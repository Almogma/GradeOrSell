"""Is a card worth sending, by the prices of its grades and how often the company gives them?

Pure functions. The rules and their limits are explained in docs/RECOMMENDATIONS.md.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

ZERO, ONE = Decimal(0), Decimal(1)
LEAST_GRADED = 30
"""Of fewer graded copies, a share says nothing."""
LEAST_RETURN = Decimal("0.10")
"""Of what is tied up. Below it, months of waiting are not worth the risk."""

EVEN_CHANCE = Decimal("0.5")

Verdict = Literal[
    "safe", "likely", "promising", "no_shares", "unlikely", "unsure", "does_not_pay", "unknown"
]
"""safe: pays at a 9 already. likely: pays at a 10, and on average at the shares.

unlikely: pays at a 10 that is too rare. unsure: only at a price that is not sure.
no_shares: pays at a 10, and how often the company gives one is not known yet.
promising: the same, and it takes no more than an even chance of a 10.
"""


@dataclass(frozen=True)
class Graded:
    """How many copies of a printing the company graded, over all years.

    It is no chance for one copy: people mostly send their best ones.
    """

    ten: int
    nine: int
    total: int
    grades: Mapping[str, int] = field(default_factory=dict)
    """Of every grade, by its name on the label."""

    @property
    def is_enough(self) -> bool:
        return self.total >= LEAST_GRADED

    @property
    def shares(self) -> tuple[Decimal, Decimal, Decimal]:
        """Of a 10, a 9, and everything below."""
        ten, nine = Decimal(self.ten) / self.total, Decimal(self.nine) / self.total
        return ten, nine, max(ZERO, ONE - ten - nine)


@dataclass(frozen=True)
class Result:
    """Against selling raw, after all costs."""

    gain: Decimal
    is_sure: bool


@dataclass(frozen=True)
class Worth:
    verdict: Verdict
    average: Decimal | None = None
    """The gain when many copies get the grades that the company gave so far."""
    average_return: Decimal | None = None
    """Of what is tied up: what selling raw would bring, and what grading costs."""
    needed_share: Decimal | None = None
    """The chance of a 10 at which both choices are equal, when every other copy gets a 9."""


def tied_up(raw_net: Decimal, grading: Decimal) -> Decimal:
    """What is given up for grading: what selling raw would leave, and the costs."""
    return max(raw_net, ZERO) + grading


def judge(
    ten: Result | None,
    nine: Result | None,
    raw_net: Decimal | None,
    grading: Decimal | None,
    graded: Graded | None,
) -> Worth:
    if raw_net is None or grading is None or (ten is None and nine is None):
        return Worth("unknown")
    # A copy that misses both grades, and a 9 whose price is not known, count as worth nothing.
    # That is too strict, and invents no price.
    stake = tied_up(raw_net, grading)
    lost = -stake
    average = rate = None
    if ten and graded and graded.is_enough:
        share_ten, share_nine, below = graded.shares
        average = share_ten * ten.gain + share_nine * (nine.gain if nine else lost) + below * lost
        rate = average / stake if stake else None
    needed = (
        -nine.gain / (ten.gain - nine.gain) if ten and nine and nine.gain < 0 < ten.gain else None
    )
    return Worth(_verdict(ten, nine, rate, needed), average, rate, needed)


def _verdict(
    ten: Result | None, nine: Result | None, rate: Decimal | None, needed: Decimal | None
) -> Verdict:
    sure = [item for item in (ten, nine) if item and item.gain > 0 and item.is_sure]
    if not sure:
        may_pay = any(item and item.gain > 0 for item in (ten, nine))
        return "unsure" if may_pay else "does_not_pay" if ten else "unknown"
    if rate is not None and rate < LEAST_RETURN:
        return "unlikely"
    if nine in sure:
        return "safe"
    if rate is not None:
        return "likely"
    return "promising" if needed is not None and needed <= EVEN_CHANCE else "no_shares"
