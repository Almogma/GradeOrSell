"""How the market moves, what is cheap, what pays to grade, and why so little of it is advice.

All amounts are in dollars.
"""

from collections import Counter
from collections.abc import Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Literal
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.errors import NotFoundError
from gradeorsell.modules.buying import ready_offers
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.ready_offers import ReadyFound
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.intelligence import shadow_trading
from gradeorsell.modules.intelligence.assessment import Assessed, Buyer, assess, market_of
from gradeorsell.modules.intelligence.budget import Basket, Choice, fill
from gradeorsell.modules.intelligence.characters import Card as SoldCard
from gradeorsell.modules.intelligence.characters import Following, followings
from gradeorsell.modules.intelligence.gates import GATES, Gate, Reason, Status
from gradeorsell.modules.intelligence.heat import Moved, Pulse, State, by_character, pulse
from gradeorsell.modules.intelligence.integrity import FRESH
from gradeorsell.modules.intelligence.markets import MARKETS, Market
from gradeorsell.modules.intelligence.models import (
    MarketHeat,
    MarketRanking,
    MarketRecord,
    MarketSignal,
)
from gradeorsell.modules.intelligence.signals import NEAR
from gradeorsell.modules.intelligence.valuation import Value
from gradeorsell.modules.market_sales import service as market_sales
from gradeorsell.modules.market_sales.models import MarketSale
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot
from gradeorsell.modules.submissions import service as submissions

IS_PAUSED = True
"""Nothing is listed as cheap, as worth grading or for a budget until the reviewer has retested the
repairs, see ADR 0072. What the market does is still shown, and shadow portfolios go on. So are
ready PSA 10: the owner decided on 2026-12-31 to keep them, and they pass checks of their own."""

Mode = Literal["research", "validated"]
"""Research shows everything with its state. Validated shows only what passed every gate, by an
engine that the reviewer has validated."""

SHOWN = 20
MOVERS = 8
CHARACTERS = 10
LOOKED_UP = 400
"""Cards of the ranking whose graded sales are asked about, about sixty requests a day."""
LEAST_SCORE = 80
YEAR, MONTH = timedelta(days=365), timedelta(days=28)
HIGH = 90
"""The band of the ranking that its record is about."""
ANY_GAIN = Decimal("-0.99")
"""As the least gain of a PSA 10: every card whose graded prices are known."""


@dataclass(frozen=True)
class Asked:
    budget: Decimal
    mode: Mode = "research"
    game: str | None = None
    language: str | None = None


@dataclass(frozen=True)
class MarketState:
    market: Market
    pulse: Pulse
    ranking: MarketRanking | None
    """What the last ranking looked at and left out."""


@dataclass(frozen=True)
class Mover:
    product: PriceProduct
    heat: MarketHeat


@dataclass(frozen=True)
class CharacterHeat:
    name: str
    market: Market
    pulse: Pulse
    following: Following | None
    """Its graded sales. None: those of too few of its cards are known."""


@dataclass(frozen=True)
class Record:
    """What became of the cards that were ranked on the first ranking of a month."""

    ranked_on: date
    method: int
    cards: int
    high: Decimal
    """The middle change of the highest band until now."""
    all: Decimal


@dataclass(frozen=True)
class Explorer:
    """What of the lists fits a budget. An empty one is an answer."""

    basket: Basket
    cards: list[Assessed]
    considered: int
    """Cards whose price is of today."""
    closed: Mapping[Gate, int]
    """How many of them each gate stopped. One card can be stopped by several."""
    reasons: Mapping[Reason, int]
    """The first reason of each card that did not pass."""


@dataclass(frozen=True)
class Brain:
    markets: list[MarketState]
    movers: Mapping[State, list[Mover]]
    characters: list[CharacterHeat]
    undervalued: list[Assessed]
    grading: list[Assessed]
    ready: ReadyFound
    """Cards that have their PSA 10 already and cost less than others paid for them."""
    explorer: Explorer
    records: list[Record]


def is_available(settings: Settings) -> bool:
    return near_mint_source(settings) is not None


def buyer_of(session: Session, actor: Actor) -> Buyer:
    return Buyer(
        terms=buying.usual_terms(session, actor, ANY_GAIN),
        usual=buying.usual_costs(session, actor),
        own=submissions.share_of_rate(session, actor),
    )


def look(session: Session, actor: Actor, settings: Settings, asked: Asked) -> Brain:
    now = utcnow()
    buyer = buyer_of(session, actor)
    heats = _heats(session, asked)
    known = [] if IS_PAUSED else list(assess(session, _ranked(session, asked), buyer, now).values())
    return Brain(
        markets=_markets(session, heats) if is_available(settings) else [],
        movers=_movers(heats),
        characters=_characters(session, heats),
        undervalued=[card for card in undervalued(known) if is_shown(card.for_resale, asked)][
            :SHOWN
        ],
        grading=[card for card in to_grade(known) if is_shown(card.for_grading, asked)][:SHOWN],
        ready=ready_offers.search(
            session,
            actor,
            settings,
            buyer.terms,
            most_paid=asked.budget,
            game=asked.game,
            language=asked.language,
        ),
        explorer=explore(known, asked),
        records=_records(session),
    )


