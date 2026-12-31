"""The daily ranking and what a budget can buy, with an invented market."""

from collections.abc import Iterator
from dataclasses import replace
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Delete, Engine, Update, delete, func, select, text, update
from sqlalchemy.exc import IntegrityError

from conftest import Register
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying.collect import collect
from gradeorsell.modules.buying.models import MarketCard
from gradeorsell.modules.intelligence import ranking, service
from gradeorsell.modules.intelligence.models import MarketRanking, MarketRecord, MarketSignal
from gradeorsell.modules.market_sales.checking import Checked
from gradeorsell.modules.market_sales.service import keep
from gradeorsell.modules.market_sales.source import Transaction
from gradeorsell.modules.pricing.history import moved_on, weekly_offers
from gradeorsell.modules.pricing.models import PriceOffer, PriceProduct, PriceSnapshot
from gradeorsell.worker.app import rank_the_market
from test_graded_sales import Source, source  # noqa: F401
from test_pricing import PLAIN, Sync, publish, usd  # noqa: F401
from test_worth_buying import market as to_grade  # noqa: F401

NAMES = ("Nami", "Zoro", "Luffy", "Robin", "Sanji", "Law", "Ace", "Shanks", "Yamato", "Kid")
SETS = 6


@pytest.fixture
def market(
    publish: Sync,  # noqa: F811
    owner_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[None]:
    """Sixty old cards. Those of the first characters rose, and cost less than cards like them."""
    monkeypatch.setattr(service, "IS_PAUSED", False)
    released = utcnow().date() - timedelta(days=700)
    publish(
        *(
            replace(
                PLAIN,
                external_id=f"{row}{column}:Foil",
                name=f"{name} ({row}{column:02})",
                number=f"OP0{column + 1}-0{row}0",
                set_name=f"Set {column}",
                set_code=f"OP0{column + 1}",
                rarity="Super Rare",
                finish="Foil",
                quote=replace(usd(str(30 + row + column)), low=Decimal(29 + row + column)),
                released_on=released,
            )
            for row, name in enumerate(NAMES)
            for column in range(SETS)
        )
    )
    now = utcnow()
    with session_scope() as session:
        for product in session.scalars(select(PriceProduct)):
            assert product.amount is not None
            before = product.amount / (Decimal("1.19") - Decimal(product.amount % 10) / 50)
            session.add_all(
                PriceSnapshot(
                    product_id=product.id,
                    observed_at=now - timedelta(days=days),
                    amount=before,
                    currency="USD",
                )
                for days in (400, 100, 31, 8)
            )
    yield
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE market_signals, market_records, market_rankings"))
        connection.execute(text("TRUNCATE price_offers, market_sales, graded_medians"))


@pytest.fixture
def ada(register: Register) -> TestClient:
    return register("ada@example.com")


def ranked(now: datetime | None = None) -> str:
    with session_scope() as session:
        return ranking.refresh(session, get_settings(), now or utcnow())


def seen(browser: TestClient, **query: str) -> Any:
    response = browser.get("/api/v1/market-intelligence", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_before_the_first_ranking_nothing_is_recommended(market: None, ada: TestClient) -> None:
    found = seen(ada)
    assert (found["is_on"], found["ranked_on"]) == (True, None)
    assert found["chosen"] == found["opportunities"] == found["markets"] == []
    assert found["basket"]["left"] == found["budget"] == "500"


def test_a_budget_buys_whole_cards_with_all_costs(market: None, ada: TestClient) -> None:
    assert ranked() == "60 cards ranked"
    found = seen(ada, budget="200", risk="aggressive")
    [state] = found["markets"]
    assert (state["game"], state["language"], state["ranked"]) == ("one-piece", "en", 60)
    basket = found["basket"]
    assert found["chosen"]
    assert Decimal(basket["cost"]) + Decimal(basket["left"]) == 200
    assert sum(Decimal(card["cost"]) for card in found["chosen"]) == Decimal(basket["cost"])
    characters = [card["character"] for card in found["chosen"]]
    assert max(characters.count(name) for name in characters) <= 2
    best = found["opportunities"][0]
    # Shipping of a single card is part of what it costs.
    assert Decimal(best["cost"]) == Decimal(best["pay"]) + 5
    assert float(best["score"]) >= 80
    assert set(best["parts"]) == {"offers", "breadth", "character", "comparables"}
    assert Decimal(best["net"]["low"]) < 0 < Decimal(best["net"]["middle"])
    assert best["graded"] is None
    assert len(best["history"]) >= 2


def test_a_pause_withdraws_the_advice_and_nothing_else(
    market: None, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ranked()
    before = seen(ada, budget="5000")
    monkeypatch.setattr(service, "IS_PAUSED", True)
    found = seen(ada, budget="5000")
    assert before["chosen"]
    assert before["opportunities"]
    assert (before["is_paused"], found["is_paused"]) == (False, True)
    assert (found["chosen"], found["opportunities"], found["fitting"]) == ([], [], 0)
    assert found["basket"]["left"] == "5000"
    assert found["markets"][0]["worth"] == 0
    for same in ("ranked_on", "week", "month", "fallen", "grading", "ready", "records"):
        assert found[same] == before[same]


def test_money_is_kept_when_nothing_fits(market: None, ada: TestClient) -> None:
    ranked()
    small = seen(ada, budget="20")
    assert (small["chosen"], small["opportunities"], small["fitting"]) == ([], [], 0)
    assert small["basket"]["left"] == "20"
    # Over a quarter, costs were more than such cards brought.
    assert seen(ada, weeks="13", budget="5000")["chosen"] == []


def test_cards_that_mislead_are_ranked_and_never_chosen(market: None, ada: TestClient) -> None:
    ranked()
    before = {card["printing"]["id"] for card in seen(ada, budget="5000")["opportunities"]}
    assert before
    with session_scope() as session:
        first, second, third, *others = before
        for product, times in ((second, 2), (third, None)):
            session.execute(
                update(PriceProduct)
                .where(PriceProduct.id == product)
                .values(low=PriceProduct.amount * times if times else None)
            )
        session.execute(
            update(MarketSignal).where(MarketSignal.product_id == first).values(jumped=True)
        )
        fell = others.pop()
        session.get_one(MarketSignal, fell).facts = {
            **session.get_one(MarketSignal, fell).facts,
            "fell": True,
        }
        session.execute(
            update(PriceProduct)
            .where(PriceProduct.id.in_(others))
            .values(sold=PriceProduct.amount / 3)
        )
    found = seen(ada, budget="5000")
    assert before.isdisjoint(card["printing"]["id"] for card in found["opportunities"])
    assert found["markets"][0]["ranked"] == 60


def test_the_amounts_are_in_the_currency_of_the_user(
    market: None, ada: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    ranked()
    dollars = seen(ada, budget="200")
    monkeypatch.setattr("gradeorsell.modules.buying.service.dollar_rate", lambda *_: Decimal(2))
    doubled = seen(ada, budget="400")
    assert [card["printing"] for card in doubled["chosen"]] == [
        card["printing"] for card in dollars["chosen"]
    ]
    assert Decimal(doubled["basket"]["cost"]) == 2 * Decimal(dollars["basket"]["cost"])


def records_become(engine: Engine, changes: str) -> None:
    """As if time had passed. Only the owner of the table can do it, by lifting the guard."""
    with engine.begin() as connection:
        connection.execute(text("ALTER TABLE market_records DISABLE TRIGGER never_changed"))
        connection.execute(text(changes))
        connection.execute(text("ALTER TABLE market_records ENABLE TRIGGER never_changed"))


def test_the_first_ranking_of_a_month_is_kept_and_judged_later(
    market: None, ada: TestClient, owner_engine: Engine
) -> None:
    now = utcnow()
    ranked(now)
    ranked(now)
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(MarketRecord)) == 60
    # As if it was made two months ago, and all prices doubled since.
    records_become(
        owner_engine, "UPDATE market_records SET ranked_on = ranked_on - 60, price = price / 2"
    )
    [record] = seen(ada)["records"]
    assert (record["cards"], record["high"], record["all"]) == (60, "1", "1")
    records_become(owner_engine, "DELETE FROM market_records")
    ranked(now)
    assert seen(ada)["records"] == []


@pytest.mark.parametrize("change", [update(MarketRecord).values(price=1), delete(MarketRecord)])
def test_a_record_cannot_be_changed_by_the_application(
    market: None, change: Update | Delete
) -> None:
    """SA-08: 60 rows could be."""
    ranked()
    with pytest.raises(IntegrityError, match="never changed"), session_scope() as session:
        session.execute(change)
    # A product that is removed on purpose takes its record along.
    with session_scope() as session:
        gone = session.scalars(select(MarketRecord.product_id).limit(1)).one()
        session.execute(delete(PriceProduct).where(PriceProduct.id == gone))
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(MarketRecord)) == 59


def left_out_now() -> tuple[int, dict[str, int]]:
    with session_scope() as session:
        row = session.scalars(select(MarketRanking).where(MarketRanking.considered > 0)).one()
        return row.ranked, row.left_out


def test_old_prices_are_not_ranked_under_todays_date(market: None, ada: TestClient) -> None:
    """AR-01, AR-06 and AR-09."""
    now = utcnow()
    with session_scope() as session:
        gone = session.scalars(select(PriceProduct.id).limit(5)).all()
        session.execute(
            update(PriceProduct)
            .where(PriceProduct.id.in_(gone))
            .values(seen_at=now - timedelta(days=5))
        )
    assert ranked(now) == "55 cards ranked"
    assert left_out_now() == (55, {"stale": 5})
    with session_scope() as session:
        session.execute(update(PriceProduct).values(seen_at=now - timedelta(days=30)))
    assert ranked(now) == "0 cards ranked"
    assert left_out_now() == (0, {"stale": 60})
    found = seen(ada, budget="5000")
    assert (found["ranked_on"], found["chosen"], found["opportunities"]) == (None, [], [])


def test_old_prices_make_no_record_of_a_month(market: None) -> None:
    with session_scope() as session:
        session.execute(update(PriceProduct).values(seen_at=utcnow() - timedelta(days=30)))
    ranked()
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(MarketRecord)) == 0
        session.execute(update(PriceProduct).values(seen_at=utcnow()))
    ranked()
    with session_scope() as session:
        assert session.scalar(select(func.count()).select_from(MarketRecord)) == 60


def test_a_source_that_is_off_takes_its_ranking_along(
    market: None, ada: TestClient, settings: Settings
) -> None:
    """AR-08"""
    ranked()
    settings.price_providers = ""
    assert ranked() == "no source is on"
    found = seen(ada, budget="5000")
    assert (found["is_on"], found["ranked_on"], found["markets"]) == (False, None, [])


def test_the_offers_of_a_week_are_kept_once(market: None) -> None:
    now = utcnow()
    ranked(now)
    with session_scope() as session:
        product = session.scalars(select(PriceProduct).limit(1)).one()
        first, product.low = product.low, Decimal("0.01")
        key = product.id
    ranked(now)
    with session_scope() as session:
        assert session.scalars(
            select(PriceOffer.low).where(PriceOffer.product_id == key)
        ).all() == [first]
    for weeks in (1, 2, 3, 4, 60):
        ranked(now + timedelta(weeks=weeks))
    with session_scope() as session:
        product = session.get_one(PriceProduct, key)
        found = weekly_offers(session, [product], (now + timedelta(weeks=60)).date(), 4)
        assert found == {}  # Nothing fresh was seen, so nothing was written down as today's.
        assert session.scalar(select(func.count()).select_from(PriceOffer)) == 0


def test_a_price_has_a_day_since_when_it_stands(market: None) -> None:
    now = utcnow()
    with session_scope() as session:
        one, two, three = session.scalars(select(PriceProduct).limit(3))
        # The first moved and came back, the second never moved, the third has no history.
        for item in (one, two, three):
            session.execute(delete(PriceSnapshot).where(PriceSnapshot.product_id == item.id))
        assert one.amount is not None
        session.add_all(
            PriceSnapshot(
                product_id=key,
                observed_at=now - timedelta(days=days),
                amount=amount,
                currency="USD",
            )
            for key, days, amount in (
                (one.id, 90, one.amount),
                (one.id, 50, one.amount + 1),
                (one.id, 20, one.amount),
                (one.id, 10, one.amount),
                (two.id, 200, two.amount),
                (two.id, 10, two.amount),
            )
        )
        session.flush()
        assert moved_on(session, [one, two, three]) == {
            one.id: (now - timedelta(days=20)).date(),
            two.id: (now - timedelta(days=200)).date(),
        }


def test_new_cards_and_cards_without_a_price_are_left_out(market: None) -> None:
    with session_scope() as session:
        one, two = session.scalars(select(PriceProduct).limit(2))
        one.released_on = utcnow().date() - timedelta(days=90)
        two.amount = None
    assert ranked() == "58 cards ranked"


def test_a_card_is_as_old_as_its_stored_prices_say(market: None) -> None:
    """Asked for by the retest of TC-02: `rank` knew the rule, and nothing checked that the first
    price reaches it."""
    with session_scope() as session:
        young, unknown = session.scalars(select(PriceProduct).limit(2))
        for item in (young, unknown):
            assert item.released_on is not None
            assert item.released_on < utcnow().date() - timedelta(days=365)
        # A promo in a list of 2022 that was first sold this summer.
        session.execute(
            delete(PriceSnapshot).where(
                PriceSnapshot.product_id == young.id,
                PriceSnapshot.observed_at < utcnow() - timedelta(days=200),
            )
        )
        session.execute(delete(PriceSnapshot).where(PriceSnapshot.product_id == unknown.id))
        gone = {young.id, unknown.id}
    assert ranked() == "58 cards ranked"
    assert left_out_now()[1] == {"young": 2}
    with session_scope() as session:
        assert not gone & set(session.scalars(select(MarketSignal.product_id)))


def one_card(change: str) -> tuple[Any, Any, dict[str, int]]:
    """The signal of a card before and after a change of what is stored, and who is left out."""
    with session_scope() as session:
        key = session.scalars(select(PriceProduct.id).order_by(PriceProduct.external_id)).first()

    def signal() -> tuple[Any, Any] | None:
        ranked()
        with session_scope() as session:
            row = session.get(MarketSignal, key)
            return (row.score, row.facts) if row else None

    before = signal()
    with session_scope() as session:
        for part in change.split("; "):
            session.execute(text(part), {"key": key})
    return before, signal(), left_out_now()[1]


SNAPSHOTS = "UPDATE price_snapshots SET {} WHERE product_id = :key"
PRODUCT = "UPDATE price_products SET {} WHERE id = :key"
OLD = "released_on = '2016-12-31'"
# Five sales of this week that a source reported one by one.
SALES = """INSERT INTO market_sales (provider, external_id, product_id, marketplace, listing_id,
    url, title, sold_on, price, currency, condition, sale_format, record, retrieved_at)
    SELECT 'pokeinvest', day, id, 'TCGplayer', '', '', '', current_date - day, {}, 'USD',
    'near_mint', 'unknown', '{{}}', now()
    FROM price_products, generate_series(0, 4) AS day WHERE id = :key"""
# The middle of twenty sales that nobody can see, at half the price.
MIDDLE = """INSERT INTO graded_medians (provider, product_id, ungraded, currency, seen_at)
    SELECT 'oneprice', split_part(external_id, ':', 1),
    jsonb_build_object('value', amount / 2, 'sales', 20, 'days', 30), 'USD', now()
    FROM price_products WHERE id = :key"""
MIXED = "UPDATE graded_medians SET mixes_prints = true"
IN_EUROS = "UPDATE graded_medians SET currency = 'EUR'"
FEW = "DELETE FROM market_sales WHERE external_id::int >= {}"


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        (PRODUCT.format("seen_at = now() - interval '4 days'"), "stale"),
        (PRODUCT.format("currency = 'JPY'"), "currency"),
        # It has stood at the price of today since the oldest day that we know.
        (
            SNAPSHOTS.format("amount = (SELECT amount FROM price_products WHERE id = :key)"),
            "standing",
        ),
        (PRODUCT.format(OLD), "unconfirmed"),
        (SALES.format("amount / 2"), "contradicted"),
        (MIDDLE, "contradicted"),
        # The sales are of two prints, so they contradict nothing. MD-03
        (f"{MIDDLE}; {MIXED}", None),
        # R3-05: three sales are too few for a value, and enough to doubt a price.
        (f"{SALES.format('amount / 2')}; {FEW.format(3)}", "contradicted"),
        (f"{SALES.format('amount / 2')}; {FEW.format(2)}", None),
        (f"{SALES.format('amount')}; {FEW.format(3)}", None),
        (f"{MIDDLE}; {IN_EUROS}", None),
        # A second source that agrees is enough for an old set.
        (f"{SALES.format('amount')}; {PRODUCT.format(OLD)}", None),
        (PRODUCT.format("low = NULL"), "no_offer"),
        (PRODUCT.format("rarity = 'Unconfirmed'"), "unnamed_rarity"),
    ],
)
def test_each_reason_reaches_the_ranking(
    market: None, settings: Settings, change: str, reason: str | None
) -> None:
    """R2-02: what is known about a price could get lost between the tables and the rules."""
    settings.graded_sales = "oneprice"
    before, after, left = one_card(change)
    assert before
    assert (after is None) == (reason is not None)
    assert left == ({reason: 1} if reason else {})


