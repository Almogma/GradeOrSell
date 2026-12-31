"""What a budget can buy, and how the market stands. All amounts are in dollars."""

from collections import defaultdict
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from statistics import median
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, contains_eager

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.modules.buying import ready_offers
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.demand import Demand
from gradeorsell.modules.buying.ready_offers import ReadyFound
from gradeorsell.modules.buying.rules import Offer
from gradeorsell.modules.buying.service import Pick, Wanted
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.intelligence.appraisal import Appraisal, appraise
from gradeorsell.modules.intelligence.basket import (
    PROFILES,
    Basket,
    Candidate,
    Risk,
    choose,
    is_worth,
)
from gradeorsell.modules.intelligence.characters import Card as SoldCard
from gradeorsell.modules.intelligence.characters import Following, followings
from gradeorsell.modules.intelligence.models import MarketRecord, MarketSignal
from gradeorsell.modules.intelligence.outlook import (
    BANDS,
    DEAREST,
    HORIZONS,
    MARKETS,
    Horizon,
    Market,
)
from gradeorsell.modules.intelligence.signals import NEAR, PARTS
from gradeorsell.modules.marketplaces.registry import near_mint_source
from gradeorsell.modules.pricing.models import PriceProduct, PriceSnapshot

type Change = Callable[[MarketSignal], Decimal | None]

IS_PAUSED = True
"""No card is recommended until the critical findings of the audit are repaired, see ADR 0072. The
ranking itself goes on."""

WEEKS: Mapping[str, Horizon] = {str(weeks): weeks for weeks in HORIZONS}
SHOWN = 20
MOVERS = 5
FOLLOWED = 10
"""Characters that are shown."""
LOOKED_UP = 400
"""Cards of the ranking whose graded sales are asked about, about sixty requests a day."""
LEAST_SCORE = min(profile.least_score for profile in PROFILES.values())
BELIEVED = Decimal(3)
"""A price that rose more in a month, or fell as far, is a mistake somewhere more often than not."""
GRADING = 10
YEAR = timedelta(days=365)
ANY_GAIN = Decimal("-0.99")
"""As the least gain of a PSA 10: every card whose graded prices are known."""


@dataclass(frozen=True)
class Asked:
    budget: Decimal
    risk: Risk = "balanced"
    weeks: Horizon = 52
    game: str | None = None
    language: str | None = None


@dataclass(frozen=True)
class Found:
    signal: MarketSignal
    appraisal: Appraisal
    owned: int
    pay: Decimal
    """The price of a copy: the market price, or the cheapest offer when that is higher."""
    graded: Pick | None
    """What a PSA 10 of it brings, where that is known."""
    demand: Demand | None
    """None: its sales were not asked about yet."""
    following: Following | None
    """Of its character. None: too few of its cards are known."""

    @property
    def product(self) -> PriceProduct:
        return self.signal.product


@dataclass(frozen=True)
class MarketState:
    market: Market
    ranked: int
    week: Decimal | None
    """The middle change of the ranked cards."""
    month: Decimal | None
    worth: int
    """Cards that meet the profile, at any budget."""


@dataclass(frozen=True)
class Mover:
    product: PriceProduct
    price: Decimal
    change: Decimal
    score: Decimal


@dataclass(frozen=True)
class Record:
    """What became of the cards that were ranked on the first ranking of a month."""

    ranked_on: date
    cards: int
    high: Decimal
    """The middle change of the highest band until now."""
    all: Decimal


@dataclass(frozen=True)
class Intelligence:
    ranked_on: date | None
    markets: list[MarketState]
    basket: Basket
    chosen: list[Found]
    opportunities: list[Found]
    """That meet the profile and the budget, the highest score first."""
    fitting: int
    """How many these are, also those that are not shown."""
    grading: list[Pick]
    """To buy raw and have graded, within the budget with all costs."""
    ready: ReadyFound
    """Cards that have their PSA 10 already and cost less than others paid for them."""
    week: list[Mover]
    month: list[Mover]
    fallen: list[Mover]
    """In a month."""
    records: list[Record]
    characters: list[Following]
    """Whose graded cards sell the most, the first ones."""
    counted: int
    """Cards that this rests on."""
    history: Mapping[UUID, list[tuple[datetime, Decimal]]] = field(default_factory=dict)


