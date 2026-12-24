from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from conftest import Register

URL = "/api/v1/cards"
NAMI = {
    "game": "one-piece",
    "set_code": "OP01",
    "set_name": "Romance Dawn",
    "number": "OP01-016",
    "name": "Nami",
    "language": "en",
    "rarity": "R",
}


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def make_collection(browser: TestClient, name: str = "Binder") -> str:
    created = browser.post("/api/v1/collections", json={"name": name})
    return str(created.json()["id"])


def add(
    browser: TestClient,
    collection: str,
    card: dict[str, Any] | None = None,
    quantity: int = 1,
    **copy: Any,
) -> Any:
    return browser.post(
        URL,
        json={
            "card": NAMI | (card or {}),
            "copy_info": {"collection_id": collection} | copy,
            "quantity": quantity,
        },
    )


def test_each_copy_is_its_own_card(ada: TestClient) -> None:
    binder = make_collection(ada)
    ids = add(ada, binder, quantity=3, price="12.50", currency="USD").json()
    assert len(set(ids)) == 3

    body = ada.get(f"{URL}/{ids[0]}").json()
    assert body["card"]["artwork"] == "Standard"
    assert body["copy_info"]["price"] == "12.5"
    graded = body["copy_info"] | {"grading_company": "PSA", "grade": "9"}
    changed = ada.put(f"{URL}/{ids[0]}", json={"card": body["card"], "copy_info": graded})
    assert changed.json()["copy_info"]["grade"] == "9"
    assert ada.get(f"{URL}/{ids[1]}").json()["copy_info"]["grade"] is None


def test_unknown_cost_stays_unknown(ada: TestClient) -> None:
    [card_id] = add(ada, make_collection(ada)).json()
    copy = ada.get(f"{URL}/{card_id}").json()["copy_info"]
    assert (copy["price"], copy["currency"], copy["condition"]) == (None, None, None)


@pytest.mark.parametrize(
    ("card", "copy"),
    [
        ({}, {"grade": "9"}),
        ({}, {"grading_company": "PSA"}),
        ({}, {"grading_company": "PSA", "grade": "9.3"}),
        ({}, {"grading_company": "PSA", "grade": "9", "condition": "near_mint"}),
        ({}, {"price": "5"}),
        ({}, {"price": "-5", "currency": "USD"}),
        ({}, {"price": 5.1, "currency": "USD"}),
        ({}, {"acquired_on": "2999-01-01"}),
        ({"set_code": "", "set_name": ""}, {}),
        ({"kind": "sealed", "number": ""}, {"condition": "near_mint"}),
        ({"game": "chess"}, {}),
    ],
)
def test_contradictions_are_refused(
    ada: TestClient, card: dict[str, Any], copy: dict[str, Any]
) -> None:
    assert add(ada, make_collection(ada), card, **copy).status_code == 422
    assert ada.get(URL).json()["total"] == 0


def test_filters_search_and_sort(ada: TestClient) -> None:
    binder, box = make_collection(ada), make_collection(ada, "Box")
    add(ada, binder)
    add(ada, binder, {"language": "ja", "artwork": "Manga"}, grading_company="PSA", grade="10")
    add(ada, box, {"kind": "sealed", "number": "", "name": "Booster Box", "rarity": ""})
    add(ada, box, {"game": "pokemon", "set_code": "SV1", "number": "1", "name": "100% Pika"})

    def names(**query: Any) -> list[str]:
        page = ada.get(URL, params={"sort": "name", "descending": False, **query}).json()
        assert page["total"] == len(page["items"])
        return [item["card"]["name"] for item in page["items"]]

    assert names() == ["100% Pika", "Booster Box", "Nami", "Nami"]
    assert names(collection=box) == ["100% Pika", "Booster Box"]
    assert names(game="pokemon") == ["100% Pika"]
    assert names(language="ja") == ["Nami"]
    assert names(state="sealed") == ["Booster Box"]
    assert names(state="graded") == ["Nami"]
    assert names(state="raw") == ["100% Pika", "Nami"]
    assert names(q="nami manga op01") == ["Nami"]
    assert names(q="0%") == ["100% Pika"]
    assert names(q="_") == []


