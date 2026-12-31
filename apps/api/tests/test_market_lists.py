"""Rules of the lists that the audit could break without any test noticing (SA-01)."""

from dataclasses import replace
from datetime import timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, select, update

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.core.redis import get_redis
from gradeorsell.modules.buying.collect import collect
from gradeorsell.modules.intelligence import registry, service, shadow_trading
from gradeorsell.modules.intelligence.assessment import assess
from gradeorsell.modules.intelligence.models import MarketHeat, MarketSignal
from gradeorsell.modules.market_sales.models import MarketSale
from gradeorsell.modules.market_sales.service import keep
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from test_currencies import forget_rates, set_rates  # noqa: F401
from test_graded_sales import Source, source  # noqa: F401
from test_graded_sales import sold as sold_ten
from test_market_intelligence import (  # noqa: F401
    ada,
    evidence,
    market,
    ranked,
    records_become,
    seen,
    sell,
    sold,
)
from test_pricing import publish  # noqa: F401
from test_worth_buying import market as to_grade  # noqa: F401


def past(cards: Any, changes: dict[int, str]) -> None:
    """What these cards cost so many days ago, as a part of today's price."""
    with session_scope() as session:
        for product in session.scalars(select(PriceProduct).where(cards)):
            assert product.amount is not None
            for days, part in changes.items():
                session.execute(
                    update(PriceSnapshot)
                    .where(
                        PriceSnapshot.product_id == product.id,
                        PriceSnapshot.observed_at < utcnow() - timedelta(days=days - 1),
                        PriceSnapshot.observed_at > utcnow() - timedelta(days=days + 1),
                    )
                    .values(amount=product.amount * Decimal(part))
                )


@pytest.mark.parametrize(
    "change",
    [
        # Nobody can buy near the price, also not at a fifth above it.
        lambda product: {"low": product.amount * Decimal("1.2")},
        lambda product: {"low": None},
        # Copies sold for half of what the market price says.
        lambda product: {"sold": product.amount / 2},
    ],
    ids=["dear", "no offer", "above its sales"],
)
def test_a_card_nobody_can_buy_well_is_not_looked_up(market: None, change: Any) -> None:  # noqa: F811
    ranked()
    with session_scope() as session:
        before = service.to_look_up(session)
        product = session.get_one(PriceProduct, before[0])
        for name, value in change(product).items():
            setattr(product, name, value)
        session.flush()
        assert service.to_look_up(session) == before[1:]


def test_a_price_that_just_jumped_is_a_risk(market: None, ada: TestClient) -> None:  # noqa: F811
    [card] = sell(1, low="0.76", part="1.24")
    ranked()
    assert "risk" not in {one["gate"] for one in evidence(ada, card)["card"]["closed"]}
    past(PriceProduct.id == UUID(card), {31: "0.77", 8: "0.77"})
    ranked()
    found = evidence(ada, card)["card"]
    assert {"gate": "risk", "reason": "jumped"} in found["closed"]
    assert found["status"] == "suspicious"


def test_only_the_market_that_was_asked_for_is_shown(market: None, ada: TestClient) -> None:  # noqa: F811
    with session_scope() as session:
        session.execute(
            update(PriceProduct)
            .where(PriceProduct.external_id.like("0%"))
            .values(game_slug="pokemon", language="ja")
        )
    ranked()

    def considered(**query: str) -> int:
        return int(seen(ada, **query)["explorer"]["considered"])

    everything = considered()
    japanese, english = considered(language="ja"), considered(language="en")
    assert (japanese, english) == (considered(game="pokemon"), considered(game="one-piece"))
    assert 0 < japanese < english
    assert japanese + english == everything


def test_a_week_and_a_month_are_different_changes(market: None) -> None:  # noqa: F811
    past(PriceProduct.id.is_not(None), {8: "1", 31: "0.9"})
    ranked()
    with session_scope() as session:
        for heat in session.scalars(select(MarketHeat)):
            assert heat.week == 0
            assert heat.month is not None
            assert round(heat.month, 2) == Decimal("0.11")


