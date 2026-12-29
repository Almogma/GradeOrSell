"""What copies cost together: dividing it, filling it in, and taking it back. Invented prices."""

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from gradeorsell.modules.purchases.split import split
from test_cards import NAMI, URL, add, make_collection
from test_pricing import BOX, PLAIN, Sync, publish, usd  # noqa: F401

PURCHASES = "/api/v1/purchases"


def decimals(*amounts: str) -> list[Decimal]:
    return [Decimal(amount) for amount in amounts]


@pytest.mark.parametrize(
    ("total", "weights", "currency", "parts"),
    [
        ("100", ["1", "1", "1"], "USD", ["33.34", "33.33", "33.33"]),
        ("100", ["90", "9", "1"], "USD", ["90", "9", "1"]),
        # The cent goes to the part that lost the most, not to the first.
        ("0.10", ["1", "1", "4"], "USD", ["0.02", "0.02", "0.06"]),
        ("0.01", ["1", "5"], "USD", ["0", "0.01"]),
        ("1000", ["1", "1", "1"], "JPY", ["334", "333", "333"]),
        ("0", ["1", "2"], "USD", ["0", "0"]),
        ("1.0005", ["1", "1"], "USD", ["0.5005", "0.5"]),
    ],
)
def test_the_parts_are_whole_cents_in_proportion(
    total: str, weights: list[str], currency: str, parts: list[str]
) -> None:
    assert split(Decimal(total), decimals(*weights), currency) == decimals(*parts)


def test_the_parts_always_add_up() -> None:
    for copies in (1, 7, 499):
        for total in ("0.01", "3.33", "12345.67", "99999999999.9999"):
            weights = [Decimal(place % 13 + 1) / 7 for place in range(copies)]
            parts = split(Decimal(total), weights, "ILS")
            assert sum(parts) == Decimal(total)
            assert min(parts) >= 0
    for nothing in ([], decimals("0"), decimals("1", "-1", "5")):
        with pytest.raises(ValueError, match="divide"):
            split(Decimal(1), nothing, "USD")


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def ok(response: Any) -> Any:
    assert response.is_success, response.text
    return response.json() if response.content else None


def owned(browser: TestClient, binder: str, number: str, quantity: int = 1, **copy: Any) -> Any:
    return ok(add(browser, binder, NAMI | {"number": number}, quantity=quantity, **copy))


def missing(browser: TestClient, **query: Any) -> Any:
    return ok(browser.get(f"{PURCHASES}/missing", params=query))


def bought(ids: list[str], total: str = "100", **other: Any) -> dict[str, Any]:
    return {"ids": ids, "total": total, "currency": "USD", "method": "value"} | other


def paid(browser: TestClient, card: str) -> Any:
    return ok(browser.get(f"{URL}/{card}"))["copy_info"]


@pytest.fixture
def cards(ada: TestClient, publish: Sync) -> dict[str, list[str]]:  # noqa: F811
    """One of 90, two of 5, and one that no source knows."""
    publish(
        replace(PLAIN, external_id="1:Normal", number="OP01-001", quote=usd("90")),
        replace(PLAIN, external_id="2:Normal", number="OP01-002", quote=usd("5")),
    )
    binder = make_collection(ada)
    return {
        "cheap": owned(ada, binder, "OP01-002", quantity=2),
        "unknown": owned(ada, binder, "OP01-003"),
        "dear": owned(ada, binder, "OP01-001"),
        "paid": owned(ada, binder, "OP01-002", price="4", currency="USD"),
    }


def test_the_most_valuable_cards_without_a_price_come_first(
    ada: TestClient, cards: dict[str, list[str]]
) -> None:
    page = missing(ada)
    assert [row["ids"] for row in page["items"]] == [
        cards["dear"],
        cards["cheap"],
        cards["unknown"],
    ]
    assert [row["value"] for row in page["items"]] == ["90", "5", None]
    assert (page["total"], page["copies"], page["without_cost"]) == (3, 5, 4)
    assert (page["value"], page["value_with_cost"], page["currency"]) == ("105", "5", "USD")

    assert [row["ids"] for row in missing(ada, limit=1, offset=1)["items"]] == [cards["cheap"]]
    assert missing(ada, q="op01-003")["copies"] == 1
    assert missing(ada, state="sealed")["total"] == 0
    every = ok(ada.get(f"{PURCHASES}/missing/ids"))
    assert every == cards["dear"] + cards["cheap"] + cards["unknown"]

    # A free card has a price. A sold one is not here any more.
    ok(
        ada.post(
            f"{URL}/change",
            json={"ids": cards["unknown"], "change": {"price": "0", "currency": "USD"}},
        )
    )
    terms = {"ids": cards["dear"], "sold_on": "2026-12-01", "price": "5", "currency": "USD"}
    ok(ada.post("/api/v1/sold", json=terms))
    assert [row["ids"] for row in missing(ada)["items"]] == [cards["cheap"]]


