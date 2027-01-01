"""When something is worth an alert, as pure functions."""

from datetime import timedelta
from decimal import Decimal

from gradeorsell.modules.notifications.values import AlertSettings, Direction, Kind
from gradeorsell.modules.recommendations.rules import Category

PERIOD = timedelta(days=7)
# Sources publish once a day. This leaves room for a weekend without data.

BUY_QUIET = timedelta(days=30)
"""A price that swings around the limit is told once in this time."""

UPDATES: tuple[Kind, ...] = ("price", "graded", "gain", "advice")
"""Good to know, and often dozens in a day. Every other kind is something that the user waits for,
or that is broken, and needs an action."""

BUY_FRESH = PERIOD
"""After it, a price to buy is probably gone, and asks for nothing any more."""

# Nothing to act on, or an answer that goes away when the price holds still.
_QUIET: frozenset[Category] = frozenset({"insufficient_data", "monitor"})


def price_move(before: Decimal, now: Decimal, settings: AlertSettings) -> Decimal | None:
    """The change as a fraction, when it is large enough on a card that is worth enough."""
    if before <= 0 or max(before, now) < settings.min_value:
        return None
    change = now / before - 1
    return change if abs(change) >= settings.min_change else None


def gain_move(before: Decimal, now: Decimal, settings: AlertSettings) -> bool:
    """Grading pays off, and by enough more than before."""
    return now > 0 and now - before >= settings.min_gain


def is_reached(direction: Direction, target: Decimal, now: Decimal) -> bool:
    return now >= target if direction == "above" else now <= target


def is_news(before: Category, now: Category) -> bool:
    """A first verdict is none: it only says that a price has arrived, for hundreds of cards."""
    return now not in _QUIET and before != "insufficient_data"
