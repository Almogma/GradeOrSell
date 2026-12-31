"""The health of outside sources. All prices and rates are invented."""

from dataclasses import replace
from datetime import datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.orm import Session

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.modules.integrations.rules import State, state_of
from gradeorsell.modules.system.jobs import run_once
from test_cards import add, make_collection
from test_currencies import forget_rates, set_rates  # noqa: F401
from test_pricing import PARALLEL, PLAIN, Sync, publish  # noqa: F401

URL = "/api/v1/admin/integrations"
NOW = datetime.fromisoformat("2026-03-10T12:00:00Z")


@pytest.fixture
def admin(register: Register, owner_engine: Engine) -> TestClient:
    browser = register("ada@example.com")
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    return browser


def source(browser: TestClient, key: str) -> Any:
    return next(item for item in browser.get(URL).json()["sources"] if item["key"] == key)


def attempt(job: str, key: str, *, fails: bool = False) -> None:
    def work(_: Session) -> str:
        if fails:
            raise TimeoutError("https://example.com/private?token=1")
        return "done"

    if fails:
        with pytest.raises(TimeoutError):
            run_once(job, key, work)
    else:
        run_once(job, key, work)


@pytest.mark.parametrize(
    ("is_enabled", "has_failed", "days", "expected"),
    [
        (False, True, 1, "off"),
        (True, True, 1, "failing"),
        (True, False, None, "waiting"),
        (True, False, 3, "working"),
        (True, False, 4, "late"),
    ],
)
def test_state(is_enabled: bool, has_failed: bool, days: int | None, expected: State) -> None:
    state = state_of(
        is_enabled=is_enabled,
        has_failed=has_failed,
        delivered_at=None if days is None else NOW - timedelta(days=days),
        silent_after=timedelta(days=3),
        now=NOW,
    )
    assert state == expected


def test_only_for_admins(register: Register) -> None:
    assert register("ada@example.com").get(URL).status_code == 403


def test_a_source_that_is_off(admin: TestClient) -> None:
    prices = source(admin, "tcgcsv")
    assert (prices["state"], prices["delivered_at"], prices["records"]) == ("off", None, 0)
    assert admin.get(URL).json()["coverage"] == []


def test_a_failure_shows_until_the_part_succeeds(admin: TestClient, settings: Settings) -> None:
    settings.price_providers = "tcgcsv"
    assert source(admin, "tcgcsv")["state"] == "waiting"
    attempt("pricing.sync", "tcgcsv:3:2026-03-09T20:00:00", fails=True)
    attempt("pricing.sync", "tcgcsv:68:2026-03-10T20:00:00")
    found = source(admin, "tcgcsv")
    # Only the type of the error: its message can hold private data.
    assert (found["state"], found["errors"]) == ("failing", ["TimeoutError"])
    # Newer data for the same part settles it.
    attempt("pricing.sync", "tcgcsv:3:2026-03-10T20:00:00")
    assert source(admin, "tcgcsv")["errors"] == []


def test_past_days_are_counted(admin: TestClient) -> None:
    attempt("pricing.history", "tcgcsv:2026-01-01")
    attempt("pricing.history", "tcgcsv:2026-02-01", fails=True)
    past = source(admin, "tcgcsv")["past_days"]
    assert past["filled"] == 1 < past["wanted"]


def test_exchange_rates(admin: TestClient) -> None:
    assert source(admin, "ecb")["state"] == "waiting"
    set_rates(utcnow().date() - timedelta(days=20), USD="1.25")
    assert source(admin, "ecb")["state"] == "late"
    set_rates(utcnow().date(), USD="1.25", ILS="4")
    assert (source(admin, "ecb")["state"], source(admin, "ecb")["records"]) == ("working", 3)
    attempt("currencies.sync", "2026-03-10T09", fails=True)
    assert source(admin, "ecb")["state"] == "failing"
    attempt("currencies.sync", "2026-03-10T12")
    assert source(admin, "ecb")["state"] == "working"


def test_single_raw_sales(admin: TestClient, settings: Settings) -> None:
    assert source(admin, "pokeinvest")["state"] == "off"
    settings.market_sales = "pokeinvest"
    found = source(admin, "pokeinvest")
    assert (found["name"], found["state"], found["records"]) == ("PokeInvest", "waiting", 0)
    attempt("market_sales.collect", "2026-03-10T06", fails=True)
    found = source(admin, "pokeinvest")
    assert (found["state"], found["errors"]) == ("failing", ["TimeoutError"])
    attempt("market_sales.collect", "2026-03-10T12")
    assert source(admin, "pokeinvest")["state"] == "working"


def test_coverage_by_game_and_language(
    admin: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(PLAIN, replace(PARALLEL, quote=None))
    binder = make_collection(admin)
    add(admin, binder, quantity=2)
    add(admin, binder, grading_company="PSA", grade="10")
    add(admin, binder, {"language": "ja"})
    body = admin.get(URL).json()
    assert source(admin, "tcgcsv")["state"] == "working"
    assert [
        (item["game"], item["language"], item["copies"], item["priced"], item["review"])
        for item in body["coverage"]
    ] == [("One Piece Card Game", "en", 2, 2, 0), ("One Piece Card Game", "ja", 1, 0, 0)]


def test_failed_jobs_are_listed_until_they_succeed(admin: TestClient) -> None:
    attempt("demo", "today", fails=True)
    [failed] = admin.get("/api/v1/admin/system").json()["failed_jobs"]
    assert (failed["job"], failed["summary"]) == ("demo", "TimeoutError")
    attempt("demo", "today")
    assert admin.get("/api/v1/admin/system").json()["failed_jobs"] == []
