"""Is now a time to sell a raw card? By facts about its price, its grades and the collection.

Pure functions. The rules and their limits are explained in docs/RECOMMENDATIONS.md. They say what
happened to a price, never what comes next.
"""

from collections.abc import Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from typing import Literal

from gradeorsell.modules.grading.worth import Verdict
from gradeorsell.modules.recommendations.rules import Reason, ReasonCode

NEAR_HIGH = Decimal("0.95")
"""Of the highest price of the year."""
MOVED = Decimal("0.80")
"""A year whose lowest price is above this part of its highest had no real high."""

STEEP = Decimal("-0.5")
"""A fall in 90 days after which the price before it is in doubt: that of a card just released, of
another card, or of a single offer. It says little about now."""

State = Literal["sell", "consider", "keep", "open", "check", "grade", "too_little", "unknown"]
"""sell: grading does not pay, and nothing speaks for waiting.

consider: whether grading pays is not known, but something speaks for selling.
keep: the price is rising. open: nothing speaks for either. check: the price is in doubt.
grade: worth sending. too_little: the sale leaves nothing, or less than was asked for.
"""
Signal = Literal["grading_does_not_pay", "price_falling", "near_high", "spare_copy"]

_DOUBTS: tuple[ReasonCode, ...] = (
    "price_stale",
    "price_unstable",
    "price_frozen",
    "price_above_sales",
)


@dataclass(frozen=True)
class Year:
    """The estimate over a year that is known from its start, in the source's currency."""

    low: Decimal
    high: Decimal
    now: Decimal

    @property
    def of_high(self) -> Decimal:
        return self.now / self.high

    @property
    def is_near_high(self) -> bool:
        return self.low <= self.high * MOVED and self.now >= self.high * NEAR_HIGH


@dataclass(frozen=True)
class Offer:
    state: State
    signals: tuple[Signal, ...] = ()
    """What speaks for selling now."""
    doubts: tuple[Reason, ...] = ()
    """What to look at before believing the price."""


def judge(
    net: Decimal | None,
    least: Decimal,
    grading: Verdict,
    market: Sequence[Reason],
    year: Year | None,
    copies: int,
) -> Offer:
    """`net` is what a sale leaves, `market` what the price did, `copies` of the printing."""
    if net is None:
        return Offer("unknown")
    if grading in ("safe", "likely"):
        return Offer("grade")
    if net <= 0 or net < least:
        return Offer("too_little")
    market = [_doubted(item) for item in market]
    codes = {item.code for item in market}
    does_not_pay = grading in ("does_not_pay", "unlikely")
    known: dict[Signal, bool] = {
        "grading_does_not_pay": does_not_pay,
        "price_falling": "price_falling" in codes,
        "near_high": year is not None and year.is_near_high,
        "spare_copy": copies > 1,
    }
    signals = tuple(signal for signal, applies in known.items() if applies)
    if doubts := doubts_in(market):
        return Offer("check", signals, doubts)
    if "price_rising" in codes:
        return Offer("keep", signals)
    if does_not_pay:
        return Offer("sell", signals)
    return Offer("consider" if signals else "open", signals)


def doubts_in(market: Sequence[Reason]) -> tuple[Reason, ...]:
    """What to look at before believing the price."""
    return tuple(item for item in map(_doubted, market) if item.code in _DOUBTS)


def _doubted(reason: Reason) -> Reason:
    """A steep fall is no reason to sell now. It is a reason to look at the price."""
    if reason.code == "price_falling" and (reason.fraction or 0) <= STEEP:
        return replace(reason, code="price_unstable")
    return reason
