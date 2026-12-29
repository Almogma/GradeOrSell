"""What an alert says, and when a user wants one."""

from collections.abc import Mapping
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from gradeorsell.core.money import Amount, Currency, Ratio, Result
from gradeorsell.modules.recommendations.rules import Category

Kind = Literal["price", "graded", "gain", "advice", "source", "server", "target"]


class AlertSettings(BaseModel):
    prices: bool = True
    min_change: Annotated[Amount, Field(ge=Decimal("0.05"), le=Decimal(10))] = Decimal("0.2")
    """0.2 is a change of 20% within a week."""
    min_value: Amount = Decimal(5)
    """In the currency of the estimate. Cheaper cards move a lot and mean little."""
    graded: bool = True
    """The value at the top grade, by the same limits as raw prices."""
    gains: bool = True
    min_gain: Amount = Decimal(20)
    """How much more grading must bring than before, in the currency of the calculation."""
    advice: bool = True
    sources: bool = True
    server: bool = True
    """Only administrators get these."""
    summary: bool = True
    """One message each day with what moved and what to sell or to grade."""
    summary_hour: Annotated[int, Field(ge=0, le=23)] = 8
    """In the time zone of the user."""


class PriceMove(BaseModel):
    before: Amount
    amount: Amount
    currency: Currency
    fraction: Ratio


class GradedMove(PriceMove):
    """The value at the top grade, from recorded sales."""


class GainMove(BaseModel):
    """What grading is expected to bring over selling raw, with the user's own odds."""

    before: Result
    amount: Result
    currency: Currency


class AdviceChange(BaseModel):
    before: Category
    now: Category


Direction = Literal["above", "below"]


class TargetReached(BaseModel):
    """The estimate rose or fell to the price that the user waited for."""

    direction: Direction
    target: Amount
    amount: Amount
    """The estimate in the currency of the target."""
    currency: Currency


class SilentSource(BaseModel):
    provider: str
    last_seen: datetime


class LateBackup(BaseModel):
    copy_kind: Literal["here", "elsewhere"]
    last: datetime | None
    """Null when none has ever succeeded."""


Details = (
    PriceMove | GradedMove | GainMove | AdviceChange | TargetReached | SilentSource | LateBackup
)
DETAILS: Mapping[Kind, type[Details]] = {
    "price": PriceMove,
    "graded": GradedMove,
    "gain": GainMove,
    "advice": AdviceChange,
    "target": TargetReached,
    "source": SilentSource,
    "server": LateBackup,
}
