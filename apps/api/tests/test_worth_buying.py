"""Which raw cards are worth buying, and for how much. Every price and card is invented."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from types import SimpleNamespace
from typing import Any, cast
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text, update

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying import collect
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.buying.rules import (
    Card,
    Offer,
    Price,
    Second,
    Sold,
    Terms,
    careful_price,
    confirmed,
    estimated,
    held_against,
    judge,
)
from gradeorsell.modules.graded_sales import promos as promotional
from gradeorsell.modules.graded_sales import set_lists
from gradeorsell.modules.graded_sales.assetra import Assetra
from gradeorsell.modules.graded_sales.source import Allowance, Listed
from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.grading.worth import Graded, odds_of
from gradeorsell.modules.market_sales.models import MarketSale
from gradeorsell.modules.marketplaces.client import SourceUnavailableError
from gradeorsell.modules.marketplaces.provider import ListedProduct
from gradeorsell.modules.pricing import medians
from gradeorsell.modules.pricing.graded_values import TEN, GradedValue, Medians
from gradeorsell.modules.pricing.models import GradedMedian, PriceProduct
from test_cards import NAMI, URL, add, make_collection
from test_graded_sales import Source, population, sold, source  # noqa: F401
from test_pricing import PARALLEL, PLAIN, Sync, picture, publish, usd  # noqa: F401

D = Decimal
TODAY = date(2026, 1, 31)
COSTS = Costs(grading=D(40), selling_rate=D("0.1"), selling_fixed=D(0))
CARD = Card(
    price=D(50),
    ten=Price(D(300), 10, is_sure=True),
    nine=Price(D(100), 5, is_sure=True),
    graded=Graded(ten=50, nine=40, total=100),
    growth=D("0.05"),
    released_on=TODAY - timedelta(days=400),
)


WANTED = Terms(least_gain=D("0.5"))
ENTRY = Listed(
    external_id="1",
    title="Nami",
    set_name="Romance Dawn",
    number="016",
    variety="",
    language="en",
    sales=0,
    url="https://assetra.co/comps/invented-1",
    ten_estimate="400",
)


def offer(card: Card = CARD, plan: Terms = WANTED, upcharge: int = 0) -> Offer:
    found = judge(card, COSTS, lambda value: D(upcharge if value >= 300 else 0), plan, TODAY)
    assert found is not None
    return found


def days_ago(*sales: tuple[int, int]) -> list[Sold]:
    return [Sold(TODAY - timedelta(days=days), D(amount)) for days, amount in sales]


def test_the_formula() -> None:
    # 30% tens, and the other 70% in the proportion of 40 nines to 10 lower ones.
    odds = odds_of(Graded(ten=50, nine=40, total=100), D("0.6"))
    assert (odds.ten, odds.nine, odds.lower) == (D("0.30"), D("0.560"), D("0.140"))
    found = offer()
    # 0.3 x 270 + 0.56 x 90 + 0.14 x 22.50, less the card and the grading.
    assert found.profit == D("134.55") - 90
    assert (found.if_ten, found.if_nine, found.if_lower) == (D(180), D(0), D("-67.5"))
    assert found.gain == 2
    # At that price a 10 brings exactly the gain that is wanted.
    assert found.most == 270 / D("1.5") - 40
    assert offer(replace(CARD, price=found.most)).gain == D("0.5")
    assert offer(plan=Terms(least_gain=D(2))).most == 50


def test_at_the_needed_chance_nothing_is_won() -> None:
    found = offer()
    assert found.needed is not None
    share = found.needed / D("0.5")
    assert abs(offer(plan=Terms(share_of_rate=share)).profit) < D("0.0001")
    fallen = replace(CARD, ten=Price(D(300) * (1 - found.cushion), 10, is_sure=True))
    assert abs(offer(fallen).profit) < D("0.0001")


def test_shipping_and_tax_lower_the_price_to_pay() -> None:
    free = offer().most
    assert (
        offer(plan=replace(WANTED, shipping=D(5), tax_rate=D("0.2"), tax_from=D(200))).most
        == free - 5
    )
    taxed = replace(WANTED, shipping=D(5), tax_rate=D("0.2"), tax_from=D(20))
    assert offer(plan=taxed).most == free / D("1.2") - 5
    assert taxed.landed(taxed.price_for(D(60))) == 60
    # Just over the line, it is cheaper to stay under it.
    assert taxed.price_for(D(21)) == 15


def test_an_upcharge_for_a_ten_counts() -> None:
    assert offer().profit - offer(upcharge=28).profit == 28 * D("0.3")


@pytest.mark.parametrize(
    ("change", "caution"),
    [
        ({}, None),
        ({"ten": Price(D(300), 4, is_sure=False)}, "unsure"),
        ({"released_on": TODAY - timedelta(days=30)}, "too_new"),
        ({"released_on": None, "growth": None}, None),
        ({"growth": D("0.2")}, "flood"),
        ({"is_price_sound": False}, "raw_price"),
    ],
)
def test_cautions(change: dict[str, Any], caution: str | None) -> None:
    assert offer(replace(CARD, **change)).caution == caution


@pytest.mark.parametrize(
    "change", [{"ten": None}, {"graded": None}, {"graded": Graded(ten=9, nine=9, total=29)}]
)
def test_nothing_is_said_without_prices_and_grades(change: dict[str, Any]) -> None:
    assert judge(replace(CARD, **change), COSTS, lambda _: D(0), Terms(), TODAY) is None


def test_a_nine_without_a_price_counts_like_a_lower_grade() -> None:
    found = offer(replace(CARD, nine=None))
    assert found.if_nine == found.if_lower


@pytest.mark.parametrize(
    ("nine", "counted"),
    [
        (Price(D(100), 5, is_sure=True), 100),
        # Sales of long ago, or far apart.
        (Price(D(100), 5, is_sure=False), 50),
        (Price(D(30), 5, is_sure=False), 30),
        # More than a 10 is a mistake somewhere.
        (Price(D(900), 5, is_sure=True), 50),
    ],
)
def test_a_doubtful_nine_counts_no_more_than_the_raw_card(nine: Price, counted: int) -> None:
    found = offer(replace(CARD, nine=nine))
    assert found.if_nine == counted * D("0.9") - found.paid


def test_old_sales_of_a_nine_do_not_make_a_card_pay_on_average() -> None:
    old = careful_price(days_ago(*((n, 850) for n in range(330, 336))), TODAY, enough=3)
    card = replace(CARD, price=D(11), ten=Price(D(122), 10, is_sure=True), nine=old)
    assert offer(card).profit < 0


@pytest.mark.parametrize(
    ("sales", "value", "is_sure"),
    [
        ([(1, 100), (2, 100), (3, 100), (4, 100), (5, 100)], "100", True),
        # Falling: the newest count. Rising: they do not yet.
        ([*((n, 60) for n in range(5)), *((n, 100) for n in range(20, 27))], "60", True),
        ([*((n, 130) for n in range(5)), *((n, 100) for n in range(20, 27))], "100", True),
        ([(1, 100), (2, 100), (200, 100)], "100", False),
        ([(1, 10), (2, 50), (3, 100), (4, 150), (5, 400)], "100", False),
        ([(1, 100), (2, 100)], None, False),
        # R4-04: more than half of them are of one day.
        (5 * [(1, 100)], "100", False),
        ([*3 * [(1, 100)], (2, 100), (3, 100)], "100", False),
        ([*3 * [(1, 100)], (2, 100), (3, 100), (4, 100)], "100", True),
        # Of three sales two are easily of one day. They are too few anyway.
        ([*2 * [(1, 100)], (2, 100)], "100", False),
    ],
)
def test_careful_prices(sales: list[tuple[int, int]], value: str | None, is_sure: bool) -> None:
    found = careful_price(days_ago(*sales), TODAY, enough=5)
    assert (found and str(found.value)) == value
    assert found is None or found.is_sure is is_sure


def second(value: int, sales: int = 9, days: int = 30) -> Second:
    return Second(D(value), sales, days, "other")


@pytest.mark.parametrize(
    ("price", "other", "value", "is_sure"),
    [
        # Too few sales at the first source, and the second one agrees.
        (Price(D(100), 3, is_sure=False), second(110), 100, True),
        (Price(D(100), 3, is_sure=False), second(90), 90, True),
        # They do not agree, so one of them is wrong. That also holds for a price that was sure.
        (Price(D(180), 9, is_sure=True), second(60), 60, False),
        (Price(D(100), 9, is_sure=True), second(300), 100, False),
        # What speaks against a price is not undone.
        (Price(D(100), 9, is_sure=False, is_doubted=True), second(100), 100, False),
        # Too few there as well, or too old: it says nothing.
        (Price(D(100), 3, is_sure=False), second(60, sales=4), 100, False),
        (Price(D(100), 9, is_sure=True), second(60, days=180), 100, True),
        # A single source is not enough.
        (None, second(100), 100, False),
        (Price(D(100), 9, is_sure=True), None, 100, True),
    ],
)
def test_a_second_source_confirms_a_price_or_speaks_against_it(
    price: Price | None, other: Second | None, value: int, is_sure: bool
) -> None:
    found = confirmed(price, other)
    assert found is not None
    assert (found.value, found.is_sure) == (D(value), is_sure)


def test_no_second_source_confirms_a_jump() -> None:
    price = Price(D(200), 9, is_sure=True)
    jumped = held_against(price, [D(100)] * 3, sales=9)
    unknown = held_against(price, [], sales=0)
    assert [found and found.is_sure for found in (jumped, unknown)] == [False, False]
    agrees = [confirmed(found, second(200)) for found in (jumped, unknown)]
    assert [found and found.is_sure for found in agrees] == [False, True]


@pytest.mark.parametrize(
    ("other", "value", "sales"),
    [
        (None, 100, 0),
        (second(300), 300, 9),
        (second(30), 30, 9),
        # A few of them only lower it.
        (second(300, sales=3), 100, 3),
        (second(30, sales=3), 30, 3),
    ],
)
def test_real_sales_replace_an_estimate(other: Second | None, value: int, sales: int) -> None:
    assert estimated(D(100), other) == Price(D(value), sales, is_sure=False)


# --- With sources that answer ---------------------------------------------------------------


def spec(variety: str, number: int, estimate: float | None, **change: Any) -> dict[str, Any]:
    return {
        "number": "016",
        "name": "Nami",
        "variety": variety,
        "language": "English",
        "psa_population": 100,
        "card_url": f"https://assetra.co/comps/2022-nami-016-{number}",
        "estimated_value_usd": estimate,
        "estimated_value_grade": "PSA 10",
    } | change


@pytest.fixture
def market(
    source: Source,  # noqa: F811
    publish: Sync,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    owner_engine: Engine,
) -> Iterator[Source]:
    monkeypatch.setattr(collect, "FEWEST", 1)
    released = utcnow().date() - timedelta(days=500)
    publish(
        replace(PLAIN, quote=usd("4"), released_on=released, picture_url=picture(1)),
        replace(PARALLEL, quote=usd("20"), released_on=released, picture_url=picture(2)),
    )
    source.pages = [[spec("Base", 7, 30), spec("Op Alt Art", 8, 400)]]
    source.sales = {
        "10": [sold(400, day) for day in range(1, 7)],
        "9": [sold(90, day, slab="PSA 9") for day in range(1, 4)],
    }
    source.months, source.month_value = 2, 400
    source.populations = [population("PSA", 80, 15, 5)]
    yield source
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE market_cards, market_sets, market_offers"))


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def listed(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/worth-buying", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_the_list_fills_itself_without_a_collection(market: Source, ada: TestClient) -> None:
    assert listed(ada)["progress"]["sets_waiting"] == 1
    # The plain card would lose money even with a sure 10, so nobody asks about it.
    assert collect.collect(get_redis()) == "1 sets, 1 cards"
    found = listed(ada)
    [row] = found["items"]
    assert (row["name"], row["version"], row["caution"]) == ("Nami", "Parallel", None)
    assert (row["ten"]["value"], row["nine"]["value"]) == ("400", "90")
    assert (row["average"]["ten_rate"], row["average"]["chance"]) == ("0.8", "0.48")
    assert row["graded"] == 100
    assert Decimal(row["most"]) > 20
    assert Decimal(row["gain"]) > 2
    assert row["owned"] == 0
    # Of the parallel, and not of the plain card with the same number.
    assert row["picture_url"] == picture(2)
    assert row["large_picture_url"] == picture(2).replace("_200w", "_in_1000x1000")
    assert found["progress"]["sets"] == found["progress"]["checked"] == 1
    # Each sale is also kept by itself, with its place and address.
    with session_scope() as session:
        kept = session.scalars(select(MarketSale)).all()
        assert {sale.grade for sale in kept} == {Decimal(9), Decimal(10)}
        assert all(sale.url and sale.grading_company == "PSA" for sale in kept)
        assert all(sale.held_back is None for sale in kept)
        # With the day on which it was sold, and not the one on which we read it.
        today = utcnow().date()
        assert sorted((today - sale.sold_on).days for sale in kept) == [1, 1, 2, 2, 3, 3, 4, 5, 6]
    # Nothing is due for a while, once what is for sale was looked at.
    collect.collect(get_redis())
    asked = len(market.asked)
    assert collect.collect(get_redis()) == "0 sets, 0 cards"
    assert len(market.asked) == asked


def test_a_card_is_shown_with_an_estimate_until_it_is_checked(
    market: Source, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(collect, "cards_to_ask", lambda _: [])
        assert collect.collect(get_redis()) == "1 sets, 0 cards"
    found = listed(ada)
    # The plain card, at an estimate of 30, does not bring enough.
    [row] = found["items"]
    assert (row["caution"], row["average"], row["checked_at"]) == ("estimate", None, None)
    assert row["ten"] == {"value": "400", "sales": 0, "is_sure": False}
    assert row["graded"] == 100
    assert Decimal(row["gain"]) > 2
    assert (found["unsure"], found["progress"]["checked"]) == (0, 0)
    assert listed(ada, pays_on_average="true")["total"] == 0
    assert listed(ada, sort="gain")["total"] == 1
    collect.collect(get_redis())
    # At the same price of a 10, only the doubt is gone.
    [checked] = listed(ada)["items"]
    assert (checked["caution"], checked["gain"]) == (None, row["gain"])


def test_nobody_can_pay_less_than_the_cheapest_offer(market: Source, ada: TestClient) -> None:
    collect.collect(get_redis())
    [usual] = listed(ada)["items"]

    def price(**values: Any) -> dict[str, Any]:
        with session_scope() as session:
            session.execute(update(PriceProduct).values(**values))
        return cast(dict[str, Any], listed(ada, with_unsure="true", sort="gain")["items"][0])

    assert (usual["price"], usual["is_price_sound"]) == ("20", True)
    assert price(low=15)["price"] == "20"
    dearer = price(low=40)
    assert dearer["price"] == "40"
    assert Decimal(dearer["paid"]) > Decimal(usual["paid"])
    # More than twice what raw copies really sold for.
    above = price(low=None, sold=8)
    assert (above["caution"], above["is_price_sound"]) == ("raw_price", False)


def test_a_sale_starts_with_the_postage_to_the_buyer() -> None:
    assert buying.standard_costs().others.selling_fixed == D("5.4")


def test_what_is_left_of_an_hour_goes_to_single_cards(
    market: Source, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    collect.collect(get_redis())
    monkeypatch.setattr(collect, "READ_AGAIN", timedelta(0))
    monkeypatch.setattr(collect, "ASK_AGAIN", timedelta(0))
    # Too few for a whole list.
    monkeypatch.setattr(Assetra, "limits", replace(Assetra.limits, for_buying=Allowance(10, 300)))
    assert collect.collect(get_redis()) == "0 sets, 1 cards"


def test_filters_and_assumptions(market: Source, ada: TestClient) -> None:
    collect.collect(get_redis())
    assert listed(ada, q="nami 016 romance")["total"] == 1
    assert listed(ada, q="zoro")["total"] == 0
    assert listed(ada, game="pokemon")["total"] == 0
    assert listed(ada, max_price="19")["total"] == 0
    usual, careful = listed(ada)["items"][0], listed(ada, share_of_rate="0.4")["items"][0]
    # The chance changes the average, and not what a 10 brings.
    assert Decimal(careful["average"]["profit"]) < Decimal(usual["average"]["profit"])
    assert careful["gain"] == usual["gain"]
    assert listed(ada)["plan"]["least_gain"] == "0.5"
    assert Decimal(listed(ada, least_gain="3")["items"][0]["most"]) < Decimal(usual["most"])
    assert listed(ada, least_gain="10")["total"] == 0
    assert ada.get("/api/v1/worth-buying?share_of_rate=1.1").status_code == 422


def test_the_scale_says_what_is_left_at_each_step(market: Source, ada: TestClient) -> None:
    collect.collect(get_redis())
    usual = listed(ada)
    gain = Decimal(usual["items"][0]["gain"])
    step = max(at for at, least in enumerate(usual["scale"]) if Decimal(least) <= gain)
    spread = {"one-piece": [int(at == step) for at in range(19)], "pokemon": [0] * 19}
    assert usual["spread"] == spread
    # It is there to choose another gain and another game, so these do not change it.
    assert listed(ada, least_gain="10")["spread"] == spread
    assert listed(ada, game="pokemon")["spread"] == spread
    assert sum(listed(ada, q="zoro")["spread"]["one-piece"]) == 0


def test_the_cards_next_to_the_wanted_gain_can_come_first() -> None:
    def order(tens: int, sort: buying.Sort) -> Any:
        found = offer(replace(CARD, ten=Price(D(tens), 10, is_sure=True)))
        pick = SimpleNamespace(offer=found, product=SimpleNamespace(id=uuid4()))
        return buying._order(cast(buying.Pick, pick), sort)

    assert order(900, "gain") < order(300, "gain")
    assert order(300, "near") < order(900, "near")


def test_a_long_shot_can_be_left_out(market: Source, ada: TestClient) -> None:
    market.populations = [population("PSA", 5, 5, 90)]
    collect.collect(get_redis())
    assert listed(ada)["total"] == 1
    assert Decimal(listed(ada)["items"][0]["average"]["profit"]) < 0
    assert listed(ada, pays_on_average="true")["total"] == 0


def test_a_price_that_is_not_sure_has_to_be_asked_for(market: Source, ada: TestClient) -> None:
    market.sales["10"] = [sold(400, day) for day in range(1, 4)]
    collect.collect(get_redis())
    assert (listed(ada)["total"], listed(ada)["unsure"]) == (0, 1)
    [row] = listed(ada, with_unsure="true")["items"]
    assert row["caution"] == "unsure"


@pytest.mark.parametrize(
    ("days", "dollars", "sets"),
    [
        (500, "20", 1),
        # At any price, and for six years.
        (6 * 365, "9000", 1),
        (6 * 365 + 10, "20", 0),
        # Hardly any copy of it is graded yet.
        (30, "20", 0),
        (500, "2", 0),
    ],
)
def test_what_is_looked_at(
    market: Source,
    publish: Sync,  # noqa: F811
    days: int,
    dollars: str,
    sets: int,
) -> None:
    released = utcnow().date() - timedelta(days=days)
    publish(
        replace(PLAIN, quote=usd("1"), released_on=released),
        replace(PARALLEL, quote=usd(dollars), released_on=released),
    )
    assert len(collect.sets_to_read(utcnow())) == sets


def test_it_says_which_ones_are_here_already(market: Source, ada: TestClient) -> None:
    add(ada, make_collection(ada), card=NAMI | {"artwork": "Parallel"})
    collect.collect(get_redis())
    assert listed(ada)["items"][0]["owned"] == 1


def test_a_new_answer_replaces_the_old_one(
    market: Source, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    collect.collect(get_redis())
    market.sales["10"] = [sold(50, day) for day in range(1, 7)]
    monkeypatch.setattr(collect, "ASK_AGAIN", timedelta(0))
    assert collect.collect(get_redis()) == "0 sets, 1 cards"
    assert listed(ada)["total"] == 0


def test_two_printings_are_never_one_entry(
    market: Source,
    ada: TestClient,
    publish: Sync,  # noqa: F811
) -> None:
    twin = replace(PARALLEL, external_id="99:Foil", quote=usd("20"))
    publish(PLAIN, PARALLEL, twin)
    collect.collect(get_redis())
    assert listed(ada, with_unsure="true")["total"] == listed(ada)["progress"]["checked"] == 0


def sold_elsewhere(value: int, sales: int = 9, product_id: str = "2") -> None:
    """What the source of medians answered about the parallel."""
    found = GradedValue(TEN, D(value), "USD", sales, 30)
    with session_scope() as session:
        medians.store(session, "oneprice", {product_id: Medians((found,))}, "USD", utcnow())


@pytest.fixture
def both_sources(market: Source, settings: Settings, owner_engine: Engine) -> Iterator[Source]:
    settings.graded_sales = "assetra, oneprice"
    yield market
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE graded_medians"))


def test_two_sources_that_agree_make_a_price_sure(both_sources: Source, ada: TestClient) -> None:
    both_sources.sales["10"] = [sold(400, day) for day in range(1, 4)]
    collect.collect(get_redis())
    assert listed(ada)["total"] == 0
    sold_elsewhere(390)
    [row] = listed(ada)["items"]
    assert (row["caution"], row["ten"]) == (None, {"value": "390", "sales": 9, "is_sure": True})
    expected = {"value": "390", "sales": 9, "days": 30, "source": "oneprice", "is_enough": True}
    assert row["second"] == expected
    sold_elsewhere(250)
    assert (listed(ada)["total"], listed(ada)["unsure"]) == (0, 1)
    # Of two prints, or not asked about for long.
    for change in ({"mixes_prints": True}, {"seen_at": utcnow() - timedelta(days=40)}):
        sold_elsewhere(390)
        with session_scope() as session:
            session.execute(update(GradedMedian).values(**change))
        [row] = listed(ada, with_unsure="true")["items"]
        assert (row["caution"], row["second"]) == ("unsure", None)


def test_real_sales_elsewhere_correct_an_estimate(
    both_sources: Source, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patch:
        patch.setattr(collect, "cards_to_ask", lambda _: [])
        collect.collect(get_redis())
    sold_elsewhere(300)
    [row] = listed(ada)["items"]
    assert (row["caution"], row["ten"]["value"], row["ten"]["sales"]) == ("estimate", "300", 9)
    with session_scope() as session:
        parallel = session.scalars(
            select(PriceProduct.id).where(PriceProduct.external_id == "2:Foil")
        ).one()
    assert [product_id for product_id, _ in collect.cards_to_ask(utcnow())] == [parallel]
    sold_elsewhere(40)
    assert listed(ada, with_unsure="true")["total"] == 0
    # Nobody spends a request on it, but the other source is asked again.
    assert collect.cards_to_ask(utcnow()) == []
    assert collect.to_confirm() == [parallel]


def test_the_games_take_turns(
    market: Source,
    publish: Sync,  # noqa: F811
) -> None:
    cards = [
        replace(PARALLEL, external_id=f"{number}:Foil", game=game, quote=usd(dollars))
        for number, game, dollars in (
            (11, "pokemon", "20"),
            (12, "pokemon", "21"),
            (13, "one-piece", "90"),
            (14, "one-piece", "91"),
        )
    ]
    publish(*(replace(card, released_on=date(2025, 1, 1)) for card in cards))
    with session_scope() as session:
        ids = {item.external_id: item.id for item in session.scalars(select(PriceProduct))}
    for number in (11, 12, 13, 14):
        entry = replace(ENTRY, external_id=str(number))
        with session_scope() as session:
            collect._store_cards(session, "assetra", {ids[f"{number}:Foil"]: entry})

    def order() -> list[str]:
        return [entry.external_id for _, entry in collect.cards_to_ask(utcnow())]

    assert order() == ["13", "11", "14", "12"]
    # An answer without the months before is asked for again, one that has them is not.
    with session_scope() as session:
        answers: dict[int, dict[str, Any]] = {13: {"months": []}, 14: {}}
        for number, known in answers.items():
            card = session.get_one(MarketCard, ids[f"{number}:Foil"])
            card.facts, card.checked_at = known, utcnow()
    assert order() == ["14", "11", "12"]


def promo(number: int, occasion: str, dollars: str = "20") -> ListedProduct:
    return replace(
        PARALLEL,
        external_id=f"{number}:Foil",
        set_code="OP-PR",
        set_name="One Piece Promotion Cards",
        name=f"Nami ({occasion})",
        quote=usd(dollars),
        released_on=utcnow().date() - timedelta(days=500),
    )


@pytest.fixture
def promos(
    market: Source,
    publish: Sync,  # noqa: F811
) -> Source:
    """Two packs with the same card, and one that says nothing about where it is from."""
    publish(
        replace(PLAIN, quote=usd("1")),
        replace(PARALLEL, quote=usd("1")),
        promo(1, "Event Pack Vol. 4"),
        promo(2, "CS 2024 Event Pack) [Finalist]"),
        promo(3, "Judge"),
    )
    market.sets = [
        {"set_key": "all", "name": "One Piece Promos", "year": 2022},
        {"set_key": "event", "name": "One Piece Event Pack Vol.4", "year": 2024},
        {"set_key": "cs", "name": "One Piece Championship 2024 Event Pack", "year": 2024},
        {"set_key": "other", "name": "One Piece Event Pack Vol.5", "year": 2024},
    ]
    market.lists = {
        "all": [spec("Treasure Cup-Top 64", 20, 9000)],
        "event": [spec("", 21, 400)],
        "cs": [spec("", 22, 100), spec("Finalist", 23, 400)],
    }
    return market


def test_promotional_cards_are_found_in_the_packs_they_came_in(
    promos: Source, ada: TestClient
) -> None:
    assert listed(ada)["progress"]["sets_waiting"] == 1
    assert collect.collect(get_redis()) == "3 sets, 2 cards"
    found = listed(ada)["items"]
    assert {(row["version"], row["graded_url"].rsplit("-", 1)[-1]) for row in found} == {
        ("Event Pack Vol. 4", "21"),
        ("CS 2024 Event Pack, Finalist", "23"),
    }
    # That of the first promotional card says nothing about these.
    assert {row["released_on"] for row in found} == {None}
    assert not any(request.url.path == "/sets/other" for request in promos.asked)
    collect.collect(get_redis())
    asked = len(promos.asked)
    assert collect.collect(get_redis()) == "0 sets, 0 cards"
    assert len(promos.asked) == asked


def test_an_owned_promotional_card_takes_the_entry_of_its_product(
    promos: Source, ada: TestClient, settings: Settings
) -> None:
    settings.graded_sales = "assetra"
    card = NAMI | {
        "set_name": "One Piece Promotion Cards",
        "set_code": "OP-PR",
        "detail": "Event Pack Vol. 4",
        "artwork": "Standard",
    }
    [card_id] = add(ada, make_collection(ada), card).json()
    assert ada.get(f"{URL}/{card_id}/price").json()["status"] == "automatic"
    collect.collect(get_redis())

    def link() -> Any:
        return ada.get(f"{URL}/{card_id}/graded-sales").json()["result"]

    assert (link()["status"], link()["entry"]["external_id"]) == ("automatic", "21")

    # A person says otherwise, and that stays.
    response = ada.put(f"{URL}/{card_id}/graded-sales", json={"external_id": None})
    assert response.status_code == 200
    collect.link_owned_promos("assetra")
    assert link()["status"] == "none"


def test_an_entry_of_another_card_is_taken_back_everywhere(
    promos: Source,
    ada: TestClient,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    settings.graded_sales = "assetra"
    fest = "https://assetra.co/comps/2024-nami-no-016-card-games-fest-23-24-21"
    promos.lists["event"] = [spec("", 21, 400, card_url=fest)]
    card = NAMI | {
        "set_name": "One Piece Promotion Cards",
        "set_code": "OP-PR",
        "detail": "Event Pack Vol. 4",
        "artwork": "Standard",
    }
    [card_id] = add(ada, make_collection(ada), card).json()
    ada.get(f"{URL}/{card_id}/price")
    with monkeypatch.context() as patch:
        # As it was before this was looked at.
        patch.setattr(promotional, "is_contradicted", lambda *_: False)
        collect.collect(get_redis())
    assert len(listed(ada)["items"]) == 2
    link = ada.get(f"{URL}/{card_id}/graded-sales").json()["result"]
    assert link["entry"]["external_id"] == "21"

    asked = len(promos.asked)
    collect.forget_contradicted("assetra")
    [row] = listed(ada)["items"]
    assert row["version"] == "CS 2024 Event Pack, Finalist"
    link = ada.get(f"{URL}/{card_id}/graded-sales").json()["result"]
    assert (link["status"], link["entry"]) == ("new", None)
    assert len(promos.asked) == asked


def test_a_new_pack_is_a_warning(promos: Source, ada: TestClient) -> None:
    promos.released = str(utcnow().date() - timedelta(days=30))
    collect.collect(get_redis())
    assert {row["caution"] for row in listed(ada)["items"]} == {"too_new"}


def test_packs_that_are_left_are_read_the_next_hour(
    promos: Source, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    with monkeypatch.context() as patch:
        # For the names of the sets and one pack.
        patch.setattr(set_lists, "MOST_PAGES", 5)
        patch.setattr(Assetra, "limits", replace(Assetra.limits, for_buying=Allowance(6, 300)))
        patch.setattr(collect, "cards_to_ask", lambda _: [])
        assert collect.collect(get_redis()) == "1 sets, 0 cards"
    assert listed(ada)["progress"]["sets_waiting"] == 1
    assert collect.collect(get_redis()) == "2 sets, 2 cards"
    assert listed(ada)["progress"]["sets_waiting"] == 0


def test_a_pack_that_no_longer_has_a_card(
    promos: Source, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    collect.collect(get_redis())
    promos.lists["event"] = []
    monkeypatch.setattr(collect, "READ_AGAIN", timedelta(0))
    assert collect.collect(get_redis()) == "3 sets, 0 cards"
    [row] = listed(ada)["items"]
    assert row["version"] == "CS 2024 Event Pack, Finalist"


def test_a_pack_that_fails_is_read_again(promos: Source, ada: TestClient) -> None:
    good = promos.lists.pop("event")
    promos.pages = [[{"another": "shape"}]]
    assert collect.collect(get_redis()) == "2 sets, 1 cards"
    promos.lists["event"] = good
    assert collect.collect(get_redis()) == "1 sets, 1 cards"


def test_a_source_that_is_off_or_silent(
    market: Source, ada: TestClient, settings: Settings
) -> None:
    collect.collect(get_redis())
    settings.graded_sales = ""
    assert (listed(ada)["is_on"], listed(ada)["total"]) == (False, 0)
    settings.graded_sales = "assetra"
    collect.purge()
    assert listed(ada)["progress"]["sets"] == 0
    market.pages = [[{"another": "shape"}]]
    with pytest.raises(SourceUnavailableError):
        collect.collect(get_redis())
