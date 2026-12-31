"""Would the signals have helped? Buys what they say on past days, and sells it later.

    cd apps/api
    uv run --with pandas,pyarrow python ../../scripts/research/backtest.py <directory> [<signals>]

The directory is the one of download.py. The other file holds the signals of an earlier version of
the application, to put both beside each other; v1_signals.py makes it. What every rule is for, and
what the results mean, is in docs/research/v2/10_BACKTESTING_METHODOLOGY.md.

Nothing here chooses with a look at what came later: cards are chosen first, then somebody tries to
buy them a week later, and then they are sold, or nobody knows a price for them.
"""

import sys
import warnings
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd
from panel import MARKETS, MONTH, QUARTER, Panel, at, signals

from gradeorsell.modules.intelligence.laboratory import FEW_PERIODS, SLIP
from gradeorsell.modules.intelligence.shadow import DEARER, HIGH
from gradeorsell.modules.intelligence.signals import NEAR, PARTS, RANKED, RANKED_TO
from gradeorsell.modules.intelligence.trading import POSTAGE

warnings.simplefilter("ignore", RuntimeWarning)
HORIZONS = 4, 13, 26, 52
"""Weeks that a card is kept."""
CARDS, PER_SET, TENTHS, FEWEST = 10, 3, 10, 100
DRAWS = 10
"""Random picks for each day, so that luck does not decide how good chance is."""
SEED = 7
FEE, FIXED, SHIPPING, TAX, TAX_FROM = 0.1325, 0.40, 5.0, 0.18, 75.0
"""What the application starts with, for a buyer in Israel."""
UNSOLD = "worthless"
type Table = pd.DataFrame
type Numbers = pd.Series


@dataclass(frozen=True)
class Assumed:
    """How a purchase and a sale go. The defaults are those of the shadow portfolios."""

    tax: bool = True
    postage: float = float(POSTAGE)
    slip: float = float(SLIP)
    pay: str = "paid"
    sell: str = "raw"
    unsold: str = UNSOLD
    """A card without a price on the last day: worthless, dropped, or sold at its last price."""
    cut: float | None = None
    """The most that one card may win, as a part of what it cost."""


ASSUMPTIONS: Mapping[str, Assumed] = {
    "base": Assumed(),
    "no price: last known one": Assumed(unsold="last"),
    "no price: left out": Assumed(unsold="dropped"),
    "gains cut at 300%": Assumed(cut=3),
    "bought on the day itself": Assumed(pay="now"),
    "bought at the median offer": Assumed(pay="typical"),
    "sold at the lowest offer": Assumed(sell="low", slip=1),
    "no import tax": Assumed(tax=False),
    "as in version 1": Assumed(postage=0, slip=1, tax=False, unsold="dropped", cut=3),
}


def with_outcomes(panel: Panel, rows: Table) -> Table:
    now = at(panel, panel.raw, rows, 0)
    week, offer = at(panel, panel.raw, rows, 1), at(panel, panel.low, rows, 1)
    dearer = np.fmax(week, offer)
    last = panel.raw.ffill()
    rows = rows.assign(
        jumped=rows.jumped.astype(bool),
        now=now,
        paid=np.fmax(now, dearer),
        typical=np.fmax(np.fmax(now, dearer), at(panel, panel.mid, rows, 1)),
        # The rule of the shadow portfolios. Whoever finds the card gone keeps the money.
        is_bought=~np.isnan(week) & ~np.isnan(offer) & (dearer <= now * float(DEARER)),
        random=np.random.default_rng(SEED).random(len(rows)),
    )
    for name, weeks in (("momentum_4", MONTH), ("momentum_13", QUARTER)):
        rows[name] = now / at(panel, panel.market, rows, -weeks) - 1
    for weeks in HORIZONS:
        rows[f"raw{weeks}"] = at(panel, panel.raw, rows, 1 + weeks)
        rows[f"last{weeks}"] = at(panel, last, rows, 1 + weeks)
        lowest = at(panel, panel.low, rows, 1 + weeks)
        rows[f"low{weeks}"] = np.fmin(rows[f"raw{weeks}"], lowest)
    return rows


def net(rows: Table, weeks: int, how: Assumed) -> Numbers:
    """What is won, as a part of everything that was paid. Not a number: the card is left out."""
    order = rows[how.pay] + SHIPPING
    cost = order.where(~(how.tax & (order > TAX_FROM)), order * (1 + TAX))
    price = rows[f"last{weeks}" if how.unsold == "last" else f"{how.sell}{weeks}"]
    sale = (price * how.slip * (1 - FEE) - FIXED - how.postage).clip(lower=0)
    if how.unsold == UNSOLD:
        sale = sale.fillna(0)
    found = sale / cost - 1
    return found if how.cut is None else found.clip(upper=how.cut)


