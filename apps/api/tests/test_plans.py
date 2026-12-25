"""Limits and feature switches of accounts."""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from test_cards import add, make_collection
from test_inspection import upload

PLANS = "/api/v1/admin/plans"


@pytest.fixture
def ada(register: Register, owner_engine: Engine) -> TestClient:
    browser = register("ada@example.com")
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    return browser


@pytest.fixture
def bob(ada: TestClient, register: Register) -> TestClient:
    return register("bob@example.com")


def give(ada: TestClient, email: str, **limits: Any) -> Any:
    plan = ada.post(PLANS, json={"name": "Small", **limits})
    assert plan.status_code == 201, plan.text
    [account] = ada.get("/api/v1/admin/accounts", params={"text": email}).json()["items"]
    url = f"/api/v1/admin/accounts/{account['id']}/plan"
    assert ada.put(url, json={"plan_id": plan.json()["id"]}).status_code == 200
    return plan.json()


def test_accounts_start_without_limits(bob: TestClient) -> None:
    usage = bob.get("/api/v1/me/usage").json()
    assert usage["plan"] == "Standard"
    assert usage["copies"] == {"used": 0, "limit": None}
    assert usage["without"] == []


def test_only_administrators_see_plans(bob: TestClient) -> None:
    assert bob.get(PLANS).status_code == 403
    assert bob.post(PLANS, json={"name": "Mine"}).status_code == 403
    assert bob.get("/api/v1/admin/accounts").status_code == 403


def test_a_limit_counts_all_copies(ada: TestClient, bob: TestClient) -> None:
    binder = make_collection(bob)
    give(ada, "bob@example.com", most_copies=3)
    assert add(bob, binder, quantity=2).status_code == 201
    refused = add(bob, binder, quantity=2)
    assert (refused.status_code, refused.json()["error"]["code"]) == (403, "plan_limit")
    assert add(bob, binder).status_code == 201
    assert bob.get("/api/v1/me/usage").json()["copies"] == {"used": 3, "limit": 3}
    # Nobody else is limited by it.
    assert add(ada, make_collection(ada), quantity=5).status_code == 201


def test_photos_have_a_limit_and_a_switch(ada: TestClient, bob: TestClient) -> None:
    [card] = add(bob, make_collection(bob)).json()

    def send() -> str | None:
        sent = upload(bob, card)
        return None if sent.is_success else str(sent.json()["error"]["code"])

    plan = give(ada, "bob@example.com", most_photo_megabytes=0)
    assert send() == "plan_limit"
    limits = {"name": "Small", "without": ["photos"]}
    assert ada.put(f"{PLANS}/{plan['id']}", json=limits).status_code == 200
    assert send() == "feature_off"
    # A deleted plan leaves its accounts with the default one.
    assert ada.delete(f"{PLANS}/{plan['id']}").status_code == 204
    assert send() is None
    assert bob.get("/api/v1/me/usage").json()["photo_bytes"]["used"] > 0


def test_plans_have_names_of_their_own_and_one_default(ada: TestClient) -> None:
    [standard] = ada.get(PLANS).json()
    assert standard["is_default"]
    refused = ada.delete(f"{PLANS}/{standard['id']}")
    assert refused.json()["error"]["code"] == "default_plan"
    taken = ada.post(PLANS, json={"name": " STANDARD "})
    assert taken.json()["error"]["code"] == "plan_name_taken"
    assert ada.post(PLANS, json={"name": "X", "most_copies": -1}).status_code == 422
