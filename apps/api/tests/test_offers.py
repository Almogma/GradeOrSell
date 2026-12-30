"""Offers at eBay of a card that is worth buying. Every answer here is invented."""

from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient

from gradeorsell.core.config import Settings
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying import collect, offers
from gradeorsell.modules.buying.titles import Printing, doubts_of, version_words, words_of
from test_graded_sales import Source, source  # noqa: F401
from test_lookups import ANSWERS, asked, keys  # noqa: F401
from test_pricing import publish  # noqa: F401
from test_worth_buying import ada, listed, market  # noqa: F401

LUFFY = Printing(
    name="Monkey.D.Luffy",
    number="OP13-118",
    set_name="OP13: Carrying On His Will",
    language="en",
    artwork="Parallel",
    detail="",
    finish="Foil",
    shares_number=True,
)
PLAIN = Printing(**{**vars(LUFFY), "artwork": ""})
# From a set of reprints, with the number of the first one.
KAIDO = Printing(
    **{
        **vars(LUFFY),
        "name": "Kaido",
        "number": "OP04-044",
        "set_name": "PRB01: Premium Booster -The Best-",
        "artwork": "Alternate Art",
        "has_twin": True,
    }
)
FIRST_KAIDO = Printing(**{**vars(KAIDO), "set_name": "OP04: Kingdoms of Intrigue"})
MAGIKARP = Printing(
    name="Magikarp",
    number="203/193",
    set_name="SV02: Paldea Evolved",
    language="en",
    artwork="",
    detail="",
    finish="Holofoil",
    shares_number=False,
)
TREASURE = Printing(
    **{
        **vars(LUFFY),
        "number": "OP07-109",
        "set_name": "OP08: Two Legends",
        "artwork": "",
        "detail": "TR",
    }
)
JOLLY = Printing(**{**vars(LUFFY), "detail": "Jolly Roger Foil", "artwork": ""})
BALL = Printing(**{**vars(MAGIKARP), "language": "ja", "detail": "Master Ball Pattern"})
LILLIE = Printing(
    **{**vars(MAGIKARP), "name": "Lillie's Determination", "number": "091/063", "language": "ja"}
)
BUGGY = Printing(
    **{
        **vars(LUFFY),
        "name": "Buggy",
        "number": "P-098",
        "set_name": "One Piece Promotion Cards",
        "artwork": "",
        "detail": "Event Pack Vol. 8",
        "is_promo": True,
    }
)
FINALIST = Printing(**{**vars(BUGGY), "detail": "CS 26-27 Event Pack Finalist Ver."})
WARLORD = Printing(**{**vars(BUGGY), "detail": "Seven Warlords of the Sea Binder Set"})


