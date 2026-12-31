"""Buys cards with money that does not exist, and looks later at what became of them.

Nothing here can order or pay for anything. Every step only adds rows, and the database refuses to
change one. A step that was done is not done again, so it can run after every ranking.
See docs/research/v2/09_SHADOW_TRADING_ENGINE.md.
"""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import asdict
from datetime import date, datetime, timedelta
from decimal import Decimal
from itertools import batched
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.config import Settings
from gradeorsell.core.db import one_of
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.grading.economics import Costs as SellingCosts
from gradeorsell.modules.intelligence import laboratory
from gradeorsell.modules.intelligence.assessment import Assessed, Buyer, assess, market_of
from gradeorsell.modules.intelligence.integrity import FRESH
from gradeorsell.modules.intelligence.laboratory import FIRST_LOOK, HORIZONS, Mark, Result
from gradeorsell.modules.intelligence.models import (
    MarketSignal,
    ShadowCandidate,
    ShadowLook,
    ShadowMark,
    ShadowPortfolio,
    ShadowResult,
    ShadowRound,
)
from gradeorsell.modules.intelligence.registry import versions
from gradeorsell.modules.intelligence.shadow import (
    BUDGETS,
    GRADED_AFTER,
    STRATEGIES,
    Candidate,
    choose,
)
from gradeorsell.modules.intelligence.trading import Route
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.submissions.own_share import own_share

JOB = "intelligence.shadow"
EVERY = timedelta(days=7)
LATE = timedelta(days=3)
"""A look that is later than this is not made: its number would be about another period."""
LEAST_PRICED = Decimal("0.8")
"""Of the cards that had a price. Below it the source is late, and it is not the cards that lost."""
CENT, PART = Decimal("0.01"), Decimal("0.000001")
UNRELIABLE = frozenset({"stale", "currency", "contradicted"})


def run(session: Session, settings: Settings, now: datetime) -> str:
    source = near_mint_source(settings)
    if source is None:
        return "no source is on"
    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:job, 0))"), {"job": JOB})
    is_new = _open_round(session, source, now)
    looks = sum(_look(session, day, now) for day in _unfinished(session, now.date()))
    for day in session.scalars(select(ShadowRound.made_on).order_by(ShadowRound.made_on)).all():
        _choose_and_settle(session, day, now)
    return f"{'a new round, ' if is_new else ''}{looks} looks"


def _open_round(session: Session, source: str, now: datetime) -> bool:
    today = now.date()
    last = session.scalar(select(func.max(ShadowRound.made_on)))
    if last and today - last < EVERY:
        return False
    products = session.scalars(
        select(PriceProduct)
        .join(MarketSignal, MarketSignal.product_id == PriceProduct.id)
        .where(PriceProduct.provider == source, MarketSignal.ranked_on == today)
        .order_by(PriceProduct.id)
    ).all()
    if not products:
        return False
    buyer = standard_buyer()
    assessed = assess(session, products, buyer, now)
    closed = Counter(gate for card in assessed.values() for gate in card.verdict.closed)
    session.add(
        ShadowRound(
            made_on=today,
            made_at=now,
            versions=versions(),
            costs=_written(buyer.route),
            considered=len(assessed),
            closed=dict(closed),
        )
    )
    session.flush()
    rows = [
        {"made_on": today, "product_id": key, "facts": facts_of(card, buyer.route)}
        for key, card in assessed.items()
        if card.product.low
    ]
    _add(session, ShadowCandidate, rows)
    return True


def standard_buyer() -> Buyer:
    """Somebody who has entered nothing. The records belong to no user and show nothing of one."""
    return Buyer(buying.STANDARD, buying.standard_costs(), own_share([]))


def facts_of(card: Assessed, route: Route) -> dict[str, Any]:
    """Of a card that is offered. Everything that a strategy sees, and what a reader checks."""
    product, value = card.product, card.valuation.value
    pay = price_to_pay(product)
    cost = route.acquisition(pay)
    usual = card.grading.usual if card.grading else None
    # The margin is about the price that is paid here, not about the cheapest offer.
    left = route.resale(value.low) - cost if value else None
    signal, heat = card.signal, card.heat
    return {
        "pay": str(pay),
        "cost": str(cost.quantize(CENT)),
        "market": "/".join(market_of(product)),
        "set_name": product.set_name,
        "characters": list(card.characters),
        "heat": heat.state if heat else None,
        "place": float(heat.place) if heat and heat.place is not None else None,
        "score": float(signal.score) if signal else None,
        "margin": None if left is None else str((left / cost).quantize(PART)),
        "grading_cost": None
        if usual is None or card.pick is None
        else str((usual.paid - route.acquisition(card.pick.card.price)).quantize(CENT)),
        "grading_rate": None if usual is None else str(usual.rate.quantize(PART)),
        "is_eligible": card.verdict.is_eligible,
        "is_gradable": card.grading_verdict.is_eligible,
        "seen": {
            "name": product.name,
            "number": product.number,
            "rarity": product.rarity,
            "finish": product.finish,
            "market_price": str(product.amount),
            "low": str(product.low),
            "priced_at": product.seen_at.isoformat(),
            "url": product.url,
            "value": None
            if value is None
            else [str(part.quantize(CENT)) for part in (value.low, value.amount, value.high)],
            "sold": card.known.sold,
            "confidence": card.confidence,
            "closed": dict(card.verdict.closed),
        },
    }


