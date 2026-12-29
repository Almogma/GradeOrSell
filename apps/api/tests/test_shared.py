"""A list that requests share, as long as nothing was saved since."""

from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from gradeorsell.core.db import session_scope
from gradeorsell.core.shared import Shared

NOW = datetime(2026, 3, 6, tzinfo=UTC)


class Counted:
    """Knows how often it was asked to calculate."""

    def __init__(self, during: Callable[[], None] = lambda: None) -> None:
        self.times = 0
        self._during = during

    def __call__(self) -> Sequence[int]:
        self.times += 1
        self._during()
        return [self.times]


@pytest.fixture
def shared() -> Shared[int]:
    return Shared(lifetime=timedelta(minutes=1), most=2)


def ask(shared: Shared[int], work: Counted, key: str = "ada", now: datetime = NOW) -> Sequence[int]:
    with session_scope() as session:
        return shared.get(session, key, now, work)


def change(session: Session) -> None:
    """Saves something, whatever it is."""
    session.execute(text("SELECT pg_current_xact_id()"))


def save() -> None:
    with session_scope() as session:
        change(session)


def test_the_same_list_until_something_is_saved(clean_state: None, shared: Shared[int]) -> None:
    work = Counted()
    assert ask(shared, work) == ask(shared, work) == [1]
    save()
    assert ask(shared, work) == [2]


def test_each_key_has_its_own(clean_state: None, shared: Shared[int]) -> None:
    work = Counted()
    assert [ask(shared, work, key) for key in ("ada", "ben", "ada")] == [[1], [2], [1]]
    # Only two items fit, and the oldest goes.
    assert ask(shared, work, "cem") == [3]
    assert ask(shared, work, "ada") == [4]


def test_not_for_long(clean_state: None, shared: Shared[int]) -> None:
    work = Counted()
    ask(shared, work)
    assert ask(shared, work, now=NOW + timedelta(seconds=59)) == [1]
    assert ask(shared, work, now=NOW + timedelta(seconds=60)) == [2]


def test_what_was_saved_meanwhile_is_not_kept(clean_state: None, shared: Shared[int]) -> None:
    work = Counted(during=save)
    ask(shared, work)
    assert ask(shared, work) == [2]


def test_own_changes_stay_with_the_one_who_made_them(
    clean_state: None, shared: Shared[int]
) -> None:
    work = Counted()
    ask(shared, work)
    with session_scope() as session:
        change(session)
        assert shared.get(session, "ada", NOW, work) == [2]
        # The others do not see them before they are saved.
        assert ask(shared, work) == [1]
    assert ask(shared, work) == [3]


def test_together_they_calculate_once(clean_state: None, shared: Shared[int]) -> None:
    work, ready = Counted(), Barrier(4)

    def request(_: int) -> Sequence[int]:
        ready.wait()
        return ask(shared, work)

    with ThreadPoolExecutor(4) as pool:
        assert list(pool.map(request, range(4))) == [[1]] * 4


def test_a_failure_is_not_kept(clean_state: None, shared: Shared[int]) -> None:
    def fail() -> Sequence[int]:
        raise ValueError("no")

    with session_scope() as session, pytest.raises(ValueError, match="no"):
        shared.get(session, "ada", NOW, fail)
    assert ask(shared, Counted()) == [1]
