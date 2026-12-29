"""Which graded prices to look up. All prices are invented."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.modules.recommendations.price_checks import Verdict, is_settled
from test_cards import add, make_collection
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL
from test_sales import raw, sale

NOW = datetime(2026, 6, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    ("verdict", "needed_now", "days", "settled"),
    [
        ("sells_for_less", "100", 89, True),
        ("sells_for_less", "100", 90, False),
        # A higher bar cannot turn a "no" into a "yes".
        ("sells_for_less", "500", 1, True),
        ("sells_for_less", "80", 1, True),
        ("sells_for_less", "79.99", 1, False),
        ("nothing_sold", "10", 29, True),
        ("nothing_sold", "100", 30, False),
    ],
)
def test_how_long_an_answer_holds(
    verdict: Verdict, needed_now: str, days: int, settled: bool
) -> None:
    assert settled is is_settled(
        verdict,
        needed_then=Decimal(100),
        needed_now=Decimal(needed_now),
        checked_at=NOW - timedelta(days=days),
        now=NOW,
    )


def tasks(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/price-checks", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def with_raw_value(browser: TestClient, collection: str, number: str, amount: str) -> str:
    [card] = add(browser, collection, {"number": number, "name": f"Card {number}"}).json()
    for _ in range(3):
        done = browser.post(f"/api/v1/cards/{card}/sales", json=raw(amount))
        assert done.status_code == 201, done.text
    return str(card)


def test_the_queue_starts_where_a_grade_has_to_add_the_least(register: Register) -> None:
    ada = register("ada@example.com")
    binder = make_collection(ada)
    cheap = with_raw_value(ada, binder, "OP01-001", "10")
    dear = with_raw_value(ada, binder, "OP01-002", "400")
    # Before anything is filled in, the price list counts.
    body = tasks(ada)
    assert (body["total"], body["needs_costs"]) == (2, False)
    assert {item["level"] for item in body["items"]} == {"Value"}
    without_a_fee = USUAL | {"company": "BGS", "grading_fee": None}
    ada.put("/api/v1/grading-costs", json=without_a_fee)
    assert tasks(ada) == {"items": [], "total": 0, "answered": 0, "needs_costs": True}

    ada.put("/api/v1/grading-costs", json=USUAL)
    body = tasks(ada)
    assert body["items"][0]["level"] is None
    assert [item["opportunity"]["card"]["id"] for item in body["items"]] == [dear, cheap]
    assert (body["items"][0]["grade"], body["items"][0]["company"]) == ("10", "PSA")
    assert Decimal(body["items"][0]["times"]) < 2 < Decimal(body["items"][1]["times"])
    assert tasks(ada, max_times="2")["total"] == 1
    assert [i["opportunity"]["card"]["id"] for i in tasks(ada, offset="1")["items"]] == [cheap]

    # With enough recorded sales of the top grade there is nothing left to look up.
    for _ in range(3):
        ada.post(f"/api/v1/cards/{dear}/sales", json=sale("900", grading_company="PSA", grade="10"))
    assert tasks(ada)["total"] == 1
    refused = ada.post(f"/api/v1/cards/{dear}/price-checks", json={"verdict": "nothing_sold"})
    assert refused.status_code == 404


def test_an_answer_holds_until_the_price_falls(
    register: Register,
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
) -> None:
    ada = register("ada@example.com")
    publish(replace(PLAIN, quote=usd("400")))
    binder = make_collection(ada)
    [card, _] = add(ada, binder, quantity=2).json()
    ada.put("/api/v1/grading-costs", json=USUAL)
    assert (tasks(ada)["total"], tasks(ada)["items"][0]["opportunity"]["copies"]) == (1, 2)

    done = ada.post(f"/api/v1/cards/{card}/price-checks", json={"verdict": "sells_for_less"})
    assert done.status_code == 201, done.text
    assert (tasks(ada)["total"], tasks(ada)["answered"]) == (0, 1)
    publish(replace(PLAIN, quote=usd("100")))
    assert (tasks(ada)["total"], tasks(ada)["answered"]) == (1, 0)

    again = ada.post(f"/api/v1/cards/{card}/price-checks", json={"verdict": "nothing_sold"}).json()
    assert tasks(ada)["total"] == 0
    with owner_engine.begin() as connection:
        assert connection.scalar(text("SELECT count(*) FROM price_checks")) == 2
    # Taking the last answer back leaves the one before it, which no longer holds.
    assert ada.delete(f"/api/v1/price-checks/{again['id']}").status_code == 204
    assert tasks(ada)["total"] == 1


def test_answers_are_private(register: Register) -> None:
    ada, eve = register("ada@example.com"), register("eve@example.com")
    ada.put("/api/v1/grading-costs", json=USUAL)
    card = with_raw_value(ada, make_collection(ada), "OP01-001", "50")
    path = f"/api/v1/cards/{card}/price-checks"
    assert eve.post(path, json={"verdict": "nothing_sold"}).status_code == 404
    check = ada.post(path, json={"verdict": "nothing_sold"}).json()["id"]
    assert eve.delete(f"/api/v1/price-checks/{check}").status_code == 404
    assert ada.post(path, json={"verdict": "maybe"}).status_code == 422
    assert tasks(ada)["answered"] == 1