@pytest.mark.parametrize(
    ("printing", "title", "doubts"),
    [
        (LUFFY, "Monkey D Luffy OP13-118 SEC Alt Art Carrying on His Will NM", ()),
        (LUFFY, "Luffy OP13 118 parallel English", ()),
        (LUFFY, "Luffy OP13-118 SEC NM", ("version",)),
        (LUFFY, "Luffy OP13-118 Manga Alt Art", None),
        (LUFFY, "Luffy OP13-118 Super Alternate Art", None),
        (LUFFY, "Luffy OP13-118 alt art Japanese", None),
        (LUFFY, "Luffy OP13-118 alt art PSA 10", None),
        (LUFFY, "Luffy OP13-118 + OP13-119 alt art", None),
        (LUFFY, "Luffy OP13-118 alt art proxy", None),
        (LUFFY, "Luffy OP13-118 alt art signed", None),
        (LUFFY, "Luffy OP13-118 alt art 3rd Anniversary Set English", None),
        (LUFFY, "Luffy OP13-118 alt art OP-13Japanese", None),
        (TREASURE, "Monkey.D.Luffy OP07-109 Super Rare Card Game English", ("version",)),
        (TREASURE, "Monkey.D.Luffy OP07-109 Alt Art SR English", ("version",)),
        (TREASURE, "Monkey.D.Luffy (TR) OP07-109 Two Legends", ()),
        (TREASURE, "Luffy OP07-109 Treasure Rare OP08 NM", ()),
        (TREASURE, "Luffy OP07-109 SP", None),
        (JOLLY, "Luffy OP13-118 Jolly Roger Foil", ()),
        (JOLLY, "Luffy OP13-118 Foil", ("version",)),
        (PLAIN, "Luffy OP13-118 SEC", ()),
        (PLAIN, "Luffy OP13-118 SEC AA", None),
        (KAIDO, "Kaido OP04-044 Alt Art", ("set",)),
        (KAIDO, "Kaido OP04-044 Alt Art PRB-01", ()),
        (KAIDO, "Kaido OP04-044 Alternate Art Premium Booster The Best", ()),
        (FIRST_KAIDO, "Kaido OP04-044 Alt Art", ("set",)),
        (FIRST_KAIDO, "Kaido OP04-044 Alt Art PRB01", None),
        (MAGIKARP, "Pokemon Magikarp 203/193 Illustration Rare NM", ()),
        (MAGIKARP, "Magikarp 203/193 HP 30", ()),
        (MAGIKARP, "Magikarp 203/193 LP", ("condition",)),
        (MAGIKARP, "Magikarp #203 Paldea Evolved", ("number",)),
        (MAGIKARP, "Magikarp 203/197", None),
        (MAGIKARP, "Karpador 203/193 Deutsch", None),
        (MAGIKARP, "Pokemon 203/193", ("name",)),
        (MAGIKARP, "Magikarp 203/193 reverse holo", None),
        (MAGIKARP, "Magikarp 203/193 choose your card", None),
        (MAGIKARP, "Extended Art Binder Insert 9-Pocket Magikarp 203/193", None),
        (MAGIKARP, "Magikarp & Gyarados set 202 203/193", None),
        (MAGIKARP, "Carte Pokemon Magikarp 203/193", None),
        (MAGIKARP, "Pokemon Magikarp 203/193 Base Set 2023", ()),
        (BUGGY, "Buggy P-098 Event Pack Vol 8 Promo NM", ()),
        (BUGGY, "Buggy P-098 Event Pack Volume 8 Foil", ()),
        # Which one it is has to be looked up in the photos.
        (BUGGY, "Buggy P-098 Promo Foil", ("version",)),
        (BUGGY, "Buggy P-098 Stamped Promo", ("version",)),
        (BUGGY, "Buggy P-098 Event Pack Vol 7", None),
        (BUGGY, "Buggy P-098 Championship 26-27 Event Pack", None),
        (BUGGY, "Buggy P-098 Winner Promo", None),
        (BUGGY, "Buggy P-098 Event Pack Vol 8 Finalist", None),
        (BUGGY, "Buggy P-099 Event Pack Vol 8", None),
        (BUGGY, "Buggy P-098 Event Pack Vol 8 Japanese", None),
        (FINALIST, "Buggy P-098 Championship 26-27 Event Pack Finalist", ()),
        (FINALIST, "Buggy P-098 Championship 26-27 Event Pack", ("version",)),
        (WARLORD, "Buggy P-098 Seven Warlords of the Sea Binder Set", ()),
        (WARLORD, "Buggy P-098 Seven Warlords of the Sea sleeve binder set", None),
        (BALL, "Magikarp 203/193 Master Ball Japanese", ()),
        (BALL, "Magikarp 203/193 Japanese", ("version",)),
        (LILLIE, "Lillie's Determination 91/63 M1L Japanese", ()),
        (LILLIE, "Lillies Determination 091/063", ("language",)),
        (LILLIE, "Lillie 091/063 Korean", None),
    ],
)
def test_titles(printing: Printing, title: str, doubts: tuple[str, ...] | None) -> None:
    assert doubts_of(title, printing) == doubts


def test_the_character_ace_is_no_grading_company() -> None:
    ace = Printing(**{**vars(LUFFY), "name": "Portgas.D.Ace", "number": "OP13-119"})
    assert doubts_of("Portgas D Ace OP13-119 alt art", ace) == ()
    assert doubts_of("Portgas D Ace OP13-119 alt art ACE 10", ace) is None


def test_a_seller_abroad_may_forget_the_language() -> None:
    title = "Magikarp 203/193"
    assert doubts_of(title, MAGIKARP, country="US") == ()
    assert doubts_of(title, MAGIKARP, country="DE") == ("language",)
    assert doubts_of(f"{title} English", MAGIKARP, country="DE") == ()


