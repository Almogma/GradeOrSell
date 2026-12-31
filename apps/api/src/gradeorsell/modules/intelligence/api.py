from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field

from gradeorsell.api_deps import Config, CurrentActor, Db
from gradeorsell.core.money import Currency, Ratio, Result
from gradeorsell.modules.buying import service as buying
from gradeorsell.modules.buying.demand import Demand, Pace
from gradeorsell.modules.buying.ready import ReadyWarning
from gradeorsell.modules.buying.ready_offers import Ready
from gradeorsell.modules.buying.rules import Caution, Offer
from gradeorsell.modules.buying.service import Pick
from gradeorsell.modules.catalog.naming import split_name
from gradeorsell.modules.intelligence import service
from gradeorsell.modules.intelligence.basket import Risk
from gradeorsell.modules.intelligence.characters import Following
from gradeorsell.modules.intelligence.outlook import DEAREST, Range
from gradeorsell.modules.intelligence.signals import RANKED, Part
from gradeorsell.modules.inventory.api import Language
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


class Shares(BaseModel):
    """Past results of cards that stood as high, as parts of the price. No forecast of one card."""

    low: Ratio
    """One in ten did worse."""
    middle: Ratio
    high: Ratio
    """One in ten did better."""


class Amounts(BaseModel):
    low: Result
    middle: Result
    high: Result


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


class FollowingRow(BaseModel):
    """How much the graded cards of a character sell."""

    name: str
    game: str
    cards: int
    """Whose sales are known. The character has more."""
    sales: Sales
    change: Ratio | None
    """Of its sales in three months, against those of all known cards of the game. Null: too few
    sales to say, or the source did not count long enough."""


class OpportunityRow(BaseModel):
    printing: RankedPrinting
    score: Ratio
    """0 to 100: above so many percent of the cards of its game and language."""
    parts: dict[Part, float]
    """Each from 0 to 100. A part that is not known is drawn to 50."""
    unknown: list[Part]
    character: str
    others: int
    """Other cards of the character that are worth something."""
    character_change: Ratio | None
    """What these changed in 91 days, on average."""
    comparable: Result | None
    """What cards like it cost: same market, rarity and age."""
    peers: int
    price: Result
    """The market price, when the ranking was made."""
    lowest_offer: Result | None
    """An asking price, in any condition."""
    week_change: Ratio | None
    month_change: Ratio | None
    pay: Result
    """The market price, or the cheapest offer when that is higher."""
    cost: Result
    """With shipping and import tax."""
    change: Shares
    net: Amounts
    """What cards like it left after buying and selling."""
    owned: int
    graded: IfGraded | None
    sales: Sales | None
    """Null: not asked about yet."""
    following: FollowingRow | None
    """Null: the sales of too few cards of its character are known."""
    history: list[PastPrice]
    """Of a year. Each price holds until the next one."""


class BasketRow(BaseModel):
    ids: list[UUID]
    cost: Result
    left: Result
    """Money that is better kept: nothing else meets the limits."""
    net: Amounts
    """As if all cards did badly, usually or well at once."""


class MarketRow(BaseModel):
    game: str
    language: Language
    ranked: int
    week: Ratio | None
    """The middle change of its ranked cards."""
    month: Ratio | None
    worth: int
    """Cards that meet the chosen risk, at any budget."""


class MoverRow(BaseModel):
    printing: RankedPrinting
    price: Result
    change: Ratio
    score: Ratio


class GradingRow(BaseModel):
    printing: RankedPrinting
    price: Result
    graded: IfGraded


class RecordRow(BaseModel):
    ranked_on: date
    cards: int
    high: Ratio
    """The middle change until now of the cards that scored 90 or more on that day."""
    all: Ratio


class MarketIntelligence(BaseModel):
    is_on: bool
    is_paused: bool
    """No card is chosen or listed as an opportunity until the ranking is repaired."""
    ranked_on: date | None
    """Null: the first ranking is still to come."""
    currency: Currency
    budget: Result
    dearest: Result
    """Dearer cards are ranked and never chosen: too few past results."""
    cheapest: Result
    """Cheaper cards are not ranked: costs eat what they bring."""
    markets: list[MarketRow]
    basket: BasketRow
    chosen: list[OpportunityRow]
    opportunities: list[OpportunityRow]
    fitting: int
    """How many meet the risk and the budget. Not all of them are listed."""
    grading: list[GradingRow]
    ready: ReadyOffers
    has_offers: bool
    """Whether eBay can be asked what is for sale."""
    week: list[MoverRow]
    month: list[MoverRow]
    fallen: list[MoverRow]
    """The most in a month."""
    records: list[RecordRow]
    """How earlier rankings of this app turned out. Empty in the first month."""
    characters: list[FollowingRow]
    """Whose graded cards sell the most."""
    counted: int
    """Cards whose sales are known."""


