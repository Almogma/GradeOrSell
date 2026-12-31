"""Single raw sales: which of them count, and how they are kept. All of them are invented."""

import json
from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from sqlalchemy import Engine, delete, select, text

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying.titles import Printing
from gradeorsell.modules.market_sales import collect, pokeinvest, service
from gradeorsell.modules.market_sales.checking import Reason, check
from gradeorsell.modules.market_sales.models import MarketSale, MarketSaleSearch
from gradeorsell.modules.market_sales.pokeinvest import PokeInvest
from gradeorsell.modules.market_sales.registry import check_market_sales
from gradeorsell.modules.market_sales.source import Transaction
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.pricing.models import PriceProduct

TODAY = date(2026, 12, 31)
PLAIN = Printing(
    name="Charizard",
    number="4/102",
    set_name="Base Set",
    language="en",
    artwork="",
    detail="",
    finish="Holofoil",
    shares_number=False,
)
REVERSE = replace(PLAIN, finish="Reverse Holofoil")
SOLD = Transaction(
    external_id="1",
    marketplace="eBay",
    sold_on=TODAY - timedelta(days=3),
    price=Decimal(300),
    currency="USD",
    title="Pokemon Charizard 4/102 Base Set Holo NM",
    listing_id="77",
)
CATALOG = replace(
    SOLD,
    marketplace="TCGplayer",
    title="Charizard",
    listing_id="",
    finish="Holofoil",
    language="English",
    condition="near_mint",
)


@pytest.mark.parametrize(
    ("sale", "reason"),
    [
        (SOLD, None),
        (CATALOG, None),
        (replace(SOLD, price=Decimal(0)), "no_price"),
        (replace(SOLD, sold_on=TODAY + timedelta(days=1)), "future"),
        (replace(SOLD, currency="EUR"), "currency"),
        (replace(SOLD, grading_company="PSA", grade=Decimal(9)), "graded"),
        (replace(SOLD, is_odd=True), "odd_at_source"),
        (replace(SOLD, title="PSA 9 Charizard 4/102 Base Set"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 custom proxy"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Japanese"), "other_card"),
        (replace(SOLD, title="Charizard 6/110 Legendary"), "other_card"),
        (replace(SOLD, title="Lot of cards with Charizard 4/102"), "other_card"),
        (replace(SOLD, title="Charizard 4 Base Set"), "unclear"),
        (replace(SOLD, title="Charizard 4/102 LP creased"), "worn"),
        (replace(CATALOG, condition="moderately_played"), "worn"),
        (replace(CATALOG, finish="Reverse Holofoil"), "other_card"),
        (replace(CATALOG, language="Japanese"), "other_card"),
    ],
)
def test_what_is_not_surely_one_ordinary_copy_is_held_back(
    sale: Transaction, reason: Reason | None
) -> None:
    [found] = check([sale], {"plain": PLAIN}, TODAY)
    assert (found.reason, found.product) == (reason, "plain")


def test_a_sale_goes_to_the_printing_that_it_is_of() -> None:
    both = {"plain": PLAIN, "reverse": REVERSE}
    reverse = replace(SOLD, title="Charizard 4/102 Reverse Holo")
    worn = replace(CATALOG, finish="Reverse Holofoil", condition="damaged")
    found = [check([sale], both, TODAY)[0] for sale in (reverse, SOLD, worn)]
    assert [(one.product, one.reason) for one in found] == [
        ("reverse", None),
        ("plain", None),
        ("reverse", "worn"),
    ]


def test_the_same_sale_under_two_numbers_counts_once() -> None:
    twice = [SOLD, replace(SOLD, external_id="2")]
    other_day = replace(SOLD, external_id="3", sold_on=TODAY)
    found = check([*twice, other_day], {"plain": PLAIN}, TODAY)
    assert [one.reason for one in found] == [None, "repeated", None]
    # Without a listing nobody can say whether two are the same.
    catalog = [CATALOG, replace(CATALOG, external_id="2")]
    assert [one.reason for one in check(catalog, {"plain": PLAIN}, TODAY)] == [None, None]


def row(**changes: Any) -> dict[str, Any]:
    return {
        "collected_at": "2026-12-29T12:25:51Z",
        "date": (utcnow().date() - timedelta(days=4)).isoformat(),
        "grade": None,
        "grader": None,
        "list_price_usd": None,
        "outlier": False,
        "platform": "TCGplayer",
        "price_usd": 12.5,
        "sale_id": "ps_1",
        "sale_type": "marketplace",
        "status": "counted",
        "title": "Bulbasaur \u00b7 Near Mint \u00b7 Normal \u00b7 English",
        "url": None,
        **changes,
    }


EBAY = {
    "platform": "eBay",
    "sale_id": "ps_2",
    "sale_type": "best_offer",
    "list_price_usd": 20,
    "title": "Pokemon Bulbasaur 1/165 NM",
    "url": "https://www.ebay.com/itm/123456?nordt=true",
}


