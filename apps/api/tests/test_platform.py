"""Configuration, request protection, health, jobs and migrations."""

from collections.abc import Callable
from datetime import timedelta
from typing import Any, get_args

import pytest
from alembic import command
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import Engine, text
from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

from conftest import ALEMBIC, PASSWORD, Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Environment, Settings
from gradeorsell.core.ids import uuid7
from gradeorsell.core.queue import get_queue
from gradeorsell.core.redis import get_redis
from gradeorsell.core.storage import get_storage
from gradeorsell.main import create_app
from gradeorsell.modules.system import service as system
from gradeorsell.modules.system.api import Runnable
from gradeorsell.modules.system.jobs import ABANDONED_AFTER, run_once
from gradeorsell.worker.app import app as celery_app


def test_production_refuses_unsafe_settings() -> None:
    safe_url = SecretStr("postgresql+psycopg://gradeorsell_app:long-secret@db/gos")
    with pytest.raises(ValidationError, match="https"):
        Settings(
            environment=Environment.production,
            database_url=safe_url,
            public_origin="http://example.com",
        )
    with pytest.raises(ValidationError, match="development password"):
        Settings(
            environment=Environment.production,
            database_url=SecretStr("postgresql+psycopg://gradeorsell_app:app@db/gos"),
            public_origin="https://example.com",
        )
    with pytest.raises(ValidationError, match="GOS_SECRETS_KEY"):
        Settings(
            environment=Environment.production,
            database_url=safe_url,
            public_origin="https://example.com",
        )
    settings = Settings(
        environment=Environment.production,
        database_url=safe_url,
        public_origin="https://example.com",
        secrets_key=SecretStr("s" * 32),
    )
    assert settings.session_cookie_name.startswith("__Host-")
    with pytest.raises(ValidationError, match="GOS_OTHER_ORIGIN"):
        Settings(**{**settings.model_dump(), "other_origin": "http://localhost:3000"})


def test_one_installation_with_two_addresses(settings: Settings) -> None:
    """On one's own computer and, through a private network, on the phone."""
    private = "https://my-pc.tail1a2b.ts.net"
    settings.other_origin = private
    account = {"email": "ada@example.com", "password": PASSWORD}
    with TestClient(create_app()) as browser:
        register = "/api/v1/auth/register"
        first = browser.post(
            register,
            json=account | {"display_name": "Ada"},
            headers={"Origin": "http://testserver"},
        )
        assert first.status_code == 201, first.text
        assert "secure" not in first.headers["set-cookie"].lower()
        second = browser.post("/api/v1/auth/login", json=account, headers={"Origin": private})
        assert second.is_success, second.text
        # The browser may not send this one without encryption.
        assert "secure" in second.headers["set-cookie"].lower()
        for origin in (
            f"{private}.evil.example",
            "http://my-pc.tail1a2b.ts.net",
            "https://b.ts.net",
        ):
            refused = browser.post("/api/v1/auth/login", json=account, headers={"Origin": origin})
            assert refused.status_code == 403


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "https://evil.example"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
    ],
)
def test_requests_from_other_sites_are_rejected(
    register: Register, headers: dict[str, str]
) -> None:
    browser = register("ada@example.com")
    response = browser.post("/api/v1/collections", json={"name": "x"}, headers=headers)
    assert response.json()["error"]["code"] == "cross_origin"
    same = {"Origin": "http://testserver"}
    assert browser.post("/api/v1/collections", json={"name": "x"}, headers=same).is_success


def test_responses_carry_an_id_and_are_not_cached(client: TestClient) -> None:
    response = client.get("/api/v1/me", headers={"X-Request-ID": "bad id\twith spaces"})
    assert response.headers["x-request-id"] != "bad id\twith spaces"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["cross-origin-resource-policy"] == "same-origin"
    assert response.headers["content-security-policy"].startswith("default-src 'none'")
    kept = client.get("/api/v1/me", headers={"X-Request-ID": "trace-12345"})
    assert kept.headers["x-request-id"] == "trace-12345"