class MarketQuery(BaseModel):
    budget: Annotated[Decimal, Field(gt=0, le=1_000_000, max_digits=12, decimal_places=2)] = (
        Decimal(500)
    )
    """In the user's currency, with all costs of buying."""
    risk: Risk = "balanced"
    weeks: Literal["13", "26", "52"] = "52"
    game: str | None = None
    language: Language | None = None


@router.get("/market-intelligence")
def get_market_intelligence(
    query: Annotated[MarketQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> MarketIntelligence:
    """What a budget can buy by the signals that held in the backtest, and how the market stands."""
    currency = cast(Currency, actor.user.preferences.currency)
    rate = buying.dollar_rate(db, currency)
    asked = service.Asked(
        budget=query.budget / rate,
        risk=query.risk,
        weeks=service.WEEKS[query.weeks],
        game=query.game,
        language=query.language,
    )
    found = service.look(db, actor, settings, asked)
    return MarketIntelligence(
        is_on=service.is_available(settings),
        is_paused=service.IS_PAUSED,
        ranked_on=found.ranked_on,
        currency=currency,
        budget=query.budget,
        dearest=DEAREST * rate,
        cheapest=RANKED * rate,
        markets=[
            MarketRow(
                game=state.market[0],
                language=cast(Language, state.market[1]),
                ranked=state.ranked,
                week=state.week,
                month=state.month,
                worth=state.worth,
            )
            for state in found.markets
        ],
        basket=BasketRow(
            ids=[item.product.id for item in found.chosen],
            cost=found.basket.cost * rate,
            left=found.basket.left * rate,
            net=_amounts(found.basket.net, rate),
        ),
        chosen=[_opportunity(item, found, rate) for item in found.chosen],
        opportunities=[_opportunity(item, found, rate) for item in found.opportunities],
        fitting=found.fitting,
        grading=[
            GradingRow(
                printing=printing_of(pick.product),
                price=pick.card.price * rate,
                graded=_graded(pick, rate),
            )
            for pick in found.grading
        ],
        ready=ReadyOffers(
            offers=[_ready(one, rate) for one in found.ready.offers],
            seen=found.ready.seen,
            waiting=found.ready.waiting,
            seen_at=found.ready.seen_at,
        ),
        has_offers=settings.has_ebay,
        week=[_mover(item, rate) for item in found.week],
        month=[_mover(item, rate) for item in found.month],
        fallen=[_mover(item, rate) for item in found.fallen],
        records=[
            RecordRow(ranked_on=item.ranked_on, cards=item.cards, high=item.high, all=item.all)
            for item in found.records
        ],
        characters=[_following(one) for one in found.characters],
        counted=found.counted,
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


def _amounts(net: Range, rate: Decimal) -> Amounts:
    return Amounts(low=net.low * rate, middle=net.middle * rate, high=net.high * rate)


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


def _following(one: Following) -> FollowingRow:
    return FollowingRow(
        name=one.name,
        game=one.character[0],
        cards=one.cards,
        sales=_sales(one.demand),
        change=None if one.change is None else Decimal(str(one.change)),
    )


def _opportunity(item: service.Found, found: service.Intelligence, rate: Decimal) -> OpportunityRow:
    signal, facts, product = item.signal, item.signal.facts, item.product
    others, comparable = facts["character_change"], facts["comparable"]
    return OpportunityRow(
        printing=printing_of(product),
        score=signal.score,
        parts=facts["parts"],
        unknown=facts["unknown"],
        character=signal.character,
        others=facts["others"],
        character_change=None if others is None else Decimal(str(others)),
        comparable=None if comparable is None else Decimal(comparable) * rate,
        peers=facts["peers"],
        price=signal.price * rate,
        lowest_offer=None if product.low is None else product.low * rate,
        week_change=signal.change_since(signal.week_ago),
        month_change=signal.change_since(signal.month_ago),
        pay=item.pay * rate,
        cost=item.appraisal.cost * rate,
        change=Shares(
            low=item.appraisal.change.low,
            middle=item.appraisal.change.middle,
            high=item.appraisal.change.high,
        ),
        net=_amounts(item.appraisal.net, rate),
        owned=item.owned,
        graded=_graded(item.graded, rate) if item.graded else None,
        sales=_sales(item.demand) if item.demand else None,
        following=_following(item.following) if item.following else None,
        history=[
            PastPrice(at=at, value=value * rate) for at, value in found.history.get(product.id, [])
        ],
    )


def _mover(item: service.Mover, rate: Decimal) -> MoverRow:
    return MoverRow(
        printing=printing_of(item.product),
        price=item.price * rate,
        change=item.change,
        score=item.score,
    )
