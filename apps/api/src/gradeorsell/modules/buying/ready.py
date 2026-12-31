"""Is a card that has its PSA 10 already cheap, against what others really paid? Pure functions.

It forecasts nothing. An asking price is compared with completed sales of the same printing and
grade, after everything that buying costs. See docs/BUYING.md. All amounts are in dollars.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from statistics import median
from typing import Literal

from gradeorsell.modules.buying.rules import (
    ENOUGH_TENS,
    FLOOD,
    NEW_SET,
    NEWEST_SALES,
    Price,
    Sold,
    Terms,
)
from gradeorsell.modules.buying.titles import TOO_CHEAP, Doubt

LEAST_SAVING = Decimal("0.1")
"""Of what the same card costs at its usual price. Less is within what prices differ anyway."""
LOWEST = Decimal("0.2")
"""An offer is no bargain when more than a fifth of the last buyers paid as little. With 10% less
alone, one in five ordinary sales would have been called one."""
FALLING = Decimal("0.9")
"""The newest sales against all of the last 90 days."""
FRESH = timedelta(days=3)
"""Offers that the source did not see for longer are often sold."""
TOLD: frozenset[Doubt] = frozenset({"language"})
"""Doubts that are said beside an offer. With any other one it is not recommended at all: Japanese
sellers seldom write that their card is Japanese, but a missing version is another card."""

ReadyWarning = Literal["language", "falling", "flood", "too_new"]


@dataclass(frozen=True)
class Offered:
    price: Decimal
    doubts: tuple[Doubt, ...] | None
    """Of its title. None: it is another card."""


@dataclass(frozen=True)
class Known:
    """What is known about the printing."""

    ten: Price | None
    sold: Sequence[Sold]
    """Completed sales of a PSA 10."""
    raw: Decimal
    growth: Decimal | None
    released_on: date | None
    resale: Decimal
    """What a sale at the usual price leaves after its costs."""


@dataclass(frozen=True)
class Bargain:
    paid: Decimal
    """With shipping and import tax."""
    usual: Decimal
    """The same card at the price of recent sales, bought in the same way."""
    if_resold: Decimal
    """What is left when it is sold at that price. Mostly below zero: costs take a third."""
    warnings: tuple[ReadyWarning, ...]

    @property
    def saved(self) -> Decimal:
        return self.usual - self.paid

    @property
    def saving(self) -> Decimal:
        return self.saved / self.usual


def bargain_of(offered: Offered, known: Known, plan: Terms, today: date) -> Bargain | None:
    """None for whatever cannot be recommended: not cheap, not sure, or too good to be true."""
    ten = known.ten
    if ten is None or not ten.is_sure or ten.sales < ENOUGH_TENS:
        return None
    if offered.doubts is None or not TOLD.issuperset(offered.doubts):
        return None
    # Below the raw card, or far below all sales, it is another card, a fake or a mistake.
    if offered.price < max(ten.value * TOO_CHEAP, known.raw):
        return None
    # Of the price itself too: just below the tax limit, only one of the two is taxed.
    if offered.price > ten.value * (1 - LEAST_SAVING) or not _is_low(offered.price, known.sold):
        return None
    paid = plan.landed(offered.price)
    found = Bargain(
        paid=paid,
        usual=plan.landed(ten.value),
        if_resold=known.resale - paid,
        warnings=_warnings(offered, known, today),
    )
    return found if found.saving >= LEAST_SAVING else None


def _warnings(offered: Offered, known: Known, today: date) -> tuple[ReadyWarning, ...]:
    found: list[tuple[ReadyWarning, bool]] = [
        ("language", "language" in (offered.doubts or ())),
        ("falling", _falls(known.sold)),
        ("flood", known.growth is not None and known.growth > FLOOD),
        ("too_new", known.released_on is not None and today - known.released_on < NEW_SET),
    ]
    return tuple(warning for warning, holds in found if holds)


def _is_low(price: Decimal, sold: Sequence[Sold]) -> bool:
    return sum(sale.amount <= price for sale in sold) <= len(sold) * LOWEST


def _falls(sold: Sequence[Sold]) -> bool:
    """The newest five against those before them."""
    amounts = [sale.amount for sale in sorted(sold, key=lambda sale: sale.day, reverse=True)]
    newest, before = amounts[:NEWEST_SALES], amounts[NEWEST_SALES:]
    return len(before) >= 3 and median(newest) < FALLING * median(before)
