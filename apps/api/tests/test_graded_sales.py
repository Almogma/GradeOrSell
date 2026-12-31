"""Sales of graded cards from a source. Every sale, price and link is invented."""

from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from itertools import product
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import RegistrationMode, Settings
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.graded_sales import assetra, matching, set_lists
from gradeorsell.modules.graded_sales.budget import Budget, SpentError
from gradeorsell.modules.graded_sales.collect import collect, purge
from gradeorsell.modules.graded_sales.matching import (
    Wanted,
    find,
    find_in_list,
    has_code_of,
    has_two_prints,
    is_same_set,
    words_of,
)
from gradeorsell.modules.graded_sales.source import KnownSet, Listed
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from test_cards import URL, add, make_collection
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_sales import ago, sale

BASE = "Base / no variant"
OP01 = "ONE PIECE OP01-ROMANCE DAWN"
PRE = "POKEMON PRE EN-PRISMATIC EVOLUTIONS"

SANJI = Wanted(
    name="Sanji",
    number="OP01-013",
    set_name="Romance Dawn",
    language="en",
    artwork="Standard",
    detail="",
    finish="Foil",
    edition="",
    is_reprint=False,
    shares_number=True,
)
ALTERNATE = replace(SANJI, artwork="Alternate Art")
GLACEON = replace(
    SANJI,
    name="Glaceon",
    number="025/131",
    set_name="Prismatic Evolutions",
    finish="Holofoil",
    shares_number=False,
)


def entry(
    variety: str = BASE,
    set_name: str = OP01,
    number: str = "013",
    title: str = "Sanji",
    language: str = "en",
    sales: int = 20,
) -> Listed:
    words = f"{title} {set_name} {number} {variety} {sales}"
    return Listed(words, title, set_name, number, variety, language, sales, "https://assetra.co/")


def glaceon(variety: str, sales: int = 20) -> Listed:
    return entry(variety, PRE, "025", "Glaceon", sales=sales)


@pytest.mark.parametrize(
    ("wanted", "listed", "expected"),
    [
        (ALTERNATE, [entry("Op Alt Art"), entry()], 0),
        (replace(ALTERNATE, artwork="Parallel"), [entry(), entry("Alternate Art")], 1),
        # Labels often say nothing about the artwork. Then both could be meant.
        (ALTERNATE, [entry()], None),
        (SANJI, [entry()], None),
        # Here they do tell the two apart.
        (SANJI, [entry("Op Alt Art"), entry()], 1),
        (replace(SANJI, artwork="Parallel, Manga, Alternate Art"), [entry("Op Manga Art")], 0),
        (ALTERNATE, [entry("Op Manga Art")], None),
        (replace(SANJI, artwork="Wanted Poster"), [entry("Op Wanted Sp"), entry()], 0),
        (ALTERNATE, [entry("Op Alt Art · Special")], None),
        (ALTERNATE, [entry("Alternate Art-Errata")], None),
        (replace(ALTERNATE, is_reprint=True), [entry("Op Alt Art")], None),
        # Two that fit: only a slip is overlooked.
        (ALTERNATE, [entry("Op Alt Art"), entry("Alternate Art", sales=9)], None),
        (ALTERNATE, [entry("Op Alt Art"), entry("Op Alt Art", sales=1)], 0),
        # Another set, number, language or name.
        (ALTERNATE, [entry("Op Alt Art", "ONE PIECE OP02-PARAMOUNT WAR")], None),
        (ALTERNATE, [entry("Op Alt Art", "ONE PIECE EB01-ROMANCE DAWN")], None),
        (ALTERNATE, [entry("Op Alt Art", number="OP01013")], 0),
        (ALTERNATE, [entry("Op Alt Art", number="014")], None),
        (ALTERNATE, [entry("Op Alt Art", "ONE PIECE JAPANESE OP01-ROMANCE DAWN")], None),
        (ALTERNATE, [entry("Op Alt Art", language="ja")], None),
        (ALTERNATE, [entry("Op Alt Art", title="Zeff")], None),
        # A stamp has to be on the label too.
        (replace(SANJI, detail="Box Topper"), [entry("Box Topper")], 0),
        (replace(SANJI, detail="Box Topper"), [entry("Op Alt Art"), entry()], None),
        (SANJI, [entry("Op Alt Art"), entry("Prerelease")], None),
        # Foils of one number.
        (GLACEON, [glaceon("Reverse Holo"), glaceon("Holo"), glaceon("Holo · Mini Pack 8")], 1),
        (GLACEON, [glaceon(BASE)], 0),
        (GLACEON, [glaceon("Holo"), glaceon(BASE)], None),
        (replace(GLACEON, finish="Normal"), [glaceon("Holo"), glaceon(BASE)], 1),
        (
            replace(GLACEON, detail="Master Ball Pattern"),
            [glaceon("Poke Ball · Reverse Holo"), glaceon("Master Ball · Reverse Holo")],
            1,
        ),
        (
            replace(GLACEON, finish="Reverse Holofoil"),
            [glaceon("Master Ball · Reverse Holo"), glaceon("Reverse Holo")],
            1,
        ),
        # Every artwork of this game has its own number.
        (replace(GLACEON, artwork="Full Art"), [glaceon(BASE)], 0),
        (replace(GLACEON, detail="25 Full Art"), [glaceon("Special Art Rare")], 0),
        (replace(SANJI, detail="Full Art"), [entry("Op Alt Art"), entry()], None),
        # "Evolutions" is another set.
        (replace(GLACEON, set_name="Evolutions"), [glaceon(BASE)], None),
        (GLACEON, [glaceon("1st Edition")], None),
        (replace(GLACEON, edition="1st Edition"), [glaceon("1st Edition"), glaceon(BASE)], 0),
    ],
)
def test_which_entry_is_ours(wanted: Wanted, listed: list[Listed], expected: int | None) -> None:
    match = find(wanted, listed)
    assert match.chosen == (None if expected is None else listed[expected])
    assert match.chosen not in match.candidates


