"""How much a card is wanted, by counted sales of its PSA 9 and 10. Pure functions.

Only completed sales count: no offers, no searches and no guess. Nobody counts the sales of raw
copies, so these stand in for them. What that can and cannot say is in docs/research/DEMAND.md.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal, Self

from gradeorsell.modules.graded_sales.source import Grade, Month

Pace = Literal["often", "steady", "seldom", "hardly"]
"""At least one sale in a week, in a month, in a quarter, or not even that."""
WEEKS, MONTHS = 13, 3
"""In the 90 days that are counted."""
FEWEST = 10
"""Sales in the three months before, from which on a change says something."""


@dataclass(frozen=True)
class Turnover:
    """Sales of a PSA 10 in the last three whole months, and in the three before them."""

    recent: int
    before: int


@dataclass(frozen=True)
class Demand:
    quarter: int
    """Sales of a PSA 9 or 10 in 90 days, by all sellers together."""
    turnover: Turnover | None
    """None: not counted by month, or the source did not count long enough."""

    @property
    def pace(self) -> Pace:
        if self.quarter >= WEEKS:
            return "often"
        if self.quarter >= MONTHS:
            return "steady"
        return "seldom" if self.quarter else "hardly"

    @classmethod
    def of(cls, cards: Iterable[Self]) -> Self:
        """Of several cards together."""
        found = list(cards)
        counted = [card.turnover for card in found if card.turnover]
        both = Turnover(sum(one.recent for one in counted), sum(one.before for one in counted))
        return cls(sum(card.quarter for card in found), both if counted else None)


def demand_of(
    quarter: Mapping[Grade, int], months: Sequence[Month], today: date, complete_since: date
) -> Demand | None:
    """None when nobody counted."""
    if not quarter:
        return None
    return Demand(sum(quarter.values()), _turnover(months, today, complete_since))


def change_against(demand: Demand, market: Demand) -> float | None:
    """How the sales changed, against those of the whole market. 0.5 is half as many more.

    In some months everybody buys more. That says nothing about one character.
    """
    own, all_cards = demand.turnover, market.turnover
    if own is None or all_cards is None or own.before < FEWEST or not all_cards.recent:
        return None
    return (own.recent / own.before) / (all_cards.recent / all_cards.before) - 1


def _turnover(months: Sequence[Month], today: date, complete_since: date) -> Turnover | None:
    names = [_months_before(today, back) for back in range(1, 7)]
    if not months or names[-1] < f"{complete_since:%Y-%m}":
        return None
    sales = {month.month: month.sales for month in months}
    counts = [sales.get(name, 0) for name in names]
    return Turnover(sum(counts[:3]), sum(counts[3:]))


def _months_before(day: date, back: int) -> str:
    year, month = divmod(day.year * 12 + day.month - 1 - back, 12)
    return f"{year:04}-{month + 1:02}"
