"""What a source of single sales on the open market tells us, and how it is kept.

Five kinds of number are never mixed. Each has tables of its own, so none can pass for another:

- a completed sale: here, and what users recorded in `pricing.models.Sale`
- an asking price: `PriceOffer`, `MarketOffer`
- an estimate made of many sales: the market price of `PriceProduct`, and `GradedMedian`
- a provider's own value: `MarketCard.ten_estimate`
- an observation that nobody could check: here too, held back with the reason
"""

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Any, Literal, Protocol, Self

Condition = Literal[
    "near_mint",
    "lightly_played",
    "moderately_played",
    "heavily_played",
    "damaged",
    "not_understood",
]
"""`not_understood`: the marketplace states one in words that nobody here knows yet."""
Format = Literal["auction", "fixed_price", "best_offer", "unknown"]


@dataclass(frozen=True)
class Transaction:
    """One completed sale of one copy, as far as the source says it. None: it does not say."""

    external_id: str
    """At the source. The same sale never counts twice."""
    marketplace: str
    sold_on: date
    price: Decimal
    """What was paid for the card, without what the next two say."""
    currency: str
    title: str
    """In the words of the seller."""
    listing_id: str = ""
    """At the marketplace."""
    url: str = ""
    list_price: Decimal | None = None
    """What was asked for it at first."""
    is_accepted_offer: bool | None = None
    shipping: Decimal | None = None
    buyer_premium: Decimal | None = None
    condition: Condition | None = None
    """As the marketplace states it. What a seller writes in the title is no statement."""
    finish: str = ""
    """In the words of TCGplayer. Empty: it is only in the title."""
    language: str = ""
    grading_company: str | None = None
    grade: Decimal | None = None
    sale_format: Format = "unknown"
    is_odd: bool = False
    """The source itself does not count it."""
    record: dict[str, Any] = field(default_factory=dict)
    """The answer of the source as it came, so that a better reading can start from it."""


class TransactionSource(Protocol):
    """A source of single raw sales. It knows cards by TCGplayer's product ids.

    It is used in a `with` block. A method is one request, and raises `SourceUnavailableError` when
    there is no answer.
    """

    key: str
    name: str
    game: str
    language: str

    def __enter__(self) -> Self: ...

    def __exit__(self, *error: object) -> None: ...

    @staticmethod
    def calls_per_day(*, has_key: bool) -> int: ...

    def raw_sales(self, product_id: str) -> list[Transaction]:
        """The newest ones. Empty: it knows the card and no sale, or not the card."""
        ...
