"""What a person assumes about grading one card, as it is sent, stored and evaluated."""

from collections.abc import Callable, Mapping
from decimal import Decimal
from typing import Annotated, Any, Literal, Self

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    PlainSerializer,
    WithJsonSchema,
    model_validator,
)

from gradeorsell.core.money import Amount, Currency, plain
from gradeorsell.modules.grading.economics import Costs, Outcome
from gradeorsell.modules.grading.fees import PSA
from gradeorsell.modules.inventory.values import Grade, GradingCompany


def _refuse_numbers(value: Any) -> Any:
    if not isinstance(value, str | Decimal):
        raise ValueError("send fractions as strings")
    return value


Fraction = Annotated[
    Decimal,
    BeforeValidator(_refuse_numbers),
    Field(ge=0, le=1, max_digits=7, decimal_places=6, allow_inf_nan=False),
    PlainSerializer(plain, return_type=str),
    WithJsonSchema({"type": "string", "examples": ["0.13"]}),
]
ZERO = Decimal(0)

FeeSource = Literal["own", "price_list"]
"""An amount of the user's, or what the company's price list says for the value of the card."""


class PossibleGrade(BaseModel):
    grade: Grade | None
    """Null: returned without a grade."""
    value: Amount | None = None
    """Without a grade, null means that the card is worth what it was before."""
    probability: Fraction = ZERO
    """The user's own assumption, never a prediction by this application."""
    upcharge: Amount = ZERO


class UsualCosts(BaseModel):
    """What grading and selling cost. The same from card to card."""

    company: GradingCompany = "PSA"
    currency: Currency
    grading_fee: Amount | None = None
    """Null: not filled in. Without it nothing is calculated, unless the price list is used."""
    fees: FeeSource = "own"
    has_bulk: bool = False
    """The user can use the level for members, with enough cards at a time."""
    sending: Amount = ZERO
    """To the company, with insurance."""
    shipping: Amount = ZERO
    """The way back, with insurance."""
    other_costs: Amount = ZERO
    """Such as handling, sleeves and import tax."""
    selling_rate: Fraction = ZERO
    """Marketplace, payment and currency conversion fees together."""
    selling_fixed: Amount = ZERO
    """For each sale, with shipping to the buyer."""

    @model_validator(mode="after")
    def check_price_list(self) -> Self:
        if self.fees == "price_list" and self.company != PSA.company:
            raise ValueError("there is no price list for this company")
        return self

    def costs(self, listed_fee: Decimal | None = None) -> Costs | None:
        """`listed_fee` is that of the price list, in the currency of these costs."""
        fee = self.grading_fee if self.fees == "own" else listed_fee
        if fee is None:
            return None
        return Costs(
            grading=fee + self.sending + self.shipping + self.other_costs,
            selling_rate=self.selling_rate,
            selling_fixed=self.selling_fixed,
        )


class Scenario(UsualCosts):
    raw_value: Amount | None = None
    """Null: use the current estimate, if it is in this currency."""
    outcomes: Annotated[list[PossibleGrade], Field(min_length=1, max_length=20)]

    @model_validator(mode="after")
    def check(self) -> Self:
        grades = [item.grade for item in self.outcomes]
        if len(set(grades)) != len(grades):
            raise ValueError("each grade can be there once")
        if all(grade is None for grade in grades):
            raise ValueError("at least one grade is required")
        return self

    def possible(self, known: Mapping[Decimal, Decimal] | None = None) -> list[Outcome]:
        """`known` are values by grade, for those that the user left empty."""
        found = known or {}
        return [
            Outcome(
                item.grade,
                found.get(item.grade)
                if item.value is None and item.grade is not None
                else item.value,
                item.probability,
                item.upcharge,
            )
            for item in self.outcomes
        ]


# Where nothing is filled in. In dollars, with where they come from in docs/GRADING_ECONOMICS.md.
SENDING, RETURN_SHIPPING = Decimal("2.50"), Decimal("5.70")
SELLING_RATE, SELLING_FIXED = Decimal("0.1325"), Decimal("5.4")


def starting_costs(currency: Currency, in_currency: Callable[[Decimal], Decimal]) -> UsualCosts:
    """What can be known before the user fills anything in."""
    return UsualCosts(
        currency=currency,
        fees="price_list",
        sending=in_currency(SENDING),
        shipping=in_currency(RETURN_SHIPPING),
        selling_rate=SELLING_RATE,
        selling_fixed=in_currency(SELLING_FIXED),
    )


def with_sending(
    saved: Mapping[str, Any], in_currency: Callable[[Decimal], Decimal]
) -> Mapping[str, Any]:
    """Costs that were saved before sending had a field of its own.

    With the price list they came from our estimates, which said that sending is missing. Costs
    that a user made up were asked for both ways.
    """
    if "sending" in saved or saved.get("fees") != "price_list":
        return saved
    return {**saved, "sending": in_currency(SENDING)}


USUAL_GRADES = (Decimal(10), Decimal(9), Decimal(8), None)


def new_scenario(costs: UsualCosts) -> Scenario:
    """No odds and no graded values: nobody knows them for this card."""
    return Scenario(
        **{name: getattr(costs, name) for name in UsualCosts.model_fields},
        outcomes=[PossibleGrade(grade=grade) for grade in USUAL_GRADES],
    )
