"""The contract of places where one card is looked up at the moment a user asks.

Unlike the price sources, nothing they answer becomes a price in our database. The user
reads it, and records a sale that fits.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from typing import Literal, Protocol

from gradeorsell.core.config import Settings
from gradeorsell.modules.marketplaces.client import PoliteClient

Kind = Literal["asking", "auction", "sold", "estimate"]
"""An asking price and a running auction are not sales, and an estimate is neither."""
WantedGrade = Literal["raw", "9", "10"]
"""PSA's 9 and 10. Others are too rare to look up by the hour."""


@dataclass(frozen=True)
class Wanted:
    name: str
    number: str
    set_name: str
    language: str
    is_sealed: bool
    grade: WantedGrade


@dataclass(frozen=True)
class Found:
    kind: Kind
    title: str
    url: str
    amount: Decimal
    currency: str
    grade: str = ""
    """As the source says it, where one title has prices of several grades."""
    at: datetime | None = None
    """When it was sold, or when the auction ends."""


@dataclass(frozen=True)
class Offered:
    """Something for sale now, as the seller describes it."""

    found: Found
    picture_url: str
    country: str
    """Where it is. Empty: not said."""
    is_graded: bool


@dataclass(frozen=True)
class LookupSource:
    key: str
    name: str
    settings_needed: tuple[str, ...]
    calls_per_day: int | None
    """What the source allows. None: it does not say."""
    is_on: Callable[[Settings], bool]
    create: Callable[[Settings, PoliteClient | None], "Lookup"]
    may_show_to_others: bool = True
    may_keep: bool = True
    """Whether an answer may be kept for an hour. Redis writes to disk, so keeping is storing."""


class Lookup(Protocol):
    calls: int
    """How many requests one search takes at most."""

    def find(self, wanted: Wanted) -> list[Found]:
        """What fits, the most relevant first."""
        ...


_BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
_GRADERS = re.compile(
    # "Ace" is a character too, and "Tag Team" a kind of card.
    r"\b(?:(?:psa|bgs|beckett|cgc|sgc|graded)\b|(?:tag|ace) ?(?:10|[1-9])\b)",
    re.IGNORECASE,
)


def words_of(wanted: Wanted) -> list[str]:
    """What sellers write: "Monkey D Luffy", and rarely what stands in brackets."""
    name = _BRACKETS.sub(" ", wanted.name).replace(".", " ")
    if wanted.is_sealed:
        return [*name.split(), *wanted.set_name.split()]
    words = [*name.split(), wanted.number]
    if wanted.language == "ja":
        words.append("Japanese")
    if wanted.grade != "raw":
        words += ["PSA", wanted.grade]
    return [word for word in words if word]


def fits(title: str, wanted: Wanted) -> bool:
    """A search engine is generous. This keeps other cards and other grades out."""
    if wanted.is_sealed:
        return True
    if wanted.number and _plain(wanted.number.split("/")[0]) not in _plain(title):
        return False
    if wanted.grade == "raw":
        return _GRADERS.search(title) is None
    return re.search(rf"\bPSA\s*{wanted.grade}\b(?!\.\d)", title, re.IGNORECASE) is not None


def _plain(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())
