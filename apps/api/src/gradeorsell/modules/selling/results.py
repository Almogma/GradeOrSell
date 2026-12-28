"""What was earned with a sold copy. Unknown costs are named, never taken as zero."""

from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

Missing = Literal["cost", "grading_cost", "rate"]


@dataclass(frozen=True)
class Money:
    amount: Decimal
    currency: str
    day: date | None
    """When it was paid. An amount counts at the rate of its own day."""


Convert = Callable[[Money], Decimal | None]
"""None when there is no rate."""


@dataclass(frozen=True)
class Result:
    proceeds: Decimal | None
    """The price without the fees."""
    cost: Decimal | None
    """Everything that was paid for the copy, with grading."""
    profit: Decimal | None
    missing: tuple[Missing, ...]
    """Why there is no profit."""


@dataclass(frozen=True)
class Totals:
    copies: int
    proceeds: Decimal | None
    """None when a part of it cannot be converted."""
    profit: Decimal | None
    """Of the copies whose profit is known. None when there is none."""
    counted: int
    """How many those are."""


def result_of(
    price: Money, fees: Money, cost: Money | None, grading: Sequence[Money | None], convert: Convert
) -> Result:
    """`grading` has one entry for each time the copy was graded, None when its cost is unknown."""
    received, kept_by_others = convert(price), convert(fees)
    proceeds = None if received is None or kept_by_others is None else received - kept_by_others
    paid = [cost, *grading]
    converted = [convert(item) for item in paid if item is not None]
    missing: list[Missing] = []
    if cost is None:
        missing.append("cost")
    if None in grading:
        missing.append("grading_cost")
    if proceeds is None or None in converted:
        missing.append("rate")
    is_complete = None not in paid and None not in converted
    spent = sum((item for item in converted if item is not None), Decimal(0))
    return Result(
        proceeds=proceeds,
        cost=spent if is_complete else None,
        profit=proceeds - spent if is_complete and proceeds is not None else None,
        missing=tuple(missing),
    )


def total(results: Iterable[Result]) -> Totals:
    found = list(results)
    proceeds = [item.proceeds for item in found if item.proceeds is not None]
    profits = [item.profit for item in found if item.profit is not None]
    return Totals(
        copies=len(found),
        proceeds=sum(proceeds, Decimal(0)) if len(proceeds) == len(found) else None,
        profit=sum(profits, Decimal(0)) if profits else None,
        counted=len(profits),
    )
