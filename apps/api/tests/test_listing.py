"""An offer to copy into eBay: its words, its price, and what it must not say.

All prices are invented.
"""

from dataclasses import replace
from decimal import Decimal
from typing import Any, get_args

import pytest
from fastapi.testclient import TestClient

from conftest import Register
from gradeorsell.modules.catalog.identity import CardIdentity
from gradeorsell.modules.inventory.api import Language
from gradeorsell.modules.inventory.values import Condition
from gradeorsell.modules.marketplaces.cardmarket import CardmarketProvider
from gradeorsell.modules.marketplaces.tcgcsv import TcgCsvProvider
from gradeorsell.modules.recommendations.rules import Reason
from gradeorsell.modules.selling.listing import (
    LANGUAGES,
    LONGEST_TITLE,
    Limit,
    description_of,
    price_of,
    title_of,
)
from test_cards import NAMI, URL, add, make_collection
from test_inspection import findings, upload
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_recommendations import USUAL

LUFFY = CardIdentity(
    game="one-piece",
    kind="card",
    set_code="OP05",
    set_name="Awakening of the New Era",
    number="OP05-119",
    name="Monkey.D.Luffy",
    language="ja",
    rarity="SEC",
    finish="Foil",
    artwork="Manga",
)


def test_the_title_names_the_printing_as_buyers_search_for_it() -> None:
    title = title_of(LUFFY, "near_mint")
    assert title == "Monkey D Luffy OP05-119 Manga Foil SEC Japanese One Piece Card Game NM"
    assert "NM" not in title_of(LUFFY, None).split()
    english = title_of(replace(LUFFY, language="en"), None)
    assert "English" not in english
    assert "Romance Dawn" in title_of(replace(LUFFY, set_name="Romance Dawn"), None)
    # Said once, although it is the artwork and the rarity.
    assert title_of(replace(LUFFY, artwork="SP", rarity="SP"), None).split().count("SP") == 1


def test_the_set_goes_only_where_the_number_names_it() -> None:
    long_set = replace(
        LUFFY,
        name="Uta",
        language="en",
        artwork="Standard",
        set_name="Extra Booster: Heroines " * 2,
    )
    assert title_of(long_set, None) == "Uta OP05-119 Foil SEC One Piece Card Game"
    pokemon = replace(
        LUFFY,
        game="pokemon",
        name="Professor's Research",
        number="023/025",
        artwork="Alternate Full Art",
        rarity="Special Illustration Rare",
        set_name="Celebrations",
        language="en",
    )
    title = title_of(pokemon, None)
    assert "Celebrations Pokémon" in title
    assert "Rare" not in title


@pytest.mark.parametrize("name", ["Luffy " * 33, "L" * 200])
def test_a_long_name_never_pushes_out_what_tells_the_printing(name: str) -> None:
    title = title_of(replace(LUFFY, name=name.strip()), "near_mint")
    assert len(title) <= LONGEST_TITLE
    assert {"OP05-119", "Japanese", "Manga"} <= set(title.split())


def test_the_description_says_only_what_is_recorded() -> None:
    text = description_of(LUFFY, None, {})
    assert "Card: Monkey.D.Luffy\n" in text
    assert "Set: Awakening of the New Era (OP05)\n" in text
    assert "Rarity: SEC (Secret Rare)\n" in text
    assert "Language: Japanese\n" in text
    for unknown in ("Condition", "flaw", "Edition", "Promo", "Mint"):
        assert unknown not in text
    known = description_of(LUFFY, "lightly_played", {"edges": "minor"})
    assert "Condition: Lightly Played\nEdges: minor flaw\n" in known


def test_every_language_of_a_card_has_a_name() -> None:
    assert set(LANGUAGES) == set(get_args(Language))