def test_the_ranked_cards_are_confirmed_first_and_then_the_dearest(
    market: None, settings: Settings
) -> None:
    ranked()
    with session_scope() as session:
        some = session.scalars(
            select(PriceProduct).order_by(PriceProduct.external_id).limit(4)
        ).all()
        # Out of the ranking: one is the dearest of all, one the next, and two cost too little.
        for product, amount in zip(some, (900, 800, 19, 18), strict=True):
            product.amount = Decimal(amount)
            session.execute(delete(MarketSignal).where(MarketSignal.product_id == product.id))
        session.flush()
        by_score = session.scalars(
            select(MarketSignal.product_id).order_by(
                MarketSignal.score.desc(), MarketSignal.product_id
            )
        ).all()
        assert len(by_score) == 56
        wanted = [*by_score, some[0].id, some[1].id]
        assert ranking.to_confirm(session, settings) == wanted
        session.rollback()


def test_the_weekly_offers_reach_the_score(market: None) -> None:
    """R2-02 and MM-01: four times the offer of today would do as well for the other tests."""
    now = utcnow()
    with session_scope() as session:
        product = session.scalars(select(PriceProduct).order_by(PriceProduct.external_id)).first()
        assert product
        assert product.low is not None
        key, low, price = product.id, product.low, product.amount
        assert price
    ranked(now)

    def offers(*weeks: Decimal) -> float:
        monday = now.date() - timedelta(days=now.weekday())
        with session_scope() as session:
            session.execute(delete(PriceOffer))
            session.add_all(
                PriceOffer(product_id=item, week=monday - timedelta(weeks=back), low=amount)
                for item, amount in session.execute(select(PriceProduct.id, PriceProduct.low))
                for back in (0, 1, 2, 3)
                if item != key
            )
            session.add_all(
                PriceOffer(product_id=key, week=monday - timedelta(weeks=back), low=amount)
                for back, amount in enumerate(weeks)
            )
        ranked(now)
        with session_scope() as session:
            return float(session.get_one(MarketSignal, key).facts["parts"]["offers"])

    usual = offers(low, low, low, low)
    # The cheapest copy was bought this week.
    assert offers(low * 2, low, low, low) == usual
    assert offers(low, price, price, price) > usual