def test_one_number_in_a_set_has_one_name(ada: TestClient) -> None:
    binder = make_collection(ada)
    [card_id] = add(ada, binder, {"name": "Namy"}).json()
    refused = add(ada, binder)
    assert refused.status_code == 409
    assert refused.json()["error"]["context"] == {"existing": "Namy"}

    # Editing corrects the name for the card itself, and then both agree.
    body = ada.get(f"{URL}/{card_id}").json()
    ada.put(
        f"{URL}/{card_id}",
        json={"card": body["card"] | {"name": "Nami"}, "copy_info": body["copy_info"]},
    )
    assert add(ada, binder).status_code == 201


def test_a_removed_mistake_leaves_nothing_behind(ada: TestClient) -> None:
    binder = make_collection(ada)
    ids = add(ada, binder, {"name": "Namy"}).json()
    assert ada.post(f"{URL}/remove", json={"ids": ids}).status_code == 204
    assert ada.get("/api/v1/catalog/sets", params={"game": "one-piece"}).json() == []
    assert add(ada, binder).status_code == 201


def test_certification_numbers_are_unique(ada: TestClient) -> None:
    binder = make_collection(ada)
    slab: dict[str, Any] = {
        "grading_company": "PSA",
        "grade": "10",
        "certification_number": "12345",
    }
    assert add(ada, binder, None, 1, **slab).status_code == 201
    assert add(ada, binder, None, 1, **slab).json()["error"]["code"] == "certification_taken"


def test_bulk_actions_are_all_or_nothing(ada: TestClient) -> None:
    binder, box = make_collection(ada), make_collection(ada, "Box")
    ids = add(ada, binder, quantity=2).json()
    with_stranger = {"ids": [*ids, str(uuid4())]}
    assert ada.post(f"{URL}/remove", json=with_stranger).status_code == 404
    move = {"collection_id": box}
    assert ada.post(f"{URL}/move", json=with_stranger | move).status_code == 404
    assert ada.get(URL, params={"collection": binder}).json()["total"] == 2

    assert ada.post(f"{URL}/move", json={"ids": ids} | move).status_code == 204
    assert ada.get(URL, params={"collection": box}).json()["total"] == 2
    assert ada.get(f"{URL}/counts").json() == {box: 2}
    assert ada.delete(f"/api/v1/collections/{binder}").status_code == 204
    refused = ada.delete(f"/api/v1/collections/{box}")
    assert refused.json()["error"]["code"] == "collection_not_empty"


def test_cards_and_catalog_are_private(ada: TestClient, register: Register) -> None:
    bob = register("bob@example.com")
    binder, bobs = make_collection(ada), make_collection(bob)
    [card_id] = add(ada, binder).json()
    body = ada.get(f"{URL}/{card_id}").json()
    change = {"card": body["card"], "copy_info": body["copy_info"]}

    assert bob.get(URL).json()["total"] == 0
    assert bob.get(f"{URL}/{card_id}").status_code == 404
    assert bob.put(f"{URL}/{card_id}", json=change).status_code == 404
    assert bob.post(f"{URL}/remove", json={"ids": [card_id]}).status_code == 404
    assert bob.get("/api/v1/catalog/sets", params={"game": "one-piece"}).json() == []
    # Neither side can put a card into the other's collection.
    assert add(bob, binder).status_code == 404
    moved = {"ids": [card_id], "collection_id": bobs}
    assert ada.post(f"{URL}/move", json=moved).status_code == 404
    # The same card in two workspaces is two private entries, so names cannot conflict.
    assert add(bob, bobs, {"name": "Something else"}).status_code == 201
