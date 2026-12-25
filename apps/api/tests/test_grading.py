from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from test_cards import URL, add, make_collection
from test_pricing import PLAIN, Sync, publish  # noqa: F401

SCENARIO: dict[str, Any] = {
    "company": "PSA",
    "currency": "USD",
    "raw_value": "100",
    "grading_fee": "25",
    "shipping": "10",
    "other_costs": "5",
    "selling_rate": "0.13",
    "selling_fixed": "5",
    "outcomes": [
        {"grade": "10", "value": "300", "probability": "0.40"},
        {"grade": "9", "value": "110", "probability": "0.45"},
        {"grade": "8", "value": "80", "probability": "0.15"},
    ],
}


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def own(browser: TestClient, card: dict[str, Any] | None = None, **copy: Any) -> str:
    return f"{URL}/{add(browser, make_collection(browser), card, **copy).json()[0]}/grading"


def test_nothing_is_assumed_for_a_new_card(ada: TestClient) -> None:
    body = ada.get(own(ada)).json()
    assert (body["is_saved"], body["result"], body["raw_value"]) == (False, None, None)
    assert body["scenario"]["grading_fee"] is None
    assert {item["probability"] for item in body["scenario"]["outcomes"]} == {"0"}
    assert {item["value"] for item in body["scenario"]["outcomes"]} == {None}


def test_preview_calculates_and_save_remembers(ada: TestClient) -> None:
    url = own(ada, price="60", currency="USD")
    preview = ada.post(f"{url}/preview", json=SCENARIO).json()
    assert preview["result"]["status"] == "ready"
    expected = preview["result"]["expectation"]
    assert (expected["versus_raw"], expected["break_even_probability"]) == ("30.9", "0.2201")
    assert preview["result"]["raw"]["total_profit"] == "22"
    assert [item["factor"] for item in preview["sensitivity"]] == [
        "top_value",
        "raw_value",
        "grading_cost",
    ]
    assert ada.get(url).json()["is_saved"] is False

    assert ada.put(url, json=SCENARIO).json()["is_saved"] is True
    again = ada.get(url).json()
    assert (again["is_saved"], again["result"]) == (True, preview["result"])
    assert ada.delete(url).status_code == 204
    assert ada.get(url).json()["is_saved"] is False


def test_the_next_card_starts_with_the_same_costs_but_no_odds(ada: TestClient) -> None:
    ada.put(own(ada), json=SCENARIO)
    binder = make_collection(ada, "Other")
    [other] = add(ada, binder, {"number": "OP01-001", "name": "Zoro"}).json()
    scenario = ada.get(f"{URL}/{other}/grading").json()["scenario"]
    assert (scenario["grading_fee"], scenario["selling_rate"]) == ("25", "0.13")
    assert scenario["raw_value"] is None
    assert {(item["value"], item["probability"]) for item in scenario["outcomes"]} == {(None, "0")}


def test_the_raw_value_comes_from_the_estimate_in_the_same_currency(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    publish(PLAIN)
    url = own(ada, price="9", currency="ILS")
    dollars = ada.post(f"{url}/preview", json=SCENARIO | {"raw_value": None}).json()
    assert (dollars["raw_value"], dollars["result"]["status"]) == ("2.5", "ready")
    # What was paid is in another currency, so it is left out instead of mixed in.
    assert dollars["acquisition_cost"] is None

    euros = SCENARIO | {"raw_value": None, "currency": "EUR"}
    result = ada.post(f"{url}/preview", json=euros).json()["result"]
    assert (result["status"], result["is_raw_value_missing"]) == ("missing_value", True)


@pytest.mark.parametrize(
    "change",
    [
        {"selling_rate": "1.1"},
        {"selling_rate": 0.13},
        {"grading_fee": "-1"},
        {"outcomes": []},
        {"outcomes": [{"grade": None, "probability": "1"}]},
        {"outcomes": [{"grade": "10"}, {"grade": "10.0"}]},
        {"outcomes": [{"grade": "9.3"}]},
    ],
)
def test_wrong_input_is_refused(ada: TestClient, change: dict[str, Any]) -> None:
    assert ada.post(f"{own(ada)}/preview", json=SCENARIO | change).status_code == 422


def test_only_ungraded_cards_have_a_scenario(ada: TestClient) -> None:
    binder = make_collection(ada)
    [slab] = add(ada, binder, grading_company="PSA", grade="9").json()
    [box] = add(ada, binder, {"kind": "sealed", "number": "", "name": "Box"}).json()
    for card in (slab, box):
        response = ada.get(f"{URL}/{card}/grading")
        assert response.json()["error"]["code"] == "not_gradable"


def test_scenarios_are_private(register: Register, owner_engine: Engine) -> None:
    ada, bob = register("ada@example.com"), register("bob@example.com")
    url = own(ada)
    ada.put(url, json=SCENARIO)
    assert bob.get(url).status_code == 404
    assert bob.put(url, json=SCENARIO).status_code == 404
    assert bob.delete(url).status_code == 404
    assert bob.get(own(bob)).json()["scenario"]["grading_fee"] is None


def test_a_removed_card_takes_its_scenario_along(ada: TestClient, owner_engine: Engine) -> None:
    url = own(ada)
    ada.put(url, json=SCENARIO)
    card = url.split("/")[-2]
    assert ada.post(f"{URL}/remove", json={"ids": [card]}).status_code == 204
    with owner_engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM grading_scenarios")) == 0