SEEN = "seen"
"""The part of the facts that no strategy may use."""


def candidate(product_id: UUID, facts: Mapping[str, Any]) -> Candidate:
    known = {key: value for key, value in facts.items() if key != SEEN}
    for name in ("pay", "cost", "margin", "grading_cost", "grading_rate"):
        if known[name] is not None:
            known[name] = Decimal(known[name])
    return Candidate(**{**known, "key": str(product_id), "characters": tuple(known["characters"])})


def price_to_pay(product: PriceProduct) -> Decimal:
    price = product.amount or Decimal(0)
    return max(price, product.low or price)


def _unfinished(session: Session, today: date) -> Sequence[date]:
    longest = timedelta(days=max(HORIZONS)) + LATE
    return session.scalars(
        select(ShadowRound.made_on)
        .where(ShadowRound.made_on < today, ShadowRound.made_on >= today - longest)
        .order_by(ShadowRound.made_on)
    ).all()


def _look(session: Session, made_on: date, now: datetime) -> int:
    """Writes down what is due. The prices of a day serve every look that is due on it."""
    done = set(session.scalars(select(ShadowLook.days).where(ShadowLook.made_on == made_on)))
    passed = now.date() - made_on
    due = [
        days
        for days in (FIRST_LOOK, *HORIZONS)
        if days not in done and timedelta(days=days) <= passed <= timedelta(days=days) + LATE
    ]
    if not due:
        return 0
    ids = session.scalars(
        select(ShadowCandidate.product_id).where(ShadowCandidate.made_on == made_on)
    ).all()
    marks = _marks(session, ids, now)
    priced = sum(mark.price is not None for mark in marks.values())
    if priced < LEAST_PRICED * len(ids):
        return 0
    for days in due:
        session.add(ShadowLook(made_on=made_on, days=days, looked_on=now.date()))
        session.flush()
        _add(
            session,
            ShadowMark,
            [
                {"made_on": made_on, "days": days, "product_id": key, **asdict(mark)}
                for key, mark in marks.items()
            ],
        )
    return len(due)


def _marks(session: Session, ids: Sequence[UUID], now: datetime) -> dict[UUID, Mark]:
    """Of every card, also of those that the source does not know any more."""
    products = session.scalars(
        select(PriceProduct).where(one_of(PriceProduct.id, ids), PriceProduct.amount.is_not(None))
    ).all()
    buyer = standard_buyer()
    marks = {key: Mark(None) for key in ids}
    for key, card in assess(session, products, buyer, now).items():
        product, usual = card.product, card.grading.usual if card.grading else None
        if now.date() - product.seen_at.date() > FRESH or card.known.fault in UNRELIABLE:
            continue
        marks[key] = Mark(
            price=product.amount,
            pay=price_to_pay(product) if product.low else None,
            graded=None if usual is None else (usual.average + usual.paid).quantize(CENT),
        )
    return marks


def to_look_up(session: Session, today: date) -> list[UUID]:
    """Cards that were sent to be graded in a round that is soon looked at. Without newer sales of
    their PSA 10 they would count as worth nothing."""
    due = [
        today + timedelta(days=ahead - days)
        for days in HORIZONS
        if days >= GRADED_AFTER
        for ahead in range(-LATE.days, EVERY.days + 1)
    ]
    graded = [name for name, strategy in STRATEGIES.items() if strategy.is_graded]
    chosen = session.scalars(
        select(ShadowPortfolio.cards)
        .where(ShadowPortfolio.made_on.in_(due), ShadowPortfolio.strategy.in_(graded))
        .order_by(ShadowPortfolio.made_on, ShadowPortfolio.strategy, ShadowPortfolio.budget)
    )
    return list(dict.fromkeys(UUID(card["id"]) for cards in chosen for card in cards))