def test_a_total_is_divided_by_value_and_taken_back(
    ada: TestClient, cards: dict[str, list[str]]
) -> None:
    ids = cards["dear"] + cards["cheap"]
    lot = bought(ids, "50", acquired_on="2026-05-01", source="A friend")
    shown = ok(ada.post(f"{PURCHASES}/preview", json=lot))
    assert (shown["lowest"], shown["highest"], shown["without_value"]) == ("2.5", "45", [])
    assert shown["examples"][0] == {"name": "Nami", "number": "OP01-001", "amount": "45"}
    assert paid(ada, ids[0])["price"] is None

    purchase = ok(ada.post(PURCHASES, json=lot))
    assert [paid(ada, card)["price"] for card in ids] == ["45", "2.5", "2.5"]
    dear = paid(ada, ids[0])
    assert (dear["currency"], dear["acquired_on"], dear["source"]) == (
        "USD",
        "2026-05-01",
        "A friend",
    )
    [listed] = ok(ada.get(PURCHASES))
    assert (listed["id"], listed["total"], listed["copies"]) == (purchase, "50", 3)
    assert ok(ada.get(f"{PURCHASES}/of-card/{ids[0]}"))["id"] == purchase
    assert ok(ada.get(f"{PURCHASES}/of-card/{cards['paid'][0]}")) is None

    # Corrected by hand, so it is no part of the total any more, and undoing leaves it.
    ok(ada.post(f"{URL}/change", json={"ids": [ids[0]], "change": {"price": "40"}}))
    # Its expenses need the currency.
    ok(ada.post(f"{URL}/change", json={"ids": [ids[1]], "change": {"expenses": "1"}}))
    assert ok(ada.get(f"{PURCHASES}/of-card/{ids[0]}")) is None
    ok(ada.delete(f"{PURCHASES}/{purchase}"))
    after = [paid(ada, card) for card in ids]
    assert [copy["price"] for copy in after] == ["40", None, None]
    assert [copy["currency"] for copy in after] == ["USD", "USD", None]
    assert [copy["acquired_on"] for copy in after] == ["2026-05-01", None, None]
    assert [copy["source"] for copy in after] == ["A friend", "", ""]
    assert ok(ada.get(PURCHASES)) == []
    assert ada.delete(f"{PURCHASES}/{purchase}").status_code == 404


def test_without_a_value_the_total_is_only_divided_equally(
    ada: TestClient, cards: dict[str, list[str]]
) -> None:
    ids = cards["dear"] + cards["unknown"]
    shown = ok(ada.post(f"{PURCHASES}/preview", json=bought(ids)))
    assert (shown["lowest"], shown["without_value"]) == (None, cards["unknown"])
    refused = ada.post(PURCHASES, json=bought(ids))
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "no_value_to_split")
    assert ok(ada.get(PURCHASES)) == []

    ok(ada.post(PURCHASES, json=bought(ids, "15", method="equal")))
    assert [paid(ada, card)["price"] for card in ids] == ["7.5", "7.5"]


def test_what_is_known_is_never_replaced(ada: TestClient, cards: dict[str, list[str]]) -> None:
    refused = ada.post(PURCHASES, json=bought(cards["dear"] + cards["paid"]))
    assert (refused.status_code, refused.json()["error"]["code"]) == (409, "cost_known")
    assert paid(ada, cards["dear"][0])["price"] is None

    known = {"expenses": "3", "currency": "EUR", "acquired_on": "2025-01-01", "source": "Shop"}
    ok(ada.post(f"{URL}/change", json={"ids": cards["dear"], "change": known}))
    lot = bought(cards["dear"], acquired_on="2026-05-01", source="A friend")
    assert ada.post(PURCHASES, json=lot).status_code == 409
    purchase = ok(ada.post(PURCHASES, json=lot | {"currency": "EUR"}))
    copy = paid(ada, cards["dear"][0])
    assert (copy["price"], copy["acquired_on"], copy["source"]) == ("100", "2025-01-01", "Shop")
    ok(ada.delete(f"{PURCHASES}/{purchase}"))
    copy = paid(ada, cards["dear"][0])
    assert copy["price"] is None
    assert {name: copy[name] for name in known} == known


@pytest.mark.parametrize(
    "wrong",
    [
        {"ids": []},
        {"total": "-1"},
        {"total": 5.5},
        {"currency": "XXX"},
        {"method": "guess"},
        {"acquired_on": "2999-01-01"},
    ],
)
def test_a_wrong_purchase_is_refused(ada: TestClient, wrong: dict[str, Any]) -> None:
    [card] = owned(ada, make_collection(ada), "OP01-001")
    assert ada.post(PURCHASES, json=bought([card]) | wrong).status_code == 422
