from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from gradeorsell.api_deps import Config, CurrentActor, Db, WholeMarket
from gradeorsell.core.money import Currency, Ratio, Result
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.demand import Demand, Pace
from gradeorsell.modules.buying.ready import ReadyWarning
from gradeorsell.modules.buying.ready_offers import Ready
from gradeorsell.modules.buying.rules import Caution, Offer
from gradeorsell.modules.buying.service import Pick
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.intelligence import service
from gradeorsell.modules.intelligence.assessment import Assessed
from gradeorsell.modules.intelligence.budget import Limit
from gradeorsell.modules.intelligence.gates import (
    Gate,
    Level,
    Reason,
    Score,
    Status,
    Verdict,
    Warning_,
    scores,
)
from gradeorsell.modules.intelligence.grading_range import Change, GradingRange
from gradeorsell.modules.intelligence.grading_range import Result as Outcome
from gradeorsell.modules.intelligence.grading_range import Verdict as GradingVerdict
from gradeorsell.modules.intelligence.heat import Pulse, State
from gradeorsell.modules.intelligence.registry import MODELS, Engine, Kind
from gradeorsell.modules.intelligence.registry import State as ModelState
from gradeorsell.modules.intelligence.service import Mode
from gradeorsell.modules.intelligence.signals import RANKED, Part
from gradeorsell.modules.intelligence.undervalued import Deal
from gradeorsell.modules.intelligence.valuation import Basis, Confidence, Refusal, Value
from gradeorsell.modules.inventory.api import Language
from gradeorsell.modules.market_sales.models import MarketSale
from gradeorsell.modules.market_sales.registry import TRANSACTIONS
from gradeorsell.modules.market_sales.source import Condition
from gradeorsell.modules.marketplaces.pictures import larger
from gradeorsell.modules.pricing.models import PriceProduct

router = APIRouter(tags=["market intelligence"])


class RankedPrinting(BaseModel):
    id: UUID
    """Of the product. It is no card of a collection."""
    name: str
    version: str
    """What is special about the printing. Empty for the ordinary one."""
    number: str
    set_name: str
    game: str
    language: Language
    rarity: str
    finish: str
    picture_url: str
    """Of exactly this version. Empty: the price source has none."""
    large_picture_url: str
    url: str
    """Where the raw card is sold."""


class PastPrice(BaseModel):
    at: datetime
    value: Result


class IfGraded(BaseModel):
    """If a copy is bought raw at the market price and gets graded, at today's prices."""

    ten: Result
    sales: int
    """That the price of a 10 rests on."""
    caution: Caution | None
    if_ten: Result
    if_nine: Result | None
    if_lower: Result | None
    average: Result | None
    """Over all grades and many copies. Null: its grades are not known yet."""
    average_rate: Ratio | None
    paid: Result
    chance: Ratio | None
    """Of a 10, as assumed: a part of the rate at PSA. That rate is of copies that people chose to
    send, so it is no chance of one copy."""
    needed: Ratio | None
    """The chance at which nothing is won or lost."""
    ten_dollars: Result
    most_ready: Result
    """The highest price of a copy that has a 10 already, at which selling it again at the price of
    recent sales loses nothing."""
    most_ready_dollars: Result
    """The same for a search at a marketplace in dollars."""
    own_ten: Result | None
    """What a 10 costs on average by grading raw copies until one gets it and selling the others.
    Null: the grades are not known."""
    url: str


class ReadyRow(BaseModel):
    """A copy that has its PSA 10 and is for sale for less than others paid."""

    printing: RankedPrinting
    title: str
    """In the words of the seller."""
    marketplace: str
    url: str
    checked_at: datetime
    """When the source last saw it for sale."""
    price: Result
    """An asking price."""
    paid: Result
    """With shipping and import tax."""
    saved: Result
    """Against the same card at the price of recent sales, bought in the same way."""
    saving: Ratio
    if_resold: Result
    """What selling it again at that price leaves. Mostly below zero."""
    warnings: list[ReadyWarning]
    owned: int
    """Ungraded copies that the user has."""
    raw: Result
    is_raw_sound: bool
    graded: IfGraded


