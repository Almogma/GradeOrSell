"""Does a card cost less than selling it again would leave? Pure functions, in dollars.

    gap = what a careful sale leaves - everything that buying costs
    margin = gap / everything that buying costs

Without a value from real sales there is no answer. It says nothing about later prices.
See docs/research/v2/07_UNDERVALUED_CARD_ENGINE.md.
"""

from dataclasses import dataclass
from decimal import Decimal

from gradeorsell.modules.buying.titles import TOO_CHEAP
from gradeorsell.modules.intelligence.trading import Route
from gradeorsell.modules.intelligence.valuation import Value


@dataclass(frozen=True)
class Deal:
    pay: Decimal
    """The cheapest offer. An asking price, in a condition that nobody states."""
    cost: Decimal
    resale: Decimal
    """Net, at the low end of the value."""
    gap: Decimal
    margin: Decimal
    usual_gap: Decimal
    """The same at the middle of the value."""
    is_too_cheap: bool
    """Offers that far below the sales are mostly another card, a damaged one or a fake."""

    @property
    def pays(self) -> bool:
        return self.gap > 0 and not self.is_too_cheap


def deal(value: Value | None, asked: Decimal | None, route: Route) -> Deal | None:
    if value is None or asked is None or asked <= 0:
        return None
    cost, resale = route.acquisition(asked), route.resale(value.low)
    return Deal(
        pay=asked,
        cost=cost,
        resale=resale,
        gap=resale - cost,
        margin=(resale - cost) / cost,
        usual_gap=route.resale(value.amount) - cost,
        is_too_cheap=asked < value.amount * TOO_CHEAP,
    )
