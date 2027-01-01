import json
from collections.abc import Callable
from datetime import date
from decimal import Decimal
from io import BytesIO
from pathlib import Path
from typing import Any

import httpx2
import pytest
from py7zr import SevenZipFile

from gradeorsell.core.config import Environment, RegistrationMode, Settings
from gradeorsell.modules.lookups.ebay import PICTURES as OFFERS
from gradeorsell.modules.marketplaces import tcgcsv
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.marketplaces.pictures import PLACE, larger
from gradeorsell.modules.marketplaces.registry import check_providers
from gradeorsell.modules.marketplaces.tcgcsv import CATEGORIES, TcgCsvProvider, parse_group

Handler = Callable[[httpx2.Request], httpx2.Response]

# The shape that tcgcsv.com sends. The products and prices are invented.
ANSWERS: dict[str, Any] = {
    "/last-updated.txt": "2026-01-02T20:00:00+0000\n",
    "/tcgplayer/68/groups": {
        "results": [
            {
                "groupId": 7,
                "name": "Test Set",
                "abbreviation": "TS01",
                "publishedOn": "2026-02-06T00:00:00",
            }
        ]
    },
    "/tcgplayer/68/7/products": {
        "results": [
            {
                "productId": 1,
                "imageUrl": "https://tcgplayer-cdn.tcgplayer.com/product/1_200w.jpg",
                "imageCount": 1,
                "name": "Test Pirate (Parallel)",
                "url": "https://example.com/1",
                "extendedData": [
                    {"name": "Rarity", "value": "SR"},
                    {"name": "Number", "value": "TS01-001"},
                    {"name": "Color", "value": "Red;Blue"},
                    {"name": "CardType", "value": "Leader"},
                    {"name": "Power", "value": "5000"},
                ],
            },
            {"productId": 2, "name": "Test Set - Booster Box", "url": "https://example.com/2"},
        ]
    },
    "/tcgplayer/68/7/prices": {
        "results": [
            {"productId": 1, "subTypeName": "Foil", "marketPrice": 12.1, "lowPrice": 9.99},
            {"productId": 2, "subTypeName": "Normal", "marketPrice": None, "lowPrice": 80.0},
            {"productId": 3, "subTypeName": "Normal", "marketPrice": 1.0, "lowPrice": 1.0},
        ]
    },
}


def client(handler: Handler) -> PoliteClient:
    return PoliteClient(
        "https://prices.test", pause=0, attempts=3, transport=httpx2.MockTransport(handler)
    )


def answer(request: httpx2.Request) -> httpx2.Response:
    body = ANSWERS[request.url.path]
    if isinstance(body, str):
        return httpx2.Response(200, text=body)
    return httpx2.Response(200, json=body)


def test_tcgcsv_products_are_read() -> None:
    provider = TcgCsvProvider(lambda: client(answer))
    assert provider.version() == "2026-01-02T20:00:00+0000"

    [[card, box]] = provider.products("68")
    assert (card.external_id, card.kind, card.number, card.rarity) == (
        "1:Foil",
        "card",
        "TS01-001",
        "SR",
    )
    assert card.quote is not None
    assert (card.quote.amount, card.quote.low, card.quote.currency) == (
        Decimal("12.1"),
        Decimal("9.99"),
        "USD",
    )
    assert card.traits == {"color": ["Red", "Blue"], "type": ["Leader"]}
    assert (card.released_on, box.traits) == (date(2026, 2, 6), {})
    # An asking price does not stand in for a missing market price.
    assert (box.kind, box.quote) == ("sealed", None)


def archive_of(files: dict[str, Any]) -> bytes:
    packed = BytesIO()
    with SevenZipFile(packed, "w") as archive:
        for name, content in files.items():
            archive.writestr(json.dumps({"results": content}), name)
    return packed.getvalue()


@pytest.mark.parametrize(
    ("address", "pictures"),
    [("https://elsewhere.example.com/1.jpg", 1), (f"{PLACE}1_200w.jpg", 0), (None, 1)],
)
def test_only_a_picture_that_browsers_may_load_is_kept(address: str | None, pictures: int) -> None:
    category, group = CATEGORIES[0], {"name": "Test Set"}
    product: dict[str, Any] = {
        "productId": 1,
        "name": "A",
        "url": "",
        "imageUrl": address,
        "imageCount": pictures,
    }
    price = {"productId": 1, "subTypeName": "Normal"}
    [listed] = parse_group(category, group, [product], [price])
    assert listed.picture_url == ""


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        (
            "https://www.tcgplayer.com/product/7/a-card",
            "https://www.tcgplayer.com/product/7/a-card",
        ),
        ("https://www.tcgplayer.com.example.com/7", "https://www.tcgplayer.com/product/7"),
        (None, "https://www.tcgplayer.com/product/7"),
    ],
)
def test_the_page_of_a_product_is_at_its_shop(address: str | None, expected: str) -> None:
    product = {"productId": 7, "name": "A", "url": address}
    price = {"productId": 7, "subTypeName": "Normal"}
    [listed] = parse_group(CATEGORIES[0], {"name": "Test Set"}, [product], [price])
    assert listed.url == expected


