"""The list of cards by what a top grade leaves against selling raw. All prices are invented."""

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from test_cards import NAMI, URL, add, make_collection
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL
from test_sales import sale


def cards(browser: TestClient, path: str = "", **query: str) -> Any:
    response = browser.get(f"{URL}{path}", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def names(owned: dict[str, str], found: list[str]) -> list[str]:
    by_id = {card_id: name for name, card_id in owned.items()}
    return [by_id[card_id] for card_id in found]


@pytest.fixture
def ada(register: Register) -> TestClient:
    browser = register("ada@example.com")
    browser.put("/api/v1/grading-costs", json=USUAL)
    return browser


@pytest.fixture
def owned(
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> dict[str, str]:
    """Raw cards of 100 dollars that differ in what their top grades sell for."""
    sold = {
        "ten": {"10": ["900"] * 5, "9": ["130"] * 5},
        "both": {"10": ["500"] * 5, "9": ["400"] * 5},
        "loses": {"10": ["110"] * 5, "9": ["70"] * 5},
        # The highest of all, from too few sales to rely on.
        "doubtful": {"10": ["2000"] * 3},
        "open": {},
    }
    publish(
        *(
            replace(PLAIN, external_id=f"{n}:Normal", number=f"OP01-00{n}", quote=usd("100"))
            for n in range(1, len(sold) + 1)
        )
    )
    binder = make_collection(ada)
    found = {}
    for n, (name, grades) in enumerate(sold.items(), start=1):
        card = NAMI | {"number": f"OP01-00{n}"}
        quantity = 2 if name == "both" else 1
        found[name], *more = add(ada, binder, card, quantity=quantity).json()
        found |= {f"{name} again": other for other in more}
        for grade, prices in grades.items():
            for price in prices:
                body = sale(price, 1) | {"grade": grade}
                assert ada.post(f"{URL}/{found[name]}/sales", json=body).status_code == 201
    [found["slab"]] = add(ada, binder, NAMI, grading_company="PSA", grade="10").json()
    return found


def test_the_least_that_a_grade_must_leave(ada: TestClient, owned: dict[str, str]) -> None:
    def fitting(**query: str) -> set[str]:
        page = cards(ada, **query)
        found = [card["id"] for card in page["items"]]
        assert page["total"] == len(found)
        # What is chosen for a change to many cards is what the list shows.
        assert set(cards(ada, "/ids", **query)) == set(found)
        return set(names(owned, found))

    both = {"both", "both again"}
    assert fitting(min_return_10="0.2") == {"ten", *both}
    assert fitting(min_return_9="0.2") == both
    assert fitting(min_return_9="0.2", min_return_10="5") == set()
    # A loss is shown and fits. A gain at a doubtful price is not shown, and neither fits.
    assert fitting(min_return_10="-1") == {"ten", *both, "loses"}
    assert fitting(min_return_10="0.2", q="OP01-001") == {"ten"}
    assert len(fitting()) == len(owned)

    # They are counted, whether they are asked for or not.
    assert cards(ada, min_return_10="0.2")["unsure"] == 1
    assert cards(ada, min_return_10="0.2", with_unsure="true")["unsure"] == 1
    assert fitting(min_return_10="0.2", with_unsure="true") == {"ten", *both, "doubtful"}
    assert cards(ada, min_return_10="0.2", q="OP01-001")["unsure"] == 0
    # It has no price for a 9, so it does not reach both.
    assert cards(ada, min_return_9="0.2", min_return_10="0.2")["unsure"] == 0
    assert cards(ada)["unsure"] is None
    unsure_last = cards(ada, sort="return_10", min_return_10="0.2", with_unsure="true")["items"]
    assert unsure_last[-1]["id"] == owned["doubtful"]

    # The same number as on the tile of the card.
    ids = {"ids": [owned["ten"]]}
    [shown] = ada.get("/api/v1/graded-prices/cards", params=ids).json()
    rate = Decimal(shown["prices"][0]["rate"])
    assert fitting(min_return_10=str(rate - Decimal("0.001"))) == {"ten"}
    assert fitting(min_return_10=str(rate + Decimal("0.001"))) == set()


def test_the_best_return_comes_first(ada: TestClient, owned: dict[str, str]) -> None:
    def order(**query: str) -> list[str]:
        found = [card["id"] for card in cards(ada, **query)["items"]]
        return [name.removesuffix(" again") for name in names(owned, found)]

    # Then what is not sure, and in the end what is not known or has a grade already.
    best = ["ten", "both", "both", "loses", "doubtful"]
    assert order(sort="return_10")[:5] == best
    assert set(order(sort="return_10")[5:]) == {"open", "slab"}
    assert order(sort="return_9")[:4] == ["both", "both", "ten", "loses"]
    assert order(sort="return_10", descending="false")[:5] == [
        "loses", "both", "both", "ten", "doubtful",
    ]  # fmt: skip
    # Page by page it is the same list.
    pages = [order(sort="return_10", limit="2", offset=str(start)) for start in (0, 2, 4, 6)]
    assert [name for page in pages for name in page] == order(sort="return_10")
    # Another order of the same filter.
    assert set(order(sort="name", min_return_10="0.2")) == {"ten", "both"}


def test_only_own_cards_and_only_sensible_limits(
    owned: dict[str, str], ada: TestClient, register: Register
) -> None:
    bob = register("bob@example.com")
    assert cards(bob, sort="return_10", min_return_10="-1") == {
        "items": [],
        "total": 0,
        "unsure": 0,
    }
    for wrong in ("-1.1", "1001", "NaN", "a lot"):
        assert ada.get(URL, params={"min_return_9": wrong}).status_code == 422
