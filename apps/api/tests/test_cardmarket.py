"""Cardmarket's files. The shape is theirs, the products and prices are invented."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx2
import pytest

from gradeorsell.modules.marketplaces.cardmarket import CardmarketProvider, japanese_sets
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.marketplaces.provider import ListedProduct

PACKS = [
    (1, "Test Set Box Promotion Booster (Non-English)", 50),
    (2, "Test Set Booster Box (Non-English)", 50),
    (3, "Test Set Booster Box", 60),
    (4, "Starter Deck: Test (Non-English)", 70),
    (5, "Ultimate Deck: Pairs (Japanese)", 80),
    (6, "Premium Card Collection Test (Non-English)", 90),
    (7, "Starter Deck: Test", 95),
]
CARDS = [
    (11, "Plain (TS01-001)", 50, 0.5),
    (12, "Pair (TS01-002)", 50, 40),  # the special version was listed first
    (13, "Pair (TS01-002)", 50, 1.5),
    (14, "Close (TS01-003)", 50, 3),
    (15, "Close (TS01-003)", 50, 4),
    (16, "Three (TS01-004)", 50, 1),
    (17, "Three (TS01-004)", 50, 20),
    (18, "Three (TS01-004)", 50, 900),
    (19, "Unpriced (TS01-005)", 50, 0),
    (20, "Unpriced (TS01-005)", 50, 9),
    (21, "Guest (ST09-001)", 50, 30),
    (22, "DON!! (TS01)", 50, 1),
    (23, "Plain (TS01-001)", 60, 2),
    (31, "Leader ( ST09-001)", 70, 60),
    (32, "Leader (ST09-001)", 70, 4),
    (33, "Reprint (TS01-001)", 70, 1),
    (34, "Reprint (TS01-002)", 70, 1),
    (41, "Leader (ST08-001)", 80, 4),
    (42, "Leader (ST08-001)", 80, 60),
    (51, "Promotion (P-001)", 90, 9),
    (52, "Promotion (P-001)", 90, 900),
]


def answer(packs: list[Any]) -> Callable[[httpx2.Request], httpx2.Response]:
    def product(item: tuple[Any, ...]) -> dict[str, Any]:
        return {"idProduct": item[0], "name": item[1], "idExpansion": item[2]}

    prices = [{"idProduct": 2, "trend": 80.25, "low": 60}] + [
        {"idProduct": item[0], "trend": item[3], "low": None} for item in CARDS
    ]
    files = {
        "/productList/products_nonsingles_18.json": {"products": [product(item) for item in packs]},
        "/productList/products_singles_18.json": {"products": [product(item) for item in CARDS]},
        "/priceGuide/price_guide_18.json": {"priceGuides": prices},
    }

    def handle(request: httpx2.Request) -> httpx2.Response:
        if request.method == "HEAD":
            return httpx2.Response(200, headers={"last-modified": "Thu, 01 Jan 2026 01:00:00 GMT"})
        return httpx2.Response(200, json=files[request.url.path])

    return handle


def source(packs: list[Any] = PACKS) -> CardmarketProvider:
    transport = httpx2.MockTransport(answer(packs))
    return CardmarketProvider(
        lambda: PoliteClient("https://prices.test", pause=0, transport=transport)
    )


@pytest.fixture
def listed() -> dict[str, ListedProduct]:
    return {product.external_id: product for batch in source().products("18") for product in batch}


def test_only_japanese_products_are_read(listed: dict[str, ListedProduct]) -> None:
    assert {"3", "7", "23"}.isdisjoint(listed)
    assert {product.language for product in listed.values()} == {"ja"}
    box = listed["2"]
    assert (box.kind, box.name, box.set_name) == ("sealed", "Test Set Booster Box", "Test Set")
    assert box.quote is not None
    assert (box.quote.amount, box.quote.currency) == (Decimal("80.25"), "EUR")
    assert (listed["11"].set_code, listed["11"].number) == ("TS01", "TS01-001")


def test_versions_are_told_apart_only_when_it_is_clear(listed: dict[str, ListedProduct]) -> None:
    names = {key: product.name for key, product in listed.items()}
    assert (names["11"], names["12"], names["13"]) == ("Plain", "Pair (Special Version)", "Pair")
    assert (names["14"], names["15"]) == ("Close (Version 1)", "Close (Version 2)")
    assert (names["16"], names["17"], names["18"]) == (
        "Three",
        "Three (Version 2)",
        "Three (Version 3)",
    )
    assert (names["19"], names["20"]) == ("Unpriced (Version 1)", "Unpriced (Version 2)")
    # In this set for its new artwork, so it is not the plain card of the other set.
    assert names["21"] == "Guest (Special Version)"
    assert "22" not in names
    assert listed["19"].quote is None


def test_a_reprint_set_has_no_code() -> None:
    cards = [{"idProduct": n, "name": f"Card (OP0{n}-001)", "idExpansion": 50} for n in (1, 2, 3)]
    transport = httpx2.MockTransport(
        lambda request: httpx2.Response(
            200,
            json={
                "products": [{"idProduct": 9, "name": PACKS[1][1], "idExpansion": 50}]
                if "nonsingles" in request.url.path
                else cards,
                "priceGuides": [],
            },
        )
    )
    provider = CardmarketProvider(
        lambda: PoliteClient("https://prices.test", pause=0, transport=transport)
    )
    batch, promotions = provider.products("18")
    assert promotions == []
    assert {(item.set_code, item.name) for item in batch if item.kind == "card"} == {("", "Card")}


def test_a_set_is_named_after_its_plain_booster() -> None:
    packs = [{"name": name, "idExpansion": expansion} for _, name, expansion in PACKS]
    assert japanese_sets(packs) == {
        50: "Test Set",
        70: "Starter Deck: Test",
        80: "Ultra Deck: Pairs",
    }


def test_the_code_of_a_deck_is_its_own_also_when_most_cards_are_not(
    listed: dict[str, ListedProduct],
) -> None:
    reprint = listed["33"]
    assert (reprint.set_code, reprint.name) == ("ST09", "Reprint")
    assert (reprint.set_name, reprint.number) == ("Starter Deck: Test", "TS01-001")
    assert (listed["4"].kind, listed["4"].name) == ("sealed", "Starter Deck: Test")


def test_a_second_version_is_a_parallel_only_in_a_deck_of_parallels(
    listed: dict[str, ListedProduct],
) -> None:
    assert (listed["32"].name, listed["31"].name) == ("Leader", "Leader (Version 1)")
    assert (listed["41"].name, listed["42"].name) == ("Leader", "Leader (Special Version)")


def test_promotional_products_are_read_closed_only(listed: dict[str, ListedProduct]) -> None:
    box = listed["6"]
    assert (box.kind, box.name) == ("sealed", "Premium Card Collection Test")
    assert box.set_name == "One Piece Promotion Cards"
    # Nothing says which version or language a single card is.
    assert {"51", "52"}.isdisjoint(listed)


def test_changed_files_are_a_failure_and_not_an_empty_offer() -> None:
    with pytest.raises(SourceUnavailableError):
        list(source([PACKS[2]]).products("18"))


def test_the_version_is_the_day_of_the_file() -> None:
    assert source().version() == "Thu, 01 Jan 2026 01:00:00 GMT"
