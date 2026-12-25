"""What a person assumes about grading one card, as it is sent, stored and evaluated."""

from decimal import Decimal
from typing import Annotated, Any, Self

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
    """Null: not filled in. Without it nothing is calculated."""
    shipping: Amount = ZERO
    """Both ways, with insurance."""
    other_costs: Amount = ZERO
    """Such as import tax."""
    selling_rate: Fraction = ZERO
    """Marketplace, payment and currency conversion fees together."""
    selling_fixed: Amount = ZERO
    """For each sale, with shipping to the buyer."""

    def costs(self) -> Costs | None:
        if self.grading_fee is None:
            return None
        return Costs(
            grading=self.grading_fee + self.shipping + self.other_costs,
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

    def possible(self) -> list[Outcome]:
        return [
            Outcome(item.grade, item.value, item.probability, item.upcharge)
            for item in self.outcomes
        ]


USUAL_GRADES = (Decimal(10), Decimal(9), Decimal(8), None)


def new_scenario(costs: UsualCosts) -> Scenario:
    """No odds and no graded values: nobody knows them for this card."""
    return Scenario(
        **{name: getattr(costs, name) for name in UsualCosts.model_fields},
        outcomes=[PossibleGrade(grade=grade) for grade in USUAL_GRADES],
    )