@pytest.mark.parametrize(
    ("ours", "theirs"),
    [
        ("Celebrations: Classic Collection", "POKEMON CELEBRATIONS CLASSIC COLLECTION"),
        ("SM - Cosmic Eclipse", "POKEMON SUN & MOON COSMIC ECLIPSE"),
        ("SWSH07: Evolving Skies", "POKEMON SWORD & SHIELD EVOLVING SKIES"),
        ("Pokemon 151", "POKEMON SV2a-POKEMON CARD 151"),
        ("Crown Zenith: Galarian Gallery", "POKEMON SWORD AND SHIELD CROWN ZENITH"),
        ("SV8a: Terastal Festival ex", "POKEMON SV8a-TERASTAL FEST ex"),
        ("Scarlet & Violet Promo", "POKEMON SVP EN-SV BLACK STAR PROMO"),
        ("Black and White Promos", "POKEMON BW BLACK STAR PROMO"),
    ],
)
def test_sets_that_are_written_in_another_way(ours: str, theirs: str) -> None:
    listed = entry(BASE, theirs, "025", "Glaceon")
    assert find(replace(GLACEON, set_name=ours), [listed]).chosen == listed


@pytest.mark.parametrize(
    ("ours", "theirs"),
    [
        ("Scarlet & Violet Promo", "POKEMON SWSH BLACK STAR PROMO"),
        ("Burger King Promos", "POKEMON SWSH BLACK STAR PROMO"),
        ("Scarlet & Violet Promo", "POKEMON SCARLET & VIOLET"),
        ("Terastal Festival ex", "POKEMON FESTIVAL ex"),
        ("Base Set 2", "POKEMON BASE SET"),
        ("Crown Zenith", "POKEMON RUSSIAN CROWN ZENITH"),
    ],
)
def test_sets_that_only_look_alike(ours: str, theirs: str) -> None:
    listed = entry(BASE, theirs, "025", "Glaceon")
    assert find(replace(GLACEON, set_name=ours), [listed]).chosen is None


def test_a_person_sees_the_most_likely_entries_first() -> None:
    elsewhere = entry("Op Alt Art", "ONE PIECE PROMOS", "OP01-013", sales=900)
    same_set, fits, twin = entry(sales=50), entry("Op Alt Art"), entry("Alternate Art", sales=15)
    match = find(ALTERNATE, [elsewhere, same_set, twin, fits, entry(title="Zeff")])
    assert match.candidates == (fits, twin, same_set, elsewhere)


def registered(variety: str = "", graded: int = 50, **change: Any) -> Listed:
    return replace(entry(variety, "Romance Dawn"), graded=graded, sales=0, **change)


NOT_SOLD = registered(url="")


