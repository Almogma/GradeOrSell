"""What past prices and recorded sales say, as pure functions.

The limits are explained in docs/MARKET_ANALYSIS.md. Nothing here predicts a price.
"""

from collections import Counter
from collections.abc import Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import pairwise
from statistics import median, pstdev
from typing import Literal

# One year, a quarter, and everything that is known.
RANGES = (90, 365)
WEEKS, ENOUGH_WEEKS = 13, 8
MOVES, UNSTABLE = Decimal("0.03"), Decimal("0.10")

STALE = timedelta(days=14)
SHORT_HISTORY = timedelta(days=90)

RECENT_SALES = timedelta(days=90)
MOST_OF_A_DAY = Decimal("0.5")
"""One day may not make up more than half of the sales."""
FEW_SALES = 5
ENOUGH_FOR_UNUSUAL = 5
WIDE = Decimal("0.25")
# Makes the median distance comparable with a standard deviation.
_SCALE = Decimal("1.4826")
_LEAST_DISTANCE = Decimal("0.20")

STILL = Decimal("0.005")
"""A price that moved no more than this in a quarter stood still."""
WORTH_WATCHING = Decimal(5)
"""Below this, prices stand still because they are rounded and near the lowest there is."""

type Observed = tuple[datetime, Decimal | None]
"""A price from this moment until the next one. None: there was no price."""

Stability = Literal["steady", "moves", "unstable"]
Level = Literal["high", "medium", "low"]
Doubt = Literal[
    "stale",
    "any_condition",
    "short_history",
    "unstable",
    "frozen",
    "few_sales",
    "old_sales",
    "long_period",
    "wide_range",
    "two_prints",
    "sources_differ",
    "one_source",
    "above_sales",
]


def is_of_one_day(days: Sequence[date]) -> bool:
    """Whether most of these sales are of a single day. One person can make them all."""
    return bool(days) and max(Counter(days).values()) > MOST_OF_A_DAY * len(days)


@dataclass(frozen=True)
class Range:
    days: int
    low: Decimal
    low_at: datetime
    high: Decimal
    high_at: datetime


@dataclass(frozen=True)
class Volatility:
    weekly: Decimal
    """The standard deviation of the weekly changes. 0.1 is 10%."""
    stability: Stability


@dataclass(frozen=True)
class Confidence:
    """How far a value can be trusted, and everything that speaks against it."""

    level: Level
    doubts: tuple[Doubt, ...]

    @classmethod
    def of(cls, doubts: Mapping[Doubt, bool]) -> "Confidence":
        found = tuple(doubt for doubt, applies in doubts.items() if applies)
        # An old value is not trusted, however good it was.
        is_low = len(found) > 1 or "stale" in found
        return cls("low" if is_low else "medium" if found else "high", found)

    @property
    def is_sure(self) -> bool:
        """Nothing speaks against the value."""
        return not self.doubts


def ranges(history: Sequence[Observed], now: datetime) -> list[Range]:
    """The lowest and the highest price of each period that is known from its start."""
    found = []
    for days in RANGES:
        start = now - timedelta(days=days)
        before = [item for item in history if item[0] <= start]
        if not before:
            continue
        # The price at the start was valid inside the period too.
        valid = [(start, before[-1][1]), *(item for item in history if item[0] > start)]
        priced = [(amount, at) for at, amount in valid if amount is not None]
        if priced:
            low = min(priced, key=lambda item: item[0])
            high = max(priced, key=lambda item: item[0])
            found.append(Range(days, *low, *high))
    return found


def price_at(history: Sequence[Observed], moment: datetime) -> Decimal | None:
    return next((amount for at, amount in reversed(history) if at <= moment), None)


def volatility(history: Sequence[Observed], now: datetime) -> Volatility | None:
    """How much the price usually moves in a week, from the last quarter."""
    prices = [price_at(history, now - timedelta(weeks=weeks)) for weeks in range(WEEKS, -1, -1)]
    changes = [after / before - 1 for before, after in pairwise(prices) if before and after]
    if len(changes) < ENOUGH_WEEKS:
        return None
    weekly = pstdev(changes)
    stability: Stability = (
        "unstable" if weekly >= UNSTABLE else "moves" if weekly >= MOVES else "steady"
    )
    return Volatility(weekly, stability)


def is_frozen(price: Decimal | None, changes: Iterable[Decimal]) -> bool:
    """A price that others pay moves. One that stands still may have had no sales for long."""
    return (
        price is not None
        and price >= WORTH_WATCHING
        and all(abs(change) <= STILL for change in changes)
    )


def _stood_still(history: Sequence[Observed], now: datetime) -> bool:
    quarter = next((item for item in ranges(history, now) if item.days == RANGES[0]), None)
    if quarter is None or not quarter.low or price_at(history, now) is None:
        return False
    return is_frozen(quarter.low, [quarter.high / quarter.low - 1])


def estimate_confidence(
    history: Sequence[Observed],
    *,
    seen_at: datetime,
    is_near_mint: bool,
    is_above_sales: bool = False,
    now: datetime,
) -> Confidence:
    moving = volatility(history, now)
    return Confidence.of(
        {
            "stale": now - seen_at > STALE,
            "any_condition": not is_near_mint,
            "above_sales": is_above_sales,
            "short_history": not history or now - history[0][0] < SHORT_HISTORY,
            "unstable": moving is not None and moving.stability == "unstable",
            "frozen": _stood_still(history, now),
        }
    )


def _distance(amounts: Sequence[Decimal]) -> tuple[Decimal, Decimal]:
    """The median, and how far a sale usually is from it. One odd sale moves neither."""
    middle = median(amounts)
    return middle, median(abs(amount - middle) for amount in amounts)


def sales_confidence(amounts: Sequence[Decimal], newest: date, today: date) -> Confidence:
    middle, distance = _distance(amounts)
    return Confidence.of(
        {
            "few_sales": len(amounts) < FEW_SALES,
            "old_sales": today - newest > RECENT_SALES,
            "wide_range": distance > WIDE * middle,
        }
    )


def median_confidence(
    sales: int,
    days: int,
    *,
    mixes_prints: bool = False,
    is_disputed: bool = False,
    is_alone: bool = False,
) -> Confidence:
    """In a median of which the sales themselves are not known, only how many and since when."""
    return Confidence.of(
        {
            "few_sales": sales < FEW_SALES,
            "long_period": days > RECENT_SALES.days,
            "two_prints": mixes_prints,
            "sources_differ": is_disputed,
            "one_source": is_alone,
        }
    )


def unusual[K: Hashable](sales: Iterable[tuple[K, Decimal]]) -> set[K]:
    """Those far away from the others, to look at again. They still count."""
    found = list(sales)
    if len(found) < ENOUGH_FOR_UNUSUAL:
        return set()
    middle, distance = _distance([amount for _, amount in found])
    limit = max(3 * _SCALE * distance, _LEAST_DISTANCE * middle)
    return {key for key, amount in found if abs(amount - middle) > limit}