def test_the_strongest_move_comes_first_in_both_directions(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    for row, part in enumerate(("1.2", "1.4", "1.6")):
        past(PriceProduct.external_id == f"{row}0:Foil", {31: part, 8: part, 100: part})
    for row, part in enumerate(("0.7", "0.6", "0.5")):
        past(PriceProduct.external_id == f"{row}1:Foil", {31: part, 8: "1", 100: part})
    ranked()
    movers = {one["state"]: one["cards"] for one in seen(ada)["movers"]}
    changes = {
        state: [Decimal(card["month"]) for card in movers[state]] for state in ("hype", "falling")
    }
    assert len(changes["falling"]) == 3
    assert changes["falling"] == sorted(changes["falling"])
    assert len(changes["hype"]) >= 3
    assert changes["hype"] == sorted(changes["hype"], reverse=True)


def test_the_record_shows_the_highest_band_apart_and_not_before_a_month(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
    owner_engine: Engine,
) -> None:
    ranked()
    records_become(
        owner_engine,
        "UPDATE market_records SET ranked_on = ranked_on - 60,"
        " price = CASE WHEN score >= 90 THEN price / 2 ELSE price END",
    )
    [record] = seen(ada)["records"]
    assert (record["high"], record["all"]) == ("1", "0")
    records_become(owner_engine, "UPDATE market_records SET ranked_on = ranked_on + 33")
    assert seen(ada)["records"] == []


def grade(source: Source, tens: list[Any]) -> Any:  # noqa: F811
    """One card whose raw sales confirm its price, with these sales of a PSA 10."""
    source.sales["10"] = tens
    # What a 10 sold for before, and how many more there are.
    source.months, source.month_value, source.new_tens = 2, tens[0]["price_usd"], 1
    with session_scope() as session:
        product = session.scalars(select(PriceProduct).where(PriceProduct.amount == 20)).one()
        product.low = Decimal(20)
        session.add_all(
            PriceSnapshot(
                product_id=product.id,
                observed_at=utcnow() - timedelta(days=days),
                amount=Decimal(19),
                currency="USD",
            )
            for days in (400, 100, 31, 8)
        )
        keep(session, "pokeinvest", sold(product, "1", 6), utcnow())
        key = str(product.id)
    collect(get_redis())
    ranked()
    with session_scope() as session:
        assert session.get(MarketSignal, UUID(key))
    return key


@pytest.mark.parametrize(
    ("amount", "sales", "verdict", "is_chosen"),
    [
        (400, 6, "pays", True),
        # Too few tens were sold to rely on their price.
        (400, 3, "pays", False),
        # It only pays with the better one of the assumptions.
        (125, 6, "depends", False),
    ],
)
def test_grading_is_only_advised_when_it_pays_at_worst_and_the_price_will_hold(
    to_grade: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
    amount: int,
    sales: int,
    verdict: str,
    is_chosen: bool,
) -> None:
    monkeypatch.setattr(service, "IS_PAUSED", False)
    card = grade(to_grade, [sold_ten(amount, day) for day in range(1, sales + 1)])
    found = evidence(ada, card)["card"]
    assert found["closed"] == []
    assert found["grading"]["verdict"] == verdict
    assert (found["grading"]["closed"] == []) is (amount == 125 or is_chosen)
    chosen = seen(ada, budget="1000")["explorer"]["cards"]
    assert [one["printing"]["id"] for one in chosen] == ([card] if is_chosen else [])


def test_a_pause_hides_the_score_of_grading_too(
    to_grade: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R4-06: "Grading: High" is the same advice."""
    card = grade(to_grade, [sold_ten(400, day) for day in range(1, 7)])
    monkeypatch.setattr(service, "IS_PAUSED", False)
    assert evidence(ada, card)["card"]["scores"]["grading_economics"] == "high"
    monkeypatch.setattr(service, "IS_PAUSED", True)
    found = evidence(ada, card)["card"]
    assert (found["grading"], found["deal"]) == (None, None)
    assert "grading_economics" not in found["scores"]
    assert found["scores"]["liquidity"] == "medium"


def test_graded_and_raw_sales_are_counted_together(
    to_grade: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    to_grade.counts = {"9": 3, "10": 4}
    # Six raw sales and seven graded ones: one a week.
    card = grade(to_grade, [sold_ten(400, day) for day in range(1, 7)])
    assert evidence(ada, card)["card"]["scores"]["liquidity"] == "high"
    with session_scope() as session:
        session.execute(delete(MarketSale))
    assert evidence(ada, card)["card"]["scores"]["liquidity"] == "medium"


@pytest.mark.parametrize(
    ("changes", "reason"),
    [
        ({"number": ""}, "no_number"),
        ({"name": "Nami (Oversized)"}, "oversized"),
        ({"rarity": "Unconfirmed"}, "unnamed_rarity"),
        ({"set_name": "Jumbo Cards"}, "oversized"),
    ],
)
def test_a_product_that_is_no_ordinary_card_closes_the_first_gate(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
    changes: dict[str, str],
    reason: str,
) -> None:
    [card] = sell(1, low="0.76", part="1.24")
    ranked()
    before = len(heated())
    assert evidence(ada, card)["card"]["refusal"] is None
    with session_scope() as session:
        for name, value in changes.items():
            setattr(session.get_one(PriceProduct, UUID(card)), name, value)
    found = evidence(ada, card)["card"]
    assert (found["closed"], found["status"]) == (
        [{"gate": "identity", "reason": reason}],
        "rejected",
    )
    ranked()
    # Nor does its price say anything about the market. A missing number does not matter for that.
    assert (UUID(card) in heated()) is (reason == "no_number")
    assert len(heated()) == before - (reason != "no_number")


def test_an_old_price_is_named_as_the_reason(market: None, ada: TestClient) -> None:  # noqa: F811
    [card] = sell(1, low="0.76", part="1.24")
    ranked()
    with session_scope() as session:
        session.get_one(PriceProduct, UUID(card)).seen_at = utcnow() - timedelta(days=5)
    found = evidence(ada, card)["card"]
    assert (found["value"], found["refusal"], found["status"]) == (None, "price_fault", "stale")


def test_without_a_price_of_last_month_there_is_no_value(market: None, ada: TestClient) -> None:  # noqa: F811
    """Nobody can say then whether it just jumped, whatever six sales of this week say."""
    [card] = sell(1, low="0.76", part="1.24")
    ranked()
    with session_scope() as session:
        session.execute(
            delete(PriceSnapshot).where(
                PriceSnapshot.product_id == UUID(card),
                PriceSnapshot.observed_at < utcnow() - timedelta(days=20),
            )
        )
    found = evidence(ada, card)["card"]
    assert (found["value"], found["refusal"], found["deal"]) == (None, "price_fault", None)
    assert {"gate": "fresh", "reason": "no_history"} in found["closed"]


def test_each_list_of_the_page_asks_its_own_engine(
    to_grade: Source,  # noqa: F811
    ada: TestClient,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """R4-02."""
    monkeypatch.setattr(service, "IS_PAUSED", False)
    card = grade(to_grade, [sold_ten(400, day) for day in range(1, 7)])

    def shown(*engines: str) -> list[str]:
        models = {
            name: replace(model, state="validated" if name in engines else "experimental")
            for name, model in registry.MODELS.items()
        }
        monkeypatch.setattr(registry, "MODELS", models)
        found = seen(ada, budget="1000", mode="validated")
        assert [one["printing"]["id"] for one in seen(ada, budget="1000")["grading"]] == [card]
        # What was looked at is told in both modes.
        assert found["explorer"]["considered"] == 1
        return [one["printing"]["id"] for one in found["grading"]]

    assert shown("valuation", "undervalued") == []
    assert shown("valuation", "grading") == [card]


def heated() -> set[UUID]:
    with session_scope() as session:
        return set(session.scalars(select(MarketHeat.product_id)))


def test_the_moves_of_another_market_are_not_shown(market: None, ada: TestClient) -> None:  # noqa: F811
    japanese = PriceProduct.external_id.like("0%")
    with session_scope() as session:
        session.execute(
            update(PriceProduct).where(japanese).values(game_slug="pokemon", language="ja")
        )
    ranked()
    for query, count in (
        ({"language": "ja"}, 6),
        ({"game": "pokemon"}, 6),
        ({"language": "en"}, 54),
        ({"game": "one-piece"}, 54),
        ({"game": "pokemon", "language": "en"}, 0),
    ):
        pulses = [one["pulse"]["cards"] for one in seen(ada, **query)["markets"]]
        assert sum(pulses) == count


def test_only_cards_of_the_source_in_use_have_evidence(market: None, ada: TestClient) -> None:  # noqa: F811
    ranked()
    with session_scope() as session:
        product = session.scalars(select(PriceProduct).limit(1)).one()
        key, address = product.id, f"/api/v1/market-intelligence/cards/{product.id}"
    assert ada.get(address).status_code == 200
    for changes in ({"provider": "cardmarket"}, {"kind": "sealed"}, {"amount": None}):
        with session_scope() as session:
            product = session.get_one(PriceProduct, key)
            before = {name: getattr(product, name) for name in changes}
            for name, value in changes.items():
                setattr(product, name, value)
        assert ada.get(address).status_code == 404
        with session_scope() as session:
            for name, value in before.items():
                setattr(session.get_one(PriceProduct, key), name, value)


def test_the_change_of_a_month_is_not_that_of_a_week(market: None) -> None:  # noqa: F811
    past(PriceProduct.id.is_not(None), {8: "0.9", 31: "0.8"})
    ranked()
    with session_scope() as session:
        for signal in session.scalars(select(MarketSignal)):
            assert signal.week_ago is not None
            assert signal.month_ago is not None
            assert signal.month_ago < signal.week_ago < signal.price


def test_the_page_marks_the_sales_that_are_in_the_value(market: None, ada: TestClient) -> None:  # noqa: F811
    """R4-08: all sales of a year were called sales that count."""
    [card] = sell(1, low="0.8")
    with session_scope() as session:
        product = session.get_one(PriceProduct, UUID(card))
        old = [
            replace(
                one,
                sale=replace(
                    one.sale,
                    external_id=f"old-{n}",
                    sold_on=one.sale.sold_on - timedelta(days=100),
                ),
            )
            for n, one in enumerate(sold(product, "1", 2))
        ]
        keep(session, "pokeinvest", old, utcnow())
    ranked()
    found = evidence(ada, card)
    assert [sale["in_value"] for sale in found["sales"]] == [True] * 6 + [False] * 2
    assert found["card"]["value"]["sales"] == 6


def test_a_card_that_pays_is_no_choice_while_a_gate_is_closed(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    [card] = sell(1, low="0.76", part="1.24")
    ranked()

    def chosen() -> list[str]:
        cards = seen(ada, budget="1000")["explorer"]["cards"]
        return [one["printing"]["id"] for one in cards]

    assert chosen() == [card]
    past(PriceProduct.id == UUID(card), {31: "0.77", 8: "0.77"})
    ranked()
    [found] = [one for one in seen(ada)["undervalued"] if one["printing"]["id"] == card]
    assert Decimal(found["deal"]["gap"]) > 0
    assert found["status"] == "suspicious"
    assert chosen() == []


def test_only_single_cards_of_the_source_in_use_are_ranked(market: None) -> None:  # noqa: F811
    with session_scope() as session:
        box, other = session.scalars(
            select(PriceProduct).order_by(PriceProduct.external_id).limit(2)
        )
        box.kind = "sealed"
        other.provider = "cardmarket"
        session.flush()
        gone = {box.id, other.id}
    ranked()
    with session_scope() as session:
        found = set(session.scalars(select(MarketSignal.product_id)))
        assert len(found) == 58
        assert not found & gone


def test_a_quarter_goes_back_three_months(market: None) -> None:  # noqa: F811
    past(PriceProduct.id.is_not(None), {8: "1", 31: "1", 100: "0.8"})
    ranked()
    with session_scope() as session:
        changes = {(heat.month, heat.quarter) for heat in session.scalars(select(MarketHeat))}
    assert changes == {(Decimal(0), Decimal("0.25"))}


def test_a_budget_is_in_the_currency_of_the_user(
    market: None,  # noqa: F811
    ada: TestClient,  # noqa: F811
) -> None:
    set_rates(utcnow().date(), USD="1.25", ILS="4")
    assert ada.patch("/api/v1/me/preferences", json={"currency": "ILS"}).status_code == 200
    [card] = sell(1, low="0.76", part="1.24")
    ranked()
    found = seen(ada, budget="640")["explorer"]
    assert [one["printing"]["id"] for one in found["cards"]] == [card]
    assert Decimal(found["cost"]) + Decimal(found["left"]) == pytest.approx(Decimal(640))
    # One card may cost a quarter: 40 shekels are 12 dollars and a half.
    assert seen(ada, budget="40")["explorer"]["cards"] == []


def test_a_shadow_portfolio_marks_a_graded_card_by_what_its_sale_leaves(
    to_grade: Source,  # noqa: F811
) -> None:
    """Not by what is won: what it cost to buy and grade is taken off later, in the result."""
    key = UUID(grade(to_grade, [sold_ten(400, day) for day in range(1, 7)]))
    with session_scope() as session:
        graded = shadow_trading._marks(session, [key], utcnow())[key].graded
        product, buyer = session.get_one(PriceProduct, key), shadow_trading.standard_buyer()
        range_ = assess(session, [product], buyer, utcnow())[key].grading
        assert graded
        assert range_
        assert range_.usual.average > 0
        won = graded - range_.usual.paid
        assert won == pytest.approx(range_.usual.average, abs=Decimal("0.01"))
