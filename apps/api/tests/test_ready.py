"""Copies that have their PSA 10 already. Every offer, sale and card is invented."""

from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying import collect
from gradeorsell.modules.buying.facts import Facts
from gradeorsell.modules.buying.models import MarketOffer
from gradeorsell.modules.buying.ready import Bargain, Known, Offered, bargain_of
from gradeorsell.modules.buying.rules import Price, Sold, Terms, held_against, judge
from gradeorsell.modules.buying.titles import Doubt, Printing, doubts_of
from gradeorsell.modules.buying.titles import doubts_of as doubts
from gradeorsell.modules.graded_sales.source import Month
from gradeorsell.modules.pricing.models import PriceProduct
from test_graded_sales import Source, sold, source  # noqa: F401
from test_lookups import ANSWERS, asked, keys  # noqa: F401
from test_market_intelligence import seen
from test_offers import BALL, KAIDO, LUFFY, MAGIKARP, SEARCH, item, product  # noqa: F401
from test_pricing import publish  # noqa: F401
from test_worth_buying import CARD, COSTS, WANTED, ada, market  # noqa: F401

D = Decimal
TODAY = date(2026, 1, 31)
TERMS = Terms(shipping=D(5), tax_rate=D("0.2"), tax_from=D(75))
SALES = [Sold(TODAY - timedelta(days=days), D(200)) for days in range(1, 11)]
KNOWN = Known(
    ten=Price(D(200), 10, is_sure=True),
    sold=SALES,
    raw=D(50),
    growth=D("0.05"),
    released_on=TODAY - timedelta(days=400),
    resale=D(170),
)


def bargain(price: int, known: Known = KNOWN, doubts: tuple[Doubt, ...] | None = ()) -> Any:
    return bargain_of(Offered(D(price), doubts), known, TERMS, TODAY)


def test_an_offer_is_compared_with_sales_after_all_costs() -> None:
    found = bargain(130)
    assert isinstance(found, Bargain)
    # (130 + 5) x 1.2 against (200 + 5) x 1.2, and a sale that leaves 170.
    assert (found.paid, found.usual, found.if_resold) == (D(162), D(246), D(8))
    assert found.saved == 84
    assert found.warnings == ()
    # Cheaper than others paid, and still no money in selling it again.
    assert bargain(170).if_resold < 0
    assert bargain(195) is None


@pytest.mark.parametrize(
    "known",
    [
        replace(KNOWN, ten=None),
        replace(KNOWN, ten=Price(D(200), 10, is_sure=False)),
        replace(KNOWN, ten=Price(D(200), 4, is_sure=True)),
        # A raw copy costs more, so it is another card.
        replace(KNOWN, raw=D(140)),
    ],
)
def test_without_a_sure_price_nothing_is_recommended(known: Known) -> None:
    assert bargain(130, known) is None


def test_what_is_too_good_or_could_be_another_card_is_left_out() -> None:
    assert bargain(119) is None
    assert bargain(130, doubts=None) is None
    assert bargain(130, doubts=("version",)) is None
    assert bargain(130, doubts=("language",)).warnings == ("language",)


def test_what_speaks_against_the_usual_price_is_said() -> None:
    fell = [replace(sale, amount=D(150)) for sale in SALES[:5]] + SALES[5:]
    known = replace(KNOWN, sold=fell, growth=D("0.3"), released_on=TODAY - timedelta(days=30))
    assert bargain(130, known).warnings == ("falling", "flood", "too_new")


def test_what_a_ten_costs_by_grading_until_there_is_one() -> None:
    offer = judge(CARD, COSTS, lambda _: D(0), WANTED, TODAY)
    assert offer is not None
    assert offer.own_ten is not None
    # 30 of 100 copies get it. All of them are paid, and 70 are sold as they are.
    others = offer.odds.nine * (offer.if_nine + offer.paid)
    others += offer.odds.lower * (offer.if_lower + offer.paid)
    assert abs(offer.own_ten - (offer.paid - others) / offer.odds.ten) < D("0.0001")
    assert offer.resale == 270
    assert offer.most_ready == 270