def test_each_market_keeps_its_own_first_ranking_of_a_month(market: None) -> None:
    """R2-02 and AR-06: the prices of one market can come days after those of another."""
    late = PriceProduct.external_id.like("0%")
    with session_scope() as session:
        session.execute(update(PriceProduct).where(late).values(game_slug="pokemon", language="ja"))
        session.execute(
            update(PriceProduct).where(late).values(seen_at=utcnow() - timedelta(days=5))
        )
    ranked()

    def kept() -> dict[str, int]:
        with session_scope() as session:
            rows = session.execute(
                select(PriceProduct.language, func.count())
                .join(MarketRecord, MarketRecord.product_id == PriceProduct.id)
                .group_by(PriceProduct.language)
            )
            return {row.language: row[1] for row in rows}

    assert kept() == {"en": 54}
    with session_scope() as session:
        session.execute(update(PriceProduct).values(seen_at=utcnow()))
    ranked()
    assert kept() == {"en": 54, "ja": 6}


def test_the_worker_ranks_again_when_a_source_is_back(
    market: None, ada: TestClient, settings: Settings
) -> None:
    """R2-05: the prices were the same, so the ranking stayed empty until the next day."""
    on = settings.price_providers
    rank_the_market()
    settings.price_providers = ""
    rank_the_market()
    settings.price_providers = on
    rank_the_market()
    assert seen(ada)["ranked_on"] == date.isoformat(utcnow().date())


