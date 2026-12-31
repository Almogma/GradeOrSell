"""The scheduled work, run as the scheduler runs it, one task after another."""

from collections.abc import Iterator
from datetime import timedelta

import pytest
from celery.signals import heartbeat_sent
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.currencies import sync as currencies
from gradeorsell.modules.intelligence import ranking
from gradeorsell.modules.marketplaces import registry
from gradeorsell.modules.marketplaces.client import SourceUnavailableError
from gradeorsell.modules.pricing.service import SYNC_JOB, last_seen
from gradeorsell.modules.system import service as system
from gradeorsell.worker.app import _beaten, app
from test_cards import URL, add, make_collection
from test_currencies import client, quote
from test_pricing import PLAIN, InventedSource

SCHEDULED = sorted({entry["task"] for entry in app.conf.beat_schedule.values()})


@pytest.fixture(autouse=True)
def at_once(owner_engine: Engine) -> Iterator[None]:
    """A task that starts another one runs it here, and an error reaches the test."""
    app.conf.update(task_always_eager=True, task_eager_propagates=True)
    yield
    app.conf.update(task_always_eager=False, task_eager_propagates=False)
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE price_products, exchange_rates CASCADE"))


@pytest.fixture(autouse=True)
def source(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> None:
    monkeypatch.setitem(registry.PROVIDERS, "tcgcsv", lambda: InventedSource(PLAIN))
    settings.price_providers = "tcgcsv"
    settings.exchange_rates = False


def runs(engine: Engine) -> dict[str, tuple[str, str]]:
    with engine.connect() as connection:
        found = connection.execute(text("SELECT job, status, summary FROM job_runs"))
        return {job: (status, summary) for job, status, summary in found}


@pytest.mark.parametrize("task", SCHEDULED)
def test_every_scheduled_task_runs(task: str, register: Register) -> None:
    ada = register("ada@example.com")
    add(ada, make_collection(ada))
    app.tasks[task].delay()
    app.tasks[task].delay()


def test_new_prices_reach_the_cards_that_wait_for_them(
    register: Register, owner_engine: Engine
) -> None:
    ada = register("ada@example.com")
    [card] = add(ada, make_collection(ada)).json()
    assert ada.get(f"{URL}/{card}").json()["estimate"] is None

    app.tasks["pricing.sync"].delay()
    assert ada.get(f"{URL}/{card}").json()["estimate"]["amount"] == "2.5"
    assert {status for status, _ in runs(owner_engine).values()} == {"succeeded"}
    # New prices are ranked at once, and never before they came (AR-05).
    assert ranking.JOB in runs(owner_engine)


def test_a_failed_part_is_fetched_again_an_hour_later(
    monkeypatch: pytest.MonkeyPatch, owner_engine: Engine
) -> None:
    works = InventedSource.products

    def fails(*_: object) -> Iterator[list[object]]:
        raise ConnectionError("not for the records: https://example.com/?key=secret")

    monkeypatch.setattr(InventedSource, "products", fails)
    with pytest.raises(ConnectionError):
        app.tasks["pricing.sync"].delay()
    assert list(runs(owner_engine).values()) == [("failed", "ConnectionError")]

    monkeypatch.setattr(InventedSource, "products", works)
    app.tasks["pricing.sync"].delay()
    assert {status for status, _ in runs(owner_engine).values()} == {"succeeded"}
    # New prices are ranked at once, and never before they came (AR-05).
    assert ranking.JOB in runs(owner_engine)


class Silent(InventedSource):
    key = "cardmarket"

    def version(self) -> str:
        raise SourceUnavailableError("/today: 403")


def test_a_source_that_does_not_answer_does_not_stop_the_others(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, register: Register
) -> None:
    # As in the real worker, where an error ends only its own task.
    app.conf.update(task_eager_propagates=False)
    monkeypatch.setitem(registry.PROVIDERS, "cardmarket", lambda: Silent(PLAIN))
    settings.price_providers = "cardmarket,tcgcsv"
    app.tasks["pricing.sync"].delay()
    with session_scope() as session:
        assert system.current_errors(session, SYNC_JOB, "cardmarket") == ["SourceUnavailableError"]
        assert system.current_errors(session, SYNC_JOB, "tcgcsv") == []
        assert last_seen(session, "tcgcsv") is not None

    # It answers again.
    monkeypatch.setattr(Silent, "version", InventedSource.version)
    app.tasks["pricing.sync"].delay()
    with session_scope() as session:
        assert system.current_errors(session, SYNC_JOB, "cardmarket") == []


def test_exchange_rates_are_fetched_once_an_hour(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, owner_engine: Engine
) -> None:
    settings.exchange_rates = True
    asked: list[str] = []
    answer = [quote("2010-01-04", "USD", 1.4)]
    monkeypatch.setattr(currencies, "default_client", lambda: client(answer, asked))
    app.tasks["currencies.sync"].delay("2026-12-28T09")
    app.tasks["currencies.sync"].delay("2026-12-28T09")
    assert len(asked) == 1
    assert runs(owner_engine)[currencies.SYNC_JOB] == ("succeeded", "1 new rates")


def test_the_heartbeat_says_that_the_worker_is_there() -> None:
    app.tasks["system.heartbeat"].delay()
    seen = system.last_heartbeat(get_redis())
    assert seen is not None
    assert utcnow() - seen < timedelta(minutes=1)


def test_a_busy_worker_is_still_alive() -> None:
    """AR-14: the main process says it, and not a task that waits in the queue."""
    get_redis().delete(system.HEARTBEAT_KEY)
    _beaten.clear()
    heartbeat_sent.send(sender=None)  # type: ignore[no-untyped-call]
    first = system.last_heartbeat(get_redis())
    assert first is not None
    heartbeat_sent.send(sender=None)  # type: ignore[no-untyped-call]
    assert system.last_heartbeat(get_redis()) == first


def test_the_same_prices_are_ranked_once_a_day(owner_engine: Engine) -> None:
    """AR-05: a ranking without prices used up its turn, and the page stayed empty for hours."""
    app.tasks[ranking.JOB].delay()
    app.tasks["pricing.sync"].delay()
    app.tasks[ranking.JOB].delay()
    with owner_engine.connect() as connection:
        keys = connection.execute(
            text("SELECT idempotency_key FROM job_runs WHERE job = 'intelligence.rank'")
        ).scalars()
        assert [key.endswith(":none") for key in sorted(keys)] == [False, True]