@pytest.mark.parametrize(
    ("title", "printing", "expected"),
    [
        ("2025 One Piece OP13 Monkey D. Luffy Alternate Art #118 PSA 10 GEM MINT", LUFFY, ()),
        ("PSA GEM MINT 10 Monkey.D.Luffy OP13-118 parallel", LUFFY, ()),
        # The grade is in a field of its own at some shops.
        ("2025 One Piece Carrying On His Will Alt Art Monkey D. Luffy #118", LUFFY, ()),
        ("Monkey D Luffy OP13 Alternate Art #118 PSA 9", LUFFY, None),
        ("Monkey D Luffy OP13 Alternate Art #118 BGS 10", LUFFY, None),
        ("Monkey D Luffy OP13 Alternate Art #119 PSA 10", LUFFY, ("number",)),
        ("Monkey D Luffy OP13 #118 PSA 10", LUFFY, ("version",)),
        ("Monkey D Luffy OP13 Manga Alt Art #118 PSA 10", LUFFY, None),
        ("Monkey D Luffy OP13 Alt Art #118 Japanese PSA 10", LUFFY, None),
        ("Kaido PRB01 Alternate Art #44 PSA 10", KAIDO, ()),
        ("Kaido OP04 Alternate Art #44 PSA 10", KAIDO, ("set",)),
        ("2023 Pokemon Paldea Evolved Magikarp #203 PSA 10", MAGIKARP, ()),
        ("2023 Pokemon Paldea Evolved Magikarp 203/193 PSA 10", MAGIKARP, ()),
        ("2023 Pokemon Paldea Evolved Magikarp 103/193 PSA 10", MAGIKARP, None),
    ],
)
def test_titles_of_graded_copies(
    title: str, printing: Printing, expected: tuple[Doubt, ...] | None
) -> None:
    assert doubts_of(title, printing, is_ten=True) == expected


def test_a_raw_card_is_no_ten() -> None:
    assert doubts("Monkey D Luffy OP13-118 alt art PSA 10", LUFFY) is None
    assert BALL.finish


def for_sale(price: float, **change: Any) -> dict[str, Any]:
    """An offer of the parallel Nami, which a PSA 10 sells for 400."""
    return {
        "listing_id": int(price * 100) + len(change),
        "title": "2022 One Piece Romance Dawn Nami Alternate Art #016 PSA 10",
        "grade": "PSA 10",
        "price_type": "asking_price",
        "price_with_premium_usd": price,
        "last_checked_at": utcnow().isoformat(),
        "marketplace": "Fanatics Collect",
        "whole_lot": False,
        "warnings": [],
        "card_url": "https://assetra.co/comps/nami-op-alt-art-8",
        "listing_url": f"https://example.com/{price}",
    } | change


@pytest.fixture
def offered(market: Source) -> Source:  # noqa: F811
    market.for_sale = [
        for_sale(300),
        for_sale(320),
        # None of these is recommended, for one reason each.
        for_sale(390),
        for_sale(100),
        for_sale(290, title="Nami Romance Dawn #016 PSA 10"),
        for_sale(291, last_checked_at=(utcnow() - timedelta(days=4)).isoformat()),
    ]
    # The first round only finds out which printings there are.
    collect.collect(get_redis())
    return market


def stored() -> int:
    with session_scope() as session:
        return session.scalar(select(func.count()).select_from(MarketOffer)) or 0


def test_a_cheap_ten_is_shown_with_what_it_costs(
    offered: Source,
    ada: TestClient,  # noqa: F811
) -> None:
    collect.collect(get_redis())
    found = seen(ada)["ready"]
    [row] = found["offers"]
    assert (row["price"], row["marketplace"]) == ("300", "Fanatics Collect")
    assert row["printing"]["version"] == "Parallel"
    # 18% on an order above $75: (300 + 20) x 1.18.
    assert D(row["paid"]) == D("377.6")
    assert D(row["saved"]) == 118
    assert D(row["if_resold"]) < 0
    assert D(row["graded"]["most_ready"]) < 300
    assert D(row["graded"]["own_ten"]) > 0
    assert row["warnings"] == []
    assert (found["seen"], found["waiting"]) == (5, 0)
    # More than the budget, or another market.
    assert seen(ada, budget="370")["ready"]["offers"] == []
    assert seen(ada, game="pokemon")["ready"]["seen"] == 0