def test_the_worker_ranks_once_for_each_part_of_a_day(market: None, ada: TestClient) -> None:
    rank_the_market()
    assert seen(ada)["ranked_on"] == date.isoformat(utcnow().date())
    with session_scope() as session:
        session.execute(delete(MarketSignal))
    rank_the_market()
    assert seen(ada)["ranked_on"] is None


@pytest.mark.parametrize("query", ["budget=0", "budget=-5", "risk=wild", "weeks=4", "budget=x"])
def test_unusual_questions_are_refused(ada: TestClient, query: str) -> None:
    assert ada.get(f"/api/v1/market-intelligence?{query}").status_code == 422


def test_it_needs_a_sign_in(client: TestClient) -> None:
    assert client.get("/api/v1/market-intelligence").status_code == 401


def test_cards_to_grade_need_a_sure_price_and_an_average_that_pays(
    to_grade: Source,  # noqa: F811
    ada: TestClient,
) -> None:
    collect(get_redis())
    [row] = seen(ada)["grading"]
    assert row["graded"]["caution"] is None
    assert Decimal(row["graded"]["average"]) > 0
    assert Decimal(row["graded"]["if_lower"]) < 0
    # The copy costs less than that, and its grading does not.
    assert seen(ada, budget="30")["grading"] == []
    to_grade.sales["10"] = to_grade.sales["10"][:3]
    with session_scope() as session:
        session.execute(update(MarketCard).values(checked_at=None))
    collect(get_redis())
    assert seen(ada)["grading"] == []


def test_what_was_paid_confirms_a_price_or_denies_it(market: None, owner_engine: Engine) -> None:
    today = utcnow().date()

    def sold(product: PriceProduct, part: str) -> list[Checked[UUID]]:
        assert product.amount is not None
        price = product.amount * Decimal(part)
        return [
            Checked(
                Transaction(
                    external_id=f"{product.external_id}-{n}",
                    marketplace="TCGplayer",
                    sold_on=today - timedelta(days=n),
                    price=price,
                    currency="USD",
                    title="",
                    condition="near_mint",
                ),
                product.id,
                None,
            )
            for n in range(5)
        ]

    with session_scope() as session:
        session.execute(update(PriceProduct).values(released_on=date(2012, 1, 1)))
        one, other = session.scalars(select(PriceProduct).order_by(PriceProduct.name)).all()[:2]
        keep(session, "pokeinvest", [*sold(one, "0.9"), *sold(other, "0.5")], utcnow())
        confirmed = one.id
    assert ranked() == "1 cards ranked"
    assert left_out_now() == (1, {"unconfirmed": 58, "contradicted": 1})
    with session_scope() as session:
        assert session.scalars(select(MarketSignal.product_id)).all() == [confirmed]
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE market_sales"))