class ReadyOffers(BaseModel):
    offers: list[ReadyRow]
    seen: int
    """Offers of known cards, at any price."""
    waiting: int
    """Of these, how many wait until the sales of their card are looked up."""
    seen_at: datetime | None


class Sales(BaseModel):
    """Counted sales of copies with a PSA 9 or 10. Nobody counts those of raw copies."""

    quarter: int
    """In 90 days, by all sellers together."""
    pace: Pace
    recent: int | None
    """Of a PSA 10 in the last three whole months. Null: not counted by month."""
    before: int | None
    """In the three months before them."""


class ClosedGate(BaseModel):
    """Why nothing about a card counts as advice."""

    gate: Gate
    reason: Reason


class ValueRow(BaseModel):
    """What copies really sold for, never what is asked for one."""

    amount: Result
    low: Result
    high: Result
    basis: Basis
    sales: int
    since: date
    last_sold_on: date | None
    """Null: the source gives a median and no days."""
    confidence: Confidence


class DealRow(BaseModel):
    """Buying the cheapest offer and selling it again, after all costs."""

    pay: Result
    cost: Result
    resale: Result
    """Net, at the low end of the value."""
    gap: Result
    margin: Ratio
    usual_gap: Result
    """At the middle of the value."""


class OutcomeRow(BaseModel):
    chance: Ratio
    rejected: Ratio
    ten: Result
    paid: Result
    average: Result
    worst: Result


class Sensitivity(BaseModel):
    change: Change
    average: Result


class GradingRangeRow(BaseModel):
    verdict: GradingVerdict
    careful: OutcomeRow
    usual: OutcomeRow
    hopeful: OutcomeRow
    sensitivity: list[Sensitivity]
    """The usual average when one assumption is worse."""
    needed: Ratio | None
    """The chance of a 10 at which nothing is won. Null: a 10 does not pay either."""
    limit: Ratio
    """The company's rate of tens, of copies that people chose to send."""
    is_own: bool
    sales: int
    """That the price of a 10 rests on."""
    url: str
    status: Status
    closed: list[ClosedGate]


class AssessedRow(BaseModel):
    printing: RankedPrinting
    status: Status
    confidence: Confidence
    """How far to trust it. It says nothing about how good it is."""
    closed: list[ClosedGate]
    scores: dict[Score, Level]
    """Beside each other and never added up. Without the one of grading during a pause."""
    warnings: list[Warning_]
    price: Result
    """The market price of the price source. An estimate."""
    asked: Result | None
    """The cheapest offer, in any condition."""
    value: ValueRow | None
    refusal: Refusal | None
    """Why there is no value."""
    queried_on: date | None
    """When we last read the price."""
    source_changed_on: date | None
    """Since when the source gives this very price."""
    deal: DealRow | None
    grading: GradingRangeRow | None


class PulseRow(BaseModel):
    cards: int
    day: Ratio | None
    """The middle change."""
    week: Ratio | None
    month: Ratio | None
    rising: Ratio | None
    """The share of cards that rose in a month."""


class MarketRow(BaseModel):
    game: str
    language: Language
    pulse: PulseRow
    priced_on: date | None
    """The day of its newest prices."""
    considered: int
    ranked: int
    left_out: dict[str, int]
    """How many cards were not ranked, by the reason."""
    is_unusual: bool
    """The ranking changed more than any did before, so no card passes the gates today."""


class MoverRow(BaseModel):
    printing: RankedPrinting
    price: Result
    day: Ratio | None
    week: Ratio | None
    month: Ratio | None
    place: Ratio | None
    """0 to 100: the share of its market that changed less in 30 days."""


class Movers(BaseModel):
    state: State
    cards: list[MoverRow]


class CharacterRow(BaseModel):
    name: str
    game: str
    language: Language
    pulse: PulseRow
    sales: Sales | None
    """Of its graded cards. Null: those of too few cards are known."""


class ExplorerRow(BaseModel):
    cards: list[AssessedRow]
    cost: Result
    left: Result
    considered: int
    closed: dict[Gate, int]
    reasons: dict[str, int]
    refused: dict[Limit, int]
    """Cards that passed every gate and did not fit, by the first limit."""


class RecordRow(BaseModel):
    ranked_on: date
    method: int
    cards: int
    high: Ratio
    """The middle change until now of the cards that scored 90 or more on that day."""
    all: Ratio


