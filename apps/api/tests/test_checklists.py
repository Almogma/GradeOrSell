"""How much of a set is here and what is missing. All cards here are invented."""

from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from test_cards import NAMI, add, make_collection
from test_pricing import BOX, PARALLEL, PLAIN, publish, usd

__all__ = ["publish"]

URL = "/api/v1/checklists"
ZORO = replace(
    PLAIN,
    external_id="4:Normal",
    name="Zoro",
    number="OP01-025",
    rarity="SR",
    traits={"color": ["Red"]},
    quote=usd("7"),
)
ROBIN = replace(PLAIN, external_id="5:Normal", name="Robin", number="OP01-003", quote=None)
JAPANESE = replace(PLAIN, external_id="6:Normal", language="ja")
CODE = replace(PLAIN, external_id="7:Normal", name="Code", number="1", rarity="Code Card")
SET = [
    replace(product, set_name="OP01: Romance Dawn", released_on=date(2022, 12, 2))
    for product in (PLAIN, PARALLEL, BOX, ZORO, ROBIN, JAPANESE, CODE)
]
QUERY = {"game": "one-piece", "language": "en", "name": "OP01: Romance Dawn"}


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def sets(browser: TestClient, game: str = "one-piece") -> list[Any]:
    response = browser.get(f"{URL}/sets", params={"game": game})
    assert response.status_code == 200, response.text
    return list(response.json())


def test_a_set_counts_different_cards(ada: TestClient, publish: Callable[..., None]) -> None:
    publish(*SET)
    binder = make_collection(ada)
    add(ada, binder, quantity=3)
    # Another printing is the same card of the set.
    add(ada, binder, {**NAMI, "artwork": "Parallel"})
    [found] = sets(ada)
    # A box, a code card and another language are no cards of this set.
    assert (found["cards"], found["have"], found["copies"]) == (3, 1, 4)
    assert (found["name"], found["released_on"]) == ("OP01: Romance Dawn", "2022-12-02")


def test_a_checklist_says_what_is_missing(ada: TestClient, publish: Callable[..., None]) -> None:
    publish(*SET)
    [card_id] = add(ada, make_collection(ada)).json()
    cards = ada.get(f"{URL}/set", params=QUERY).json()["cards"]
    assert [(card["number"], card["copies"]) for card in cards] == [
        ("OP01-003", 0),
        ("OP01-016", 1),
        ("OP01-025", 0),
    ]
    _, nami, zoro = cards
    assert nami["card_id"] == card_id
    assert [(item["name"], item["amount"], item["copies"]) for item in nami["printings"]] == [
        ("", "2.5", 1),
        ("Parallel", "90", 0),
    ]
    assert (zoro["card_id"], zoro["traits"]) == (None, {"color": ["Red"]})


def test_a_set_that_no_source_lists_has_no_total(ada: TestClient) -> None:
    add(ada, make_collection(ada))
    [found] = sets(ada)
    assert (found["cards"], found["have"]) == (None, 1)
    assert ada.get(f"{URL}/set", params=QUERY).status_code == 404


def test_a_card_that_the_list_does_not_have_completes_nothing(
    ada: TestClient, publish: Callable[..., None]
) -> None:
    publish(*SET)
    add(ada, make_collection(ada), {**NAMI, "number": "OP01-999", "name": "Unknown"})
    [found] = sets(ada)
    assert (found["cards"], found["have"], found["copies"]) == (3, 0, 1)


def test_checklists_are_private(
    ada: TestClient, register: Register, publish: Callable[..., None]
) -> None:
    publish(*SET)
    add(ada, make_collection(ada))
    bob = register("bob@example.com")
    assert sets(bob) == []
    cards = bob.get(f"{URL}/set", params=QUERY).json()["cards"]
    assert {(card["copies"], card["card_id"]) for card in cards} == {(0, None)}


def test_cards_are_found_by_what_their_game_calls_them(ada: TestClient) -> None:
    binder = make_collection(ada)
    add(ada, binder, quantity=2)
    add(ada, binder, {**NAMI, "number": "OP01-120", "name": "Shanks", "rarity": "SEC"})
    values = ada.get("/api/v1/cards/values", params={"game": "one-piece"}).json()
    assert {item["value"]: item["copies"] for item in values["rarities"]}["SEC"] == 1
    set_name = values["sets"][0]["value"]

    def count(**query: str) -> int:
        return int(ada.get("/api/v1/cards", params=query).json()["total"])

    assert (count(rarity="SEC"), count(set=set_name), count(artwork="Manga")) == (1, 3, 0)