@dataclass(frozen=True)
class Evidence:
    """Everything that one card rests on."""

    card: Assessed
    sales: Sequence[MarketSale]
    """Of a year that nothing speaks against, the newest first."""
    held_back: Sequence[MarketSale]
    history: list[tuple[datetime, Decimal]] = field(default_factory=list)


def evidence_of(session: Session, actor: Actor, settings: Settings, product_id: UUID) -> Evidence:
    product = session.get(PriceProduct, product_id)
    if (
        product is None
        or product.amount is None
        or product.kind != "card"
        or product.provider != near_mint_source(settings)
    ):
        raise NotFoundError
    card = assess(session, [product], buyer_of(session, actor), utcnow())[product_id]
    sales = market_sales.all_raw_sales(session, product_id, utcnow().date() - YEAR)
    return Evidence(
        card=card,
        sales=[sale for sale in sales if sale.held_back is None],
        held_back=[sale for sale in sales if sale.held_back is not None],
        history=_history(session, [product_id]).get(product_id, []),
    )


def is_in(value: Value | None, sale: MarketSale) -> bool:
    """Whether the value rests on this sale. Nobody here has seen those behind a median."""
    if value is None or sale.held_back is not None:
        return False
    kind = "near_mint" if sale.condition == "near_mint" else "condition_not_stated"
    return value.basis == kind and value.since <= sale.sold_on <= value.until


def is_shown(status: Status, asked: Asked) -> bool:
    """By the engine that the list is of. One that is validated does not vouch for another."""
    return asked.mode == "research" or status == "verified"


def undervalued(cards: Iterable[Assessed]) -> list[Assessed]:
    """Those that would leave something at the middle of their value, the widest margin first.

    Whether they do so at its low end too is for the gates and the reader.
    """
    found = [(card.deal, card) for card in cards if card.deal and card.deal.usual_gap > 0]
    return [
        card for deal, card in sorted(found, key=lambda one: (-one[0].margin, one[1].product.id))
    ]


def to_grade(cards: Iterable[Assessed]) -> list[Assessed]:
    """Those that pay with some assumptions, by what they bring with the careful ones."""
    found = [
        (card.grading, card) for card in cards if card.grading and card.grading.verdict != "loses"
    ]
    return [
        card
        for range_, card in sorted(found, key=lambda one: (-one[0].careful.rate, one[1].product.id))
    ]


def explore(cards: Sequence[Assessed], asked: Asked) -> Explorer:
    """Only cards that passed every gate, for resale first, and never one more to fill it up."""
    chosen: dict[UUID, tuple[Decimal, Assessed]] = {}
    for card in undervalued(cards):
        if (
            card.deal
            and card.deal.pays
            and card.verdict.is_eligible
            and is_shown(card.for_resale, asked)
        ):
            chosen[card.product.id] = card.deal.cost, card
    for card in to_grade(cards):
        if (
            card.grading
            and card.grading.verdict == "pays"
            and card.grading_verdict.is_eligible
            and is_shown(card.for_grading, asked)
            and card.product.id not in chosen
        ):
            chosen[card.product.id] = card.grading.usual.paid, card
    basket = fill(
        (
            Choice(key, cost, card.characters, card.product.set_name, market_of(card.product))
            for key, (cost, card) in chosen.items()
        ),
        asked.budget,
    )
    return Explorer(
        basket=basket,
        cards=[chosen[UUID(str(card.key))][1] for card in basket.cards],
        considered=len(cards),
        closed={
            gate: count
            for gate in GATES
            if (count := sum(gate in card.verdict.closed for card in cards))
        },
        reasons=dict(
            Counter(
                next(iter(card.verdict.closed.values()))
                for card in cards
                if not card.verdict.is_eligible
            ).most_common()
        ),
    )


def to_look_up(session: Session) -> list[UUID]:
    """Cards of shadow portfolios that are soon looked at, and then those that stand high in the
    ranking, to ask how often they sell."""
    signals = session.scalars(
        select(MarketSignal)
        .join(MarketSignal.product)
        .options(contains_eager(MarketSignal.product))
        .where(MarketSignal.score >= LEAST_SCORE)
        .order_by(MarketSignal.score.desc(), MarketSignal.product_id)
    )
    found = [item.product_id for item in signals if _can_be_bought(item)]
    due = shadow_trading.to_look_up(session, utcnow().date())
    return list(dict.fromkeys([*due, *found]))[:LOOKED_UP]


def _can_be_bought(signal: MarketSignal) -> bool:
    low = signal.product.low
    return not (
        signal.jumped
        or signal.facts.get("fell")
        or signal.product.is_above_sales
        or low is None
        or low > signal.price * NEAR
    )


def all_ranked(session: Session, actor: Actor) -> list[Assessed]:
    """Also during a pause, to say how good the data is. It advises nothing."""
    products = _ranked(session, Asked(budget=Decimal(0)))
    return list(assess(session, products, buyer_of(session, actor), utcnow()).values())