def is_available(settings: Settings) -> bool:
    return near_mint_source(settings) is not None


def look(session: Session, actor: Actor, settings: Settings, asked: Asked) -> Intelligence:
    terms = buying.usual_terms(session, actor, ANY_GAIN)
    costs = buying.usual_costs(session, actor).others
    profile = PROFILES[asked.risk]
    signals = _signals(session, asked)
    able = [
        (
            signal,
            appraise(pay, float(signal.score), _market(signal.product), asked.weeks, costs, terms),
        )
        for signal in ([] if IS_PAUSED else signals)
        if signal.score >= profile.least_score and (pay := _price_to_pay(signal)) is not None
    ]
    candidates = {
        signal.product_id: (signal, appraisal, _candidate(signal, appraisal))
        for signal, appraisal in able
    }
    worth = {key: found for key, found in candidates.items() if is_worth(found[2], profile)}
    basket = choose([card for _, _, card in worth.values()], asked.budget, profile)
    fitting = [key for key, (_, appraisal, _) in worth.items() if appraisal.cost <= asked.budget]
    graded = {
        pick.product.id: pick
        for pick in buying.search(
            session, actor, settings, Wanted(game=asked.game, with_unsure=True), terms
        ).picks
    }
    owned = buying.owned_copies(session, actor)
    counted = buying.counted(session)
    demands = {item.product.id: item.demand for item in counted}
    following = followings(
        SoldCard(
            item.product.game_slug,
            item.product.name,
            item.demand,
            " ".join(item.product.traits.get("type", [])),
        )
        for item in counted
    )

    def found(key: UUID) -> Found:
        signal, appraisal, _ = worth[key]
        pay = _price_to_pay(signal) or signal.price
        return Found(
            signal=signal,
            appraisal=appraisal,
            owned=owned.get(key, 0),
            pay=pay,
            graded=graded.get(key),
            demand=demands.get(key),
            following=following.get((signal.product.game_slug, signal.character)),
        )

    chosen = [found(UUID(str(card.key))) for card in basket.cards]
    opportunities = [found(key) for key in fitting[:SHOWN]]
    shown = {item.product.id for item in (*chosen, *opportunities)}
    return Intelligence(
        ranked_on=max((signal.ranked_on for signal in signals), default=None),
        markets=_markets(signals, {key: signal for key, (signal, _, _) in worth.items()}),
        basket=basket,
        chosen=chosen,
        opportunities=opportunities,
        fitting=len(fitting),
        grading=_grading(graded.values(), asked),
        ready=ready_offers.search(
            session,
            actor,
            settings,
            terms,
            most_paid=asked.budget,
            game=asked.game,
            language=asked.language,
        ),
        week=_movers(signals, _week),
        month=_movers(signals, _month),
        fallen=_movers(signals, _month, falling=True),
        records=_records(session),
        characters=sorted(
            (one for one in following.values() if asked.game in (None, one.character[0])),
            key=lambda one: (-one.demand.quarter, one.name),
        )[:FOLLOWED],
        counted=sum(asked.game in (None, item.product.game_slug) for item in counted),
        history=_history(session, shown),
    )


def to_look_up(session: Session) -> list[UUID]:
    """The cards that the page can recommend, the highest first, to ask how often they sell."""
    signals = session.scalars(
        select(MarketSignal)
        .join(MarketSignal.product)
        .options(contains_eager(MarketSignal.product))
        .where(MarketSignal.score >= LEAST_SCORE)
        .order_by(MarketSignal.score.desc(), MarketSignal.product_id)
    )
    return [item.product_id for item in signals if _price_to_pay(item) is not None][:LOOKED_UP]


def _signals(session: Session, asked: Asked) -> Sequence[MarketSignal]:
    query = (
        select(MarketSignal)
        .join(MarketSignal.product)
        .options(contains_eager(MarketSignal.product))
        .order_by(MarketSignal.score.desc(), MarketSignal.product_id)
    )
    if asked.game:
        query = query.where(PriceProduct.game_slug == asked.game)
    if asked.language:
        query = query.where(PriceProduct.language == asked.language)
    return session.scalars(query).all()


def _market(product: PriceProduct) -> Market:
    return product.game_slug, product.language


