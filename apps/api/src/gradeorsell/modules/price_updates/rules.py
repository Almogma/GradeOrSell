"""When the next round of asking for prices starts. Pure functions."""

from datetime import datetime, timedelta
from typing import Literal, get_args

EveryHours = Literal[1, 3, 6, 12, 24]
INTERVALS: tuple[EveryHours, ...] = get_args(EveryHours)
DEFAULT: EveryHours = 1

MINUTE = 17
"""Of each hour, in which the scheduler looks whether a round is due."""
_SLACK = timedelta(minutes=30)
"""A round starts a moment after its minute, and the next one must not miss its own by that."""


def is_due(last: datetime | None, every: int, now: datetime) -> bool:
    # A round in the future was written by a clock that has been corrected since.
    return last is None or last > now + _SLACK or now - last >= timedelta(hours=every) - _SLACK


def next_round(last: datetime | None, every: int, now: datetime) -> datetime:
    """The first look of the scheduler at which a round is due."""
    look = now.replace(minute=MINUTE, second=0, microsecond=0)
    if look <= now:
        look += timedelta(hours=1)
    while not is_due(last, every, look):
        look += timedelta(hours=1)
    return look
