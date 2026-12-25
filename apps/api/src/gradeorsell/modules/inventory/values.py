"""Values that other modules use too."""

from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AfterValidator, Field

from gradeorsell.core.money import Amount

Condition = Literal["near_mint", "lightly_played", "moderately_played", "heavily_played", "damaged"]
GradingCompany = Literal["PSA", "BGS", "CGC", "SGC", "TAG", "ACE", "Other"]


def _grade_step(value: Decimal) -> Decimal:
    if value * 2 != int(value * 2):
        raise ValueError("grades go in steps of 0.5")
    return value


Grade = Annotated[Amount, Field(ge=1, le=10), AfterValidator(_grade_step)]
