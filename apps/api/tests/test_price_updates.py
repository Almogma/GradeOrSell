"""Prices are asked for by themselves, at the interval that was chosen."""

from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.config import Settings
from gradeorsell.core.queue import get_queue
from gradeorsell.modules.price_updates.rules import EveryHours, is_due, next_round
from gradeorsell.worker.app import app as worker
from test_worker import at_once, runs, source  # noqa: F401

UPDATES = "/api/v1/price-updates"


@pytest.fixture(autouse=True)
def no_plan(owner_engine: Engine) -> None:
    with owner_engine.begin() as connection:
        connection.execute(text("DELETE FROM price_update_plan"))


def at(hour: int, minute: int = 0, day: int = 29) -> datetime:
    return datetime(2026, 12, day, hour, minute, tzinfo=UTC)


@pytest.mark.parametrize(
    ("last", "every", "now", "expected"),
    [
        (None, 6, at(9, 5), at(9, 17)),
        (None, 6, at(9, 17), at(10, 17)),
        # A round ends some seconds after its minute, and the next one is still on time.
        (at(9, 18), 1, at(9, 40), at(10, 17)),
        (at(9, 18), 6, at(9, 40), at(15, 17)),
        (at(9, 18), 24, at(20), at(9, 17, day=30)),
        # The computer was off for days.
        (at(9, 18, day=20), 24, at(20), at(20, 17)),
        # Asked for by hand in between.
        (at(9, 50), 1, at(9, 55), at(11, 17)),
    ],
)
def test_when_the_next_round_is(
    last: datetime | None, every: EveryHours, now: datetime, expected: datetime
) -> None:
    found = next_round(last, every, now)
    assert found == expected
    assert is_due(last, every, found)


def test_a_round_starts_when_it_is_due(owner_engine: Engine) -> None:
    def rounds() -> int:
        with owner_engine.connect() as connection:
            count = text("SELECT count(*) FROM job_runs WHERE job = 'prices.update'")
            return connection.scalar(count) or 0

    def ended(ago: timedelta) -> None:
        with owner_engine.begin() as connection:
            connection.execute(
                text("UPDATE job_runs SET idempotency_key = id, finished_at = now() - :ago"),
                {"ago": ago},
            )

    update = worker.tasks["prices.update"]
    update.delay()
    assert {"prices.update", "pricing.sync"} <= runs(owner_engine).keys()
    update.delay()
    assert rounds() == 1
    # Somebody does not want to wait.
    update.delay("now")
    assert rounds() == 2

    with owner_engine.begin() as connection:
        connection.execute(text("INSERT INTO price_update_plan (id, every_hours) VALUES (1, 24)"))
    ended(timedelta(hours=20))
    update.delay()
    assert rounds() == 2
    ended(timedelta(days=3))
    update.delay()
    assert rounds() == 3


def test_the_interval_is_chosen_by_an_administrator(
    register: Register, settings: Settings, owner_engine: Engine
) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin' WHERE email = 'ada@example.com'"))
        connection.execute(text("UPDATE users SET role = 'user' WHERE email = 'bob@example.com'"))
    seen = bob.get(UPDATES).json()
    assert (seen["is_on"], seen["every_hours"], seen["last"]) == (True, 1, None)
    assert seen["next"] is not None
    assert seen["can_change"] is False

    asked: list[tuple[str, ...]] = []
    assert isinstance(ada.app, FastAPI)
    ada.app.dependency_overrides[get_queue] = lambda: lambda *task: asked.append(task)
    assert ada.put(UPDATES, json={"every_hours": 6}).json()["every_hours"] == 6
    assert ada.put(UPDATES, json={"every_hours": 12}).json()["can_change"] is True
    assert bob.get(UPDATES).json()["every_hours"] == 12
    assert ada.put(UPDATES, json={"every_hours": 5}).status_code == 422
    assert ada.post(UPDATES).status_code == 202
    assert asked == [("prices.update", "now")]
    assert bob.put(UPDATES, json={"every_hours": 1}).status_code == 403
    assert bob.post(UPDATES).status_code == 403

    settings.price_providers = ""
    off = ada.get(UPDATES).json()
    assert (off["is_on"], off["next"]) == (False, None)


def test_a_clock_that_was_ahead_stops_nothing() -> None:
    """AR-17: a round of next week kept all rounds away until then."""
    now = datetime(2026, 12, 31, 12, tzinfo=UTC)
    assert is_due(now + timedelta(days=5), 1, now)
    assert not is_due(now + timedelta(minutes=5), 1, now)
