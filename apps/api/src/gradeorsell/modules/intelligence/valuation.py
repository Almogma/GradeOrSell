"""What a raw card is worth, from what people paid for it. Or that nobody can say. Pure functions.

The market price of a source never becomes a value by itself: it does not say how many sales it
rests on, nor when. It is shown beside the value and has to agree with it. The limits and their
reasons are in docs/research/v2/05_MARKET_VALUATION_MODEL.md.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from math import comb
from statistics import median
from typing import Literal

from gradeorsell.modules.intelligence.integrity import AGREES, Fault, agrees
from gradeorsell.modules.pricing.analysis import is_of_one_day

COUNTED = timedelta(days=90)
"""Older sales say what the card was worth."""
RECENT = timedelta(days=45)
"""One sale at least has to be this new."""
FEWEST = 5
"""With fewer, not even the lowest and the highest one hold the middle nine times in ten."""
ENOUGH_TO_DENY = 3
"""So few sales give no value, and are still enough to doubt a price that lies far from them."""
SURE = 0.9
"""How often the range holds the middle of all sales."""
MANY = 20
NARROW, WIDE = Decimal("0.15"), Decimal("0.35")
"""How far the range may lie below the value for a high and for a medium confidence."""

Confidence = Literal["high", "medium", "low"]
Basis = Literal["near_mint", "condition_not_stated", "median"]
"""Single sales that were stated to be near mint, single sales of whatever condition, or a median
that a source took and whose sales nobody here has seen."""
Refusal = Literal[
    "price_fault",
    "no_sales",
    "too_few",
    "too_old",
    "one_day",
    "contradicted",
]


@dataclass(frozen=True)
class Paid:
    """A sale that counts."""

    day: date
    amount: Decimal
    marketplace: str
    is_near_mint: bool


@dataclass(frozen=True)
class Middle:
    """A median that a source took."""

    value: Decimal
    sales: int
    days: int
    """How far back they go."""
    seen_on: date


@dataclass(frozen=True)
class Evidence:
    """All that is known. What is asked is kept apart, and never counts as a sale."""

    price: Decimal
    """The market price of the price source. An estimate."""
    priced_on: date | None
    """When we last read it."""
    moved_on: date | None
    """When the source last changed it."""
    fault: Fault | None = None
    asked: Decimal | None = None
    sales: Sequence[Paid] = ()
    middle: Middle | None = None
    held_back: Mapping[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class Value:
    amount: Decimal
    low: Decimal
    """What to count on: below it lies a quarter of the sales or fewer."""
    high: Decimal
    basis: Basis
    sales: int
    since: date
    last_sold_on: date | None
    """None: a median does not say it."""
    until: date
    """The newest sale, or the day on which the source took its median."""
    confidence: Confidence


@dataclass(frozen=True)
class Valuation:
    value: Value | None
    refusal: Refusal | None
    """Why there is no value. None: there is one."""


def valuation(evidence: Evidence, today: date) -> Valuation:
    """What was paid, when neither the market price nor another kind of sales denies it."""
    if evidence.fault not in (None, "unconfirmed", "contradicted", "standing"):
        return Valuation(None, "price_fault")
    found = paid_for(evidence, today)
    if not isinstance(found, Value):
        return Valuation(None, found)
    # Two numbers for one card that lie far apart: at least one is of something else.
    others = [one.amount for one in _attempts(evidence, today) if isinstance(one, Value)]
    is_same = all(agrees(other, found.amount) for other in (evidence.price, *others))
    return Valuation(found, None) if is_same else Valuation(None, "contradicted")


def paid_for(evidence: Evidence, today: date) -> Value | Refusal:
    """By the best kind of evidence that there is enough of, whatever the market price says."""
    refusals: list[Refusal] = []
    for found in _attempts(evidence, today):
        if isinstance(found, Value):
            return found
        refusals.append(found)
    # The one that came the closest to a value.
    order: tuple[Refusal, ...] = ("one_day", "too_old", "too_few", "no_sales")
    return min(refusals, key=order.index)


def _attempts(evidence: Evidence, today: date) -> list[Value | Refusal]:
    """What each kind of evidence says by itself, the best kind first."""
    near_mint = [sale for sale in evidence.sales if sale.is_near_mint]
    unstated = [sale for sale in evidence.sales if not sale.is_near_mint]
    return [
        _of_sales(near_mint, "near_mint", today),
        _of_sales(unstated, "condition_not_stated", today),
        *([_of_middle(evidence.middle, today)] if evidence.middle else []),
    ]


def denied_by(evidence: Evidence, today: date) -> Decimal | None:
    """What a few sales say, when it speaks against the price. For it they are too few."""
    counted = [sale for sale in evidence.sales if today - COUNTED <= sale.day <= today]
    middle = evidence.middle
    found = None
    if len(counted) >= ENOUGH_TO_DENY and today - max(sale.day for sale in counted) <= RECENT:
        found = median(sale.amount for sale in counted)
    elif (
        middle
        and middle.sales >= ENOUGH_TO_DENY
        and middle.days <= COUNTED.days
        and today - middle.seen_on <= RECENT
    ):
        found = middle.value
    return found if found is not None and not agrees(evidence.price, found) else None


def _of_sales(sales: Sequence[Paid], basis: Basis, today: date) -> Value | Refusal:
    counted = [sale for sale in sales if today - COUNTED <= sale.day <= today]
    if not counted:
        return "too_old" if sales else "no_sales"
    if len(counted) < FEWEST:
        return "too_few"
    newest = max(sale.day for sale in counted)
    if today - newest > RECENT:
        return "too_old"
    if is_of_one_day([sale.day for sale in counted]):
        return "one_day"
    amounts = sorted(sale.amount for sale in counted)
    low, high = range_of(amounts)
    amount = median(amounts)
    return Value(
        amount=amount,
        low=low,
        high=high,
        basis=basis,
        sales=len(amounts),
        since=min(sale.day for sale in counted),
        last_sold_on=newest,
        until=newest,
        confidence=_confidence(
            amount,
            low,
            len(amounts),
            is_near_mint=basis == "near_mint",
            places=len({sale.marketplace.casefold() for sale in counted}),
        ),
    )


def _of_middle(found: Middle, today: date) -> Value | Refusal:
    if today - found.seen_on > RECENT:
        return "too_old"
    if found.sales < FEWEST:
        return "too_few"
    if found.days > COUNTED.days:
        return "too_old"
    # It does not say how far its sales lie apart. The range is what agrees with it.
    return Value(
        amount=found.value,
        low=found.value * (1 - AGREES),
        high=found.value * (1 + AGREES),
        basis="median",
        sales=found.sales,
        since=found.seen_on - timedelta(days=found.days),
        last_sold_on=None,
        until=found.seen_on,
        confidence="medium" if found.sales >= MANY else "low",
    )


def range_of(amounts: Sequence[Decimal]) -> tuple[Decimal, Decimal]:
    """The wider of two: where the middle of all sales surely lies, and the middle half of these.

    By counting only, so that no single price can stretch it. `amounts` are sorted, at least FEWEST.
    """
    count = len(amounts)
    outside, rank = 0.0, 0
    # The chance that the middle lies below the `rank` lowest or above the `rank` highest ones.
    while rank < count // 2:
        outside += 2 * comb(count, rank) / 2**count
        if 1 - outside < SURE:
            break
        rank += 1
    sure = max(0, rank - 1)
    quarter = count // 4
    index = min(sure, quarter)
    return amounts[index], amounts[-1 - index]


def _confidence(
    amount: Decimal, low: Decimal, sales: int, *, is_near_mint: bool, places: int
) -> Confidence:
    below = 1 - low / amount
    if is_near_mint and sales >= MANY and places > 1 and below <= NARROW:
        return "high"
    return "medium" if below <= WIDE else "low"
