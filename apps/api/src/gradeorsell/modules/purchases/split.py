"""Divide what was paid for several copies together. The parts always add up to the total."""

from collections.abc import Sequence
from decimal import ROUND_DOWN, Decimal
from typing import Literal

Method = Literal["value", "equal"]
_WITHOUT_CENTS = {"JPY"}


def smallest_unit(currency: str) -> Decimal:
    return Decimal(1) if currency in _WITHOUT_CENTS else Decimal("0.01")


def split(total: Decimal, weights: Sequence[Decimal], currency: str) -> list[Decimal]:
    """Each part in proportion to its weight, in whole cents.

    The cents that are left after rounding down go to the parts that lost the most by it.
    """
    whole = sum(weights, Decimal(0))
    if whole <= 0 or min(weights) < 0:
        raise ValueError("nothing to divide by")
    unit = smallest_unit(currency)
    exact = [total * weight / whole for weight in weights]
    parts = [part.quantize(unit, ROUND_DOWN) for part in exact]
    left = total - sum(parts)
    by_loss = sorted(range(len(parts)), key=lambda place: (parts[place] - exact[place], place))
    for place in by_loss[: int(left / unit)]:
        parts[place] += unit
        left -= unit
    # A total with a fraction of a cent.
    parts[by_loss[0]] += left
    return parts
