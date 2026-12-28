"""Looking cards up at outside sources. Every answer here is invented, in the documented shape."""

from collections.abc import Callable
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import Engine, text

from conftest import Register
from gradeorsell.core.config import RegistrationMode, Settings
from gradeorsell.core.rate_limit import Limit
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.lookups import api, ebay, pricecharting, psa, service
from gradeorsell.modules.lookups.source import Wanted, WantedGrade, fits
from gradeorsell.modules.marketplaces.client import PoliteClient
from test_cards import add, make_collection

Answers = dict[str, Any]


def wanted(grade: WantedGrade = "raw", number: str = "OP01-016") -> Wanted:
    return Wanted("Nami", number, "Romance Dawn", "en", is_sealed=False, grade=grade)


@pytest.mark.parametrize(
    ("title", "grade", "expected"),
    [
        ("Nami OP01-016 R Romance Dawn NM", "raw", True),
        ("Nami OP01 016 One Piece", "raw", True),
        ("Nami OP01-016 PSA 10 GEM MINT", "raw", False),
        ("Nami OP01-061", "raw", False),
        ("Nami OP01-016 PSA 10 GEM MINT", "10", True),
        ("Nami OP01-016 PSA10", "10", True),
        ("Nami OP01-016 PSA 9", "10", False),
        ("Nami OP01-016 BGS 9", "9", False),
        ("Nami OP01-016 psa 9 mint", "9", True),
    ],
)
def test_other_cards_and_grades_stay_out(title: str, grade: WantedGrade, expected: bool) -> None:
    assert fits(title, wanted(grade)) is expected


def test_a_number_with_a_total_fits_without_it() -> None:
    assert fits("Eevee 173/131 Prismatic", wanted(number="173/131"))
    assert fits("Eevee #173 Prismatic", wanted(number="173/131"))