@pytest.mark.parametrize(
    ("wanted", "listed", "expected", "to_choose"),
    [
        # A list is complete, so "nothing special" needs no second entry to mean that.
        (SANJI, [registered()], 0, 0),
        (ALTERNATE, [registered(), registered("Alternate Art")], 1, 0),
        (ALTERNATE, [registered()], None, 0),
        (ALTERNATE, [registered(), replace(NOT_SOLD, variety="Alternate Art")], None, 0),
        (replace(SANJI, artwork="SP"), [registered("Special Alternate Art")], 0, 0),
        (replace(SANJI, artwork="Manga"), [registered("Manga Alternate Art")], 0, 0),
        (replace(SANJI, artwork="Wanted Poster"), [registered("Wanted Alternate Art")], 0, 0),
        (replace(SANJI, detail="TR"), [registered(), registered("Treasure Rare")], 1, 0),
        (replace(SANJI, detail="Galdino"), [registered()], 0, 0),
        (replace(SANJI, artwork="SP"), [registered("Haki Special Alternate Art")], 0, 0),
        (
            replace(SANJI, artwork="SP, Wanted Poster"),
            [registered("Special Alternate Art"), registered("Wanted Alternate Art")],
            1,
            0,
        ),
        (replace(ALTERNATE, detail="TR"), [registered("Treasure Rare")], 0, 0),
        # Other names for one card, and a name that stands for several people.
        (replace(SANJI, name="Mr.2.Bon.Kurei"), [registered(title="Mr. 2 Bon Clay")], 0, 0),
        (replace(SANJI, name="Dracule Mihawk"), [registered(title="Dracule")], 0, 0),
        (replace(SANJI, name="Asura Dead Man's Game"), [registered(title="Dead Man's Game")], 0, 0),
        (replace(SANJI, name="Monkey.D.Luffy"), [registered(title="Monkey D. Garp")], None, 0),
        (SANJI, [registered("Box Topper"), registered(title="Zeff")], None, 0),
        # The corrected print has the same number, and nobody has told us which one this is.
        (SANJI, [registered(), registered("Errata")], None, 2),
        (ALTERNATE, [registered("Alternate Art-Errata"), registered("Alternate Art")], None, 2),
        (SANJI, [registered(), replace(NOT_SOLD, variety="Errata")], None, 1),
        (SANJI, [registered("Errata")], 0, 0),
        (replace(SANJI, is_reprint=True), [registered()], None, 1),
        (GLACEON, [glaceon("Reverse Holo"), glaceon("")], 1, 0),
        (replace(GLACEON, finish="Reverse Holofoil"), [glaceon("Holo"), glaceon("")], None, 0),
        (
            replace(GLACEON, detail="Master Ball Pattern"),
            [glaceon("Poke Ball Reverse Holo"), glaceon("Master Ball Reverse Holo")],
            1,
            0,
        ),
        (
            replace(GLACEON, finish="Reverse Holofoil"),
            [glaceon("Master Ball Reverse Holo"), glaceon("Reverse Holo")],
            1,
            0,
        ),
        (GLACEON, [glaceon("Hyper Rare")], 0, 0),
        (GLACEON, [glaceon("Secret")], 0, 0),
    ],
)
def test_which_registered_version_is_ours(
    wanted: Wanted, listed: list[Listed], expected: int | None, to_choose: int
) -> None:
    match = find_in_list(wanted, listed)
    assert match.chosen == (None if expected is None else listed[expected])
    assert len(match.candidates) == to_choose


def test_the_first_and_the_corrected_print_need_both_to_be_sold() -> None:
    first, corrected = registered(), registered("Errata")
    assert has_two_prints(SANJI, [first, corrected])
    assert not has_two_prints(SANJI, [corrected])
    assert not has_two_prints(SANJI, [first, replace(NOT_SOLD, variety="Errata")])
    assert not has_two_prints(ALTERNATE, [first, corrected])
    assert not has_two_prints(replace(SANJI, artwork="Unheard Of"), [first, corrected])


@pytest.mark.parametrize(
    ("ours", "theirs", "same"),
    [
        ("Romance Dawn", "One Piece Japanese Romance Dawn", True),
        ("500 Years in the Future", "One Piece Op07-500 Years In The Future", True),
        (
            "Extra Booster: Memorial Collection",
            "One Piece Extra Booster -Memorial Collection-",
            True,
        ),
        ("Celebrations", "Pokémon Celebrations", True),
        ("Celebrations", "Pokémon Celebrations Ultra-Premium Collection", False),
        ("Celebrations", "Pokémon Celebrations Classic Collection", False),
        ("Prismatic Evolutions", "Pokémon Prismatic Evolutions Mini Tins", False),
        ("Evolutions", "Pokémon Prismatic Evolutions", False),
        ("Crown Zenith: Galarian Gallery", "Pokémon Sword And Shield Crown Zenith", True),
        ("Pokemon 151", "Japanese Pokemon Card 151", True),
        ("Base Set", "Pokémon Base Set 2", False),
        ("SV: Prismatic Evolutions", "Pokémon Prismatic Evolutions", True),
        ("SV: Black Bolt", "Pokémon Black Bolt", True),
        ("SV: Black Bolt", "Pokémon White Flare", False),
        ("M2a: High Class Pack: MEGA Dream ex", "Pokémon Japanese Mega Dream ex", True),
        # Nothing is left that tells it from others.
        ("Scarlet & Violet", "Pokémon Scarlet & Violet", False),
    ],
)
def test_sets_by_name(ours: str, theirs: str, same: bool) -> None:
    assert is_same_set(ours, theirs) is same


def test_a_japanese_set_is_known_by_its_code() -> None:
    key = "pokemon-japanese-m3-nullifying-zero"
    assert has_code_of("M3: Nihil Zero", key)
    assert not has_code_of("M3a: Nihil Zero", key)
    assert not has_code_of("Nihil Zero", key)
    assert not has_code_of("OP05: Release Event Cards", "one-piece-op05-awakening")


def test_what_is_searched_for() -> None:
    kid = replace(SANJI, name='Eustass"Captain"Kid', language="ja", set_name="OP01: Romance Dawn")
    assert words_of(kid) == "Eustass Captain Kid OP01-013 Romance Dawn Japanese"
    assert words_of(GLACEON, with_set=False) == "Glaceon 025"


# --- With a source that answers -------------------------------------------------------------

PAGE = "https://assetra.co/comps/2022-nami-016-7"


def card(variety: str, number: int = 7, sales: int = 30) -> dict[str, Any]:
    return {
        "id": number,
        "title": "Nami",
        "set_name": OP01,
        "card_number": "016",
        "year": "2022",
        "variety": variety,
        "language": "English",
        "sales_recorded": sales,
        "url": f"https://assetra.co/comps/2022-nami-016-{number}",
    }