def ten_of(cards: Table, by: str) -> Table:
    """The highest, one of a character and three of a set. Equal ones in random order."""
    cards = cards.sort_values([by, "random"], ascending=False)
    cards = cards[~cards.duplicated("whom")]
    return cards[cards.groupby("set").cumcount() < PER_SET].head(CARDS)


def by_chance(cards: Table, luck: np.random.Generator) -> Table:
    draws = [ten_of(cards.assign(random=luck.random(len(cards))), "random") for _ in range(DRAWS)]
    return pd.concat(draws)


PICKS = ("score", *PARTS, "momentum_4", "momentum_13", "random")


def picked(rows: Table, picks: tuple[str, ...] = PICKS) -> dict[tuple[object, int, str], Table]:
    """The cards of each day, market and way to choose. All ways choose from the same cards: those
    that neither jumped nor fell, because the application advises against these."""
    luck, found = np.random.default_rng(SEED), {}
    for (day, market), cards in rows[~rows.jumped].groupby(["day", "market"]):
        if len(cards) >= FEWEST:
            for pick in picks:
                found[day, market, pick] = (
                    by_chance(cards, luck) if pick == "random" else ten_of(cards, pick)
                )
    return found


def results(
    rows: Table, chosen: Mapping[tuple[object, int, str], Table], weeks: int, how: Assumed
) -> Table:
    """One line for each day, market and way to choose.

    `more` is what the cards brought above all cards of the same day, market and tenth of prices.
    """
    last = rows.day.max() - pd.Timedelta(weeks=1 + weeks)
    rows = rows[(rows.day <= last) & rows.is_bought & ~rows.jumped]
    rows = rows.assign(net=net(rows, weeks, how))
    rows = rows[rows.net.notna()]
    groups = rows.groupby(["day", "market"])
    place = groups.now.rank(method="first", pct=True)
    rows["tenth"] = np.ceil(place * TENTHS).clip(1, TENTHS)
    usual = rows.groupby(["day", "market", "tenth"]).net.transform("mean")
    rows["more"] = rows.net - usual
    values = rows.set_index(["day", "key"])[["net", "more"]]
    everything = groups.net.mean()
    found = []
    for (day, market, pick), cards in chosen.items():
        if day > last or (day, market) not in everything.index:
            continue
        ours = values.reindex(pd.MultiIndex.from_product([[day], cards.key])).dropna()
        if len(ours):
            found.append(
                {
                    "day": day,
                    "market": market,
                    "pick": pick,
                    "net": ours.net.mean(),
                    "more": ours.more.mean(),
                    "winners": (ours.net > 0).mean(),
                    "bought": len(ours) / len(cards),
                    "all": everything[day, market],
                }
            )
    return pd.DataFrame(found)


def periods(days: Numbers, weeks: int) -> int:
    """How many of them can stand one after the other."""
    count, free = 0, pd.Timestamp.min
    for day in sorted(days.unique()):
        if day >= free:
            count, free = count + 1, day + pd.Timedelta(weeks=weeks)
    return count


# The 95% points of Student's t for 1 to 30 degrees of freedom, one side.
T = (
    *(6.31, 2.92, 2.35, 2.13, 2.02, 1.94, 1.89, 1.86, 1.83, 1.81),
    *(1.80, 1.78, 1.77, 1.76, 1.75, 1.75, 1.74, 1.73, 1.73, 1.72),
    *(1.72, 1.72, 1.71, 1.71, 1.71, 1.71, 1.70, 1.70, 1.70, 1.70),
)


def apart(line: Table, name: str, weeks: int) -> list[np.ndarray]:
    """The weeks in as many rows as a period is long, so that no two of a row overlap."""
    values = line.set_index("day")[name].asfreq("7D").to_numpy()
    return [found[~np.isnan(found)] for start in range(weeks) if len(found := values[start::weeks])]


def interval(line: Table, name: str, weeks: int) -> tuple[float, float, float] | None:
    """90%, and the chance of such a mean if there was nothing: the middle of all starting weeks.
    None: fewer than three periods that do not overlap, from which nothing can be said."""
    found = []
    for values in apart(line, name, weeks):
        if len(values) > FEW_PERIODS:
            mean, error = values.mean(), values.std(ddof=1) / np.sqrt(len(values))
            width = T[min(len(values) - 2, len(T) - 1)] * error
            # Student's t brought to the normal scale (Wallace). Exact enough for a table.
            free = len(values) - 1
            t = abs(mean / error) if error else 0.0
            z = np.sqrt(free * np.log1p(t * t / free)) * (8 * free + 1) / (8 * free + 3)
            found.append((mean - width, mean + width, 2 * (1 - NormalDist().cdf(z))))
    if len(found) < weeks / 2:
        return None
    low, high, chance = np.median(np.array(found), axis=0)
    return float(low), float(high), float(chance)


