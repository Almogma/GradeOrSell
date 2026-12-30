"""Which value of a graded card counts, when several are known. No database, no clock."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from gradeorsell.modules.pricing.analysis import Confidence, median_confidence
from gradeorsell.modules.pricing.sale_values import NEWEST, Summary

TEN, NINE = Decimal(10), Decimal(9)
LEAST_OF_RAW = Decimal("0.6")
"""A PSA 10 that sells for less than this share of the raw card is probably another card."""

SOURCES_DIFFER = Decimal("1.15")
"""Two sources that are this far apart cannot both be right."""
ABOVE_SALES = Decimal("1.15")
"""An estimate can lag behind a falling price. Less than this is the usual distance."""


@dataclass(frozen=True)
class GradedValue:
    """The median of completed sales, with what it rests on."""

    grade: Decimal
    value: Decimal
    currency: str
    sales: int
    days: int
    """How far back the sales go."""
    source: str = ""
    """Who took the median. Empty: it is of the sales in this application."""
    newest: date | None = None
    mixes_prints: bool = False
    """The sales are of the first and of the corrected print, and nobody can tell them apart."""
    other: Decimal | None = None
    """What another source says that it is worth, in the same currency."""
    measured: Confidence | None = None
    """From the sales themselves, where these are known."""

    @property
    def confidence(self) -> Confidence:
        return self.measured or median_confidence(
            self.sales,
            self.days,
            mixes_prints=self.mixes_prints,
            is_disputed=self.other is not None and _differ(self.value, self.other),
        )


def _differ(one: Decimal, other: Decimal) -> bool:
    return max(one, other) > min(one, other) * SOURCES_DIFFER


@dataclass(frozen=True)
class SoldRaw:
    """The median of completed sales of the ungraded card, taken by a source."""

    value: Decimal
    currency: str
    sales: int
    days: int
    source: str

    def contradicts(self, estimate: Decimal) -> bool:
        """Whether the estimate, in the same currency, is clearly more than people paid lately."""
        return self.days <= NEWEST.days and estimate > self.value * ABOVE_SALES


@dataclass(frozen=True)
class Medians:
    """What a source knows about one product."""

    graded: tuple[GradedValue, ...] = ()
    ungraded: SoldRaw | None = None


def choose(
    own: Iterable[Summary], others: Iterable[GradedValue], raw_value: Decimal | None
) -> dict[Decimal, GradedValue]:
    """One value for each grade of one company, all in one currency.

    The newest sales count: ours of the last months, then the median of a source, and only then
    our older sales.
    """
    found: dict[Decimal, GradedValue] = {}
    given = {item.grade: item for item in plausible(others, raw_value)}
    for item in own:
        grade = item.bucket.grade
        if grade is None or item.value is None:
            continue
        found[grade] = GradedValue(
            grade=grade,
            value=item.value,
            currency=item.bucket.currency,
            sales=item.recent,
            days=item.days,
            newest=item.newest,
            measured=item.confidence,
        )
    return {
        grade: found[grade]
        if grade in found and (grade not in given or found[grade].days <= NEWEST.days)
        else given[grade]
        for grade in sorted(found.keys() | given.keys(), reverse=True)
    }


def plausible(others: Iterable[GradedValue], raw_value: Decimal | None) -> list[GradedValue]:
    """None of them when they cannot all be right. Which one is wrong cannot be seen."""
    found = list(others)
    values = {item.grade: item.value for item in found}
    ten, nine = values.get(TEN), values.get(NINE)
    if ten is not None and nine is not None and nine > ten:
        return []
    if ten is not None and raw_value is not None and ten < raw_value * LEAST_OF_RAW:
        return []
    return found