def sold(price: float, days: int, **change: Any) -> dict[str, Any]:
    return {
        "sold_at": ago(days),
        "price_usd": price,
        "slab": "PSA 10",
        "marketplace": "eBay",
        "format": "Auction, 3 bids",
        "copy": None,
        "assetra_record_url": f"{PAGE}#sale={price}-{days}",
    } | change


def population(grader: str, *counts: int) -> dict[str, Any]:
    """How many got a 10, a 9, an 8 and so on."""
    return {
        "grader": grader,
        "total": sum(counts),
        "integers": [
            {"grade": 10 - below, "label": str(10 - below), "count": count}
            for below, count in enumerate(counts)
        ],
    }


class Source:
    """Answers like Assetra. Nothing leaves the test."""

    def __init__(self) -> None:
        self.cards = [card("Op Alt Art", 8), card(BASE)]
        self.sales = {
            "10": [
                sold(100, 5),
                sold(110, 20),
                sold(120, 40),
                # None of these is a sale of an ordinary PSA 10.
                sold(1, 1, copy="unpaid"),
                sold(3, 1, copy="Signed: The artist"),
                sold(4, 1, slab="BGS 10"),
                sold(0, 1),
                sold(5, 1, assetra_record_url="https://example.com/elsewhere"),
            ],
            "9": [sold(40, 9, slab="PSA 9"), sold(41, 9, slab="PSA 9.5")],
        }
        self.sets: list[dict[str, Any]] = [
            {"set_key": "romance-dawn", "name": "One Piece Romance Dawn"},
            {"set_key": "romance-dawn-pack", "name": "One Piece Romance Dawn Pack"},
        ]
        self.pages: list[list[dict[str, Any]]] = [[]]
        self.lists: dict[str, list[dict[str, Any]]] = {}
        """Of single sets, by key. The others have `pages`."""
        self.released: str | None = None
        self.populations = [population("CGC", 5, 5), population("PSA", 80, 15, 5)]
        self.counts: dict[str, int] = {}
        """Sales in 90 days, by grade."""
        self.for_sale: list[dict[str, Any]] = []
        """Open offers. The same answer for every game and language."""
        self.months = 0
        """Sales of a PSA 10 in each month of the last year."""
        self.month_value = 9.5
        self.new_tens: int | None = None
        """In 30 days. None: the source does not say it."""
        self.history_grade = "10"
        self.asked: list[httpx2.Request] = []
        self.refusal: httpx2.Response | None = None

    @property
    def searches(self) -> list[str]:
        words = (item.url.params.get("q") for item in self.asked)
        return [str(item) for item in words if item]

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.asked.append(request)
        if self.refusal:
            return self.refusal
        if request.url.path == "/.well-known/search":
            if request.url.params["type"] == "live":
                return httpx2.Response(200, json={"listings": self.for_sale, "next_page": None})
            kind = "sets" if request.url.params["type"] == "sets" else "cards"
            return httpx2.Response(200, json={kind: getattr(self, kind)})
        if request.url.path == "/sets":
            return httpx2.Response(200, json={"sets": self.sets, "next_page": None})
        if (key := request.url.path.removeprefix("/sets/")) in self.lists:
            about = {"release_date": self.released}
            answer = {"set": about, "specs": self.lists[key], "next_page": None}
            return httpx2.Response(200, json=answer)
        if request.url.path.startswith("/sets/"):
            page = int(request.url.params["page"])
            more = f"page={page + 1}" if page < len(self.pages) else None
            return httpx2.Response(200, json={"specs": self.pages[page - 1], "next_page": more})
        groups: list[dict[str, Any]] = [
            {
                "label": f"PSA {grade}",
                "sales": self.sales.get(grade, []),
                "sales_by_days": {"90": self.counts.get(grade, 0)},
                "population_change": None
                if self.new_tens is None or grade != "10"
                else {"copies": self.new_tens},
            }
            for grade in {**self.sales, **self.counts}
        ]
        today = utcnow().date()
        history = [
            {
                "month": f"{month // 12:04}-{month % 12 + 1:02}",
                "value_usd": self.month_value,
                "sales": count,
            }
            for month in range(today.year * 12 + today.month - 13, today.year * 12 + today.month)
            if (count := self.months)
        ]
        return httpx2.Response(
            200,
            json={
                "currency": "USD",
                "sales_by_grade": groups,
                "populations": self.populations,
                "value_history": {
                    "grader": "PSA",
                    "grade": self.history_grade,
                    "months": history,
                },
            },
        )


