"""Whether an answer of a source can be right, next to the one before it. Pure functions.

A source can keep answering after something broke: its files come without prices, or with cents
where dollars were. What is stored is better than that, so such an answer is not stored.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from gradeorsell.modules.marketplaces.client import SourceUnavailableError

ENOUGH = 20
"""Prices to compare. With fewer, a single card could decide."""
MANY_TIMES = Decimal(3)
"""So far most cards of a set do not move from one day to the next. On the day of its release a set
does fall by half: so it was at 3 of 10 releases of 2026, with up to 68% of the cards. Most other
currencies are further from the dollar than this."""

Price = tuple[Decimal | None, str | None]


class ImplausibleAnswerError(SourceUnavailableError):
    """The source answered, and it cannot be right. The administrator sees this name."""


def has_lost_most(before: int, after: int) -> bool:
    """Of what was known before, how much the new answer still has."""
    return before >= ENOUGH and after * 2 < before


@dataclass
class Comparison:
    """The prices of one answer beside those that they would replace."""

    had: int = 0
    kept: int = 0
    relabelled: int = 0
    """In another currency than before."""
    comparable: int = 0
    ups: int = 0
    downs: int = 0
    counted: set[str] = field(default_factory=set)

    def add(self, before: Mapping[str, Price], after: Iterable[tuple[str, Price]]) -> None:
        for key, (amount, currency) in after:
            old, old_currency = before.get(key, (None, None))
            if not old or key in self.counted:
                continue
            self.counted.add(key)
            self.had += 1
            if not amount:
                continue
            self.kept += 1
            if currency != old_currency:
                self.relabelled += 1
                continue
            self.comparable += 1
            self.ups += amount >= old * MANY_TIMES
            self.downs += amount * MANY_TIMES <= old

    @property
    def is_enough(self) -> bool:
        return self.had >= ENOUGH

    @property
    def fault(self) -> str | None:
        """Why most of the answer cannot be right. None: it can be."""
        if has_lost_most(self.had, self.kept):
            return f"{self.kept} of {self.had} prices are left"
        if self.relabelled >= ENOUGH and self.relabelled * 2 > self.kept:
            return f"{self.relabelled} of {self.kept} prices are in another currency"
        moved = max(self.ups, self.downs)
        if self.comparable >= ENOUGH and moved * 2 > self.comparable:
            return f"{moved} of {self.comparable} prices moved {MANY_TIMES} times or more"
        return None
