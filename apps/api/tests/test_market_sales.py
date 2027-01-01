"""Single raw sales: which of them count, and how they are kept. All of them are invented."""

import json
from collections.abc import Iterator, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from sqlalchemy import Engine, delete, select, text

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Environment, RegistrationMode, Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying.titles import Printing
from gradeorsell.modules.intelligence import evidence
from gradeorsell.modules.intelligence.valuation import Evidence, Middle, Paid, valuation
from gradeorsell.modules.market_sales import collect, pokeinvest, service
from gradeorsell.modules.market_sales.checking import Reason, check
from gradeorsell.modules.market_sales.models import MarketSale, MarketSaleSearch
from gradeorsell.modules.market_sales.pokeinvest import PokeInvest
from gradeorsell.modules.market_sales.registry import check_market_sales, transaction_source
from gradeorsell.modules.market_sales.source import Transaction
from gradeorsell.modules.marketplaces.client import PoliteClient, SourceUnavailableError
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.models import GradedMedian, PriceProduct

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
USED = "EX", "EX-NM", "Good", "inked", "used"
OLD = "1. Edition", "no shadow", "4th print UK"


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
        # R3-02: another edition or a changed copy costs many times more, or less.
        (replace(SOLD, title="Charizard 4/102 Base Set 1st Edition Holo"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Base Set 1st ed. Holo"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Shadowless Base Set"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Base Set signed by Arita"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Base Set altered art"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Celebrations Classic Collection"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Base Set Error no rarity"), "other_card"),
        (replace(SOLD, title="Charizard 4/102 Base Set Unlimited"), None),
        (replace(SOLD, title="Charizard 4/102 Base Set Heavy play"), "worn"),
        (replace(SOLD, title="Charizard 4/102 Base Set Moderate Play"), "worn"),
        (replace(SOLD, title="Charizard 4/102 Base Set PL"), "worn"),
        (replace(SOLD, title="Charizard 4/102 Base Set EX condition"), "worn"),
        (replace(SOLD, title="Charizard 4/102 Base Set Excellent"), "worn"),
        *((replace(SOLD, title=f"Charizard 4/102 Base Set {word}"), "worn") for word in USED),
        *((replace(SOLD, title=f"Charizard 4/102 Base Set {word}"), "other_card") for word in OLD),
        (replace(CATALOG, condition="not_understood"), "unclear"),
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


@pytest.mark.parametrize(
    ("title", "product", "reason"),
    [
        ("Flareon 3/64 Jungle Holo 1st Edition", "first", None),
        ("Flareon 3/64 Jungle Holo Unlimited", "unlimited", None),
        # One is worth a few times the other, and this can be either.
        ("Flareon 3/64 Jungle Holo", "first", "unclear"),
        ("Flareon 3/64 Jungle Shadowless", "first", "other_card"),
    ],
)
def test_an_edition_has_to_be_named(title: str, product: str, reason: Reason | None) -> None:
    flareon = replace(PLAIN, name="Flareon", number="3/64", set_name="Jungle")
    both = {
        "first": replace(flareon, finish="1st Edition Holofoil"),
        "unlimited": replace(flareon, finish="Unlimited Holofoil"),
    }
    [found] = check([replace(SOLD, title=title)], both, TODAY)
    assert (found.product, found.reason) == (product, reason)
    # Also when the source knows of the dear one only.
    silent = replace(SOLD, title="Flareon 3/64 Jungle Holo")
    [found] = check([silent], {"first": both["first"]}, TODAY)
    assert found.reason == "unclear"


def test_a_word_of_the_name_is_no_condition() -> None:
    card = replace(PLAIN, name="Charizard ex", number="6/165", set_name="151")
    sales = [replace(SOLD, title=f"Charizard ex 6/165 151 {word}") for word in ("NM", "inked")]
    found = [check([sale], {"plain": card}, TODAY)[0].reason for sale in sales]
    assert found == [None, "worn"]


def test_a_reprint_is_told_by_the_name_of_its_set() -> None:
    reprint = replace(PLAIN, set_name="Celebrations: Classic Collection")
    title = "Charizard 4/102 Celebrations Classic Collection"
    [found] = check([replace(SOLD, title=title)], {"reprint": reprint}, TODAY)
    assert found.reason is None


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


WORN = "Bulbasaur \u00b7 Worn \u00b7 Normal \u00b7 English"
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
        self.odd: set[str] = set()
        self.long_grader: set[str] = set()

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.asked.append((request.url.path, request.headers.get("x-api-key")))
        if request.url.path in self.odd:
            return httpx2.Response(200, json={"currency": "USD", "sales": [{"price": 1}]})
        if request.url.path in self.long_grader:
            graded = row(sale_id="ps_3", grader="Certified Guaranty Company", grade=9)
            return httpx2.Response(200, json={"currency": "USD", "sales": [graded]})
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


