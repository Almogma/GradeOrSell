"""How an answer about a printing is kept: the newest sales, the grades and how fast they grow."""

from collections.abc import Mapping
from dataclasses import asdict, dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from gradeorsell.modules.buying.rules import Sold
from gradeorsell.modules.graded_sales.source import Grade, Known, Listed
from gradeorsell.modules.grading.worth import Graded


@dataclass(frozen=True)
class Facts:
    sold: Mapping[Grade, list[Sold]]
    """Up to ten of each grade, in dollars."""
    quarter: Mapping[Grade, int]
    graded: Graded | None
    growth: Decimal | None


def to_store(known: Known) -> dict[str, Any]:
    return {
        "sold": {
            grade: [[sale.sold_on.isoformat(), str(sale.amount)] for sale in sales]
            for grade, sales in known.sold.items()
        },
        "quarter": dict(known.quarter),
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
        graded=graded,
        growth=Decimal(new) / before if new is not None and before > 0 else None,
    )