def _price_to_pay(signal: MarketSignal) -> Decimal | None:
    """None for a card that the past results say nothing about, or whose price misleads."""
    low = signal.product.low
    # The backtest bought only what was on offer near its market price.
    if signal.jumped or signal.facts.get("fell") or low is None or low > signal.price * NEAR:
        return None
    # What raw copies sold for says that the market price is too high.
    if signal.product.is_above_sales:
        return None
    pay = max(signal.price, low)
    return pay if pay <= DEAREST else None


def _candidate(signal: MarketSignal, appraisal: Appraisal) -> Candidate:
    return Candidate(
        key=signal.product_id,
        score=float(signal.score),
        cost=appraisal.cost,
        net=appraisal.net,
        characters=tuple(signal.facts.get("characters", [signal.character])),
        set_name=signal.product.set_name,
        market=_market(signal.product),
        known_parts=len(PARTS) - len(signal.facts["unknown"]),
    )


def _week(signal: MarketSignal) -> Decimal | None:
    return signal.change_since(signal.week_ago)


def _month(signal: MarketSignal) -> Decimal | None:
    return signal.change_since(signal.month_ago)


def _middle(values: Sequence[Decimal]) -> Decimal | None:
    return median(values) if values else None


def _changes(signals: Sequence[MarketSignal], change_of: Change) -> list[Decimal]:
    return [change for signal in signals if (change := change_of(signal)) is not None]


def _markets(
    signals: Sequence[MarketSignal], worth: Mapping[UUID, MarketSignal]
) -> list[MarketState]:
    of: dict[Market, list[MarketSignal]] = defaultdict(list)
    for signal in signals:
        of[_market(signal.product)].append(signal)
    return [
        MarketState(
            market=market,
            ranked=len(of[market]),
            week=_middle(_changes(of[market], _week)),
            month=_middle(_changes(of[market], _month)),
            worth=sum(_market(signal.product) == market for signal in worth.values()),
        )
        for market in MARKETS
        if of[market]
    ]


def _movers(
    signals: Sequence[MarketSignal], change_of: Change, *, falling: bool = False
) -> list[Mover]:
    """What moved the most. It says what happened: cards did worse after a jump, not better."""
    found = [
        Mover(signal.product, signal.price, change, signal.score)
        for signal in signals
        if (change := change_of(signal)) is not None
        and (1 / (1 + BELIEVED) - 1 <= change < 0 if falling else 0 < change <= BELIEVED)
    ]
    return sorted(found, key=lambda mover: mover.change, reverse=not falling)[:MOVERS]


def _grading(picks: Iterable[Pick], asked: Asked) -> list[Pick]:
    """Those that pay on average over all grades, with nothing against the price of a 10."""
    found = [
        (pick.offer.rate, pick)
        for pick in picks
        if isinstance(pick.offer, Offer)
        and pick.offer.caution is None
        and pick.offer.profit > 0
        and pick.offer.paid <= asked.budget
        and asked.language in (None, pick.product.language)
    ]
    return [pick for _, pick in sorted(found, key=lambda item: item[0], reverse=True)[:GRADING]]


def _records(session: Session) -> list[Record]:
    """The kept rankings of the last year that are at least 28 days old, the newest first."""
    today = utcnow().date()
    rows = session.execute(
        select(MarketRecord.ranked_on, MarketRecord.score, MarketRecord.price, PriceProduct.amount)
        .join(PriceProduct, PriceProduct.id == MarketRecord.product_id)
        .where(
            PriceProduct.amount.is_not(None),
            MarketRecord.ranked_on <= today - timedelta(days=28),
            MarketRecord.ranked_on > today - YEAR,
        )
    )
    days: dict[date, list[tuple[Decimal, Decimal]]] = defaultdict(list)
    for day, score, price, amount in rows:
        if amount is not None:
            days[day].append((score, amount / price - 1))
    records = []
    for day, changes in sorted(days.items(), reverse=True):
        high = [change for score, change in changes if score >= BANDS[0]]
        if high:
            every = [change for _, change in changes]
            records.append(Record(day, len(changes), median(high), median(every)))
    return records


def _history(
    session: Session, products: Collection[UUID]
) -> dict[UUID, list[tuple[datetime, Decimal]]]:
    """The prices of a year. Each holds until the next one."""
    found: dict[UUID, list[tuple[datetime, Decimal]]] = defaultdict(list)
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
            found[product_id].append((day, amount))
    return found
