"""The contract that every price source implements. See docs/ARCHITECTURE.md."""

from collections.abc import Iterator
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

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


@dataclass(frozen=True)
class ProviderRights:
    """The licence terms that the application enforces."""

    may_show_to_others: bool
    """False: only for the person who runs the application, so not in a public service."""


class PriceProvider(Protocol):
    key: str
    name: str
    rights: ProviderRights

    def version(self) -> str:
        """Changes when the source has new data."""
        ...

    def parts(self) -> list[str]:
        """The source's offer in pieces that are each fetched in a few minutes."""
        ...

    def products(self, part: str) -> Iterator[list[ListedProduct]]:
        """Everything in one part, in batches."""
        ...
