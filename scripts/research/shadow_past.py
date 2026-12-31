"""What the shadow portfolios would have made on past weeks, by the application's own code.

    cd apps/api
    uv run --with pandas,pyarrow python ../../scripts/research/shadow_past.py <directory>

The directory is the one of download.py. Only the strategies that need nothing but prices can be
tried: nobody kept past sales, so those that ask for a value from sales or for grading cannot.
The results are in docs/research/v2/10_BACKTESTING_METHODOLOGY.md. They are no proof: the score was
made with these weeks in sight.
"""

import sys
from collections import defaultdict
from collections.abc import Iterable, Mapping
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from pathlib import Path
from typing import NamedTuple

import numpy as np
import pandas as pd
from backtest import FEE, FIXED, SHIPPING, TAX, TAX_FROM
from panel import MARKETS, MONTH, SEPARATOR, Panel, at, signals

from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.grading.economics import Costs as SaleCosts
from gradeorsell.modules.intelligence.heat import Moved, state_of
from gradeorsell.modules.intelligence.laboratory import (
    Costs,
    Mark,
    Seen,
    benchmark,
    performance,
    result,
)
from gradeorsell.modules.intelligence.shadow import STRATEGIES, Candidate, StrategyName, choose
from gradeorsell.modules.intelligence.trading import Route

TRIED: tuple[StrategyName, ...] = ("heat", "long_term", "diversified", "random")
BUDGETS = 100, 500, 2500, 10000
HORIZONS = 13, 26, 52
"""Weeks."""
EVERY = 4
"""Weeks between two rounds. A round each week says little more, because they overlap."""
CENT = Decimal("0.01")
ROUTE = Route.of(
    Terms(
        shipping=Decimal(str(SHIPPING)), tax_rate=Decimal(str(TAX)), tax_from=Decimal(str(TAX_FROM))
    ),
    SaleCosts(Decimal(0), Decimal(str(FEE)), Decimal(str(FIXED))),
)
COSTS = Costs(ROUTE.acquisition, ROUTE.resale)


class Line(NamedTuple):
    """One portfolio, or the benchmark of one round."""

    strategy: str
    budget: int
    weeks: int
    seen: Seen


def money(value: float) -> Decimal | None:
    return None if np.isnan(value) else Decimal(str(value)).quantize(CENT)


def _change(now: float, before: float) -> Decimal | None:
    return None if np.isnan(before) or np.isnan(now) else Decimal(str(round(now / before - 1, 6)))


def candidates(rows: pd.DataFrame) -> list[Candidate]:
    found = []
    for row in rows.itertuples():
        pay = money(float(np.fmax(row.now, row.low)))
        if pay is None:
            continue
        month = _change(row.now, row.month)
        moved = Moved(
            row.key,
            (),
            day=None,
            week=_change(row.now, row.week),
            month=month,
            quarter=_change(row.now, row.quarter),
        )
        found.append(
            Candidate(
                key=row.key,
                pay=pay,
                cost=ROUTE.acquisition(pay),
                market=MARKETS[row.market],
                set_name=row.set,
                characters=tuple(filter(None, row.characters.split(SEPARATOR))),
                heat=state_of(moved),
                place=None if month is None else float(month),
                score=None if row.jumped else row.score,
            )
        )
    return found


def _round(task: tuple[pd.Timestamp, pd.DataFrame]) -> list[Line]:
    day, rows = task
    cards = {card.key: card for card in candidates(rows)}
    first = {row.key: Mark(money(row.next), _pay(row)) for row in rows.itertuples()}
    marks = {
        weeks: {
            key: Mark(money(price)) for key, price in zip(rows.key, rows[f"at{weeks}"], strict=True)
        }
        for weeks in HORIZONS
        if rows[f"at{weeks}"].notna().any()
    }
    market = {
        weeks: benchmark(STRATEGIES["benchmark"], cards, first, prices, COSTS)
        for weeks, prices in marks.items()
    }
    found = []
    for weeks, whole in market.items():
        if whole:
            found.append(Line("benchmark", 0, weeks, Seen(day.date(), whole, whole.net)))
    for name in TRIED:
        for budget in BUDGETS:
            basket = choose(
                STRATEGIES[name], list(cards.values()), Decimal(budget), f"{day.date()}:{budget}"
            )
            keys = [str(card.key) for card in basket.cards]
            for weeks, prices in marks.items():
                made = result(keys, Decimal(budget), STRATEGIES[name], cards, first, prices, COSTS)
                whole = market[weeks]
                found.append(
                    Line(name, budget, weeks, Seen(day.date(), made, whole.net if whole else None))
                )
    return found


def _pay(row: object) -> Decimal | None:
    """Of a week later. None: nobody offered one, or there was no price."""
    price, low = row.next, row.next_low
    return None if np.isnan(price) or np.isnan(low) else money(max(price, low))


def rounds(panel: Panel, rows: pd.DataFrame) -> Iterable[tuple[pd.Timestamp, pd.DataFrame]]:
    rows = rows.assign(
        now=at(panel, panel.raw, rows, 0),
        low=at(panel, panel.low, rows, 0),
        next=at(panel, panel.raw, rows, 1),
        next_low=at(panel, panel.low, rows, 1),
        week=at(panel, panel.market, rows, -1),
        month=at(panel, panel.market, rows, -MONTH),
        quarter=at(panel, panel.market, rows, -13),
        **{f"at{weeks}": at(panel, panel.raw, rows, weeks) for weeks in HORIZONS},
    )
    days = sorted(rows.day.unique())
    for day in days[::EVERY]:
        yield pd.Timestamp(day), rows[rows.day == day]


def table(lines: Iterable[Line]) -> pd.DataFrame:
    groups: Mapping[tuple[int, str, int], list[Seen]] = defaultdict(list)
    for line in lines:
        groups[line.weeks, line.strategy, line.budget].append(line.seen)
    found = []
    for (weeks, strategy, budget), seen in sorted(groups.items()):
        # The application's own summary, with days for weeks.
        made = performance(seen, weeks * 7)
        assert made
        found.append(
            {
                "weeks": weeks,
                "strategy": strategy,
                "budget": budget or "",
                "net": made.net,
                "at market prices": made.marked,
                "ahead": made.ahead if budget else "",
                "won": made.positive,
                "worst": made.lowest,
                "best": made.highest,
                "money used": made.used,
                "cards": made.bought / made.portfolios if budget else "",
                "missed": made.missed / (made.missed + made.bought) if made.bought else "",
                "no price": made.unpriced / made.bought if made.bought else "",
                "lost": made.lost if budget else "",
                "rounds": made.portfolios,
                "periods": made.periods,
            }
        )
    return pd.DataFrame(found)


def main(directory: Path) -> None:
    pd.set_option("display.width", 250)
    panel = Panel(directory)
    run(panel, signals(panel))


def run(panel: Panel, rows: pd.DataFrame) -> None:
    with ProcessPoolExecutor() as pool:
        lines = [line for part in pool.map(_round, rounds(panel, rows)) for line in part]
    print(table(lines).map(_short).to_string(index=False))


def _short(value: object) -> object:
    return f"{value:+.2f}" if isinstance(value, Decimal | float) else value


if __name__ == "__main__":
    main(Path(sys.argv[1]))
