"""One calculation for the requests of one page, as long as the database stays the same."""

from collections import OrderedDict
from collections.abc import Callable, Hashable, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from threading import Lock
from typing import TYPE_CHECKING

from sqlalchemy import text

if TYPE_CHECKING:
    from collections.abc import Iterator

    from sqlalchemy.orm import Session

# Every change that is saved gives another snapshot, whoever made it. A transaction with an id
# has changed something itself that no other can see yet.
_STATE = text("SELECT pg_current_snapshot()::text, pg_current_xact_id_if_assigned() IS NOT NULL")


@dataclass
class _Wait:
    lock: Lock = field(default_factory=Lock)
    users: int = 0


@dataclass(frozen=True)
class _Kept[T]:
    state: str
    at: datetime
    found: Sequence[T]


class Shared[T]:
    """Keeps lists that are expensive to calculate, for requests that arrive together.

    A list is only given again while nothing was saved in the database since, so it is what
    calculating again would give. `lifetime` limits it for what depends on the time.
    The key has to name the workspace, and everything else that the calculation depends on.
    """

    def __init__(self, *, lifetime: timedelta, most: int) -> None:
        self._lifetime = lifetime
        self._most = most
        """Items to keep in all lists together."""
        self._kept: OrderedDict[Hashable, _Kept[T]] = OrderedDict()
        self._waits: dict[Hashable, _Wait] = {}
        self._lock = Lock()

    def get(
        self, session: "Session", key: Hashable, now: datetime, calculate: Callable[[], Sequence[T]]
    ) -> Sequence[T]:
        """The list must not be changed, because others get the same one."""
        session.flush()
        state = _state(session)
        if state is None:
            return calculate()
        # The second request waits for the first, and does not do the same work beside it.
        with self._alone(key):
            kept = self._kept.get(key)
            if kept and kept.state == state and abs(now - kept.at) < self._lifetime:
                return kept.found
            found = calculate()
            # Something saved meanwhile may be in one half of it only.
            if _state(session) == state:
                self._keep(key, _Kept(state, now, found))
            return found

    def _keep(self, key: Hashable, kept: _Kept[T]) -> None:
        with self._lock:
            self._kept[key] = kept
            self._kept.move_to_end(key)
            while sum(len(item.found) for item in self._kept.values()) > self._most:
                self._kept.popitem(last=False)

    @contextmanager
    def _alone(self, key: Hashable) -> "Iterator[None]":
        with self._lock:
            wait = self._waits.setdefault(key, _Wait())
            wait.users += 1
        try:
            with wait.lock:
                yield
        finally:
            with self._lock:
                wait.users -= 1
                if not wait.users:
                    del self._waits[key]


def _state(session: "Session") -> str | None:
    """None when this transaction has changes of its own."""
    snapshot, has_changes = session.execute(_STATE).one()
    return None if has_changes else snapshot
