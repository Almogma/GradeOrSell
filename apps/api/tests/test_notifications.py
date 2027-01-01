"""Alerts and past advice. All prices are invented."""

import contextlib
from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import TypeAdapter
from sqlalchemy import Engine, select, text, update
from sqlalchemy.orm import Session

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.modules.identity.service import workspace_ids
from gradeorsell.modules.intelligence import ranking
from gradeorsell.modules.notifications import service
from gradeorsell.modules.notifications.rules import price_move
from gradeorsell.modules.notifications.values import AlertSettings
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.recommendations.rules import Facts, advise
from gradeorsell.modules.system.jobs import run_once
from gradeorsell.modules.system.models import JobRun
from test_cards import URL, add, make_collection
from test_currencies import forget_rates, set_rates  # noqa: F401
from test_grading import SCENARIO
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL, facts
from test_sales import sale

ALERTS = "/api/v1/alerts"
Later = Callable[[int], datetime]


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


@pytest.fixture
def later(owner_engine: Engine) -> Later:
    """Let days pass, by moving everything that was recorded into the past."""

    def run(days: int) -> datetime:
        moved = {
            "price_snapshots": "observed_at",
            "price_products": "seen_at",
            "alerts": "created_at",
            "recommendations": "created_at",
        }
        with owner_engine.begin() as connection:
            for table, column in moved.items():
                connection.execute(
                    text(f"UPDATE {table} SET {column} = {column} - make_interval(days => :days)"),  # noqa: S608
                    {"days": days},
                )
        return utcnow()

    return run


def check() -> int:
    with session_scope() as session:
        [workspace_id] = workspace_ids(session)
    return service.check(workspace_id, get_settings())


def alerts(browser: TestClient, **query: Any) -> list[Any]:
    response = browser.get(ALERTS, params=query)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == len(body["items"])
    items: list[Any] = body["items"]
    return items


@pytest.mark.parametrize(
    ("before", "now", "expected"),
    [
        ("10", "12", "0.2"),
        ("10", "11.99", None),
        ("10", "8", "-0.2"),
        ("1", "4.99", None),
        ("6", "3", "-0.5"),
        ("0", "10", None),
    ],
)
def test_price_moves(before: str, now: str, expected: str | None) -> None:
    change = price_move(Decimal(before), Decimal(now), AlertSettings())
    assert change == (None if expected is None else Decimal(expected))


