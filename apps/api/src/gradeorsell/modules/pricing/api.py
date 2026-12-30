from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, BeforeValidator, ConfigDict
from sqlalchemy.orm import Session

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Calculated, Ratio, Result
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.marketplaces.registry import PROVIDERS
from gradeorsell.modules.pricing import analysis, medians, portfolio, service, trends
from gradeorsell.modules.pricing.history import changes
from gradeorsell.modules.pricing.models import PriceProduct
from gradeorsell.modules.pricing.sales_api import ConfidenceOut
from gradeorsell.modules.pricing.service import PriceDetails

router = APIRouter(prefix="/cards", tags=["prices"])
portfolio_router = APIRouter(prefix="/portfolio", tags=["prices"])

MAX_CANDIDATES = 30


class Product(BaseModel):
    id: UUID
    name: str
    set_name: str
    number: str
    finish: str
    url: str
    picture_url: str
    """Empty when the source has none."""
    traits: dict[str, list[str]]
    """What the card is in its game, such as its colour."""
    amount: Calculated | None
    value: Calculated | None
    """What a copy counts for: the amount, or what copies sold for when it is far above that."""
    low: Calculated | None
    """The lowest asking price. Not a sale and not a value."""
    currency: str | None
    seen_at: datetime

    @classmethod
    def of(cls, product: PriceProduct) -> "Product":
        return cls.model_validate(product, from_attributes=True)


class PricePoint(BaseModel):
    observed_at: datetime
    amount: Calculated | None


class PriceChange(BaseModel):
    days: int
    before: Calculated
    fraction: Ratio
    """0.1 is 10% more than before."""


class Converted(BaseModel):
    amount: Calculated
    value: Calculated
    """What a copy counts for."""
    currency: str
    rate_day: date


