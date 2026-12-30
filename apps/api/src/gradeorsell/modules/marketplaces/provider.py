"""The contract that every price source implements. See docs/ARCHITECTURE.md."""

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Literal, Protocol, runtime_checkable

from gradeorsell.modules.catalog.games import Trait
from gradeorsell.modules.catalog.identity import Kind


@dataclass(frozen=True)
class Quote:
    """An estimate by the source. It is not a sale."""

    amount: Decimal
    currency: str
    low: Decimal | None = None


@dataclass(frozen=True)
class ListedProduct:
    """One printing in the source's own catalog, in words we can compare."""

    external_id: str
    game: str
    kind: Kind
    language: str
    set_code: str
    set_name: str
    name: str
    """As the source writes it, often with the printing in brackets."""
    number: str
    rarity: str
    finish: str
    url: str
    quote: Quote | None
    """None when the source lists the product without a price."""
    traits: Mapping[Trait, list[str]] = field(default_factory=dict)
    released_on: date | None = None
    """When its set came out."""
    picture_url: str = ""
    """A small picture of it, for the browser to load from there. See `pictures.py`."""


@dataclass(frozen=True)
class PastPrices:
    """What the source said on an earlier day, by external id. None: no price that day."""

    observed_at: datetime
    quotes: dict[str, Quote | None]


@dataclass(frozen=True)
class ProviderRights:
    """The licence terms that the application enforces."""

    may_show_to_others: bool
    """False: only for the person who runs the application, so not in a public service."""


Catalog = Literal["tcgplayer", ""]
"""Whose numbers a source uses for its products. With TCGplayer's, an external id is that number,
a colon and the finish. Other sources can then be asked about the same product. Empty: its own."""


class PriceProvider(Protocol):
    key: str
    name: str
    rights: ProviderRights
    catalog: Catalog
    is_near_mint: bool
    """The estimates are for Near Mint copies. False: the source does not say."""
    is_low_for_ebay: bool
    """Completed sales on eBay were found to be higher more often than not."""

    def covers(self, game: str, language: str) -> bool:
        """Whether this is where to look for cards of this game in this language."""
        ...

    def version(self) -> str:
        """Changes when the source has new data."""
        ...

    def parts(self) -> list[str]:
        """The source's offer in pieces that are each fetched in a few minutes."""
        ...

    def products(self, part: str) -> Iterator[list[ListedProduct]]:
        """Everything in one part, in batches."""
        ...


@runtime_checkable
class HasPastPrices(Protocol):
    """A source that also publishes its earlier prices."""

    def past_days(self, today: date) -> list[date]:
        """The days worth fetching, the oldest first."""
        ...

    def past_prices(self, day: date) -> PastPrices | None:
        """None when the source has nothing for that day."""
        ...