def test_searches_use_the_words_that_every_seller_writes() -> None:
    assert words_of(LUFFY) == "OP13-118"
    assert words_of(MAGIKARP) == "magikarp 203/193"
    assert words_of(LILLIE) == "determination 091/063"


def test_words_that_tell_a_version_from_the_others() -> None:
    assert version_words(TREASURE) == ("TR", "treasure")
    assert "masterball" in version_words(BALL)
    assert version_words(PLAIN) == version_words(MAGIKARP) == ()


def item(title: str, value: str, **change: Any) -> dict[str, Any]:
    return {
        "title": title,
        "price": {"value": value, "currency": "USD"},
        "itemWebUrl": f"https://example.com/{title}{value}{len(change)}?found=1",
        "buyingOptions": ["FIXED_PRICE"],
        "conditionId": "4000",
        "itemLocation": {"country": "US"},
        "image": {"imageUrl": "https://i.ebayimg.com/images/g/1/s-l225.jpg"},
    } | change


SEARCH = "/buy/browse/v1/item_summary/search"


@pytest.fixture
def product(market: Source, ada: TestClient) -> str:  # noqa: F811
    collect.collect(get_redis())
    return str(listed(ada)["items"][0]["id"])


def test_offers_of_one_card(
    keys: Settings,  # noqa: F811
    asked: list[httpx2.Request],  # noqa: F811
    product: str,
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    items = [
        item("Nami OP01-016 parallel", "6.00"),
        item("Nami OP01-016", "17.00"),
        item("Nami OP01-016 alt art", "19.00", image={"imageUrl": "https://example.com/1.jpg"}),
        item("Nami OP01-016 parallel", "18.00", conditionId="2750"),
        item(
            "Nami OP01-016 parallel",
            "0",
            buyingOptions=["AUCTION"],
            currentBidPrice={"value": "7.00", "currency": "USD"},
            itemEndDate="2027-01-02T10:00:00.000Z",
        ),
    ]
    monkeypatch.setitem(ANSWERS, SEARCH, {"itemSummaries": items})
    assert listed(ada)["has_offers"] is True
    answer = ada.get(f"/api/v1/worth-buying/{product}/offers")
    assert answer.headers["cache-control"] == "no-store"
    found = [(row["kind"], row["amount"], row["is_exact"], row["doubts"]) for row in answer.json()]
    assert found == [
        ("auction", "7", True, []),
        ("asking", "19", True, []),
        ("asking", "6", True, ["cheap"]),
        ("asking", "17", False, ["version"]),
    ]
    # Pictures come from eBay's own place alone.
    assert [bool(row["picture_url"]) for row in answer.json()] == [True, False, True, True]
    params = asked[-1].url.params
    assert (params["q"], params["sort"], params["category_ids"]) == ("OP01-016", "price", "183454")
    assert "price:[5.00..200.00],priceCurrency:USD,deliveryCountry:IL" in params["filter"]
    assert get_redis().keys("gos:lookup:ebay:*") == []


def test_the_version_is_asked_for_when_cheaper_ones_fill_the_answer(
    keys: Settings,  # noqa: F811
    asked: list[httpx2.Request],  # noqa: F811
    product: str,
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    items = [item("Nami OP01-016", f"{value}.00") for value in (6, 7)]
    items.append(item("Nami OP01-016 parallel", "19.00"))
    monkeypatch.setitem(ANSWERS, SEARCH, {"itemSummaries": items})
    monkeypatch.setattr(offers, "MOST_OFFERS", 3)
    answer = ada.get(f"/api/v1/worth-buying/{product}/offers").json()
    # Found by several words, and listed once.
    assert [row["amount"] for row in answer] == ["19", "6", "7"]
    searched = [words for request in asked if (words := request.url.params.get("q"))]
    assert searched[0] == "OP01-016"
    assert searched[1:] == [f"OP01-016 {word}" for word in ("alternate", "alt", "parallel", "AA")]


def test_offers_need_a_key_and_a_card_of_the_list(
    settings: Settings,
    product: str,
    ada: TestClient,  # noqa: F811
) -> None:
    assert listed(ada)["has_offers"] is False
    assert ada.get(f"/api/v1/worth-buying/{product}/offers").status_code == 404
    unknown = "00000000-0000-0000-0000-000000000000"
    assert ada.get(f"/api/v1/worth-buying/{unknown}/offers").status_code == 404