def _ranked(session: Session, asked: Asked) -> list[PriceProduct]:
    query = (
        select(PriceProduct)
        .join(MarketSignal, MarketSignal.product_id == PriceProduct.id)
        .order_by(PriceProduct.id)
    )
    if asked.game:
        query = query.where(PriceProduct.game_slug == asked.game)
    if asked.language:
        query = query.where(PriceProduct.language == asked.language)
    return list(session.scalars(query))


def _heats(session: Session, asked: Asked) -> Sequence[MarketHeat]:
    query = (
        select(MarketHeat)
        .join(MarketHeat.product)
        .options(contains_eager(MarketHeat.product))
        # A move of last week is no news, and nobody should take it for one.
        .where(MarketHeat.measured_on >= utcnow().date() - FRESH)
        .order_by(MarketHeat.product_id)
    )
    if asked.game:
        query = query.where(PriceProduct.game_slug == asked.game)
    if asked.language:
        query = query.where(PriceProduct.language == asked.language)
    return session.scalars(query).all()


def _moved(heat: MarketHeat) -> Moved:
    return Moved(
        heat.product_id, tuple(heat.characters), heat.day, heat.week, heat.month, heat.quarter
    )


def _markets(session: Session, heats: Sequence[MarketHeat]) -> list[MarketState]:
    rankings: dict[Market, MarketRanking] = {}
    for ranking in session.scalars(select(MarketRanking).order_by(MarketRanking.ranked_on)):
        rankings[ranking.game_slug, ranking.language] = ranking
    of = {
        market: [_moved(heat) for heat in heats if market_of(heat.product) == market]
        for market in MARKETS
    }
    return [
        MarketState(market, pulse(cards), rankings.get(market))
        for market, cards in of.items()
        # Also one whose prices are all too old: the page has to say so.
        if cards or (market in rankings and rankings[market].considered)
    ]


def _movers(heats: Sequence[MarketHeat]) -> dict[State, list[Mover]]:
    """The strongest of each state. It says what happened, and nothing about what comes."""
    states: tuple[tuple[State, bool], ...] = (
        ("hype", True),
        ("emerging", True),
        ("cooling", False),
        ("falling", False),
    )
    return {
        state: [
            Mover(heat.product, heat)
            for heat in sorted(
                (heat for heat in heats if heat.state == state and heat.month is not None),
                key=lambda heat: heat.month or Decimal(0),
                reverse=is_rise,
            )[:MOVERS]
        ]
        for state, is_rise in states
    }


def _characters(session: Session, heats: Sequence[MarketHeat]) -> list[CharacterHeat]:
    """Those whose cards rose the most in a month, in the middle of all their cards."""
    counted = followings(
        SoldCard(
            item.product.game_slug,
            item.product.name,
            item.demand,
            " ".join(item.product.traits.get("type", [])),
        )
        for item in buying.counted(session)
    )
    found = [
        CharacterHeat(name, market, one, counted.get((market[0], name.casefold())))
        for market in MARKETS
        for name, one in by_character(
            _moved(heat) for heat in heats if market_of(heat.product) == market
        ).items()
        if one.month is not None
    ]
    return sorted(found, key=lambda one: (-(one.pulse.month or 0), one.name))[:CHARACTERS]


def _records(session: Session) -> list[Record]:
    """The kept rankings of the last year that are at least 28 days old, the newest first."""
    today = utcnow().date()
    change = PriceProduct.amount / MarketRecord.price - 1
    middle = func.percentile_cont(0.5)
    rows = session.execute(
        select(
            MarketRecord.ranked_on,
            func.max(MarketRecord.method),
            func.count(),
            middle.within_group(change).filter(MarketRecord.score >= HIGH),
            middle.within_group(change),
        )
        .join(PriceProduct, PriceProduct.id == MarketRecord.product_id)
        .where(
            PriceProduct.amount.is_not(None),
            MarketRecord.ranked_on <= today - MONTH,
            MarketRecord.ranked_on > today - YEAR,
        )
        .group_by(MarketRecord.ranked_on)
        .order_by(MarketRecord.ranked_on.desc())
    )
    return [
        Record(day, method, cards, Decimal(str(high)), Decimal(str(every)))
        for day, method, cards, high, every in rows
        if high is not None
    ]


def _history(
    session: Session, products: Collection[UUID]
) -> dict[UUID, list[tuple[datetime, Decimal]]]:
    """The prices of a year. Each holds until the next one."""
    found: dict[UUID, list[tuple[datetime, Decimal]]] = {}
    for product_id, day, amount in session.execute(
        select(PriceSnapshot.product_id, PriceSnapshot.observed_at, PriceSnapshot.amount)
        .where(
            PriceSnapshot.product_id.in_(products),
            PriceSnapshot.observed_at >= utcnow() - YEAR,
            PriceSnapshot.amount.is_not(None),
        )
        .order_by(PriceSnapshot.observed_at)
    ):
        if amount is not None:
            found.setdefault(product_id, []).append((day, amount))
    return found