def test_the_browser_may_load_pictures_from_these_places_only() -> None:
    policy = (Path(__file__).parents[2] / "web/src/proxy.ts").read_text()
    assert f"img-src 'self' blob: data: {PLACE} {OFFERS}\"" in policy


def test_a_larger_picture_is_only_asked_for_where_there_is_one() -> None:
    assert larger(f"{PLACE}1_200w.jpg") == f"{PLACE}1_in_1000x1000.jpg"
    assert larger(f"{PLACE}1.png") == f"{PLACE}1.png"


def test_tcgcsv_archive_gives_the_prices_of_our_games() -> None:
    archive = archive_of(
        {
            "2026-01-01/68/7/prices": [
                {"productId": 1, "subTypeName": "Foil", "marketPrice": 9.5, "lowPrice": 8},
                {"productId": 2, "subTypeName": "Normal", "marketPrice": None, "lowPrice": 8},
            ],
            "2026-01-01/1/9/prices": [
                {"productId": 3, "subTypeName": "Normal", "marketPrice": 1, "lowPrice": 1}
            ],
        }
    )
    provider = TcgCsvProvider(lambda: client(lambda _: httpx2.Response(200, content=archive)))
    past = provider.past_prices(date(2026, 1, 1))
    assert past is not None
    assert past.observed_at.isoformat() == "2026-01-01T20:00:00+00:00"
    assert set(past.quotes) == {"1:Foil", "2:Normal"}
    assert past.quotes["2:Normal"] is None
    assert past.quotes["1:Foil"] is not None
    assert past.quotes["1:Foil"].amount == Decimal("9.5")


def test_tcgcsv_days_without_an_archive_are_not_an_error() -> None:
    provider = TcgCsvProvider(lambda: client(lambda _: httpx2.Response(404)))
    assert provider.past_prices(date(2026, 1, 1)) is None


def test_tcgcsv_is_not_asked_for_its_removed_archive() -> None:
    assert TcgCsvProvider().past_days(date(2027, 1, 4)) == []


def test_tcgcsv_takes_only_some_of_the_past(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tcgcsv, "ARCHIVE_IS_OPEN", True)
    days = TcgCsvProvider().past_days(date(2026, 12, 25))
    assert days == sorted(days)
    assert (days[0], days[-1]) == (date(2024, 3, 1), date(2026, 12, 20))
    assert len(days) == 47


def test_client_retries_a_busy_source_and_says_nothing_about_the_user() -> None:
    seen: list[httpx2.Request] = []

    def busy_once(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(503 if len(seen) == 1 else 200, text="ok")

    with client(busy_once) as http:
        assert http.text("/x") == "ok"
    assert len(seen) == 2
    assert seen[0].headers["user-agent"] == "trading-card-price-sync/1.0"


@pytest.mark.parametrize(("status", "requests"), [(404, 1), (500, 3)])
def test_client_gives_up(status: int, requests: int) -> None:
    seen: list[httpx2.Request] = []

    def broken(request: httpx2.Request) -> httpx2.Response:
        seen.append(request)
        return httpx2.Response(status)

    with client(broken) as http, pytest.raises(SourceUnavailableError, match=str(status)):
        http.text("/x")
    assert len(seen) == requests


def test_client_refuses_a_page_that_is_not_data() -> None:
    with (
        client(lambda _: httpx2.Response(200, text="<html>")) as http,
        pytest.raises(SourceUnavailableError),
    ):
        http.json("/x")


def test_a_personal_source_is_refused_where_anyone_can_register(settings: Settings) -> None:
    settings.price_providers = "tcgcsv"
    settings.registration_mode = RegistrationMode.open
    check_providers(settings)

    settings.environment = Environment.production
    with pytest.raises(RuntimeError, match="personal use"):
        check_providers(settings)
    settings.registration_mode = RegistrationMode.closed
    check_providers(settings)


def test_an_unknown_source_is_refused(settings: Settings) -> None:
    settings.price_providers = "tcgcsv, nonsense"
    with pytest.raises(RuntimeError, match="nonsense"):
        check_providers(settings)