@pytest.fixture
def source(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> Source:
    answers = Source()

    def pretend(url: str, *, pause: float, attempts: int) -> PoliteClient:
        return PoliteClient(url, pause=0, attempts=1, transport=httpx2.MockTransport(answers))

    monkeypatch.setattr(assetra, "PoliteClient", pretend)
    settings.graded_sales = "assetra"
    return answers


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


@pytest.fixture
def nami(ada: TestClient) -> str:
    [found] = add(ada, make_collection(ada)).json()
    return str(found)


type Call = Callable[..., Any]


@pytest.fixture
def collected(ada: TestClient, nami: str) -> Call:
    def run(method: str = "GET", path: str = "", body: Any = None, status: int = 200) -> Any:
        response = ada.request(method, f"{URL}/{nami}/graded-sales{path}", json=body)
        assert response.status_code == status, response.text
        return response.json()

    return run


def recorded(browser: TestClient, card_id: str) -> list[tuple[str, str, str]]:
    items = browser.get(f"{URL}/{card_id}/sales").json()["items"]
    return [(item["grade"], item["amount"].split(".")[0], item["provider"]) for item in items]


def test_sales_are_collected_and_become_the_value(
    source: Source, ada: TestClient, nami: str, collected: Call
) -> None:
    assert collected()["result"]["status"] == "new"
    assert collect(get_redis()) == "1 printings, 4 new sales"
    assert [str(item.url.params["q"]) for item in source.asked[:1]] == [
        "Nami OP01-016 Romance Dawn"
    ]

    result = collected()["result"]
    assert (result["status"], result["entry"]["external_id"]) == ("automatic", "7")
    assert recorded(ada, nami) == [
        ("10", "100", "assetra"),
        ("9", "40", "assetra"),
        ("10", "110", "assetra"),
        ("10", "120", "assetra"),
    ]
    best = ada.get(f"{URL}/{nami}/sales").json()["summaries"][0]
    assert (best["grade"], best["value"].split(".")[0]) == ("10", "110")

    # Not due again before a week. Asking now finds what is new, without another search.
    before = len(source.asked)
    assert collect(get_redis()) == "0 printings, 0 new sales"
    source.sales["10"].insert(0, sold(130, 1))
    collected("POST", "/check")
    assert len(source.asked) - before == 1
    assert len(recorded(ada, nami)) == 5


def test_a_sale_that_the_source_takes_back_no_longer_counts(
    source: Source, ada: TestClient, nami: str, collected: Call
) -> None:
    ada.post(f"{URL}/{nami}/sales", json=sale("115", days=10))
    collected("POST", "/check")
    # One is unpaid after all, another one is gone, and the oldest is no longer among the newest.
    source.sales["10"] = [sold(100, 5, copy="unpaid"), sold(130, 4), sold(105, 30)]
    source.sales["9"] = []
    collected("POST", "/check")
    assert sorted(recorded(ada, nami)) == [
        ("10", "105", "assetra"),
        ("10", "115", ""),
        ("10", "120", "assetra"),
        ("10", "130", "assetra"),
        ("9", "40", "assetra"),
    ]


def test_an_entry_that_is_asked_afresh_starts_without_its_old_sales(
    source: Source, ada: TestClient, nami: str, owner_engine: Engine
) -> None:
    collect(get_redis())
    # What migration 0035 does.
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE sale_links SET checked_at = NULL"))
    assert len(recorded(ada, nami)) == 4
    source.sales = {"10": [sold(200, 3)], "9": []}
    collect(get_redis())
    assert recorded(ada, nami) == [("10", "200", "assetra")]


def test_a_removed_or_typed_sale_is_not_collected(
    source: Source, ada: TestClient, nami: str, collected: Call
) -> None:
    ada.post(f"{URL}/{nami}/sales", json=sale("110", days=20))
    collected("POST", "/check")
    assert recorded(ada, nami).count(("10", "110", "")) == 1
    assert ("10", "110", "assetra") not in recorded(ada, nami)

    items = ada.get(f"{URL}/{nami}/sales").json()["items"]
    unwanted = next(item for item in items if item["amount"].startswith("120"))
    assert ada.delete(f"{URL}/{nami}/sales/{unwanted['id']}").status_code == 200
    collected("POST", "/check")
    assert ("10", "120", "assetra") not in recorded(ada, nami)


def test_a_choice_says_which_print_it_is() -> None:
    first, corrected = entry("Alternate Art"), entry("Alternate Art-Errata")
    regular = entry()
    others = [first, corrected, regular]
    assert [matching.print_of(item, others) for item in others] == ["first", "corrected", None]
    assert matching.print_of(regular, [regular, entry("Errata")]) == "first"
    # Alone, or of another number, it says nothing about the print.
    assert matching.print_of(first, [first, entry("Alternate Art-Errata", number="014")]) is None


def test_the_dearest_choice_comes_first(
    source: Source,
    ada: TestClient,
    nami: str,
    publish: Sync,  # noqa: F811
) -> None:
    [dear] = add(ada, make_collection(ada, "Dear"), {"number": "OP01-017"}).json()
    other = replace(PLAIN, external_id="17:Normal", number="OP01-017", quote=usd("90"))
    publish(replace(PLAIN, quote=usd("5")), other)
    source.cards = [
        card(variety, number) | {"card_number": code}
        for number, (code, variety) in enumerate(product(("016", "017"), (BASE, "Prerelease")))
    ]
    collect(get_redis())

    def waiting(**page: int) -> list[str]:
        found = ada.get("/api/v1/graded-sales", params=page).json()["waiting"]
        return [item["card"]["id"] for item in found]

    assert waiting() == [dear, nami]
    assert waiting(limit=1, offset=1) == [nami]
    assert waiting(limit=0) == []


def test_a_person_chooses_when_in_doubt(
    source: Source, ada: TestClient, nami: str, collected: Call
) -> None:
    source.cards = [card(BASE), card("Prerelease", 9)]
    collect(get_redis())
    page = ada.get("/api/v1/graded-sales").json()
    assert page["progress"] == {"printings": 1, "found": 0, "review": 1, "unknown": 0}
    [waiting] = page["waiting"]
    assert waiting["card"]["id"] == nami
    assert [item["variety"] for item in waiting["result"]["candidates"]] == [BASE, "Prerelease"]
    assert recorded(ada, nami) == []

    collected("PUT", "", {"external_id": "404"}, status=404)
    result = collected("PUT", "", {"external_id": "7"})["result"]
    assert (result["status"], result["entry"]["external_id"]) == ("confirmed", "7")
    # Its turn comes at once.
    assert collect(get_redis()) == "1 printings, 4 new sales"
    assert collected()["result"]["status"] == "confirmed"

    # The choice was wrong: what came with it goes, and nobody asks again.
    assert collected("PUT", "", {"external_id": None})["result"]["status"] == "none"
    assert recorded(ada, nami) == []
    assert collect(get_redis()) == "0 printings, 0 new sales"
    assert len(collected()["result"]["candidates"]) == 2


@pytest.mark.usefixtures("source")
def test_a_price_below_the_raw_card_is_doubted(
    ada: TestClient,
    nami: str,
    collected: Call,
    publish: Sync,  # noqa: F811
) -> None:
    publish(replace(PLAIN, quote=usd("300")))
    result = collected("POST", "/check")["result"]
    assert (result["status"], result["doubt"]) == ("review", "price")
    assert [item["external_id"] for item in result["candidates"]] == ["7", "8"]
    assert recorded(ada, nami) == []
    # Somebody who has looked knows better.
    collected("PUT", "", {"external_id": "7"})
    assert collected("POST", "/check")["result"]["status"] == "confirmed"
    assert len(recorded(ada, nami)) == 4


@pytest.mark.usefixtures("source")
def test_everything_from_the_source_can_be_deleted(
    ada: TestClient, nami: str, collected: Call
) -> None:
    ada.post(f"{URL}/{nami}/sales", json=sale("77"))
    collected("POST", "/check")
    assert purge() == 4
    assert recorded(ada, nami) == [("10", "77", "")]
    assert collected()["result"]["status"] == "new"


def test_an_unknown_card_is_searched_twice(
    source: Source, ada: TestClient, collected: Call
) -> None:
    source.cards = []
    assert collected("POST", "/check")["result"]["status"] == "none"
    assert source.searches == ["Nami OP01-016 Romance Dawn", "Nami OP01-016"]
    assert ada.get("/api/v1/graded-sales").json()["progress"]["unknown"] == 1


def spec(number: str, variety: str = "", sold_as: int | None = 7, **change: Any) -> dict[str, Any]:
    url = f"https://assetra.co/comps/2022-card-no-{number}-{sold_as}"
    return {
        "number": number,
        "name": f"Card {number}",
        "variety": variety,
        "language": "English",
        "psa_population": 90,
        "card_url": url if sold_as else None,
    } | change


@pytest.fixture
def five(ada: TestClient) -> list[str]:
    """Enough cards of one set for its list to be worth a look."""
    binder = make_collection(ada)
    return [
        str(add(ada, binder, {"number": f"OP01-02{n}", "name": f"Card 02{n}"}).json()[0])
        for n in range(5)
    ]


def states(browser: TestClient, cards: list[str]) -> list[str]:
    return [browser.get(f"{URL}/{card}/graded-sales").json()["result"]["status"] for card in cards]


def test_the_list_of_a_set_answers_for_all_its_cards(
    source: Source, ada: TestClient, five: list[str]
) -> None:
    source.pages = [
        [
            spec("020", sold_as=20),
            spec("020", "Alternate Art", sold_as=120),
            spec("021", sold_as=None),
            # A group of the source's own, and another language.
            spec("022", psa_population=None),
            spec("022", language="Japanese"),
        ],
        [spec("023", sold_as=23), spec("023", "Errata", sold_as=123)],
    ]
    assert collect(get_redis()) == "1 printings, 4 new sales"
    assert states(ada, five) == ["automatic", "none", "none", "review", "none"]
    # The set, two pages, and the one card that has sales.
    assert [item.url.path for item in source.asked] == [
        "/.well-known/search",
        "/sets/romance-dawn",
        "/sets/romance-dawn",
        "/comps/2022-card-no-020-20",
    ]
    assert collect(get_redis()) == "0 printings, 0 new sales"

    # A card that comes later is on the list already.
    binder = make_collection(ada, "Another")
    [late] = add(ada, binder, {"number": "OP01-020", "name": "Card 020"}).json()
    [other] = add(
        ada, binder, {"number": "OP01-020", "name": "Card 020"} | {"artwork": "SP"}
    ).json()
    assert collect(get_redis()) == "0 printings, 0 new sales"
    assert states(ada, [late, other]) == ["automatic", "none"]
    assert len(source.asked) == 4


def test_a_new_list_corrects_what_a_search_said(
    source: Source, ada: TestClient, five: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    card_id = five[0]
    source.cards = [
        card(BASE, 7) | {"title": "Card 020", "card_number": "020"},
        card("Op Alt Art", 8) | {"title": "Card 020", "card_number": "020"},
    ]
    assert ada.post(f"{URL}/{card_id}/graded-sales/check").json()["result"]["status"] == "automatic"
    assert len(recorded(ada, card_id)) == 4
    source.pages = [[spec("020", sold_as=20), spec("020", "Errata", sold_as=21)]]
    collect(get_redis())
    assert states(ada, [card_id]) == ["review"]
    assert recorded(ada, card_id) == []

    # What a person decided stays, whatever the next list says.
    ada.put(f"{URL}/{card_id}/graded-sales", json={"external_id": "21"})
    source.pages = [[spec("020", sold_as=20)]]
    monkeypatch.setattr(set_lists, "FRESH", timedelta(0))
    collect(get_redis())
    result = ada.get(f"{URL}/{card_id}/graded-sales").json()["result"]
    assert (result["status"], result["entry"]["external_id"]) == ("confirmed", "21")


def test_a_list_that_only_words_it_differently(
    source: Source, ada: TestClient, five: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    card_id = five[0]
    source.cards = [
        card(BASE, 20) | {"title": "Card 020", "card_number": "020"},
        card("Op Alt Art", 8) | {"title": "Card 020", "card_number": "020"},
    ]
    ada.post(f"{URL}/{card_id}/graded-sales/check")
    source.pages = [[spec("020", "Unheard Of", sold_as=20), spec("021", "Unheard Of", sold_as=21)]]
    collect(get_redis())
    assert states(ada, five[:2]) == ["automatic", "none"]
    assert len(recorded(ada, card_id)) == 4

    # Better rules find it without a new list.
    monkeypatch.setattr(matching, "_NOTHING_SPECIAL", {"", "base", "unheard of"})
    collect(get_redis())
    assert states(ada, five[:2]) == ["automatic", "automatic"]


def test_a_set_that_the_source_does_not_name(
    source: Source, ada: TestClient, five: list[str]
) -> None:
    """Two that fit are as good as none. The cards are searched one by one."""
    source.sets.append({"set_key": "again", "name": "Romance Dawn"})
    source.cards = []
    assert collect(get_redis()) == "5 printings, 0 new sales"
    assert set(states(ada, five)) == {"none"}
    assert not any(item.url.path.startswith("/sets/") for item in source.asked)


def test_a_list_is_not_begun_without_enough_requests_for_all_of_it(
    source: Source, ada: TestClient, five: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    limits = assetra.Assetra.limits
    hour = limits.for_people.per_hour + limits.for_buying.per_hour + set_lists.MOST_PAGES
    monkeypatch.setattr(
        assetra.Assetra, "limits", replace(limits, whole=replace(limits.whole, per_hour=hour))
    )
    assert collect(get_redis()) == "0 printings, 0 new sales"
    assert source.asked == []
    assert set(states(ada, five)) == {"new"}


def test_old_sets_name_their_foils_in_the_address_only(source: Source) -> None:
    source.pages = [
        [
            spec(
                "1", card_url="https://assetra.co/comps/2006-ampharos-dragon-frontiers-no-1-holo-5"
            ),
            spec(
                "1",
                card_url="https://assetra.co/comps/2006-ampharos-dragon-frontiers-no-1-reverse-holo-6",
            ),
        ]
    ]
    with assetra.Assetra() as client:
        found, has_more = client.set_page(KnownSet("x", "X"), "en", 1)
    assert [(item.variety, item.external_id) for item in found] == [
        ("Holo", "5"),
        ("Reverse Holo", "6"),
    ]
    assert not has_more


def test_the_limits_of_the_source_are_kept(
    source: Source, collected: Call, monkeypatch: pytest.MonkeyPatch
) -> None:
    source.refusal = httpx2.Response(429, headers={"Retry-After": "900"})
    assert collected("POST", "/check", status=429)["error"]["code"] == "source_quota"
    # It said when to come back. Until then nobody asks, also not in the background.
    source.refusal = None
    assert collect(get_redis()) == "0 printings, 0 new sales"
    assert collected("POST", "/check", status=429)["error"]["code"] == "source_quota"
    assert len(source.asked) == 1

    get_redis().flushdb()
    now = datetime(2026, 1, 1, tzinfo=UTC)
    background = Budget(get_redis(), "demo", per_hour=2, per_day=9)
    background.spend(now)
    background.spend(now)
    with pytest.raises(SpentError):
        background.spend(now)
    # People still have what was left for them, and the next hour is new.
    Budget(get_redis(), "demo", per_hour=3, per_day=9).spend(now)
    background.spend(now + timedelta(hours=1))


def test_a_source_that_fails_changes_nothing(source: Source, collected: Call) -> None:
    source.refusal = httpx2.Response(500)
    assert collected("POST", "/check", status=502)["error"]["code"] == "source_failed"
    source.refusal = httpx2.Response(200, json={"cards": [{"id": 1}]})
    assert collected("POST", "/check", status=502)["error"]["code"] == "source_failed"
    assert collected()["result"]["status"] == "new"


def test_the_background_work_gives_up_on_a_source_that_is_down(
    source: Source, ada: TestClient
) -> None:
    binder = make_collection(ada)
    for number in range(4):
        add(ada, binder, {"number": f"OP01-02{number}"})
    source.refusal = httpx2.Response(500)
    with pytest.raises(SourceUnavailableError):
        collect(get_redis())
    assert len(source.asked) == 3


def test_what_comes_first(source: Source, ada: TestClient) -> None:
    """An owned PSA 10, then the others. Sealed items and cards without a number never."""
    binder = make_collection(ada)
    add(ada, binder, {"number": "OP01-020"})
    add(ada, binder, {"number": "OP01-021"}, grading_company="PSA", grade="10", condition=None)
    add(ada, binder, {"kind": "sealed", "number": "", "name": "Booster Box"})
    collect(get_redis())
    numbers = [
        str(item.url.params["q"]).split()[1] for item in source.asked if item.url.params.get("q")
    ]
    assert list(dict.fromkeys(numbers)) == ["OP01-021", "OP01-020"]


def test_dear_cards_come_first(
    source: Source,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    prices = {"OP01-020": "20", "OP01-021": "60", "OP01-022": "90"}
    binder = make_collection(ada)
    for number, price in prices.items():
        publish(replace(PLAIN, external_id=number, number=number, quote=usd(price)))
    for number in prices:
        add(ada, binder, {"number": number})
    collect(get_redis())
    numbers = [
        str(item.url.params["q"]).split()[1] for item in source.asked if item.url.params.get("q")
    ]
    assert list(dict.fromkeys(numbers)) == ["OP01-022", "OP01-021", "OP01-020"]


def test_it_is_off_unless_chosen_and_not_for_strangers(
    ada: TestClient, collected: Call, settings: Settings
) -> None:
    assert collected() == {"is_on": False, "result": None}
    collected("POST", "/check", status=404)
    collected("PUT", "", {"external_id": None}, status=404)
    assert ada.get("/api/v1/graded-sales").json()["is_on"] is False

    settings.graded_sales = "assetra"
    assert collected()["is_on"] is True
    deployed = settings.model_copy(
        update={"environment": "production", "registration_mode": RegistrationMode.open}
    )
    assert deployed.is_for_strangers


def test_a_short_pause_is_kept_and_a_long_one_is_not() -> None:
    answers = iter(
        [httpx2.Response(429, headers={"Retry-After": "0"}), httpx2.Response(200, text="fine")]
    )
    transport = httpx2.MockTransport(lambda _: next(answers))
    with PoliteClient("https://example.com", pause=0, transport=transport) as client:
        assert client.text("/") == "fine"


def test_how_often_a_grade_was_given_is_kept_and_asked_for_once(
    source: Source, nami: str, owner_engine: Engine
) -> None:
    def kept() -> Any:
        with owner_engine.begin() as connection:
            return connection.scalar(text("SELECT graded FROM sale_links"))

    assert collect(get_redis()) == "1 printings, 4 new sales"
    assert kept() == {
        "ten": 80,
        "nine": 15,
        "total": 100,
        "grades": {"10": 80, "9": 15, "8": 5},
    }
    assert collect(get_redis()) == "0 printings, 0 new sales"
    # Checked before the shares were kept: asked again at once, but not for ever.
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE sale_links SET graded = NULL"))
    source.populations = []
    assert collect(get_redis()) == "1 printings, 0 new sales"
    assert kept() == {}
    assert collect(get_redis()) == "0 printings, 0 new sales"


def test_the_population_is_kept_day_by_day(
    source: Source, ada: TestClient, nami: str, owner_engine: Engine
) -> None:
    def seen() -> Any:
        return ada.get(f"{URL}/{nami}/population").json()

    assert seen() == {"grades": [], "days": []}
    collect(get_redis())
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE population_days SET day = day - 7"))
        # Kept before every grade was: asked again at once.
        connection.execute(text("UPDATE sale_links SET graded = graded - 'grades'"))
        connection.execute(text("UPDATE population_days SET graded = graded - 'grades'"))
    # Until then the two top grades are known, and nothing is said about the others.
    assert seen()["grades"] == [{"grade": "10", "count": 80}, {"grade": "9", "count": 15}]
    source.populations = [population("PSA", 90, 20, 5)]
    collect(get_redis())
    found = seen()
    assert found["grades"] == [
        {"grade": "10", "count": 90},
        {"grade": "9", "count": 20},
        {"grade": "8", "count": 5},
    ]
    assert [(day["ten"], day["nine"], day["total"]) for day in found["days"]] == [
        (80, 15, 100),
        (90, 20, 115),
    ]
    # Another entry has another population.
    assert ada.put(f"{URL}/{nami}/graded-sales", json={"external_id": None}).status_code == 200
    assert seen() == {"grades": [], "days": []}