@pytest.fixture
def ivysaur(bulbasaur: PriceProduct) -> Iterator[PriceProduct]:
    """The next card, at another number of TCGplayer."""
    fields = {
        column.name: getattr(bulbasaur, column.name)
        for column in PriceProduct.__table__.columns
        if column.name not in ("id", "external_id", "name")
    }
    product = PriceProduct(**fields, external_id="502:Normal", name="Ivysaur")
    with session_scope() as session:
        session.add(product)
        session.flush()
        session.expunge(product)
    yield product
    with session_scope() as session:
        session.execute(delete(PriceProduct).where(PriceProduct.id == product.id))
    for key in get_redis().scan_iter("market_sales:failed:*"):
        get_redis().delete(key)


def test_one_odd_answer_does_not_keep_the_others_from_their_turn(
    source: Answers, bulbasaur: PriceProduct, ivysaur: PriceProduct
) -> None:
    """R3-01: the first card stopped every run, and no other was ever asked for."""
    source.odd = {"/api/sales/501"}
    wanted = [bulbasaur.id, ivysaur.id]
    assert collect.collect(get_redis(), wanted) == "1 cards, 2 sales"
    assert [path for path, _ in source.asked] == ["/api/sales/501", "/api/sales/502"]
    # Today nobody asks for it again, and tomorrow somebody does.
    assert collect.collect(get_redis(), wanted) == "0 cards, 0 sales"
    assert 0 < int(str(get_redis().ttl("market_sales:failed:pokeinvest:501"))) <= 24 * 3600
    with session_scope() as session:
        assert set(service.searched(session, "pokeinvest")) == {"502"}


def test_a_sale_that_cannot_be_stored_does_not_stop_the_others(
    source: Answers, bulbasaur: PriceProduct, ivysaur: PriceProduct
) -> None:
    """The whole run failed, and the next one began with the same card."""
    source.long_grader = {"/api/sales/501"}
    wanted = [bulbasaur.id, ivysaur.id]
    assert collect.collect(get_redis(), wanted) == "1 cards, 2 sales"
    assert collect.collect(get_redis(), wanted) == "0 cards, 0 sales"
    with session_scope() as session:
        assert set(service.searched(session, "pokeinvest")) == {"502"}


def test_a_source_that_answers_nothing_is_a_failed_run(
    source: Answers, bulbasaur: PriceProduct, ivysaur: PriceProduct, monkeypatch: pytest.MonkeyPatch
) -> None:
    source.odd = {"/api/sales/501", "/api/sales/502"}
    monkeypatch.setattr(collect, "MOST_FAILURES", 1)
    with pytest.raises(SourceUnavailableError):
        collect.collect(get_redis(), [bulbasaur.id, ivysaur.id])
    assert len(source.asked) == 1
    monkeypatch.setattr(collect, "MOST_FAILURES", 3)
    with pytest.raises(SourceUnavailableError):
        collect.collect(get_redis(), [bulbasaur.id, ivysaur.id])