def test_unexpected_errors_hide_their_details(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def explode(*_: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr("gradeorsell.modules.identity.service.registration_is_open", explode)
    response = client.get("/api/v1/auth/options")
    assert response.status_code == 500
    assert "secret detail" not in response.text


def test_the_error_log_holds_no_values(
    settings: Settings,
    new_client: Callable[[], TestClient],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def explode(session: Session, *_: object, **typed: object) -> None:
        secret = f"{typed} and more"
        nested = [ValueError(f"inner kind\n{secret}")]
        try:
            session.execute(text("SELECT CAST(:typed AS text), 1/0"), {"typed": secret})
        except DataError as error:
            raise ExceptionGroup(f"outer kind\n{secret}", nested) from error

    monkeypatch.setattr("gradeorsell.modules.identity.service.register", explode)
    registration = {"email": "ada@example.com", "password": PASSWORD, "display_name": "Ada"}
    for settings.log_json in (True, False):
        capsys.readouterr()
        client = new_client()
        client.cookies.set(settings.session_cookie_name, "the-session-of-ada")
        answer = client.post("/api/v1/auth/register", json=registration)
        assert answer.status_code == 500
        logged = capsys.readouterr().out
        assert "unhandled_error" in logged
        assert "test_platform.py" in logged
        assert "the-session-of-ada" not in logged
        if settings.log_json:
            for kind in ("DivisionByZero", "outer kind", "inner kind"):
                assert kind in logged
            assert PASSWORD not in logged
            assert "ada@example.com" not in logged


def test_health(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    assert client.get("/api/health/live").json() == {"status": "ok"}
    assert client.get("/api/health/ready").json() == {"database": True, "redis": True}
    monkeypatch.setattr(system, "redis_is_ready", lambda _: False)
    assert client.get("/api/health/ready").status_code == 503


def test_readiness_follows_the_schema() -> None:
    assert not system.schema_is_current(None)
    assert system.schema_is_current("from_a_newer_release")


def test_system_status_is_for_admins(register: Register, owner_engine: Engine) -> None:
    browser = register("ada@example.com")
    assert browser.get("/api/v1/admin/system").status_code == 403
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    assert browser.get("/api/v1/admin/system").json()["worker_last_seen"] is None
    system.beat(get_redis())
    status = browser.get("/api/v1/admin/system").json()
    assert status["worker_last_seen"] is not None
    assert status["schema_revision"] == "0043"


@pytest.mark.parametrize(
    ("status", "hours", "shown", "recent"),
    [
        ("succeeded", 30, True, True),
        ("succeeded", 40, True, False),
        ("failed", 1, False, False),
    ],
)
def test_a_missing_backup_is_visible(
    register: Register, owner_engine: Engine, status: str, hours: int, shown: bool, recent: bool
) -> None:
    browser = register("ada@example.com")
    finished = utcnow() - timedelta(hours=hours)
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    assert browser.get("/api/v1/admin/system").json()["offsite"] is None
    with owner_engine.begin() as connection:
        for job in ("system.backup", "system.offsite_backup"):
            connection.execute(
                text(
                    "INSERT INTO job_runs "
                    "(id, job, idempotency_key, status, attempts, started_at, finished_at) "
                    "VALUES (:id, :job, :key, :status, 1, :at, :at)"
                ),
                {"id": uuid7(), "job": job, "key": job, "status": status, "at": finished},
            )
    result = browser.get("/api/v1/admin/system").json()
    assert (result["offsite"]["last"] is not None) is shown
    assert result["offsite"]["is_recent"] is recent
    assert (result["last_backup"] is not None) is shown
    assert result["backup_is_recent"] is recent


def _counter() -> tuple[list[int], Callable[[Session], str]]:
    calls: list[int] = []

    def work(_: Session) -> str:
        calls.append(1)
        return "done"

    return calls, work


def test_a_job_runs_once_per_key() -> None:
    calls, work = _counter()
    assert run_once("demo", "today", work)
    assert not run_once("demo", "today", work)
    assert run_once("demo", "tomorrow", work)
    assert len(calls) == 2


def test_a_failed_job_can_be_retried(owner_engine: Engine) -> None:
    def fail(_: Session) -> str:
        raise ValueError("card owner's private note")

    with pytest.raises(ValueError, match="private"):
        run_once("demo", "today", fail)
    with owner_engine.connect() as connection:
        run = connection.execute(text("SELECT status, summary FROM job_runs")).one()
    assert tuple(run) == ("failed", "ValueError")

    _, work = _counter()
    assert run_once("demo", "today", work)
    with owner_engine.connect() as connection:
        run = connection.execute(text("SELECT status, attempts FROM job_runs")).one()
    assert tuple(run) == ("succeeded", 2)


@pytest.mark.parametrize(("extra", "runs"), [(-60, False), (60, True)])
def test_only_an_abandoned_run_is_taken_over(owner_engine: Engine, extra: int, runs: bool) -> None:
    started = utcnow() - ABANDONED_AFTER - timedelta(seconds=extra)
    with owner_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO job_runs (id, job, idempotency_key, status, attempts, started_at) "
                "VALUES (:id, 'demo', 'demo:today', 'running', 1, :started)"
            ),
            {"id": uuid7(), "started": started},
        )
    _, work = _counter()
    assert run_once("demo", "today", work) is runs


def test_scheduled_tasks_exist_and_time_limits_fit_together() -> None:
    for entry in celery_app.conf.beat_schedule.values():
        assert entry["task"] in celery_app.tasks
    hard_limit = celery_app.conf.task_time_limit
    assert hard_limit < ABANDONED_AFTER.total_seconds()
    assert hard_limit < celery_app.conf.broker_transport_options["visibility_timeout"]


def test_migrations_reverse_and_match_the_models(owner_engine: Engine) -> None:
    command.check(ALEMBIC)
    command.downgrade(ALEMBIC, "base")
    command.upgrade(ALEMBIC, "head")


def test_ids_sort_by_creation_time() -> None:
    ids = [uuid7() for _ in range(100)]
    assert {item.version for item in ids} == {7}
    assert [item.int >> 80 for item in ids] == sorted(item.int >> 80 for item in ids)


def test_administrators_see_storage_and_start_work(
    register: Register, owner_engine: Engine
) -> None:
    sent: list[tuple[str, ...]] = []
    browser = register("ada@example.com")
    app: Any = browser.app
    app.dependency_overrides[get_queue] = lambda: lambda *task: sent.append(task)
    assert browser.get("/api/v1/admin/storage").status_code == 403
    assert browser.post("/api/v1/admin/jobs", json={"job": "pricing.sync"}).status_code == 403
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))

    before = browser.get("/api/v1/admin/storage").json()
    get_storage().put(f"{uuid7()}/photo.jpg", b"12345")
    use = browser.get("/api/v1/admin/storage").json()
    assert use["photos"] == before["photos"] + 1
    assert use["photo_bytes"] == before["photo_bytes"] + 5
    assert use["free_bytes"] > 0
    sizes = [table["bytes"] for table in use["tables"]]
    assert sizes == sorted(sizes, reverse=True)

    assert browser.post("/api/v1/admin/jobs", json={"job": "system.backup"}).status_code == 422
    assert browser.post("/api/v1/admin/jobs", json={"job": "pricing.sync"}).status_code == 202
    assert sent == [("pricing.sync",)]
    app.dependency_overrides.clear()


def test_every_job_that_can_be_started_exists() -> None:
    assert set(get_args(Runnable)) <= set(celery_app.tasks)