@pytest.mark.parametrize(
    "change",
    [
        {"whole_lot": True},
        {"warnings": ["Not rechecked for 9 days, may no longer be available"]},
        {"grade": "PSA 9"},
        {"price_type": "current_bid"},
        {"listing_url": "http://example.com/1"},
        {"card_url": None},
        {"card_url": "https://assetra.co/comps/another-card-999"},
    ],
)
def test_only_a_known_card_at_a_fixed_price_is_kept(
    market: Source,  # noqa: F811
    change: dict[str, Any],
) -> None:
    collect.collect(get_redis())
    market.for_sale = [for_sale(300, **change)]
    collect.collect(get_redis())
    assert stored() == 0


def test_what_is_sold_is_forgotten_and_a_silent_source_changes_nothing(offered: Source) -> None:
    redis = get_redis()

    def again() -> None:
        redis.delete("gos:market-offers:assetra:one-piece:en")
        collect.collect(redis)

    again()
    assert stored() == len(offered.for_sale)
    lives = sum(request.url.params.get("type") == "live" for request in offered.asked)
    collect.collect(redis)
    assert lives == sum(request.url.params.get("type") == "live" for request in offered.asked)
    offered.for_sale = [{"another": "shape"}]
    again()
    assert stored() == 6
    offered.for_sale = []
    again()
    assert stored() == 0


def test_an_offer_can_move_to_a_printing_in_another_language(
    offered: Source,
    ada: TestClient,  # noqa: F811
) -> None:
    redis = get_redis()
    collect.collect(redis)
    # The rows are left from a round that found the same offers on Japanese printings.
    with session_scope() as session:
        known = session.scalars(select(MarketOffer.product_id).distinct()).one()
        ours = session.get_one(PriceProduct, known)
        other = session.scalars(select(PriceProduct).where(PriceProduct.id != known)).first()
        assert other is not None
        session.execute(update(MarketOffer).values(product_id=other.id))
        assert ours.language == "en"
        other.language = "ja"
    redis.delete("gos:market-offers:assetra:one-piece:en")
    collect.collect(redis)
    with session_scope() as session:
        assert session.scalars(select(MarketOffer.product_id).distinct()).one() == known
    assert stored() == len(offered.for_sale)


