"""What a source of completed sales of graded cards tells us."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal, get_args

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


@dataclass(frozen=True)
class Sold:
    """One completed sale of one card."""

    sold_on: date
    amount: Decimal
    currency: str
    marketplace: str
    url: str
    """At the source. Unique for the sale, so it is never stored twice."""
