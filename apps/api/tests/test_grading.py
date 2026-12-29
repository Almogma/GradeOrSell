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


def test_a_new_card_has_costs_but_no_value_and_no_odds(ada: TestClient) -> None:
    body = ada.get(own(ada)).json()
    assert (body["is_saved"], body["raw_value"]) == (False, None)
    assert body["result"]["is_raw_value_missing"] is True
    assert (body["scenario"]["fees"], body["scenario"]["grading_fee"]) == ("price_list", None)
    assert body["fee"] == {"level": "Value", "amount": "39.99"}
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
        {"company": "BGS", "fees": "price_list"},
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
    assert bob.get(own(bob)).json()["scenario"]["fees"] == "price_list"


def test_a_removed_card_takes_its_scenario_along(ada: TestClient, owner_engine: Engine) -> None:
    url = own(ada)
    ada.put(url, json=SCENARIO)
    card = url.split("/")[-2]
    assert ada.post(f"{URL}/remove", json={"ids": [card]}).status_code == 204
    with owner_engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM grading_scenarios")) == 0


LISTED = SCENARIO | {"grading_fee": None, "fees": "price_list", "has_bulk": True}


def outcomes(top: str | None, **more: str) -> dict[str, Any]:
    ten = {"grade": "10", "value": top, "probability": "1"} | more
    return {"outcomes": [ten, {"grade": "9", "value": "110", "probability": "0"}]}


def test_the_fee_follows_the_value_of_the_card(ada: TestClient) -> None:
    url = f"{own(ada)}/preview"

    def preview(**change: Any) -> dict[str, Any]:
        body: dict[str, Any] = ada.post(url, json=LISTED | change).json()
        return body

    body = preview()
    assert (body["fee"], body["upcharges"]) == ({"level": "Bulk", "amount": "31.99"}, ["0"] * 3)
    assert body["result"]["expectation"]["versus_raw"] == "23.92"  # 30.905 with a fee of 25.
    assert preview(has_bulk=False)["fee"]["level"] == "Value"
    assert preview(raw_value="501")["fee"]["level"] == "Standard"
    # Worth 1,200 as a 10: PSA moves it to Priority and charges the difference.
    assert preview(**outcomes("1200"))["upcharges"] == ["48", "0"]
    assert preview(**outcomes("1200", upcharge="7"))["upcharges"] == ["7", "0"]
    # A card that is worth less at a grade gets nothing back.
    assert preview(raw_value="600", **outcomes("700"))["upcharges"] == ["0", "0"]


def test_the_needed_value_includes_the_level_it_leads_to(ada: TestClient) -> None:
    url = own(ada)
    ada.put(url, json=LISTED | {"raw_value": "450"} | outcomes(None))
    needed = ada.get(url.replace("/grading", "/advice")).json()["advice"]["needed_top_value"]
    # With Bulk 504.01 would do, which is over its limit, so it is Standard: 74.99 / 0.87 more.
    assert needed == "536.2"


def test_the_price_list_in_another_currency(
    ada: TestClient, owner_engine: Engine, request: pytest.FixtureRequest
) -> None:
    url = f"{own(ada)}/preview"
    shekels = LISTED | {"currency": "ILS", "raw_value": "1000"}
    body = ada.post(url, json=shekels).json()
    assert (body["fee"], body["result"]) == (None, None)

    request.addfinalizer(lambda: _forget_rates(owner_engine))
    with owner_engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO exchange_rates (rate_date, currency, per_euro)"
                " VALUES ('2026-12-28', 'USD', 1.25), ('2026-12-28', 'ILS', 5)"
            )
        )
    assert ada.post(url, json=shekels).json()["fee"] == {"level": "Bulk", "amount": "127.96"}
    # 2,040 shekels are 510 dollars.
    fee = ada.post(url, json=shekels | {"raw_value": "2040"}).json()["fee"]
    assert fee == {"level": "Standard", "amount": "239.96"}


def _forget_rates(engine: Engine) -> None:
    with engine.begin() as connection:
        connection.execute(text("TRUNCATE exchange_rates"))


def test_the_price_list_says_where_it_is_from(ada: TestClient) -> None:
    body = ada.get("/api/v1/grading-costs/price-list").json()
    assert (body["company"], body["currency"], body["read_on"]) == ("PSA", "USD", "2026-12-29")
    assert body["url"].startswith("https://www.psacard.com/")
    [bulk, *others] = body["levels"]
    assert (bulk["is_for_members"], bulk["min_cards"], bulk["most_per_month"]) == (True, 15, 50)
    assert not any(level["is_for_members"] for level in others)
    assert body["growth"] == {"above": "350000", "step": "10000", "fee": "399"}
