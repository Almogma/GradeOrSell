"""Whether the machinery behind the pages can be trusted right now. Pure functions."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import Literal

COMPARED_WITHIN = timedelta(days=7)
FEWEST_HIGH = 20
"""Cards that stood high, from which on their share says something."""
LEAST_KEPT, LEAST_RANKED = Decimal("0.3"), Decimal("0.75")
"""In 327 pairs of past weeks at least 35% of the cards that stood high still did a week later, and
at least 83% as many cards were ranked. Whatever changes more is no market but a mistake in the data
or in the code, or something that nobody has seen yet."""

JobState = Literal["off", "waiting", "good", "failing", "late"]
"""Off: its source is switched off. Waiting: it never ran, or runs for the first time."""


def is_unusual(kept: Decimal, ranked: int, ranked_before: int) -> bool:
    return kept < LEAST_KEPT or ranked < ranked_before * LEAST_RANKED


def state_of(
    *,
    is_on: bool,
    last_run: datetime | None,
    last_success: datetime | None,
    has_failed: bool,
    late_after: timedelta,
    now: datetime,
) -> JobState:
    if not is_on:
        return "off"
    if last_run is None or (last_success is None and not has_failed):
        return "waiting"
    if last_success is None or now - last_success > late_after:
        # It tried and could not, or nobody started it.
        return "failing" if has_failed else "late"
    return "good"
