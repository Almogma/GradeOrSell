"""Whether a source of data can be relied on right now."""

from datetime import datetime, timedelta
from typing import Literal

State = Literal["off", "waiting", "working", "late", "failing"]


def state_of(
    *,
    is_enabled: bool,
    has_failed: bool,
    delivered_at: datetime | None,
    silent_after: timedelta,
    now: datetime,
) -> State:
    """A failure comes before old data, because it says why the data is old."""
    if not is_enabled:
        return "off"
    if has_failed:
        return "failing"
    if delivered_at is None:
        return "waiting"
    return "late" if now - delivered_at > silent_after else "working"