class Answers:
    def __init__(self) -> None:
        self.asked: list[tuple[str, str | None]] = []
        self.sales: Any = [row(), row(**EBAY)]
        self.refusal: httpx2.Response | None = None

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.asked.append((request.url.path, request.headers.get("x-api-key")))
        return self.refusal or httpx2.Response(200, json={"currency": "USD", "sales": self.sales})


@pytest.fixture
def source(
    monkeypatch: pytest.MonkeyPatch, settings: Settings, owner_engine: Engine
) -> Iterator[Answers]:
    answers = Answers()

    def pretend(url: str, *, pause: float, attempts: int) -> PoliteClient:
        return PoliteClient(url, pause=0, attempts=1, transport=httpx2.MockTransport(answers))

    monkeypatch.setattr(pokeinvest, "PoliteClient", pretend)
    settings.market_sales = "pokeinvest"
    yield answers
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE market_sales, market_sale_searches"))


@pytest.fixture
def bulbasaur() -> Iterator[PriceProduct]:
    product = PriceProduct(
        provider="tcgcsv",
        external_id="501:Normal",
        game_slug="pokemon",
        kind="card",
        language="en",
        set_code="MEW",
        set_name="151",
        name="Bulbasaur",
        number="1/165",
        number_key="1",
        rarity="Common",
        finish="Normal",
        url="",
        amount=Decimal(13),
        currency="USD",
        seen_at=utcnow(),
    )
    with session_scope() as session:
        session.add(product)
        session.flush()
        session.expunge(product)
    yield product
    with session_scope() as session:
        session.execute(delete(PriceProduct).where(PriceProduct.id == product.id))


def test_what_a_sale_says_is_kept_and_nothing_is_added(source: Answers) -> None:
    with PokeInvest("secret") as asked:
        plain, ebay = asked.raw_sales("501")
    assert source.asked == [("/api/sales/501", "secret")]
    assert (plain.condition, plain.finish, plain.language) == ("near_mint", "Normal", "English")
    assert (plain.is_accepted_offer, plain.shipping, plain.sale_format) == (None, None, "unknown")
    # "NM" in a title is what a seller says.
    assert (ebay.condition, ebay.finish) == (None, "")
    assert (ebay.listing_id, ebay.url) == ("123456", "https://www.ebay.com/itm/123456")
    assert (ebay.is_accepted_offer, ebay.list_price) == (True, Decimal(20))
    assert ebay.record == row(**EBAY)


def test_an_answer_of_another_shape_is_refused(source: Answers) -> None:
    for sales in ([{"price": 1}], None, [row(date="yesterday")], [row(price_usd="much")]):
        source.sales = sales
        with PokeInvest() as asked, pytest.raises(SourceUnavailableError):
            asked.raw_sales("501")
    source.refusal = httpx2.Response(404)
    with PokeInvest() as asked:
        assert asked.raw_sales("501") == []


def test_sales_are_collected_within_the_limit(source: Answers, bulbasaur: PriceProduct) -> None:
    source.sales.append(row(sale_id="ps_3", outlier=True))
    assert collect.collect(get_redis(), [bulbasaur.id]) == "1 cards, 3 sales"
    since = utcnow().date() - timedelta(days=90)
    with session_scope() as session:
        kept = service.raw_sales(session, [bulbasaur.id], since)[bulbasaur.id]
        assert {(sale.marketplace, sale.price) for sale in kept} == {
            ("TCGplayer", Decimal("12.5")),
            ("eBay", Decimal("12.5")),
        }
        assert service.held_back(session, [bulbasaur.id], since) == {
            bulbasaur.id: {"odd_at_source": 1}
        }
        assert session.get_one(MarketSale, ("pokeinvest", "ps_2")).record == json.loads(
            json.dumps(row(**EBAY))
        )
    # Not again within a month, and what was read again is judged again.
    assert collect.collect(get_redis(), [bulbasaur.id]) == "0 cards, 0 sales"
    source.sales = [row(outlier=True)]
    with session_scope() as session:
        session.get_one(MarketSaleSearch, ("pokeinvest", "501")).asked_at -= collect.ASK_AGAIN
    assert collect.collect(get_redis(), [bulbasaur.id]) == "1 cards, 1 sales"
    with session_scope() as session:
        assert len(session.scalars(select(MarketSale)).all()) == 3
        assert session.get_one(MarketSale, ("pokeinvest", "ps_1")).held_back == "odd_at_source"
        assert service.purge(session, "pokeinvest") == 3
        assert service.searched(session, "pokeinvest") == {}


def test_it_stops_when_the_day_is_used_up(
    source: Answers, bulbasaur: PriceProduct, settings: Settings
) -> None:
    get_redis().set(f"gos:quota:pokeinvest:{utcnow():%Y-%m-%d}", 9)
    assert collect.collect(get_redis(), [bulbasaur.id]) == "0 cards, 0 sales"
    settings.market_sales = ""
    assert collect.collect(get_redis(), [bulbasaur.id]) == "no source is on"
    assert source.asked == []


def test_an_unknown_source_is_refused(settings: Settings) -> None:
    check_market_sales(settings)
    settings.market_sales = "pokeinvets"
    with pytest.raises(RuntimeError, match="pokeinvets"):
        check_market_sales(settings)