def _choose_and_settle(session: Session, made_on: date, now: datetime) -> None:
    """Adds what is missing: portfolios of a new strategy or version, and results of a new look."""
    chosen = {
        (row.strategy, row.version, row.budget): row
        for row in session.scalars(
            select(ShadowPortfolio).where(ShadowPortfolio.made_on == made_on)
        )
    }
    missing = [
        (name, strategy, budget)
        for name, strategy in STRATEGIES.items()
        for budget in BUDGETS
        if (name, strategy.version, budget) not in chosen
    ]
    looks = session.scalars(select(ShadowLook.days).where(ShadowLook.made_on == made_on)).all()
    horizons = [days for days in looks if days in HORIZONS and FIRST_LOOK in looks]
    settled = {
        (row.strategy, row.version, row.budget, row.days)
        for row in session.execute(
            select(
                ShadowResult.strategy,
                ShadowResult.version,
                ShadowResult.budget,
                ShadowResult.days,
            ).where(ShadowResult.made_on == made_on, ShadowResult.rules == laboratory.VERSION)
        )
    }
    open_results = [
        (name, strategy, budget, days)
        for name, strategy in STRATEGIES.items()
        for budget in BUDGETS
        for days in horizons
        if (name, strategy.version, budget, days) not in settled
        and laboratory.has_result(strategy, days)
    ]
    if not missing and not open_results:
        return
    cards = candidates(session, made_on)
    for name, strategy, budget in missing:
        basket = choose(strategy, list(cards.values()), budget, f"{made_on}:{name}")
        row = ShadowPortfolio(
            made_on=made_on,
            strategy=name,
            version=strategy.version,
            budget=budget,
            is_replay=made_on != now.date(),
            cards=[{"id": str(card.key), "cost": str(card.cost)} for card in basket.cards],
        )
        session.add(row)
        chosen[name, strategy.version, budget] = row
    session.flush()
    if not open_results:
        return
    day = session.get_one(ShadowRound, made_on)
    route = _read(day.costs)
    costs = laboratory.Costs(route.acquisition, route.resale)
    marks = {days: _marks_of(session, made_on, days) for days in (FIRST_LOOK, *horizons)}
    of_all: dict[int, Result | None] = {}
    rows = []
    for name, strategy, budget, days in open_results:
        if name == "benchmark":
            if days not in of_all:
                of_all[days] = laboratory.benchmark(
                    strategy, cards, marks[FIRST_LOOK], marks[days], costs
                )
            result = of_all[days]
        else:
            keys = [card["id"] for card in chosen[name, strategy.version, budget].cards]
            result = laboratory.result(
                keys, budget, strategy, cards, marks[FIRST_LOOK], marks[days], costs
            )
        if result:
            rows.append(
                {
                    "made_on": made_on,
                    "strategy": name,
                    "version": strategy.version,
                    "budget": budget,
                    "days": days,
                    "rules": laboratory.VERSION,
                    **{
                        key: value.quantize(PART) if isinstance(value, Decimal) else value
                        for key, value in asdict(result).items()
                    },
                }
            )
    _add(session, ShadowResult, rows)


def candidates(session: Session, made_on: date) -> dict[str, Candidate]:
    rows = session.execute(
        select(ShadowCandidate.product_id, ShadowCandidate.facts)
        .where(ShadowCandidate.made_on == made_on)
        .order_by(ShadowCandidate.product_id)
    )
    return {str(key): candidate(key, facts) for key, facts in rows}


def _marks_of(session: Session, made_on: date, days: int) -> dict[str, Mark]:
    rows = session.execute(
        select(ShadowMark.product_id, ShadowMark.price, ShadowMark.pay, ShadowMark.graded).where(
            ShadowMark.made_on == made_on, ShadowMark.days == days
        )
    )
    return {str(row.product_id): Mark(row.price, row.pay, row.graded) for row in rows}


def _written(route: Route) -> dict[str, str]:
    return {
        "shipping": str(route.terms.shipping),
        "tax_rate": str(route.terms.tax_rate),
        "tax_from": str(route.terms.tax_from),
        "selling_rate": str(route.costs.selling_rate),
        "selling_fixed": str(route.costs.selling_fixed),
    }


def _read(costs: Mapping[str, str]) -> Route:
    known = {name: Decimal(amount) for name, amount in costs.items()}
    return Route(
        Terms(shipping=known["shipping"], tax_rate=known["tax_rate"], tax_from=known["tax_from"]),
        SellingCosts(
            grading=Decimal(0),
            selling_rate=known["selling_rate"],
            selling_fixed=known["selling_fixed"],
        ),
    )


def _add(session: Session, kind: type[Any], rows: Iterable[dict[str, Any]]) -> None:
    for some in batched(rows, 1000, strict=False):
        session.execute(insert(kind), list(some))
