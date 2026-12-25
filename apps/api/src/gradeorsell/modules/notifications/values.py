"""What an alert says, and when a user wants one."""

from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from gradeorsell.core.money import Amount, Currency, Ratio
from gradeorsell.modules.recommendations.rules import Category

Kind = Literal["price", "advice", "source"]


class AlertSettings(BaseModel):
    prices: bool = True
    min_change: Annotated[Amount, Field(ge=Decimal("0.05"), le=Decimal(10))] = Decimal("0.2")
    """0.2 is a change of 20% within a week."""
    min_value: Amount = Decimal(5)
    """In the currency of the estimate. Cheaper cards move a lot and mean little."""
    advice: bool = True
    sources: bool = True


class PriceMove(BaseModel):
    before: Amount
    amount: Amount
    currency: Currency
    fraction: Ratio


class AdviceChange(BaseModel):
    before: Category
    now: Category


class SilentSource(BaseModel):
    provider: str
    last_seen: datetime


Details = PriceMove | AdviceChange | SilentSource
