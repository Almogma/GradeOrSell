"""Past weeks as tables, and the signals of the application on each of them."""

import json
from concurrent.futures import ProcessPoolExecutor
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import numpy as np
import pandas as pd

from gradeorsell.modules.intelligence.signals import PARTS, Listing, rank

MARKETS = {3: "pokemon en", 68: "one-piece en", 85: "pokemon ja"}
QUARTER, MONTH = 13, 4
"""Weeks."""
SEPARATOR = "|"


class Panel:
    """Weekly prices. In `market`, `low` and `mid` a price that is missing for up to two weeks is
    the one before it. `raw` has the holes, so that nobody buys or sells at a price that was not
    there.
    """

    def __init__(self, directory: Path) -> None:
        frames = []
        for file in sorted((directory / "days").glob("*.parquet")):
            frame = pd.read_parquet(file)
            frame["day"] = pd.Timestamp(file.stem)
            frames.append(frame)
        rows = pd.concat(frames)
        rows["key"] = rows.pid.astype(str) + ":" + rows.fin
        cards = _cards(directory / "lists")
        self.unlisted = 1 - rows.pid.isin(cards.index).mean()
        cards = cards[(cards.number != "") | (cards.rarity != "")]
        rows = rows[rows.pid.isin(cards.index)]
        first = rows.drop_duplicates("key")[["key", "pid", "cat", "fin"]]
        self.cards = first.join(cards, on="pid").set_index("key")
        table = {
            name: rows.pivot_table(index="day", columns="key", values=name, aggfunc="first")
            for name in ("mkt", "low", "mid")
        }
        self.raw = table["mkt"].where(table["mkt"] > 0)
        self.market = self.raw.ffill(limit=2)
        self.low, self.mid = (
            table[name].reindex(columns=self.market.columns).ffill(limit=2)
            for name in ("low", "mid")
        )
        self.days = self.market.index
        same = self.market.round(2).diff().abs().lt(0.005)
        since = pd.DataFrame(
            np.repeat(self.days.to_numpy()[:, None], self.market.shape[1], axis=1),
            index=self.days,
            columns=self.market.columns,
        )
        # Since when each price is what it is, and when there last was one.
        self.moved = since.mask(same).ffill()
        self.priced = since.where(self.raw.notna()).ffill()
        first = self.raw.apply(pd.Series.first_valid_index)
        # Whoever has a price in the first four weeks may be older than the prices reach.
        self.first = first.where(first > self.days[4])
        assert set(np.diff(self.days)) == {np.timedelta64(timedelta(weeks=1))}


def _cards(directory: Path) -> pd.DataFrame:
    rows = []
    for category in MARKETS:
        lists = json.loads((directory / f"{category}.json").read_text())
        groups = {group["groupId"]: group for group in lists["groups"]}
        for item in lists["products"]:
            details = {detail["name"]: detail["value"] for detail in item.get("extendedData", [])}
            group = groups[item["groupId"]]
            rows.append(
                {
                    "pid": item["productId"],
                    "name": item["name"],
                    "set": group["name"],
                    "released": pd.Timestamp(group["publishedOn"][:10]),
                    "number": details.get("Number", ""),
                    "rarity": details.get("Rarity", ""),
                    "type": details.get("CardType") or details.get("Card Type", ""),
                }
            )
    return pd.DataFrame(rows).drop_duplicates("pid").set_index("pid")


def _money(value: float) -> Decimal | None:
    return None if np.isnan(value) or value <= 0 else Decimal(str(round(float(value), 2)))


def listings(frame: pd.DataFrame, day: date) -> list[Listing]:
    """The cards of `week_of` as the application would have seen them on that day."""
    return [
        Listing(
            row.Index,
            row.name,
            row.set,
            row.rarity,
            row.fin,
            Decimal(str(round(row.price, 2))),
            _money(row.low),
            row.released.date(),
            _money(row.month),
            _money(row.quarter),
            row.type,
            None if pd.isna(row.first) else row.first.date(),
            row.priced.date(),
            row.moved.date(),
            weekly_lows=tuple(
                found
                for low in (row.low3, row.low2, row.low1, row.low)
                if (found := _money(low)) is not None
            ),
        )
        for row in frame.itertuples(name="Row")
    ]


def _ranked(task: tuple[pd.Timestamp, int, pd.DataFrame]) -> pd.DataFrame:
    day, market, frame = task
    return pd.DataFrame(
        [
            {
                "key": signal.key,
                "day": day,
                "market": market,
                "score": signal.score,
                # A card of nobody is like no other.
                "whom": next(iter(signal.characters), signal.key),
                "characters": SEPARATOR.join(signal.characters),
                "jumped": signal.jumped or signal.fell,
                "unknown": len(signal.unknown),
                **signal.parts,
            }
            for signal in rank(listings(frame, day.date()), day.date())
        ],
        columns=[
            *("key", "day", "market", "score", "whom", "characters", "jumped", "unknown"),
            *PARTS,
        ],
    )


def week_of(panel: Panel, index: int) -> pd.DataFrame:
    """Prices, offers and history of all cards in one week, with nothing of later ones."""
    frame = panel.cards.assign(
        price=panel.market.iloc[index],
        low=panel.low.iloc[index],
        month=panel.market.iloc[index - MONTH],
        quarter=panel.market.iloc[index - QUARTER],
        first=panel.first,
        moved=panel.moved.iloc[index],
        priced=panel.priced.iloc[index],
        low1=panel.low.iloc[index - 1],
        low2=panel.low.iloc[index - 2],
        low3=panel.low.iloc[index - 3],
    )
    return frame[frame.price >= 5]


def signals(panel: Panel, every: int = 1) -> pd.DataFrame:
    """What the application would have said, with nothing but the prices up to that day. From the
    first week that has the history the application asks for: leaving out bad first weeks was one of
    the faults of the first backtest."""
    tasks = []
    for index in range(QUARTER, len(panel.days), every):
        frame = week_of(panel, index)
        tasks += [(panel.days[index], cat, part) for cat, part in frame.groupby("cat")]
    with ProcessPoolExecutor() as pool:
        found = pd.concat(pool.map(_ranked, tasks), ignore_index=True)
    return found.merge(panel.cards[["set"]], left_on="key", right_index=True)


def at(panel: Panel, table: pd.DataFrame, rows: pd.DataFrame, weeks: int) -> np.ndarray:
    """The value of each row's card so many weeks after its day. Not a number: not known."""
    place = panel.days.get_indexer(rows.day) + weeks
    column = table.columns.get_indexer(rows.key)
    found = np.full(len(rows), np.nan)
    inside = (place >= 0) & (place < len(table))
    found[inside] = table.to_numpy()[place[inside], column[inside]]
    return found