def test_failures_with_answers_between_them_do_not_end_a_run(
    source: Answers,
    bulbasaur: PriceProduct,
    ivysaur: PriceProduct,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(collect, "MOST_FAILURES", 2)
    monkeypatch.setattr(collect, "_due", lambda *_: ["503", "501", "504", "502"])
    source.odd = {"/api/sales/503", "/api/sales/504"}
    assert collect.collect(get_redis(), []) == "2 cards, 4 sales"


def test_a_source_that_asks_for_a_pause_gets_it(
    source: Answers, bulbasaur: PriceProduct, ivysaur: PriceProduct
) -> None:
    source.refusal = httpx2.Response(429, headers={"Retry-After": "600"})
    wanted = [bulbasaur.id, ivysaur.id]
    assert collect.collect(get_redis(), wanted) == "0 cards, 0 sales"
    source.refusal = None
    assert collect.collect(get_redis(), wanted) == "0 cards, 0 sales"
    assert len(source.asked) == 1


def test_only_what_counts_is_given_back(source: Answers, bulbasaur: PriceProduct) -> None:
    """R3-04: a sale that is held back or of a graded copy, at a price of its own each."""
    source.sales = [
        row(price_usd=10),
        row(sale_id="ps_2", price_usd=20, outlier=True),
        # The source itself took it back.
        row(sale_id="ps_3", price_usd=30, status="refunded"),
        row(sale_id="ps_4", price_usd=40, title=WORN),
        row(sale_id="ps_5", price_usd=50, url="javascript:alert(1)"),
    ]
    collect.collect(get_redis(), [bulbasaur.id])
    since = utcnow().date() - timedelta(days=90)
    with session_scope() as session:
        graded = {"grade": Decimal(9), "price": Decimal(60), "external_id": "nine"}
        kept = session.get_one(MarketSale, ("pokeinvest", "ps_1"))
        fields = {
            column.name: getattr(kept, column.name) for column in MarketSale.__table__.columns
        }
        session.add(MarketSale(**{**fields, **graded}))
        session.flush()
        counted = service.raw_sales(session, [bulbasaur.id], since)[bulbasaur.id]
        assert [(sale.price, sale.url) for sale in counted] == [
            (Decimal(10), ""),
            (Decimal(50), ""),
        ]
        assert service.held_back(session, [bulbasaur.id], since) == {
            bulbasaur.id: {"odd_at_source": 2, "unclear": 1}
        }


def test_no_source_that_forbids_it_shows_its_prices_to_strangers(
    source: Answers, bulbasaur: PriceProduct, settings: Settings
) -> None:
    assert transaction_source(settings)
    settings.environment = Environment.production
    settings.registration_mode = RegistrationMode.open
    assert settings.is_for_strangers
    assert transaction_source(settings) is None
    assert collect.collect(get_redis(), [bulbasaur.id]) == "no source is on"


def test_what_is_known_reaches_the_value(source: Answers, bulbasaur: PriceProduct) -> None:
    """R3-03 and R3-04: what the tables say has to arrive at the rules, each part of it."""
    today = utcnow().date()
    source.sales = [
        row(sale_id=f"ps_{number}", price_usd=12 + number / 10) for number in range(5)
    ] + [row(**{**EBAY, "sale_id": "ebay"}), row(sale_id="odd", outlier=True)]
    collect.collect(get_redis(), [bulbasaur.id])
    moved = {bulbasaur.id: today - timedelta(days=9)}
    with session_scope() as session:
        product = session.get_one(PriceProduct, bulbasaur.id)
        product.low = Decimal(9)

        def known() -> Evidence:
            return evidence.gather(session, [product], moved, today)[product.id]

        found = known()
        assert (found.moved_on, found.priced_on, found.fault) == (moved[product.id], today, None)
        assert (found.asked, found.held_back) == (Decimal(9), {"odd_at_source": 1})
        assert {sale.marketplace for sale in found.sales} == {"TCGplayer", "eBay"}
        # What a seller writes about the condition is no statement.
        assert [sale.is_near_mint for sale in found.sales].count(False) == 1
        assert {sale.day for sale in found.sales} == {today - timedelta(days=4)}
        assert valuation(replace(found, sales=_spread(found.sales)), today).value
        product.seen_at = utcnow() - timedelta(days=40)
        assert known().priced_on == today - timedelta(days=40)
        assert known().fault == "stale"
        assert valuation(known(), today).refusal == "price_fault"
        product.seen_at, product.currency = utcnow(), "EUR"
        assert known().fault == "currency"
        product.currency = "USD"
        moved[product.id] = today - timedelta(weeks=8)
        assert known().fault == "standing"
        session.rollback()


def _spread(sales: Sequence[Paid]) -> list[Paid]:
    """On a day each, because sales of one day give no value."""
    return [replace(sale, day=sale.day - timedelta(days=n)) for n, sale in enumerate(sales)]


def test_a_median_of_two_prints_never_counts(bulbasaur: PriceProduct, settings: Settings) -> None:
    """R3-05: the mark on the product goes after a month, and the median counted on."""
    settings.graded_sales = "oneprice"
    today = utcnow().date()
    with session_scope() as session:
        median = GradedMedian(
            provider="oneprice",
            product_id="501",
            ungraded={"value": "13", "sales": 30, "days": 30},
            currency="USD",
            seen_at=utcnow() - timedelta(days=35),
            mixes_prints=True,
        )
        session.add(median)
        session.flush()
        medians.count_sales(session, utcnow())
        product = session.get_one(PriceProduct, bulbasaur.id)
        assert not product.sold_mixes_prints

        def middle() -> Middle | None:
            return evidence.gather(session, [product], {}, today)[product.id].middle

        assert middle() is None
        median.mixes_prints = False
        session.flush()
        assert middle() == Middle(Decimal(13), 30, 30, today - timedelta(days=35))
        median.currency = "EUR"
        session.flush()
        assert middle() is None
        session.rollback()
