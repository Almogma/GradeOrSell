"""Whether a price can be relied on, before anything is concluded from it. Pure functions.

What cannot be answered counts as a fault: a card is left out until its price is known to be sound,
not until somebody shows that it is wrong. The rules and what each of them leaves out of the real
market are in docs/research/v2/04_TRANSACTION_LEVEL_ARCHITECTURE.md.
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import Literal, Protocol

FRESH = timedelta(days=3)
"""The source publishes every day. An older price is not today's."""
STANDS = timedelta(weeks=8)
"""A price that did not move for so long is one old sale and not a market."""
CURRENCY = "USD"
"""All of the ranking is in dollars, and nothing is converted: a rate would look like a change."""
OLDER_THAN = 2017
"""Sets before this year have dear near mint prices and mostly played copies. Of 41 such cards 38
were more than a quarter away from a second source."""
AGREES = Decimal("0.25")
"""How far a second source may be from the price."""

Fault = Literal["stale", "currency", "standing", "no_history", "unconfirmed", "contradicted"]


class Dated(Protocol):
    """Where a price is from and how old it is."""

    @property
    def currency(self) -> str: ...
    @property
    def priced_on(self) -> date | None:
        """The day on which the source last gave it."""
        ...

    @property
    def moved_on(self) -> date | None:
        """Since when it is this very price."""
        ...


class Priced(Dated, Protocol):
    """What is known about a price."""

    @property
    def price(self) -> Decimal: ...
    @property
    def released_on(self) -> date | None: ...
    @property
    def month_ago(self) -> Decimal | None: ...
    @property
    def second(self) -> Decimal | None:
        """What another source says that copies sold for. None: no other one knows the card."""
        ...


def agrees(price: Decimal, second: Decimal) -> bool:
    return second * (1 - AGREES) <= price <= second * (1 + AGREES)


def price_fault(card: Dated, today: date) -> Fault | None:
    """Why the price says nothing about today, not even about other cards."""
    if card.priced_on is None or today - card.priced_on > FRESH:
        return "stale"
    if card.currency != CURRENCY:
        return "currency"
    if card.moved_on is None:
        return "no_history"
    if today - card.moved_on >= STANDS:
        return "standing"
    return None


def fault_of(card: Priced, today: date) -> Fault | None:
    """The first reason not to rank a card. None: nothing speaks against its price."""
    if fault := price_fault(card, today):
        return fault
    if card.month_ago is None:
        # Nobody can say then whether it just jumped.
        return "no_history"
    if card.second is not None:
        return None if agrees(card.price, card.second) else "contradicted"
    if card.released_on is None or card.released_on.year < OLDER_THAN:
        return "unconfirmed"
    return None
