"""What goes into a daily summary, and when it is due. Pure functions."""

from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from uuid import UUID

from gradeorsell.core.money import Currency
from gradeorsell.modules.daily_summary.values import Moves, Pick, Picks, PriceMove
from gradeorsell.modules.recommendations.rules import UNSTABLE, price_reasons
from gradeorsell.modules.selling.worth import doubts_in

HOURS_TO_SEND = 4
"""A server that was off in the morning still sends it, but not in the evening."""
PERIODS = (30, 90)
MOST_MOVES, MOST_PICKS = 5, 5
LEAST_MOVE = Decimal("0.02")
"""Below it, a price wobbles."""
FRESH = timedelta(hours=36)
"""Sources publish once a day."""


def is_due(local: datetime, hour: int) -> bool:
    """By the clock of the user."""
    return 0 <= local.hour - hour < HOURS_TO_SEND


@dataclass(frozen=True)
class Seen:
    """A price that changed since the last summary."""

    move: PriceMove
    price: Decimal
    """In the currency of the source, as are the changes."""
    age_days: int
    changes: Mapping[int, Decimal]

    @property
    def is_doubtful(self) -> bool:
        """By the rules of the lists, and a jump within a day is no better than one in a month."""
        return abs(self.move.fraction) >= UNSTABLE or bool(
            doubts_in(price_reasons(self.price, self.age_days, self.changes))
        )

    @property
    def gain(self) -> Decimal:
        """Of one copy, in money. Percentages favor cheap cards."""
        return self.move.amount - self.move.before


def choose_moves(seen: Sequence[Seen], min_value: Decimal, currency: Currency) -> Moves:
    sure = [item for item in seen if not item.is_doubtful]
    doubtful = _worth_telling([item for item in seen if item.is_doubtful], min_value)
    told = _worth_telling(sure, min_value)
    return Moves(
        currency=currency,
        change=sum((item.gain * item.move.copies for item in sure), Decimal(0)),
        up=[item.move for item in told if item.gain > 0][:MOST_MOVES],
        down=[item.move for item in told if item.gain < 0][:MOST_MOVES],
        doubtful=[item.move for item in doubtful][:MOST_MOVES],
        doubtful_count=len(doubtful),
    )


def _worth_telling(seen: Sequence[Seen], min_value: Decimal) -> list[Seen]:
    """The largest first."""

    def is_large(item: Seen) -> bool:
        move = item.move
        return abs(move.fraction) >= LEAST_MOVE and max(move.before, move.amount) >= min_value

    return sorted(filter(is_large, seen), key=lambda item: (-abs(item.gain), item.move.card_id))


def choose_picks[T](
    found: Sequence[T],
    printing: Callable[[T], UUID],
    told: Collection[UUID] | None,
    pick: Callable[[T], Pick],
    currency: Currency,
) -> Picks:
    """`found` from the best. `told` are the printings of the last days, None without any."""
    best: dict[UUID, T] = {}
    for item in found:
        best.setdefault(printing(item), item)
    first = list(best.values())
    new = first if told is None else [item for item in first if printing(item) not in told]
    return Picks(
        currency=currency,
        count=len(first),
        new=None if told is None else len(new),
        items=[pick(item) for item in (new or first)[:MOST_PICKS]],
    )