def test_offers_at_ebay_can_be_asked_for_with_the_grade(
    keys: Settings,  # noqa: F811
    asked: list[httpx2.Request],  # noqa: F811
    product: str,  # noqa: F811
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    items = [
        item("Nami OP01-016 parallel PSA 10", "390.00", conditionId="2750"),
        item("Nami OP01-016 parallel", "19.00"),
        item("Nami OP01-016 parallel PSA 9", "90.00", conditionId="2750"),
        item("Nami OP01-016 parallel PSA 10", "120.00", conditionId="2750"),
    ]
    monkeypatch.setitem(ANSWERS, SEARCH, {"itemSummaries": items})
    answer = ada.get(f"/api/v1/worth-buying/{product}/offers", params={"grade": "10"}).json()
    assert [(row["amount"], row["doubts"]) for row in answer] == [("390", []), ("120", ["cheap"])]
    params = asked[-1].url.params
    assert params["q"].startswith("OP01-016 PSA 10")
    assert "price:[100.00..4000.00]" in params["filter"]


def test_below_75_dollars_the_source_sees_too_little_to_call_anything_cheap() -> None:
    months = [D(60), D(60), D(60)]
    assert held_against(Price(D(75), 10, is_sure=True), months, 3) == Price(D(75), 10, is_sure=True)
    assert held_against(Price(D(74), 10, is_sure=True), months, 3) == Price(
        D(74), 10, is_sure=False
    )


def test_six_sales_at_a_made_up_price_are_held_against_the_months_before() -> None:
    months = (Month("2025-11", D(100), 8), Month("2025-12", D(104), 9), Month("2026-01", D(200), 6))
    pushed = [Sold(TODAY - timedelta(days=day), D(200)) for day in range(6)]
    facts = Facts({"10": pushed}, {}, months, None, None)
    price = facts.price_of_ten(TODAY)
    assert price is not None
    assert (price.value, price.is_sure) == (D(200), False)
    # As before, when the months say the same.
    calm = replace(facts, months=(Month("2025-12", D(190), 9),))
    assert calm.price_of_ten(TODAY) == Price(D(200), 6, is_sure=True)
    # Two sales in all these months say nothing, so nothing speaks for the price. R4-04, R5-04
    # Only the last one speaks against it, which no second source can undo.
    for value, sales, is_sure, is_doubted in (
        (190, 2, False, False),
        (190, 3, True, False),
        (100, 3, False, True),
    ):
        few = replace(facts, months=(Month("2025-12", D(value), sales),))
        assert few.price_of_ten(TODAY) == Price(D(200), 6, is_sure, is_doubted)
    # The month that runs is no past.
    running = (Month("2026-01", D(200), 9),)
    for new in (replace(facts, months=()), replace(facts, months=running)):
        assert new.price_of_ten(TODAY) == Price(D(200), 6, is_sure=False)


def test_a_card_that_sells_all_day_long_can_have_a_sure_price() -> None:
    """R5-03: the source names ten sales, and of such a card these are always of a day or two."""
    today = [Sold(TODAY, D(200))] * 7 + [Sold(TODAY - timedelta(days=1), D(200))] * 3
    facts = Facts({"10": today, "9": today}, {}, (Month("2025-12", D(190), 400),), None, None)
    for counted, is_sure in ((0, False), (359, False), (360, True), (1494, True)):
        busy = replace(facts, quarter={"10": counted, "9": counted})
        expected = Price(D(200), 10, is_sure, is_doubted=not is_sure)
        assert busy.price_of_ten(TODAY) == expected
        assert busy.price_of_nine(TODAY) == expected
    # The sales of another grade say nothing about this one.
    expected = Price(D(200), 10, is_sure=False, is_doubted=True)
    assert replace(facts, quarter={"9": 1494}).price_of_ten(TODAY) == expected
    assert replace(facts, quarter={"10": 1494}).price_of_nine(TODAY) == expected
    # A price that was pushed is still held against the months before.
    pushed = replace(facts, quarter={"10": 1494}, months=(Month("2025-12", D(150), 400),))
    assert pushed.price_of_ten(TODAY) == expected


def test_an_offer_has_to_be_cheaper_by_itself_and_not_only_by_the_tax() -> None:
    known = replace(
        KNOWN, ten=Price(D(75), 10, is_sure=True), raw=D(20), sold=[Sold(TODAY, D(75))] * 10
    )
    # (70 + 5) without tax against (75 + 5) x 1.2.
    assert bargain(70, known) is None
    assert bargain(67, known) is not None


def test_what_one_of_the_last_buyers_paid_is_no_bargain() -> None:
    """LF-06 and R5-02: an ordinary sale is as low now and then."""
    amounts = [130, 150, 190, 200, 200, 200, 205, 210, 210, 220]
    sales = [Sold(TODAY - timedelta(days=day), D(amount)) for day, amount in enumerate(amounts)]
    assert bargain(129, replace(KNOWN, sold=sales)) is not None
    assert bargain(130, replace(KNOWN, sold=sales)) is None
    assert bargain(149, replace(KNOWN, sold=sales)) is None


@pytest.mark.parametrize(
    "words",
    [
        "PSA 10 candidate raw",
        "not PSA 10",
        "PSA 10 case only",
        "PSA 10 label only",
        "mystery pack PSA 10",
        "facsimile PSA 10",
        "PSA 10 worthy",
        "possible PSA 10",
        "like PSA 10",
        "ungraded PSA 10?",
        "PSA 10 (OC)",
        "PSA 10 read description",
        "PSA 10 pre-order",
        "slab guard for PSA 10",
        "PSA 10 break spot",
        "PSA 10 art print",
        "PSA 10 tribute",
        "magnet PSA 10",
        "AI art PSA 10",
    ],
)
def test_a_title_that_denies_the_grade_is_no_ten(words: str) -> None:
    assert doubts_of(f"Luffy OP13-118 Alternate Art {words}", LUFFY, is_ten=True) is None
    assert doubts_of("Luffy OP13-118 Alternate Art PSA 10", LUFFY, is_ten=True) == ()
    assert doubts_of("Luffy OP13-118 Alt Art Print PSA 10", LUFFY, is_ten=True) == ()
