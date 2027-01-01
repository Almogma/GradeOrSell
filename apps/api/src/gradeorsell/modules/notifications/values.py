"""What an alert says, and when a user wants one."""

from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from gradeorsell.core.money import Amount, Currency, Ratio, Result
from gradeorsell.modules.recommendations.rules import Category

Kind = Literal[
    "price", "graded", "gain", "advice", "source", "server", "target", "buy", "watch", "health"
]

Group = Literal["action", "update"]
"""What asks for something, and what is only good to know."""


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
    buying: bool = True
    """Cards of the page "What to buy", whether or not the user has them."""
    min_buy_gain: Annotated[Amount, Field(ge=Decimal("0.5"), le=Decimal(5))] = Decimal("0.5")
    """What a PSA 10 has to bring on everything that is paid. 0.5 is 50%, as on the page."""
    summary: bool = True
    """One message each day with what moved and what to sell or to grade. Updates are told outside
    the application only there."""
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


class WorthThePrice(BaseModel):
    """The market price of a raw card fell to where a PSA 10 brings the gain that is wanted.

    It is no offer. The card is named here, because it may be in no collection.
    """

    product_id: UUID
    name: str
    number: str
    version: str
    set_name: str
    language: str
    before: Amount
    """The market price a week ago."""
    amount: Amount
    most: Amount
    """Up to where it pays, without shipping and tax."""
    currency: Currency
    gain: Ratio
    """At the market price, when the card gets a PSA 10."""
    average: Ratio
    """Over all grades, as a part of what is paid. Often a loss, although a 10 pays."""
    wanted: Ratio
    """The gain that the user had asked for."""


class WatchReached(BaseModel):
    """A card of the watchlist rose or fell to the price that the user waits for."""

    product_id: UUID
    name: str
    number: str
    version: str
    set_name: str
    language: str
    grade: Literal["raw", "10"]
    direction: Direction
    target: Amount
    amount: Amount
    """Today, in the currency of the target."""
    currency: Currency
    sales: int | None
    """That it rests on. Null: the market price of a raw copy."""
    last_sold_on: date | None = None
    """Null for an alert from before it was kept."""


class SilentSource(BaseModel):
    provider: str
    last_seen: datetime
    game: str | None = None
    language: str | None = None
    """Both null: nothing came from it at all. Else only this market stopped."""


class LateBackup(BaseModel):
    """Work of the server that is overdue: a backup, or the daily ranking of the market."""

    copy_kind: Literal["here", "elsewhere", "ranking"]
    last: datetime | None
    """Null when none has ever succeeded."""


class HealthProblem(BaseModel):
    """Why the numbers of the market may be wrong or old. Only administrators can do something."""

    problem: Literal["unusual_ranking", "job", "queue", "discrepancy", "update"]
    subject: str
    """The market as "one-piece en", the name of the worker or of the check. Empty: the rest."""
    since: date | None
    """Null when the work has never succeeded. For an update, the day it failed."""


Details = (
    PriceMove
    | GradedMove
    | GainMove
    | AdviceChange
    | TargetReached
    | WorthThePrice
    | WatchReached
    | SilentSource
    | LateBackup
    | HealthProblem
)
DETAILS: Mapping[Kind, type[Details]] = {
    "price": PriceMove,
    "graded": GradedMove,
    "gain": GainMove,
    "advice": AdviceChange,
    "target": TargetReached,
    "buy": WorthThePrice,
    "watch": WatchReached,
    "source": SilentSource,
    "server": LateBackup,
    "health": HealthProblem,
}