class PriceRange(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    days: int
    low: Calculated
    low_at: datetime
    high: Calculated
    high_at: datetime


class VolatilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    weekly: Ratio
    """How much the price usually moves in a week. 0.1 is 10%."""
    stability: analysis.Stability


class MarketAnalysis(BaseModel):
    """What the history of the estimate says. See docs/MARKET_ANALYSIS.md."""

    confidence: ConfidenceOut
    volatility: VolatilityOut | None
    """Null with less than eight weeks of prices in the last quarter."""
    ranges: list[PriceRange]
    """Periods that are not known from their start are left out."""


class SoldRawOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    value: Calculated
    currency: str
    sales: int
    days: int
    source: str


class CardPrice(BaseModel):
    source: str | None
    """Null when no price source is turned on."""
    is_near_mint: bool
    """The estimate is for a Near Mint copy. False: the source does not say."""
    status: Literal["automatic", "review", "confirmed", "none"]
    product: Product | None
    converted: Converted | None
    """The estimate in the user's currency, when that is another one."""
    history: list[PricePoint]
    """Each change that we know of. A null amount means that there was no price."""
    changes: list[PriceChange]
    """Periods without a known earlier price are left out."""
    analysis: MarketAnalysis | None
    """Null without an estimate."""
    sold: SoldRawOut | None
    """What ungraded copies sold for lately, by a source of medians. Null: not known."""
    candidates: list[Product]


class PriceChoice(BaseModel):
    product_id: UUID | None
    """Null says that no product is this card."""


def _converted(db: Session, actor: Actor, product: PriceProduct | None) -> Converted | None:
    wanted = actor.user.preferences.currency
    if product is None or product.amount is None or product.currency in (None, wanted):
        return None
    rates = currencies.latest(db)
    amount = rates.convert(product.amount, product.currency, wanted)
    if amount is None or rates.day is None:
        return None
    value = amount * product.counted
    return Converted(amount=amount, value=value, currency=wanted, rate_day=rates.day)


def _analysis(found: PriceDetails, is_near_mint: bool, now: datetime) -> MarketAnalysis | None:
    if found.product is None or found.product.amount is None:
        return None
    history = [(item.observed_at, item.amount) for item in found.history]
    volatility = analysis.volatility(history, now)
    return MarketAnalysis(
        confidence=ConfidenceOut.model_validate(
            analysis.estimate_confidence(
                history,
                seen_at=found.product.seen_at,
                is_near_mint=is_near_mint,
                is_above_sales=found.product.is_above_sales,
                now=now,
            )
        ),
        volatility=VolatilityOut.model_validate(volatility) if volatility else None,
        ranges=[PriceRange.model_validate(item) for item in analysis.ranges(history, now)],
    )


def _price(db: Session, actor: Actor, card_id: UUID) -> CardPrice:
    card = inventory.get(db, actor, card_id)
    found = service.details(db, actor, card.variant)
    source = PROVIDERS[found.provider]() if found.provider else None
    is_near_mint = source is not None and source.is_near_mint
    now = utcnow()
    product = found.product
    sold = medians.of_ungraded(db, [product]).get(product.id) if product else None
    return CardPrice(
        source=source.name if source else None,
        is_near_mint=is_near_mint,
        status=cast(
            Literal["automatic", "review", "confirmed", "none"],
            found.match.status if found.match else "none",
        ),
        product=Product.of(found.product) if found.product else None,
        converted=_converted(db, actor, found.product),
        history=[
            PricePoint(observed_at=item.observed_at, amount=item.amount) for item in found.history
        ],
        changes=[
            PriceChange.model_validate(item, from_attributes=True)
            for item in changes(found.history, found.product.amount if found.product else None, now)
        ],
        analysis=_analysis(found, is_near_mint, now),
        sold=SoldRawOut.model_validate(sold) if sold else None,
        candidates=[Product.of(item) for item in found.candidates[:MAX_CANDIDATES]],
    )


@router.get("/{card_id}/price")
def get_price(card_id: UUID, actor: CurrentActor, db: Db) -> CardPrice:
    """The estimate for this printing, its history, and products it could be instead."""
    return _price(db, actor, card_id)


@router.put("/{card_id}/price")
def choose_price(card_id: UUID, body: PriceChoice, actor: CurrentActor, db: Db) -> CardPrice:
    """Decide which product this printing is. Counts for all copies of the printing."""
    card = inventory.get(db, actor, card_id)
    service.choose(db, actor, card.variant, body.product_id)
    return _price(db, actor, card_id)


class Total(BaseModel):
    currency: str
    amount: Calculated


class Slice(BaseModel):
    key: str | None
    """Null: everything that is not among the largest."""
    name: str
    copies: int
    priced: int
    amount: Calculated | None


class Gain(BaseModel):
    """Of the copies that have both a known cost and an estimate. Nothing was sold."""

    amount: Result
    cost: Result
    copies: int


class GradedHoldings(BaseModel):
    """What the graded copies sell for, by the median of completed sales of the same grade.

    Not in any total, because those are estimates of ungraded copies.
    """

    valued: int
    """Copies whose sales are enough and agree. The others have no value here."""
    amount: Calculated


class Portfolio(BaseModel):
    source: str | None
    estimates: list[Total]
    """Ungraded cards and sealed products with an estimate. Nothing else is in it."""
    invested: list[Total]
    """What is known to have been paid, in the currencies it was paid in."""
    currency: str
    """The user's. The totals and the slices are in it."""
    estimate_total: Calculated | None
    """Null when a part of it cannot be converted. The same goes for the next one."""
    invested_total: Calculated | None
    """Each cost at the exchange rate of the day it was paid."""
    rate_day: date | None
    """The day of the exchange rates, when the estimates were converted."""
    copies: int
    raw: int
    graded: int
    sealed: int
    priced: int
    review: int
    without_cost: int
    stale: int
    """Priced copies whose price the source has not confirmed for two weeks."""
    by_game: list[Slice]
    by_collection: list[Slice]
    by_set: list[Slice]
    """The largest by estimate, and then the others together."""
    by_rarity: list[Slice]
    """Of cards only, because sealed products have none."""
    by_kind: list[Slice]
    gain: Gain | None
    graded_holdings: GradedHoldings


def _part(
    collection: UUID | None = None,
    game: str | None = None,
    language: str | None = None,
    state: inventory.State | None = None,
) -> inventory.CardFilter:
    """Which cards to look at. All of them without any of these."""
    return inventory.CardFilter(collection_id=collection, game=game, language=language, state=state)


Part = Annotated[inventory.CardFilter, Depends(_part)]


@portfolio_router.get("")
def get_portfolio(actor: CurrentActor, db: Db, part: Part) -> Portfolio:
    currency = actor.user.preferences.currency
    result = portfolio.summarize(db, actor, part, currency)
    sources = [PROVIDERS[key]().name for key in service.current_sources()]

    def slices(items: list[portfolio.Slice]) -> list[Slice]:
        return [Slice.model_validate(item, from_attributes=True) for item in items]

    def totals(amounts: dict[str, Decimal]) -> list[Total]:
        return [Total(currency=currency, amount=amount) for currency, amount in amounts.items()]

    return Portfolio(
        source=", ".join(sources) or None,
        estimates=totals(result.estimates),
        invested=totals(result.invested),
        currency=currency,
        estimate_total=result.estimate_total,
        invested_total=result.invested_total,
        rate_day=result.rate_day,
        copies=result.copies,
        raw=result.raw,
        graded=result.graded,
        sealed=result.sealed,
        priced=result.priced,
        review=result.review,
        without_cost=result.without_cost,
        stale=result.stale,
        by_game=slices(result.by_game),
        by_collection=slices(result.by_collection),
        by_set=slices(result.by_set),
        by_rarity=slices(result.by_rarity),
        by_kind=slices(result.by_kind),
        gain=Gain.model_validate(result.gain, from_attributes=True) if result.gain else None,
        graded_holdings=GradedHoldings.model_validate(result.graded_holdings, from_attributes=True),
    )


# A query holds text, which is not one of these numbers yet.
Days = Annotated[Literal[7, 30, 90, 365], BeforeValidator(int), Query()]


class ValuePoint(BaseModel):
    at: datetime
    amount: Result


class ValueOverTime(BaseModel):
    """What the cards that are owned today were worth before."""

    copies: int
    """Those with a price at the start and now. Only they are in the points."""
    priced: int
    currency: str
    rate_day: date | None
    """Of the one exchange rate that is used for all points."""
    points: list[ValuePoint]


@portfolio_router.get("/history")
def get_value_over_time(actor: CurrentActor, db: Db, part: Part, days: Days = 90) -> ValueOverTime:
    found = trends.value_over_time(db, actor, part, days, actor.user.preferences.currency, utcnow())
    return ValueOverTime.model_validate(found, from_attributes=True)


class MoverOut(BaseModel):
    card_id: UUID
    name: str
    number: str
    set_name: str
    copies: int
    before: Result
    amount: Result
    fraction: Ratio


class MoversOut(BaseModel):
    currency: str
    up: list[MoverOut]
    down: list[MoverOut]


@portfolio_router.get("/movers")
def get_movers(actor: CurrentActor, db: Db, part: Part, days: Days = 30) -> MoversOut:
    """The largest price changes of cards that are owned today."""
    found = trends.movers(db, actor, part, days, actor.user.preferences.currency, utcnow())
    ids = [item.card_id for item in (*found.up, *found.down)]
    cards = {card.id: card.variant.definition for card in inventory.get_many(db, actor, ids)}

    def shown(items: list[trends.Mover]) -> list[MoverOut]:
        return [
            MoverOut(
                name=cards[item.card_id].name,
                number=cards[item.card_id].number,
                set_name=cards[item.card_id].card_set.name,
                **vars(item),
            )
            for item in items
        ]

    return MoversOut(currency=found.currency, up=shown(found.up), down=shown(found.down))
