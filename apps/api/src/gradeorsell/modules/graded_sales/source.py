"""What a source of completed sales of graded cards tells us."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal, get_args

from gradeorsell.modules.grading.worth import Graded

Grade = Literal["9", "10"]
"""PSA's. Nearly all advice depends on these two, and every other one costs a request more."""
GRADES: tuple[Grade, ...] = get_args(Grade)


@dataclass(frozen=True)
class Listed:
    """One printing in the source's own catalog, in the words of the label on the slab."""

    external_id: str
    title: str
    set_name: str
    number: str
    variety: str
    """Empty where the source knows of nothing special. That is no proof: see matching.py."""
    language: str
    """Our code, or empty for a language that we do not know."""
    sales: int
    """How many sales of it the source has, of every grade."""
    url: str
    """Empty when the source has no sales of it."""
    graded: int = 0
    """Copies that PSA has graded. 0: not known."""
    ten_estimate: str = ""
    """What the source thinks that a PSA 10 is worth, in dollars. Empty: it does not say."""
    released_on: str = ""
    """The day on which its set came out, as an ISO date. Empty: not known."""

    @property
    def ten_value(self) -> Decimal | None:
        try:
            return Decimal(self.ten_estimate) or None
        except InvalidOperation:
            return None


@dataclass(frozen=True)
class KnownSet:
    """A set in the source's own catalog."""

    key: str
    name: str
    year: int = 0
    """Of its release, or a year later: that is on the labels. 0: not known."""


@dataclass(frozen=True)
class Sold:
    """One completed sale of one card."""

    sold_on: date
    amount: Decimal
    currency: str
    marketplace: str
    url: str
    """At the source. Unique for the sale, so it is never stored twice."""


@dataclass(frozen=True)
class Known:
    """What one request tells about one printing."""

    sold: Mapping[Grade, list[Sold]]
    graded: Graded | None = None
    since: Mapping[Grade, date] = field(default_factory=dict)
    """The day of the oldest sale in the answer. After it, the answer names every sale."""
    quarter: Mapping[Grade, int] = field(default_factory=dict)
    """How many sales the source knows from the last 90 days. The answer names only ten."""
    new_tens: int | None = None
    """Copies that got a 10 in the last 30 days. None: not known."""