class ModelRow(BaseModel):
    engine: Engine
    version: int
    kind: Kind
    state: ModelState


class MarketIntelligence(BaseModel):
    is_on: bool
    is_paused: bool
    """Nothing is listed as cheap or worth grading until the repairs are retested."""
    has_raw_sales: bool
    """Whether single sales of raw cards are collected. Without them most cards have no value."""
    currency: Currency
    budget: Result
    mode: Mode
    cheapest: Result
    """Cheaper cards are not looked at: costs eat what they bring."""
    models: list[ModelRow]
    markets: list[MarketRow]
    movers: list[Movers]
    characters: list[CharacterRow]
    undervalued: list[AssessedRow]
    grading: list[AssessedRow]
    ready: ReadyOffers
    has_offers: bool
    """Whether eBay can be asked what is for sale."""
    explorer: ExplorerRow
    records: list[RecordRow]
    """How earlier rankings turned out. Empty in the first month."""


class SaleRow(BaseModel):
    sold_on: date
    price: Result
    marketplace: str
    condition: Condition | None
    title: str
    url: str
    provider: str
    retrieved_at: datetime
    held_back: str | None
    in_value: bool
    """Whether the value is made of it. The others are older or of another kind."""


class RankRow(BaseModel):
    """How the card stands by four signals of past prices. A relationship, and no forecast."""

    score: Ratio
    parts: dict[Part, float]
    unknown: list[Part]
    ranked_on: date
    method: int


class CardEvidence(BaseModel):
    currency: Currency
    card: AssessedRow
    is_paused: bool
    sales: list[SaleRow]
    held_back: list[SaleRow]
    history: list[PastPrice]
    """What the card cost then, at the rate of that day. Days without a rate are left out."""
    """Of a year. Each price holds until the next one."""
    heat: MoverRow | None
    rank: RankRow | None
    models: list[ModelRow]


class MarketQuery(BaseModel):
    budget: Annotated[Decimal, Field(gt=0, le=1_000_000_000, max_digits=12, decimal_places=2)] = (
        Decimal(500)
    )
    """In the user's currency, with all costs of buying. The limit is above a million dollars in
    all of them."""
    mode: Mode = "research"
    game: str | None = None
    language: Language | None = None


