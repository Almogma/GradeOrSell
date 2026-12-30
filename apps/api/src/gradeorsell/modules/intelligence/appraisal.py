"""What a card costs until it is here, and what cards like it left after a sale."""

from dataclasses import dataclass
from decimal import Decimal

from gradeorsell.modules.buying.rules import Terms, left
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.intelligence.outlook import Horizon, Market, Range, past_range


@dataclass(frozen=True)
class Appraisal:
    cost: Decimal
    """The market price with shipping and import tax."""
    change: Range
    """Of the price, before any costs."""
    net: Range
    """What is won after buying and selling, in money."""


def appraise(
    price: Decimal, score: float, market: Market, horizon: Horizon, costs: Costs, terms: Terms
) -> Appraisal:
    cost = terms.landed(price)
    change = past_range(market, horizon, score)

    def won(part: Decimal) -> Decimal:
        return left(price * (1 + part), costs, lambda _: Decimal(0)) - cost

    return Appraisal(cost, change, Range(won(change.low), won(change.middle), won(change.high)))
