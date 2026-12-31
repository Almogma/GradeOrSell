"""How much of PSA's rate of tens the user's own cards reached. Pure functions.

The rule and its limits are explained in docs/BUYING.md.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal

from gradeorsell.modules.grading.worth import SHARE_OF_RATE
from gradeorsell.modules.submissions.returns import Returned

ENOUGH_RESULTS = 20
"""With fewer, the assumption counts alone."""
WEIGHT = Decimal(10)
"""The assumption counts like results of which so many tens were expected at PSA's rates."""
MOST = Decimal(1)
"""Better results come from choosing the cards by hand, which nobody can do with a photo."""


@dataclass(frozen=True)
class OwnShare:
    results: int
    """Grades from PSA of printings whose rate of tens is known. Only these count."""
    without_rate: int
    tens: int
    """Of the results that count."""
    expected: Decimal
    """Tens that the same cards get at PSA's rates."""
    share: Decimal
    """What to calculate with."""

    @property
    def is_own(self) -> bool:
        return self.results >= ENOUGH_RESULTS


def own_share(returned: Sequence[Returned]) -> OwnShare:
    """Each card is compared with the rate of its own printing, so hard ones do not count against
    the user. The fewer tens were expected, the closer the answer stays to the assumption."""
    rates = [(item.is_ten, item.rate) for item in returned if item.rate is not None]
    tens = sum(is_ten for is_ten, _ in rates)
    expected = sum((rate for _, rate in rates), Decimal(0))
    share = SHARE_OF_RATE
    if len(rates) >= ENOUGH_RESULTS:
        share = min(MOST, (tens + WEIGHT * SHARE_OF_RATE) / (expected + WEIGHT))
    return OwnShare(
        results=len(rates),
        without_rate=len(returned) - len(rates),
        tens=tens,
        expected=expected,
        share=share,
    )
