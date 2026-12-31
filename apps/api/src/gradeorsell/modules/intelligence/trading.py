"""What it costs to buy a card and what a sale of it leaves. Pure functions, in dollars."""

from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Self

from gradeorsell.modules.buying.rules import Terms, resale_of
from gradeorsell.modules.grading.economics import Costs

POSTAGE = Decimal(5)
"""To the buyer. The usual costs of a sale start at 40 cents, and nobody sends a card for that."""


@dataclass(frozen=True)
class Route:
    """The way of a card from a seller to the user and on to the next buyer."""

    terms: Terms
    costs: Costs

    @classmethod
    def of(cls, terms: Terms, costs: Costs) -> Self:
        """A user who entered at least the postage has thought of it."""
        fixed = costs.selling_fixed
        with_postage = fixed if fixed >= POSTAGE else fixed + POSTAGE
        return cls(terms, replace(costs, selling_fixed=with_postage))

    def acquisition(self, price: Decimal) -> Decimal:
        """With shipping and import tax. Every card comes from a seller of its own."""
        return self.terms.landed(price)

    def resale(self, value: Decimal) -> Decimal:
        """What a sale at this price leaves, before what was paid."""
        return resale_of(value, self.costs)

    def round_trip(self, price: Decimal) -> Decimal:
        """What is lost when a card is bought and sold for the same price, as a part of what it
        cost."""
        paid = self.acquisition(price)
        return (paid - self.resale(price)) / paid