@pytest.fixture
def keys(settings: Settings) -> Settings:
    settings.ebay_client_id = "id"
    settings.ebay_client_secret = SecretStr("secret")
    settings.psa_token = SecretStr("psa-key")
    settings.pricecharting_token = SecretStr("paid-key")
    return settings


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list[httpx2.Request]:
    """The requests that went out. Nothing leaves the test."""
    requests: list[httpx2.Request] = []

    def answer(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        body = ANSWERS.get(request.url.path)
        return httpx2.Response(200, json=body) if body else httpx2.Response(403)

    def pretend(url: str, *, pause: float, attempts: int) -> PoliteClient:
        return PoliteClient(url, pause=0, attempts=1, transport=httpx2.MockTransport(answer))

    for module in (ebay, psa, pricecharting):
        monkeypatch.setattr(module, "PoliteClient", pretend)
    return requests


def _money(value: str) -> Answers:
    return {"value": value, "currency": "USD"}


ANSWERS: Answers = {
    "/identity/v1/oauth2/token": {"access_token": "short", "expires_in": 7200},
    "/buy/browse/v1/item_summary/search": {
        "itemSummaries": [
            {
                "title": "Nami OP01-016 NM",
                "price": _money("12.50"),
                "itemWebUrl": "https://example.com/1",
                "buyingOptions": ["FIXED_PRICE", "BEST_OFFER"],
            },
            {
                "title": "Nami OP01-016 auction",
                "currentBidPrice": _money("3.00"),
                "itemWebUrl": "https://example.com/2",
                "buyingOptions": ["AUCTION"],
                "itemEndDate": "2026-12-30T10:00:00.000Z",
            },
            {
                "title": "Zoro OP01-001",
                "price": _money("9.00"),
                "itemWebUrl": "https://example.com/3",
                "buyingOptions": ["FIXED_PRICE"],
            },
        ]
    },
    "/buy/marketplace_insights/v1_beta/item_sales/search": {
        "itemSales": [
            {
                "title": f"Nami OP01-016 PSA {grade}",
                "lastSoldPrice": _money(amount),
                "lastSoldDate": f"2026-12-{day:02}T10:00:00.000Z",
                "itemWebUrl": "https://example.com/4",
            }
            for grade, amount, day in ((10, "300.00", 1), (9, "80.00", 2), (10, "310.00", 20))
        ]
    },
    "/api/products": {
        "status": "success",
        "products": [
            {"id": "7", "product-name": "Nami OP01-016", "console-name": "One Piece Romance Dawn"},
            {"id": "8", "product-name": "Nami [Parallel] OP02-1", "console-name": "Another"},
        ],
    },
    "/api/product": {
        "status": "success",
        "id": "7",
        "product-name": "Nami OP01-016",
        "console-name": "One Piece Romance Dawn",
        "loose-price": 1234,
        "graded-price": 4000,
        "manual-only-price": 25000,
    },
    "/publicapi/cert/GetByCertNumber/12345678": {
        "IsValidRequest": True,
        "ServerMessage": "Request successful",
        "PSACert": {
            "CertNumber": "12345678",
            "Year": "2022",
            "Brand": "ONE PIECE ROMANCE DAWN",
            "CardNumber": "016",
            "Subject": "NAMI",
            "Variety": "",
            "CardGrade": "GEM MT 10",
            "TotalPopulation": 321,
            "PopulationHigher": 0,
        },
    },
    "/publicapi/cert/GetByCertNumber/999": {
        "IsValidRequest": True,
        "ServerMessage": "No data found",
    },
}


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


@pytest.fixture
def card(ada: TestClient) -> str:
    [card_id] = add(ada, make_collection(ada)).json()
    return str(card_id)


Look = Callable[..., Any]


@pytest.fixture
def look(ada: TestClient, card: str) -> Look:
    def run(source: str, grade: str = "raw") -> Any:
        return ada.get(f"/api/v1/cards/{card}/lookups/{source}", params={"grade": grade})

    return run


def test_nothing_is_offered_without_keys(ada: TestClient, look: Look) -> None:
    assert ada.get("/api/v1/lookups").json() == {"places": [], "has_certificates": False}
    assert look("ebay").status_code == 404


def test_asking_prices_and_auctions_are_told_apart(
    keys: Settings, asked: list[httpx2.Request], look: Look
) -> None:
    found = look("ebay").json()
    assert [(item["kind"], item["amount"]) for item in found] == [
        ("asking", "12.5"),
        ("auction", "3"),
    ]
    assert found[1]["at"].startswith("2026-12-30")
    search = asked[1]
    assert search.headers["authorization"] == "Bearer short"
    assert search.url.params["q"] == "Nami OP01-016"


def test_ebay_is_asked_again_and_leaves_nothing_behind(
    keys: Settings, asked: list[httpx2.Request], look: Look
) -> None:
    keys.ebay_sold = True
    for source, grade in (("ebay", "raw"), ("ebay_sold", "10")):
        look(source, grade)
        count = len(asked)
        assert look(source, grade).status_code == 200
        assert len(asked) > count
        assert get_redis().keys(f"gos:lookup:{source}:*") == []


def test_other_answers_are_kept_for_an_hour(
    keys: Settings, asked: list[httpx2.Request], look: Look
) -> None:
    look("pricecharting")
    count = len(asked)
    look("pricecharting")
    assert len(asked) == count


def test_sold_items_need_approval(keys: Settings, asked: list[httpx2.Request], look: Look) -> None:
    assert look("ebay_sold", "10").status_code == 404
    keys.ebay_sold = True
    found = look("ebay_sold", "10").json()
    assert [(item["kind"], item["amount"]) for item in found] == [("sold", "310"), ("sold", "300")]
    assert asked[-1].url.params["q"] == "Nami,OP01-016,PSA,10"


def test_estimates_say_their_grade(keys: Settings, asked: list[httpx2.Request], look: Look) -> None:
    found = look("pricecharting").json()
    assert {item["kind"] for item in found} == {"estimate"}
    assert {item["grade"]: item["amount"] for item in found} == {
        "": "12.34",
        "9": "40",
        "PSA 10": "250",
    }


def test_a_licence_for_one_person_is_kept(keys: Settings) -> None:
    assert "pricecharting" in {item.key for item in service.available(keys)}
    public = keys.model_copy(
        update={"environment": "production", "registration_mode": RegistrationMode.open}
    )
    assert "pricecharting" not in {item.key for item in service.available(public)}


def test_a_refused_key_and_a_used_up_day_are_explained(
    keys: Settings,
    asked: list[httpx2.Request],
    look: Look,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with monkeypatch.context() as patch:
        patch.delitem(ANSWERS, "/buy/browse/v1/item_summary/search")
        assert look("ebay").json()["error"]["code"] == "source_failed"
    monkeypatch.setattr(service, "used_today", lambda *_: 5000)
    assert look("ebay").json()["error"]["code"] == "source_quota"


def test_certificates(
    keys: Settings, asked: list[httpx2.Request], ada: TestClient, owner_engine: Engine
) -> None:
    binder = make_collection(ada)

    def ask(grade: str, number: str) -> Any:
        graded: Answers = {"grading_company": "PSA", "grade": grade, "certification_number": number}
        [card_id] = add(ada, binder, **graded).json()
        return ada.get(f"/api/v1/cards/{card_id}/certificate")

    found = ask("9", "12345678").json()
    assert (found["grade"], found["population"], found["is_same_grade"]) == ("10", 321, False)
    assert ask("10", "999").json()["error"]["code"] == "certificate_unknown"

    assert ada.get("/api/v1/admin/connections").status_code == 403
    with owner_engine.begin() as connection:
        connection.execute(text("UPDATE users SET role = 'admin'"))
    [used] = [item for item in ada.get("/api/v1/admin/connections").json() if item["key"] == "psa"]
    assert (used["is_on"], used["used_today"], used["calls_per_day"]) == (True, 2, 100)


def test_one_user_leaves_certificate_checks_for_the_others(
    keys: Settings,
    asked: list[httpx2.Request],
    ada: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(api, "CERTIFICATES_PER_USER", Limit("certificates-user", 1, 3600))
    graded: Answers = {"grading_company": "PSA", "grade": "9", "certification_number": "12345678"}
    [card_id] = add(ada, make_collection(ada), **graded).json()
    codes = [ada.get(f"/api/v1/cards/{card_id}/certificate").status_code for _ in range(2)]
    assert codes == [200, 429]


def test_an_authentic_card_has_no_grade() -> None:
    answer = {"IsValidRequest": True, "PSACert": {"CertNumber": "1", "CardGrade": "AUTHENTIC"}}
    found = psa.parse(answer)
    assert found is not None
    assert found.grade is None
    assert psa.parse({**answer, "PSACert": {"CertNumber": "1", "CardGrade": "NM-MT+ 8.5"}}) == (
        psa.Certificate("1", "", "", "", "", "", Decimal("8.5"), "NM-MT+ 8.5", None, None)
    )
