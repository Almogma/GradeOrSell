"""What recorded sales say about a value. No database, no clock."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from statistics import mean, median

from gradeorsell.core.money import storable
from gradeorsell.modules.pricing import analysis

# Fewer sales than this say too little for a value.
ENOUGH_SALES = 3
# Older sales stay in the list, but the market has moved since.
RECENT = timedelta(days=365)
# Enough of these count alone, because a year-old price is often another price.
NEWEST = analysis.RECENT_SALES
_CENT = Decimal("0.01")


@dataclass(frozen=True)
class Bucket:
    """Sales that can be compared. Another grade, company or currency is another bucket."""

    grading_company: str | None
    grade: Decimal | None
    condition: str | None
    currency: str


@dataclass(frozen=True)
class SaleDetails:
    kind: str
    sold_on: date
    amount: Decimal
    bucket: Bucket
    marketplace: str = ""
    url: str = ""


@dataclass(frozen=True)
class Summary:
    bucket: Bucket
    value: Decimal | None
    """The median of the recent sales, or None when they are too few."""
    recent: int
    """How many sales the value rests on, or could."""
    low: Decimal
    high: Decimal
    newest: date
    """The range and the newest date are of all sales, also the older ones."""
    average: Decimal | None = None
    """Of the same sales as the value. Shown beside it: one unusual sale moves it a lot."""
    last_quarter: int = 0
    """How many were in the last 90 days."""
    confidence: analysis.Confidence | None = None
    """In the value. None when there is none."""
    days: int = RECENT.days
    """How far back these sales go: a quarter where there are enough of them, else a year."""


def summarize(sales: Iterable[tuple[Bucket, date, Decimal]], today: date) -> list[Summary]:
    groups: dict[Bucket, list[tuple[date, Decimal]]] = {}
    for bucket, sold_on, amount in sales:
        groups.setdefault(bucket, []).append((sold_on, amount))
    summaries = []
    for bucket, found in groups.items():
        last = [amount for sold_on, amount in found if sold_on >= today - NEWEST]
        period = NEWEST if len(last) >= ENOUGH_SALES else RECENT
        recent = [amount for sold_on, amount in found if sold_on >= today - period]
        amounts = [amount for _, amount in found]
        is_enough = len(recent) >= ENOUGH_SALES
        newest = max(sold_on for sold_on, _ in found)
        summaries.append(
            Summary(
                bucket=bucket,
                value=storable(median(recent)) if is_enough else None,
                recent=len(recent),
                low=min(amounts),
                high=max(amounts),
                newest=newest,
                average=mean(recent).quantize(_CENT) if is_enough else None,
                last_quarter=len(last),
                confidence=(
                    analysis.sales_confidence(recent, newest, today) if is_enough else None
                ),
                days=period.days,
            )
        )
    # Raw first, then each company from the highest grade down.
    return sorted(
        summaries,
        key=lambda item: (
            item.bucket.grading_company or "",
            -(item.bucket.grade or 0),
            item.bucket.condition or "",
            item.bucket.currency,
        ),
    )