def summary(lines: Table, weeks: int) -> Table:
    found = []
    for (market, pick), line in lines.groupby(["market", "pick"], sort=False):
        sure, won = interval(line, "more", weeks), interval(line, "net", weeks)
        found.append(
            {
                "weeks": weeks,
                "market": MARKETS[market],
                "pick": pick,
                "net": line.net.mean(),
                "net 90%": _range(won),
                "more": line.more.mean(),
                "more 90%": _range(sure),
                "p": sure[2] if sure else np.nan,
                "winners": line.winners.mean(),
                "all": line["all"].mean(),
                "bought": line.bought.mean(),
                "worst day": line.net.min(),
                "days": len(line),
                "periods": periods(line.day, weeks),
            }
        )
    return pd.DataFrame(found)


def _range(found: tuple[float, float, float] | None) -> str:
    return "too few" if found is None else f"{found[0]:+.2f}..{found[1]:+.2f}"


def corrected(table: Table) -> Numbers:
    """Holm's correction for having looked at so many cells. It only knows those of this table."""
    order = table.p.dropna().sort_values()
    steps = order * np.arange(len(order), 0, -1)
    return steps.cummax().clip(upper=1).reindex(table.index)


def of_missing(rows: Table) -> Table:
    """How many of the bought cards have no price on the day of the sale."""
    found = []
    for weeks in HORIZONS:
        last = rows.day.max() - pd.Timedelta(weeks=1 + weeks)
        known = rows[(rows.day <= last) & rows.is_bought & ~rows.jumped]
        for name, some in (("all", known), ("80 and more", known[known.score >= HIGH])):
            share = some[f"raw{weeks}"].isna().groupby(some.market).mean()
            found += [(weeks, name, MARKETS[key], value) for key, value in share.items()]
    table = pd.DataFrame(found, columns=["weeks", "cards", "market", "share"])
    return table.pivot_table(index=["weeks", "cards"], columns="market", values="share")


def by_weather(panel: Panel, lines: Table, weeks: int) -> Table:
    """The same result in periods in which the middle card of the market rose, and in which it
    fell. A strategy that only follows its market shows here."""
    found = []
    groups = panel.cards.groupby("cat").groups
    for market, keys in groups.items():
        prices = panel.market[panel.market.columns.intersection(keys)]
        dear = prices.where(prices >= float(RANKED))
        change = (prices.shift(-weeks - 1) / dear.shift(-1) - 1).median(axis=1)
        some = lines[(lines.market == market) & (lines.pick == "score")]
        rose = change.reindex(some.day).to_numpy() > 0
        for name, part in (("rose", some[rose]), ("fell", some[~rose])):
            if len(part):
                found.append(
                    {
                        "weeks": weeks,
                        "market": MARKETS[market],
                        "the market": name,
                        "net": part.net.mean(),
                        "more": part.more.mean(),
                        "all": part["all"].mean(),
                        "days": len(part),
                        "periods": periods(part.day, weeks),
                    }
                )
    return pd.DataFrame(found)


def walk_forward(lines: Table, weeks: int, least: int = 3) -> Table:
    """Each week the way that was best until then, by nothing but sales that were over by then.

    Whoever looks at all weeks and names the best one afterwards promises too much. This is what
    somebody would have got who had to name it before.
    """
    found = []
    for market, table in lines[lines.pick != "random"].groupby("market"):
        wide = table.pivot_table(index="day", columns="pick", values="more")
        money = table.pivot_table(index="day", columns="pick", values="net")
        for day in wide.index:
            over = wide[wide.index <= day - pd.Timedelta(weeks=weeks + 1)]
            if periods(over.index.to_series(), weeks) < least:
                continue
            best = over.mean().idxmax()
            found.append((market, day, best, wide[best][day], money[best][day], wide.score[day]))
    if not found:
        return pd.DataFrame()
    table = pd.DataFrame(found, columns=["market", "day", "best", "more", "net", "score"])
    rows = []
    for market, line in table.groupby("market"):
        rows.append(
            {
                "weeks": weeks,
                "market": MARKETS[market],
                "more": line.more.mean(),
                "90%": _range(interval(line, "more", weeks)),
                "more of the score": line.score.mean(),
                "net": line.net.mean(),
                "chosen": ", ".join(
                    f"{name} {share:.0%}"
                    for name, share in line.best.value_counts(normalize=True).items()
                ),
                "periods": periods(line.day, weeks),
            }
        )
    return pd.DataFrame(rows)