def test_a_price_move_is_told_once(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    add(ada, make_collection(ada), quantity=3)
    assert check() == 0

    later(8)
    publish(replace(PLAIN, quote=usd("150")))
    assert check() == 1
    assert check() == 0
    [alert] = alerts(ada)
    assert (alert["kind"], alert["is_read"]) == ("price", False)
    assert alert["price"] == {
        "before": "100",
        "amount": "150",
        "currency": "USD",
        "fraction": "0.5",
    }
    assert alert["card"]["card"]["name"] == "Nami"

    # Compared with the 150 that was told, not with the 100 of a week ago.
    later(2)
    publish(replace(PLAIN, quote=usd("160")))
    assert check() == 0
    publish(replace(PLAIN, quote=usd("110")))
    assert check() == 1
    assert alerts(ada, kind="price")[0]["price"]["before"] == "150"


def test_settings_decide(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    assert ada.get(f"{ALERTS}/settings").json()["min_change"] == "0.2"
    settings = {"prices": True, "min_change": "0.6", "min_value": "5"}
    assert ada.put(f"{ALERTS}/settings", json=settings).status_code == 200
    assert ada.put(f"{ALERTS}/settings", json={"min_change": "0.01"}).status_code == 422
    publish(replace(PLAIN, quote=usd("100")))
    add(ada, make_collection(ada))
    later(8)
    publish(replace(PLAIN, quote=usd("150")))
    assert check() == 0
    ada.put(f"{ALERTS}/settings", json={"min_change": "0.4", "prices": False})
    assert check() == 0
    ada.put(f"{ALERTS}/settings", json={"min_change": "0.4"})
    assert check() == 1


def test_a_silent_source_is_told_once_for_each_outage(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    publish(PLAIN)
    later(2)
    assert check() == 0
    later(2)
    assert check() == 1
    assert check() == 0
    [alert] = alerts(ada, kind="source")
    assert (alert["source"]["provider"], alert["card"]) == ("tcgcsv", None)
    publish(PLAIN)
    assert check() == 0
    later(4)
    assert check() == 1


def test_one_market_that_stops_is_told_while_others_go_on(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    """AR-03: 960 products were 10 days old, and nobody was told."""
    japanese = replace(PLAIN, external_id="2:Normal", game="pokemon", language="ja")
    publish(PLAIN, japanese)
    later(4)
    publish(PLAIN)
    assert check() == 1
    assert check() == 0
    [alert] = alerts(ada, kind="source")
    found = alert["source"]
    assert (found["provider"], found["game"], found["language"]) == ("tcgcsv", "pokemon", "ja")


def test_a_ranking_that_keeps_failing_is_told(ada: TestClient, owner_engine: Engine) -> None:
    """AR-11"""
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))

    def run(key: str, *, works: bool, ago: timedelta) -> None:
        def work(_: Session) -> str:
            if not works:
                raise ValueError
            return "done"

        with contextlib.suppress(ValueError):
            run_once(ranking.JOB, key, work)
        with session_scope() as session:
            session.execute(
                update(JobRun)
                .where(JobRun.idempotency_key == f"{ranking.JOB}:{key}")
                .values(started_at=utcnow() - ago, finished_at=utcnow() - ago)
            )

    run("1", works=True, ago=timedelta(hours=30))
    assert check() == 0
    run("2", works=False, ago=timedelta(hours=1))
    assert check() == 1
    assert check() == 0
    [alert] = alerts(ada, kind="server")
    assert alert["server"]["copy_kind"] == "ranking"
    run("3", works=True, ago=timedelta(minutes=1))
    run("4", works=False, ago=timedelta(0))
    # It worked today, so one failure is no news.
    assert check() == 0


def test_advice_that_the_market_changed_is_told_and_kept(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    [card] = add(ada, make_collection(ada)).json()
    ada.put(f"{ALERTS}/settings", json={"prices": False})
    assert check() == 0
    # What the user fills in changes the advice, and is no news to them.
    ada.put("/api/v1/grading-costs", json=USUAL)
    own = {**SCENARIO, "raw_value": None}
    assert ada.put(f"{URL}/{card}/grading", json=own).status_code == 200
    assert check() == 0
    before = ada.get(f"{URL}/{card}/advice").json()["advice"]["category"]

    later(40)
    publish(replace(PLAIN, quote=usd("120")))
    now = ada.get(f"{URL}/{card}/advice").json()["advice"]["category"]
    assert now != before
    assert check() == 1
    assert check() == 0
    [alert] = alerts(ada)
    assert alert["advice"] == {"before": before, "now": now}

    past = ada.get(f"{URL}/{card}/advice/history").json()
    assert [item["advice"]["category"] for item in past] == [now, before, "insufficient_data"]
    assert [item["raw_value"] for item in past] == ["120", "100", "100"]


def test_a_first_verdict_is_no_news(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    """Prices of hundreds of cards arrive on one day."""
    publish(replace(PLAIN, quote=usd("100")))
    ada.put("/api/v1/grading-costs", json=USUAL)
    [card] = add(ada, make_collection(ada)).json()
    assert check() == 0
    for amount in ("20", "21", "22", "23", "24"):
        body = sale(amount, 1) | {"grade": "10"}
        assert ada.post(f"{URL}/{card}/sales", json=body).status_code == 201
    assert check() == 0
    past = ada.get(f"{URL}/{card}/advice/history").json()
    assert [item["advice"]["category"] for item in past] == ["sell_raw", "insufficient_data"]


def test_better_numbers_are_told_once(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    [card] = add(ada, make_collection(ada)).json()
    outcomes = [{**item} for item in SCENARIO["outcomes"]]
    outcomes[0]["value"] = None
    own = {**SCENARIO, "raw_value": None, "outcomes": outcomes}
    assert ada.put(f"{URL}/{card}/grading", json=own).status_code == 200
    for amount in ("290", "300", "300", "300", "310"):
        ada.post(f"{URL}/{card}/sales", json=sale(amount))
    assert check() == 0

    # The median with five more is 355: 18% more, and 19.14 more on average.
    for amount in ("400", "400", "410", "410", "420"):
        ada.post(f"{URL}/{card}/sales", json=sale(amount))
    assert check() == 0
    ada.put(f"{ALERTS}/settings", json={"min_change": "0.15", "min_gain": "19"})
    assert check() == 2
    assert check() == 0
    by_kind = {item["kind"]: item for item in alerts(ada)}
    assert by_kind["graded"]["graded"] == {
        "before": "300",
        "amount": "355",
        "currency": "USD",
        "fraction": "0.1833",
    }
    assert by_kind["gain"]["gain"] == {"before": "30.9", "amount": "50.04", "currency": "USD"}
    assert by_kind["gain"]["price"] is None

    # What was told is the new number to compare with.
    for _ in range(8):
        ada.post(f"{URL}/{card}/sales", json=sale("500"))
    assert check() == 2
    assert alerts(ada, kind="graded")[0]["graded"]["before"] == "355"


def test_past_advice_can_be_worked_out_again() -> None:
    adapter = TypeAdapter(Facts)
    given = facts(condition_checked=Decimal("0.6"))
    stored = adapter.dump_json(given)
    assert adapter.validate_json(stored) == given
    assert advise(adapter.validate_json(stored)) == advise(given)


def test_reading(
    register: Register,
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    add(ada, make_collection(ada))
    later(8)
    publish(replace(PLAIN, quote=usd("150")))
    check()
    [alert] = alerts(ada)

    bob = register("bob@example.com")
    assert alerts(bob) == []
    assert bob.post(f"{ALERTS}/read", json={}).status_code == 204
    assert ada.get(f"{ALERTS}/unread").json() == {"count": 0, "updates": 1}
    assert ada.post(f"{ALERTS}/read", json={"ids": []}).status_code == 204
    assert ada.post(f"{ALERTS}/read", json={"group": "action"}).status_code == 204
    assert ada.get(f"{ALERTS}/unread").json() == {"count": 0, "updates": 1}
    assert ada.post(f"{ALERTS}/read", json={"ids": [alert["id"]]}).status_code == 204
    assert ada.get(f"{ALERTS}/unread").json() == {"count": 0, "updates": 0}
    assert alerts(ada, unread=True) == []
    assert alerts(ada)[0]["is_read"]


def test_what_needs_an_action_is_apart(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    [card] = add(ada, make_collection(ada)).json()
    ada.put(f"/api/v1/cards/{card}/target", json={"direction": "above", "amount": "140"})
    later(8)
    publish(replace(PLAIN, quote=usd("150")))
    check()
    assert [item["kind"] for item in alerts(ada, group="action")] == ["target"]
    assert [item["kind"] for item in alerts(ada, group="update")] == ["price"]
    assert len(alerts(ada)) == 2
    assert ada.get(f"{ALERTS}/unread").json() == {"count": 1, "updates": 1}
    assert ada.post(f"{ALERTS}/read", json={"group": "update"}).status_code == 204
    assert ada.get(f"{ALERTS}/unread").json() == {"count": 1, "updates": 0}


def test_a_check_that_fails_leaves_nothing(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    later: Later,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    publish(replace(PLAIN, quote=usd("100")))
    add(ada, make_collection(ada))
    later(8)
    publish(replace(PLAIN, quote=usd("150")))

    def die(*_: object) -> None:
        raise RuntimeError

    with monkeypatch.context() as patch:
        patch.setattr(service, "_source_alerts", die)
        with pytest.raises(RuntimeError):
            check()
    assert alerts(ada) == []
    assert check() == 1


def test_background_work_acts_as_the_owner(ada: TestClient) -> None:
    with session_scope() as session:
        [workspace_id] = workspace_ids(session)
    assert isinstance(workspace_id, UUID)
    assert service.check(workspace_id, get_settings(), now=utcnow() + timedelta(days=1)) == 0


def test_administrators_are_told_once_about_a_late_backup(
    ada: TestClient, owner_engine: Engine
) -> None:
    def finished(days: int) -> None:
        with owner_engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO job_runs "
                    "(id, job, idempotency_key, status, attempts, started_at, finished_at) "
                    "SELECT gen_random_uuid(), 'system.backup', gen_random_uuid(), 'succeeded', 1, "
                    "moment, moment FROM (SELECT now() - make_interval(days => :days)) t (moment)"
                ),
                {"days": days},
            )

    finished(5)
    assert check() == 0
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    assert check() == 1
    assert check() == 0
    [alert] = alerts(ada, kind="server")
    assert (alert["server"]["copy_kind"], alert["card"]) == ("here", None)
    finished(0)
    assert check() == 0


def test_administrators_are_told_once_about_a_failed_update(
    ada: TestClient, owner_engine: Engine
) -> None:
    def updated(status: str) -> None:
        with owner_engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO job_runs "
                    "(id, job, idempotency_key, status, attempts, started_at, finished_at) "
                    "VALUES (gen_random_uuid(), 'system.update', gen_random_uuid(), :status, 1, "
                    "clock_timestamp(), now())"
                ),
                {"status": status},
            )

    updated("failed")
    assert check() == 0
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    assert (check(), check()) == (1, 0)
    [alert] = alerts(ada, kind="health")
    today = str(utcnow().date())
    assert alert["health"] == {"problem": "update", "subject": "", "since": today}
    updated("succeeded")
    assert check() == 0


def test_a_target_is_told_once_when_it_is_reached(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("10")))
    first, _ = add(ada, make_collection(ada), quantity=2).json()
    target = f"{URL}/{first}/target"
    assert ada.get(target).json() is None
    wanted = {"direction": "above", "amount": "12"}
    assert ada.put(target, json=wanted).json() == {**wanted, "currency": "USD", "reached_at": None}
    # Even when nothing else is wanted.
    ada.put(f"{ALERTS}/settings", json={"prices": False})
    assert check() == 0

    publish(replace(PLAIN, quote=usd("12.5")))
    assert (check(), check()) == (1, 0)
    [alert] = alerts(ada, kind="target")
    assert alert["target"] == {
        "direction": "above",
        "target": "12",
        "amount": "12.5",
        "currency": "USD",
    }
    assert alert["card"]["id"] == first
    assert ada.get(target).json()["reached_at"]

    # A new one waits again.
    ada.put(target, json={"direction": "below", "amount": "5"})
    assert check() == 0
    publish(replace(PLAIN, quote=usd("5")))
    assert check() == 1

    ada.put(target, json=wanted)
    assert ada.delete(target).status_code == 204
    assert ada.get(target).json() is None
    publish(replace(PLAIN, quote=usd("50")))
    assert check() == 0


def test_a_price_that_changes_over_to_the_sales_is_no_fall(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    def costs(price: str) -> None:
        """New prices take the sales away, and the sales of the day come after them."""
        publish(replace(PLAIN, quote=usd(price)))
        with session_scope() as session:
            session.execute(update(PriceProduct).values(sold=100))

    costs("114")
    [card] = add(ada, make_collection(ada)).json()
    ada.put(f"{URL}/{card}/target", json={"direction": "below", "amount": "105"})
    costs("116")
    with session_scope() as session:
        assert session.scalars(select(PriceProduct)).one().value == 100
    # The card counts for 100, though its price rose.
    assert check() == 0
    costs("104")
    assert check() == 1


def test_a_target_is_in_the_currency_it_was_set_in(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    set_rates(date(2026, 3, 6), USD="1", ILS="4")
    ada.patch("/api/v1/me/preferences", json={"currency": "ILS"})
    publish(replace(PLAIN, quote=usd("10")))
    [card] = add(ada, make_collection(ada)).json()
    target = f"{URL}/{card}/target"
    assert ada.put(target, json={"direction": "above", "amount": "41"}).json()["currency"] == "ILS"
    assert check() == 0
    publish(replace(PLAIN, quote=usd("10.5")))
    assert check() == 1
    assert alerts(ada, kind="target")[0]["target"]["amount"] == "42"


def test_a_target_never_looks_at_graded_copies(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("10")))
    [card] = add(
        ada, make_collection(ada), grading_company="PSA", grade="10", certification_number="1"
    ).json()
    ada.put(f"{URL}/{card}/target", json={"direction": "above", "amount": "5"})
    assert check() == 0
    bad = ada.put(f"{URL}/{card}/target", json={"direction": "above", "amount": "0"})
    assert bad.status_code == 422