@pytest.mark.parametrize(
    ("estimate", "market", "condition", "defect", "limits"),
    [
        ("1", [], None, False, ()),
        ("50", [Reason("price_rising")], "near_mint", False, ()),
        (None, [], None, False, ("no_value",)),
        ("50", [], "lightly_played", False, ("worn_copy",)),
        ("50", [], "near_mint", True, ("major_defect",)),
        ("0.99", [], None, False, ("too_cheap",)),
    ],
)
def test_a_price_is_suggested_only_when_nothing_speaks_against_it(
    estimate: str | None,
    market: list[Reason],
    condition: Condition | None,
    defect: bool,
    limits: tuple[Limit, ...],
) -> None:
    amount = None if estimate is None else Decimal(estimate)
    price = price_of(amount, market, condition=condition, has_major_defect=defect)
    assert (price.estimate, price.limits) == (amount, limits)
    assert price.suggested == (None if limits else amount)


@pytest.mark.parametrize(
    "reason",
    [
        Reason("price_stale", days=20),
        Reason("price_frozen", days=90),
        Reason("price_falling", fraction=Decimal("-0.6"), days=90),
    ],
)
def test_a_doubtful_estimate_is_no_price(reason: Reason) -> None:
    price = price_of(Decimal(50), [reason], condition=None, has_major_defect=False)
    assert price.suggested is None
    assert price.doubts
    assert price.estimate == 50


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def test_the_offer_of_a_card(ada: TestClient, publish: Sync) -> None:  # noqa: F811
    publish(replace(PLAIN, quote=usd("100")))
    ada.put("/api/v1/grading-costs", json=USUAL)
    binder = make_collection(ada)
    private: dict[str, Any] = {
        "notes": "from a friend",
        "source": "Yard sale",
        "price": "1",
        "currency": "USD",
    }
    [card] = add(ada, binder, condition="near_mint", **private).json()

    offer = ada.get(f"{URL}/{card}/listing").json()
    assert offer["title"] == "Nami OP01-016 R Romance Dawn One Piece Card Game NM"
    assert (offer["suggested_price"], offer["currency"]) == ("100", "USD")
    assert offer["ebay_condition"] == "Near mint or better"
    advice = ada.get(f"{URL}/{card}/advice").json()["advice"]
    assert offer["net"] == advice["raw_net"]
    for secret in ("friend", "Yard"):
        assert secret not in str(offer)

    # What its owner saw is told to the buyer. The owner's own note is not.
    image = upload(ada, card).json()["id"]
    ada.post(f"{URL}/{card}/assessments", json=findings(image, edges="major"))
    offer = ada.get(f"{URL}/{card}/listing").json()
    assert "Edges: major flaw" in offer["description"]
    assert "nick" not in offer["description"]
    assert (offer["suggested_price"], offer["estimate"]) == (None, "100")
    assert offer["limits"] == ["major_defect"]


def test_a_source_that_is_low_for_ebay_is_said_to_be(
    ada: TestClient,
    publish: Sync,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert CardmarketProvider.is_low_for_ebay
    monkeypatch.setattr(TcgCsvProvider, "is_low_for_ebay", True)
    publish(replace(PLAIN, quote=usd("100")))
    [card] = add(ada, make_collection(ada)).json()
    offer = ada.get(f"{URL}/{card}/listing").json()
    assert (offer["suggested_price"], offer["is_low_for_ebay"]) == ("100", True)
    # A price that the user typed in does not come from that source.
    scenario = ada.get(f"{URL}/{card}/grading").json()["scenario"]
    ada.put(f"{URL}/{card}/grading", json=scenario | {"raw_value": "70"})
    offer = ada.get(f"{URL}/{card}/listing").json()
    assert (offer["suggested_price"], offer["is_low_for_ebay"]) == ("70", False)


def test_only_a_raw_card_that_is_here_is_offered(ada: TestClient) -> None:
    binder = make_collection(ada)
    [graded] = add(ada, binder, grading_company="PSA", grade="9").json()
    [box] = add(ada, binder, NAMI | {"kind": "sealed", "number": "", "name": "Box"}).json()
    [sold] = add(ada, binder).json()
    terms = {"ids": [sold], "sold_on": "2026-12-01", "price": "5", "currency": "USD"}
    assert ada.post("/api/v1/sold", json=terms).status_code == 204
    for card in (graded, box, sold):
        assert ada.get(f"{URL}/{card}/listing").json()["error"]["code"] == "not_listable"