@router.get("/market-intelligence", dependencies=[WholeMarket])
def get_market_intelligence(
    query: Annotated[MarketQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> MarketIntelligence:
    """How the market moves, and which cards pass every gate. It buys nothing."""
    currency = cast(Currency, actor.user.preferences.currency)
    rate = buying.dollar_rate(db, currency)
    asked = service.Asked(
        budget=query.budget / rate, mode=query.mode, game=query.game, language=query.language
    )
    found = service.look(db, actor, settings, asked)
    explorer = found.explorer
    return MarketIntelligence(
        is_on=service.is_available(settings),
        is_paused=service.IS_PAUSED,
        has_raw_sales=settings.market_sales in TRANSACTIONS,
        currency=currency,
        budget=query.budget,
        mode=query.mode,
        cheapest=RANKED * rate,
        models=_models(),
        markets=[_market(state) for state in found.markets],
        movers=[
            Movers(state=state, cards=[_mover(one, rate) for one in cards])
            for state, cards in found.movers.items()
        ],
        characters=[
            CharacterRow(
                name=one.name,
                game=one.market[0],
                language=cast(Language, one.market[1]),
                pulse=_pulse(one.pulse),
                sales=_sales(one.following.demand) if one.following else None,
            )
            for one in found.characters
        ],
        undervalued=[_assessed(card, rate) for card in found.undervalued],
        grading=[_assessed(card, rate) for card in found.grading],
        ready=ReadyOffers(
            offers=[_ready(one, rate) for one in found.ready.offers],
            seen=found.ready.seen,
            waiting=found.ready.waiting,
            seen_at=found.ready.seen_at,
        ),
        has_offers=settings.has_ebay,
        explorer=ExplorerRow(
            cards=[_assessed(card, rate) for card in explorer.cards],
            cost=explorer.basket.cost * rate,
            left=explorer.basket.left * rate,
            considered=explorer.considered,
            closed=dict(explorer.closed),
            reasons={str(reason): count for reason, count in explorer.reasons.items()},
            refused=explorer.basket.refused,
        ),
        records=[
            RecordRow(
                ranked_on=item.ranked_on,
                method=item.method,
                cards=item.cards,
                high=item.high,
                all=item.all,
            )
            for item in found.records
        ],
    )


@router.get("/market-intelligence/cards/{product_id}", dependencies=[WholeMarket])
def get_card_evidence(
    product_id: UUID, actor: CurrentActor, db: Db, settings: Config
) -> CardEvidence:
    """Everything that the conclusions about one card rest on, also what was left out."""
    currency = cast(Currency, actor.user.preferences.currency)
    rate = buying.dollar_rate(db, currency)
    found = service.evidence_of(db, actor, settings, product_id)
    then = buying.dollar_rates(db, currency, {at.date() for at, _ in found.history})
    card, signal = found.card, found.card.signal
    row = _assessed(card, rate)
    if service.IS_PAUSED:
        told = {name: level for name, level in row.scores.items() if name != "grading_economics"}
        row = row.model_copy(update={"deal": None, "grading": None, "scores": told})
    return CardEvidence(
        currency=currency,
        card=row,
        is_paused=service.IS_PAUSED,
        sales=[_sale(sale, rate, card.valuation.value) for sale in found.sales],
        held_back=[_sale(sale, rate, None) for sale in found.held_back],
        history=[
            PastPrice(at=at, value=value * then[at.date()])
            for at, value in found.history
            if at.date() in then
        ],
        heat=_mover(service.Mover(card.product, card.heat), rate) if card.heat else None,
        rank=RankRow(
            score=signal.score,
            parts=signal.facts["parts"],
            unknown=signal.facts["unknown"],
            ranked_on=signal.ranked_on,
            method=signal.method,
        )
        if signal
        else None,
        models=_models(),
    )


def printing_of(product: PriceProduct) -> RankedPrinting:
    name = split_name(product.name, product.number)
    return RankedPrinting(
        id=product.id,
        name=name.name,
        version=", ".join(filter(None, (name.artwork, name.detail))),
        number=product.number,
        set_name=product.set_name,
        game=product.game_slug,
        language=cast(Language, product.language),
        rarity=product.rarity,
        finish=product.finish,
        picture_url=product.picture_url,
        large_picture_url=larger(product.picture_url),
        url=product.url,
    )


def _models() -> list[ModelRow]:
    return [
        ModelRow(engine=name, version=model.version, kind=model.kind, state=model.state)
        for name, model in MODELS.items()
    ]


def _closed(verdict: Verdict) -> list[ClosedGate]:
    return [ClosedGate(gate=gate, reason=reason) for gate, reason in verdict.closed.items()]


def _assessed(card: Assessed, rate: Decimal) -> AssessedRow:
    value, evidence = card.valuation.value, card.evidence
    return AssessedRow(
        printing=printing_of(card.product),
        status=card.for_resale,
        confidence=card.confidence,
        closed=_closed(card.verdict),
        scores=scores(card.known),
        warnings=sorted(card.known.warnings),
        price=evidence.price * rate,
        asked=None if evidence.asked is None else evidence.asked * rate,
        value=_value(value, rate) if value else None,
        refusal=card.valuation.refusal,
        queried_on=evidence.priced_on,
        source_changed_on=evidence.moved_on,
        deal=_deal(card.deal, rate) if card.deal else None,
        grading=_range(card, card.grading, card.pick, rate) if card.grading and card.pick else None,
    )


def _value(value: Value, rate: Decimal) -> ValueRow:
    return ValueRow(
        amount=value.amount * rate,
        low=value.low * rate,
        high=value.high * rate,
        basis=value.basis,
        sales=value.sales,
        since=value.since,
        last_sold_on=value.last_sold_on,
        confidence=value.confidence,
    )


def _deal(deal: Deal, rate: Decimal) -> DealRow:
    return DealRow(
        pay=deal.pay * rate,
        cost=deal.cost * rate,
        resale=deal.resale * rate,
        gap=deal.gap * rate,
        margin=deal.margin,
        usual_gap=deal.usual_gap * rate,
    )


def _range(card: Assessed, found: GradingRange, pick: Pick, rate: Decimal) -> GradingRangeRow:
    return GradingRangeRow(
        verdict=found.verdict,
        careful=_outcome(found.careful, rate),
        usual=_outcome(found.usual, rate),
        hopeful=_outcome(found.hopeful, rate),
        sensitivity=[
            Sensitivity(change=change, average=average * rate)
            for change, average in found.sensitivity
        ],
        needed=found.needed,
        limit=found.limit,
        is_own=found.is_own,
        sales=pick.ten.sales,
        url=pick.url,
        status=card.for_grading,
        closed=_closed(card.grading_verdict),
    )


def _outcome(result: Outcome, rate: Decimal) -> OutcomeRow:
    return OutcomeRow(
        chance=result.chance,
        rejected=result.rejected,
        ten=result.ten * rate,
        paid=result.paid * rate,
        average=result.average * rate,
        worst=result.worst * rate,
    )


def _pulse(pulse: Pulse) -> PulseRow:
    return PulseRow(
        cards=pulse.cards, day=pulse.day, week=pulse.week, month=pulse.month, rising=pulse.rising
    )


def _market(state: service.MarketState) -> MarketRow:
    ranking = state.ranking
    return MarketRow(
        game=state.market[0],
        language=cast(Language, state.market[1]),
        pulse=_pulse(state.pulse),
        priced_on=ranking.priced_on if ranking else None,
        considered=ranking.considered if ranking else 0,
        ranked=ranking.ranked if ranking else 0,
        is_unusual=ranking.is_unusual if ranking else False,
        left_out=ranking.left_out if ranking else {},
    )


def _mover(item: service.Mover, rate: Decimal) -> MoverRow:
    heat = item.heat
    return MoverRow(
        printing=printing_of(item.product),
        price=(item.product.amount or Decimal(0)) * rate,
        day=heat.day,
        week=heat.week,
        month=heat.month,
        place=heat.place,
    )


def _sale(sale: MarketSale, rate: Decimal, value: Value | None) -> SaleRow:
    return SaleRow(
        sold_on=sale.sold_on,
        price=sale.price * rate,
        marketplace=sale.marketplace,
        condition=cast(Condition | None, sale.condition),
        title=sale.title,
        url=sale.url,
        provider=sale.provider,
        retrieved_at=sale.retrieved_at,
        held_back=sale.held_back,
        in_value=service.is_in(value, sale),
    )


def _graded(pick: Pick, rate: Decimal) -> IfGraded:
    offer = pick.offer
    average = offer if isinstance(offer, Offer) else None
    return IfGraded(
        ten=pick.ten.value * rate,
        sales=pick.ten.sales,
        caution=offer.caution,
        if_ten=offer.if_ten * rate,
        if_nine=average.if_nine * rate if average else None,
        if_lower=average.if_lower * rate if average else None,
        average=average.profit * rate if average else None,
        average_rate=average.rate if average else None,
        paid=offer.paid * rate,
        chance=average.odds.ten if average else None,
        needed=average.needed if average else None,
        ten_dollars=pick.ten.value,
        most_ready=offer.most_ready * rate,
        most_ready_dollars=offer.most_ready,
        own_ten=average.own_ten * rate if average and average.own_ten is not None else None,
        url=pick.url,
    )


def _ready(one: Ready, rate: Decimal) -> ReadyRow:
    offer, bargain = one.offer, one.bargain
    return ReadyRow(
        printing=printing_of(one.pick.product),
        title=offer.title,
        marketplace=offer.marketplace,
        url=offer.url,
        checked_at=offer.checked_at,
        price=offer.amount * rate,
        paid=bargain.paid * rate,
        saved=bargain.saved * rate,
        saving=bargain.saving,
        if_resold=bargain.if_resold * rate,
        warnings=list(bargain.warnings),
        owned=one.pick.owned,
        raw=one.pick.card.price * rate,
        is_raw_sound=one.pick.card.is_price_sound,
        graded=_graded(one.pick, rate),
    )


def _sales(demand: Demand) -> Sales:
    turnover = demand.turnover
    return Sales(
        quarter=demand.quarter,
        pace=demand.pace,
        recent=turnover.recent if turnover else None,
        before=turnover.before if turnover else None,
    )
