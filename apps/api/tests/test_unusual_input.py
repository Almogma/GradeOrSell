"""What nobody types on purpose is refused or calculated, never "something went wrong"."""

from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from test_cards import URL, add, make_collection
from test_currencies import FRIDAY, forget_rates, set_rates  # noqa: F401

LARGEST = "99999999999.9999"


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


@pytest.mark.parametrize(
    "asked", [{"q": "a\0b"}, {"game": "\0"}, {"set": "\0"}, {"offset": 10**20}], ids=str
)
def test_a_search_that_the_database_cannot_do(ada: TestClient, asked: dict[str, Any]) -> None:
    answer = ada.get(URL, params=asked)
    assert answer.status_code == 422
    assert answer.json()["error"]["code"] == "invalid_input"
    assert ada.get(URL).status_code == 200


def test_a_text_that_cannot_be_stored(ada: TestClient) -> None:
    binder = make_collection(ada)
    assert ada.post("/api/v1/collections", json={"name": "a\0b"}).status_code == 422
    assert add(ada, binder, notes="a\0b").status_code == 422
    assert ada.get(URL).json()["total"] == 0


@pytest.mark.parametrize(
    "copy",
    [
        {"price": "10", "acquired_on": "0001-01-01"},
        {"price": LARGEST, "expenses": LARGEST},
    ],
    ids=["the first day there is", "the largest amounts"],
)
def test_an_unusual_purchase_stops_no_page(ada: TestClient, copy: dict[str, Any]) -> None:
    set_rates(FRIDAY, USD="1.25", ILS="5")
    [card] = add(ada, make_collection(ada), currency="USD", **copy).json()
    for page in (
        "/portfolio",
        "/worth-grading",
        "/worth-selling",
        f"/cards/{card}",
        f"/cards/{card}/grading",
    ):
        assert ada.get(f"/api/v1{page}").status_code == 200, page
    sale = {"price": LARGEST, "currency": "USD", "sold_on": copy.get("acquired_on", "2026-03-06")}
    sold = ada.post("/api/v1/sold", json=sale | {"ids": [card]})
    assert sold.is_success, sold.text
    assert ada.get("/api/v1/sold").status_code == 200
    assert ada.get("/api/v1/portfolio").status_code == 200
