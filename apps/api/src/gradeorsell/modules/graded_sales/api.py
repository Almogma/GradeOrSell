from datetime import date, datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient
from gradeorsell.core.errors import NotFoundError
from gradeorsell.core.money import Amount, Currency, Result
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.graded_sales import collect, prices, service
from gradeorsell.modules.graded_sales.assetra import Assetra
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.graded_sales.prices import Sort, State, StateGroup, Why
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.values import Grade, GradingCompany
from gradeorsell.modules.pricing.sales_api import ConfidenceOut

router = APIRouter(tags=["graded sales"])

CHECKS_PER_USER = Limit("graded-sales-user", 30, 3600)


class EntryOut(BaseModel):
    """A card in the source's catalog, in the words of the label on the slab."""

    model_config = ConfigDict(from_attributes=True)

    external_id: str
    title: str
    set_name: str
    number: str
    variety: str
    sales: int
    """Of every grade."""
    url: str


class CollectedOut(BaseModel):
    """What is known about the sales of one printing at the source."""

    source: str
    status: Literal["automatic", "confirmed", "review", "none", "new"]
    """New: not asked yet."""
    doubt: Literal["", "price"]
    """price: a PSA 10 of the best entry sells for less than the raw card."""
    entry: EntryOut | None
    candidates: list[EntryOut]
    checked_at: datetime | None

    @classmethod
    def of(cls, link: SaleLink | None) -> "CollectedOut":
        if link is None:
            return cls(
                source=Assetra.name,
                status="new",
                doubt="",
                entry=None,
                candidates=[],
                checked_at=None,
            )
        return cls.model_validate(
            {
                "source": Assetra.name,
                "status": link.status,
                "doubt": link.doubt,
                "entry": link.entry,
                "candidates": link.candidates,
                "checked_at": link.checked_at,
            }
        )


class Collected(BaseModel):
    is_on: bool
    result: CollectedOut | None
    """Null when nothing is collected for this card."""


class Choice(BaseModel):
    external_id: str | None
    """Null: none of them is this printing."""


class ProgressOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    printings: int
    found: int
    review: int
    unknown: int


class Undecided(BaseModel):
    card: CardOut
    result: CollectedOut


class GradedSales(BaseModel):
    is_on: bool
    source: str
    progress: ProgressOut
    waiting: list[Undecided]
    """Printings for which a person has to choose the entry."""


class GradePriceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    grade: Grade
    value: Amount | None
    """Null: not enough sales for a value. Then the range of the few can be known."""
    low: Amount | None
    high: Amount | None
    sales: int
    days: int | None
    """How far back they go."""
    newest: date | None
    source: str
    """Who took the median. Empty: it is of the sales in this application."""
    versus_raw: Result | None
    """What it leaves after grading and selling, against selling raw."""
    confidence: ConfidenceOut | None
    """In the median. Null without one, and for what the user typed."""


class PriceRow(BaseModel):
    card: CardOut
    copies: int
    company: GradingCompany
    currency: Currency
    raw_value: Amount | None
    needed: Result | None
    """What the top grade must sell for to bring as much as selling raw."""
    prices: list[GradePriceOut]
    state: State
    why: Why | None
    """Why there is no value for the top grade."""


class GradedPrices(BaseModel):
    items: list[PriceRow]
    total: int
    counts: dict[State, int]
    """By state, before the filter by state."""


class PriceQuery(BaseModel):
    q: Annotated[str, Field(max_length=100)] = ""
    collection: UUID | None = None
    game: str | None = None
    state: StateGroup | None = None
    sort: Sort = "gain"
    limit: Annotated[int, Field(ge=1, le=100)] = 25
    offset: Annotated[int, Field(ge=0)] = 0


def _collected(db: Session, actor: Actor, card: OwnedCard) -> Collected:
    link = service.link_of(db, actor.workspace_id, card.variant_id)
    return Collected(is_on=True, result=CollectedOut.of(link))


@router.get("/graded-sales")
def get_graded_sales(
    actor: CurrentActor,
    db: Db,
    settings: Config,
    limit: Annotated[int, Query(ge=0, le=50)] = 10,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> GradedSales:
    waiting = collect.waiting_for_choice(db, actor, limit=limit, offset=offset)
    cards = inventory.get_many(db, actor, [card_id for card_id, _ in waiting])
    return GradedSales.model_construct(
        is_on=service.is_on(settings),
        source=Assetra.name,
        progress=ProgressOut.model_validate(collect.progress(db, actor)),
        waiting=[
            Undecided.model_construct(card=card, result=CollectedOut.of(link))
            for card, (_, link) in zip(describe(db, actor, cards), waiting, strict=True)
        ],
    )


@router.get("/graded-prices")
def list_graded_prices(
    query: Annotated[PriceQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> GradedPrices:
    """Every ungraded card with what its top grades sell for. It fills itself."""
    found, counts = prices.search(
        db,
        actor,
        settings,
        inventory.CardFilter(search=query.q, collection_id=query.collection, game=query.game),
        cast(Currency, actor.user.preferences.currency),
        state=query.state,
        sort=query.sort,
    )
    page = found[query.offset : query.offset + query.limit]
    cards = inventory.get_many(db, actor, [row.item.card_id for row in page])
    return GradedPrices.model_construct(
        items=[
            PriceRow.model_construct(
                card=card,
                copies=row.item.copies,
                company=row.item.company,
                currency=row.item.currency,
                raw_value=row.item.raw_value,
                needed=row.item.advice.needed_top_value,
                prices=[GradePriceOut.model_validate(price) for price in row.prices],
                state=row.state,
                why=row.why,
            )
            for card, row in zip(describe(db, actor, cards), page, strict=True)
        ],
        total=len(found),
        counts=dict(counts),
    )


@router.get("/cards/{card_id}/graded-sales")
def get_collected(card_id: UUID, actor: CurrentActor, db: Db, settings: Config) -> Collected:
    card = inventory.get(db, actor, card_id)
    if not service.is_on(settings) or card.variant.definition.kind != "card":
        return Collected(is_on=service.is_on(settings), result=None)
    return _collected(db, actor, card)


@router.post("/cards/{card_id}/graded-sales/check")
def check_now(
    card_id: UUID, actor: CurrentActor, db: Db, redis: RedisClient, settings: Config
) -> Collected:
    """Ask the source about this printing now, without waiting for its turn."""
    card = inventory.get(db, actor, card_id)
    if not service.is_on(settings):
        raise NotFoundError
    enforce(redis, CHECKS_PER_USER, str(actor.user.id))
    service.refresh(db, redis, actor, card.variant)
    return _collected(db, actor, card)


@router.put("/cards/{card_id}/graded-sales")
def choose_entry(
    card_id: UUID, body: Choice, actor: CurrentActor, db: Db, settings: Config
) -> Collected:
    """Say which entry this printing is. Its sales come with the next check."""
    card = inventory.get(db, actor, card_id)
    if not service.is_on(settings):
        raise NotFoundError
    service.choose(db, actor, card.variant, body.external_id)
    return _collected(db, actor, card)
