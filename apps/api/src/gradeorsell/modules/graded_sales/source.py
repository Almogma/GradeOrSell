"""What a source of completed sales of graded cards tells us."""

from collections.abc import Collection, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Literal, Protocol, Self, get_args

from gradeorsell.modules.grading.worth import Graded
from gradeorsell.modules.pricing.graded_values import Medians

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
class Month:
    """What a PSA 10 sold for in a month, by the source's own count."""

    month: str
    """2026-01"""
    value: Decimal
    """In dollars. The source leaves out sales that look wrong, and newer ones count more."""
    sales: int


@dataclass(frozen=True)
class Known:
    """What one request tells about one printing."""

    sold: Mapping[Grade, list[Sold]]
    graded: Graded | None = None
    since: Mapping[Grade, date] = field(default_factory=dict)
    """The day of the oldest sale in the answer. After it, the answer names every sale."""
    quarter: Mapping[Grade, int] = field(default_factory=dict)
    """How many sales the source knows from the last 90 days. The answer names only ten."""
    months: tuple[Month, ...] = ()
    """Of a PSA 10, from the oldest. Empty: not known."""
    new_tens: int | None = None
    """Copies that got a 10 in the last 30 days. None: not known."""


@dataclass(frozen=True)
class ForSale:
    """A PSA 10 that somebody offers at a fixed price. An asking price, and never a sale."""

    key: str
    """Of the offer, at the source."""
    external_id: str
    """Of the printing, as in `Listed`. The source reads it off the title, and is wrong at times."""
    title: str
    """In the words of the seller."""
    amount: Decimal
    """In dollars, with what the marketplace adds for the buyer, without shipping and tax."""
    marketplace: str
    url: str
    """Where it can be bought."""
    checked_at: datetime
    """When the source last saw it for sale."""


@dataclass(frozen=True)
class Allowance:
    """Requests that may be made. A few less than a source allows, for counting that differs."""

    per_hour: int
    per_day: int


@dataclass(frozen=True)
class Limits:
    whole: Allowance
    for_people: Allowance
    """Of the whole, what the background work leaves for somebody who presses a button."""
    for_buying: Allowance
    """Of the background work, what looks for cards to buy. The rest is for the cards of users."""

    @property
    def for_owned(self) -> Allowance:
        taken = self.for_people, self.for_buying
        return Allowance(
            self.whole.per_hour - sum(part.per_hour for part in taken),
            self.whole.per_day - sum(part.per_day for part in taken),
        )


class SalesSource(Protocol):
    """A source of completed sales of graded cards, with a catalog of its own.

    It is used in a `with` block. Every method is one request, and raises
    `SourceUnavailableError` when there is no answer. An answer of another shape may raise what
    Python raises then: the caller turns that into the same.
    """

    key: str
    name: str
    limits: Limits
    complete_since: date
    """From this day on it has counted the sales of ordinary cards. Before it, a month with few
    sales says when the source began, and not that nobody bought."""

    def __enter__(self) -> Self: ...

    def __exit__(self, *error: object) -> None: ...

    def search(self, words: str) -> list[Listed]:
        """Cards by the words that `matching.words_of` makes."""
        ...

    @staticmethod
    def has_lists_of(game: str, language: str) -> bool:
        """Whether it has the sets of this game in this language."""
        ...

    def sets(self, words: str, game: str, language: str) -> list[KnownSet]: ...

    def all_sets(self, game: str, language: str, page: int) -> tuple[list[KnownSet], bool]:
        """A page of all its sets, and whether more follow."""
        ...

    def set_page(self, known: KnownSet, language: str, page: int) -> tuple[list[Listed], bool]:
        """A page of what the grading company has registered for a set, and whether more follow."""
        ...

    def about(self, entry: Listed) -> Known:
        """The newest sales of an entry that has an address."""
        ...

    def tens_for_sale(self, game: str, language: str, page: int) -> tuple[list[ForSale], bool]:
        """PSA 10 for sale below their usual price, the cheapest against it first, and whether more
        pages follow. A source that knows no offers answers with an empty list."""
        ...


class MedianSource(Protocol):
    """A source that took the medians itself. It knows cards by TCGplayer's product ids."""

    key: str
    name: str
    game: str
    language: str
    currency: str
    per_call: int
    """Products that it answers about in one request."""
    calls_per_day: int

    def __enter__(self) -> Self: ...

    def __exit__(self, *error: object) -> None: ...

    def medians(self, product_ids: Collection[str]) -> dict[str, Medians]:
        """For each that was asked for, also when nothing is known about it."""
        ...