def order(rows: Table, names: tuple[str, ...]) -> Table:
    """How well the places by each signal go together with the places by the change of price."""
    found = []
    for weeks in HORIZONS:
        some = rows[~rows.jumped].assign(change=rows[f"raw{weeks}"] / rows.now)
        some = some[some.change.notna()]
        lines = []
        for (day, market), cards in some.groupby(["day", "market"]):
            if len(cards) >= FEWEST:
                places = cards[list(names)].rank().corrwith(cards.change.rank())
                lines.append({"day": day, "market": market, **places})
        for market, line in pd.DataFrame(lines).groupby("market"):
            for name in names:
                found.append(
                    {
                        "signal": name,
                        "cell": f"{weeks}w {MARKETS[market]}",
                        "mean": line[name].mean(),
                    }
                )
    return pd.DataFrame(found).pivot_table(index="signal", columns="cell", values="mean")


def show(table: Table) -> str:
    return table.round(3).to_string(index=False)


def main(directory: Path, old: Path | None) -> None:
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    pd.set_option("display.max_rows", 400)
    panel = Panel(directory)
    print(
        f"{len(panel.days)} weeks from {panel.days[0]:%Y-%m-%d} to {panel.days[-1]:%Y-%m-%d}, "
        f"{panel.cards.index.nunique()} printings in the archive, "
        f"{panel.unlisted:.2%} of the price lines have no card in today's lists"
    )
    versions = {"2": signals(panel)}
    if old:
        versions["1"] = pd.read_parquet(old)
    for name, rows in versions.items():
        rows = rows.sort_values(["day", "market", "key"], ignore_index=True)
        versions[name] = rows = with_outcomes(panel, rows)
        ranked = rows.groupby("market")
        print(
            f"Version {name}: {len(rows)} signals of {rows.key.nunique()} printings,",
            ", ".join(f"{MARKETS[key]} {some.key.nunique()}" for key, some in ranked),
            f"| jumped or fell {rows.jumped.mean():.0%},",
            f"bought a week later {rows.is_bought.mean():.0%}",
        )
    rows, base = versions["2"], ASSUMPTIONS["base"]
    chosen = picked(rows)
    print("\n1. No price on the day of the sale\n", of_missing(rows).round(3).to_string())
    tables, lines = [], {}
    for weeks in HORIZONS:
        lines[weeks] = results(rows, chosen, weeks, base)
        tables.append(summary(lines[weeks], weeks))
    table = pd.concat(tables, ignore_index=True)
    table["p, corrected"] = corrected(table[table.pick != "random"])
    print("\n2. Ten cards, after all costs\n" + show(table))
    names = ("score", *PARTS, "momentum_4", "momentum_13")
    print(
        "\n3. Rank correlation with the change of price\n", order(rows, names).round(2).to_string()
    )
    print("\n4. The score under other assumptions: net / more / all")
    found = {}
    for name, how in ASSUMPTIONS.items():
        for weeks in HORIZONS[1:]:
            some = results(
                rows, {key: one for key, one in chosen.items() if key[2] == "score"}, weeks, how
            )
            for market, line in some.groupby("market"):
                found[name, f"{weeks}w {MARKETS[market]}"] = (
                    f"{line.net.mean():+.2f}/{line.more.mean():+.2f}/{line['all'].mean():+.2f}"
                )
    print(pd.Series(found).unstack(sort=False).to_string())
    print("\n5. In a rising and in a falling market")
    print(show(pd.concat([by_weather(panel, lines[weeks], weeks) for weeks in HORIZONS])))
    print("\n6. The way to choose that was best until then")
    print(show(pd.concat([walk_forward(lines[weeks], weeks) for weeks in HORIZONS])))
    if old:
        print("\n7. Version 1 and version 2, with the costs and sales of this backtest")
        compare(panel, versions, base)


def compare(panel: Panel, versions: Mapping[str, Table], how: Assumed) -> None:
    """Each version chooses from what it would have ranked. `more` is measured against the same
    cards for both: everything that was offered near its price, whether a version ranked it or not.
    """
    index = panel.days.get_indexer(sorted(versions["2"].day.unique()))
    every = []
    for place in index:
        day = panel.days[place]
        price, low = panel.raw.iloc[place], panel.low.iloc[place]
        is_offered = price.between(float(RANKED), float(RANKED_TO)) & (low <= price * float(NEAR))
        keys = price.index[is_offered]
        every.append(
            pd.DataFrame({"key": keys, "day": day, "market": panel.cards.cat[keys].values})
        )
    pool = pd.concat(every, ignore_index=True).assign(jumped=False)
    pool = with_outcomes(panel, pool)
    found = []
    for name, rows in versions.items():
        # Version 1 only warned of a jump and bought all the same when it stood high.
        chosen = picked(rows, ("score",))
        for weeks in HORIZONS:
            some = summary(results(pool, chosen, weeks, how), weeks)
            found.append(some.assign(version=name))
    table = pd.concat(found).sort_values(["weeks", "market", "version"])
    columns = ["weeks", "market", "version", "net", "more", "more 90%", "winners", "bought"]
    print(table[[*columns, "worst day", "periods"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]) if len(sys.argv) > 2 else None)
