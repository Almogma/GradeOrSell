"""How an answer about a printing is kept: the newest sales, the grades and how fast they grow."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from gradeorsell.modules.buying.rules import (
    ENOUGH_BEFORE,
    ENOUGH_TENS,
    MONTHS_BEFORE,
    Price,
    Sold,
    careful_price,
    held_against,
)
from gradeorsell.modules.graded_sales.source import Grade, Known, Listed, Month
from gradeorsell.modules.grading.worth import Graded

MONTHS = 13
"""That are kept: a year and the month that runs."""


@dataclass(frozen=True)
class Facts:
    sold: Mapping[Grade, list[Sold]]
    """Up to ten of each grade, in dollars."""
    quarter: Mapping[Grade, int]
    """Counted sales of 90 days."""
    months: tuple[Month, ...]
    """Of a PSA 10, from the oldest. Empty for an answer that is older than this list."""
    graded: Graded | None
    growth: Decimal | None

    def price_of_ten(self, today: date) -> Price | None:
        """By its sales, and held against the months before them."""
        price = careful_price(self.sold.get("10", ()), today, enough=ENOUGH_TENS)
        before = self._before(today)
        return held_against(
            price, [month.value for month in before], sum(month.sales for month in before)
        )

    def has_past(self, today: date) -> bool:
        """Whether there is anything to hold the price of a 10 against."""
        return sum(month.sales for month in self._before(today)) >= ENOUGH_BEFORE

    def _before(self, today: date) -> list[Month]:
        """The last whole months with a sale."""
        this_month = today.strftime("%Y-%m")
        whole = [month for month in self.months if month.month < this_month and month.sales]
        return whole[-MONTHS_BEFORE:]


def to_store(known: Known) -> dict[str, Any]:
    return {
        "sold": {
            grade: [[sale.sold_on.isoformat(), str(sale.amount)] for sale in sales]
            for grade, sales in known.sold.items()
        },
        "quarter": dict(known.quarter),
        "months": [
            [month.month, str(month.value), month.sales] for month in known.months[-MONTHS:]
        ],
        "graded": asdict(known.graded) if known.graded else None,
        "new_tens": known.new_tens,
    }


def entry_to_store(entry: Listed) -> dict[str, Any]:
    return asdict(entry)


def from_store(stored: Mapping[str, Any]) -> Facts:
    graded = Graded(**stored["graded"]) if stored["graded"] else None
    new = stored["new_tens"]
    before = graded.ten - new if graded and new is not None else 0
    return Facts(
        sold={
            grade: [Sold(date.fromisoformat(day), Decimal(amount)) for day, amount in sales]
            for grade, sales in stored["sold"].items()
        },
        quarter=stored["quarter"],
        months=tuple(
            Month(month, Decimal(value), sales) for month, value, sales in stored.get("months", ())
        ),
        graded=graded,
        growth=Decimal(new) / before if new is not None and before > 0 else None,
    )
