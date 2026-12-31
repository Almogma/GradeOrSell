from collections.abc import Sequence
from datetime import date, datetime
from typing import Annotated, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.orm import Session

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient
from gradeorsell.core.errors import NotFoundError
from gradeorsell.core.money import Calculated, Currency, Ratio, Result
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.graded_sales import collect, population, prices, service, worth_list
from gradeorsell.modules.graded_sales.matching import Print, print_of
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.graded_sales.prices import Sort, State, StateGroup, Why
from gradeorsell.modules.graded_sales.registry import name_of
from gradeorsell.modules.graded_sales.source import Listed
from gradeorsell.modules.grading.worth import Graded, Verdict
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.inventory.values import Grade, GradingCompany
from gradeorsell.modules.pricing.sales_api import ConfidenceOut
from gradeorsell.modules.recommendations import service as recommendations

router = APIRouter(tags=["graded sales"])

CHECKS_PER_USER = Limit("graded-sales-user", 30, 3600)


def _source_name() -> str:
    """Empty while none is on."""
    source = service.source_in_use()
    return source.name if source else ""


class EntryOut(BaseModel):
    """A card in the source's catalog, in the words of the label on the slab."""

    external_id: str
    title: str
    set_name: str
    number: str
    variety: str
    sales: int
    """Of every grade."""
    url: str
    graded: int
    """Copies that the grading company has graded. 0: not known."""
    ten_value: Calculated | None
    """What the source thinks that a PSA 10 is worth, in dollars. An estimate, not a sale."""
    print: Print | None
    """Only when the same version is there in the other print too."""

    @classmethod
    def of(cls, entry: Listed, others: Sequence[Listed]) -> "EntryOut":
        return cls(
            external_id=entry.external_id,
            title=entry.title,
            set_name=entry.set_name,
            number=entry.number,
            variety=entry.variety,
            sales=entry.sales,
            url=entry.url,
            graded=entry.graded,
            ten_value=entry.ten_value,
            print=print_of(entry, others),
        )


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
                source=_source_name(),
                status="new",
                doubt="",
                entry=None,
                candidates=[],
                checked_at=None,
            )
        entry = link.entry and Listed(**link.entry)
        candidates = [Listed(**item) for item in link.candidates]
        known = [*([entry] if entry else []), *candidates]
        return cls.model_validate(
            {
                "source": name_of(link.provider),
                "status": link.status,
                "doubt": link.doubt,
                "entry": entry and EntryOut.of(entry, known),
                "candidates": [EntryOut.of(item, known) for item in candidates],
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
    value: Calculated | None
    """Null: not enough sales for a value. Then the range of the few can be known."""
    low: Calculated | None
    high: Calculated | None
    sales: int
    days: int | None
    """How far back they go."""
    newest: date | None
    source: str
    """Who took the median. Empty: it is of the sales in this application."""
    versus_raw: Result | None
    """What it leaves after grading and selling, against selling raw."""
    rate: Ratio | None
    """The same as a part of what selling raw would leave and grading costs, together."""
    confidence: ConfidenceOut | None
    """In the median. Null without one, and for what the user typed."""
    population: int | None = None
    """How many copies the company gave this grade. Null: not known, which is not zero."""


class PriceRow(BaseModel):
    card: CardOut
    copies: int
    company: GradingCompany
    currency: Currency
    raw_value: Calculated | None
    raw_net: Result | None
    """What selling raw leaves after the selling fees."""
    needed: Result | None
    """What the top grade must sell for to bring as much as selling raw."""
    prices: list[GradePriceOut]
    state: State
    why: Why | None
    """Why there is no value for the top grade."""
    population: int | None = None
    """All copies that the company graded. Null: not known."""


class CardPrices(BaseModel):
    """Enough for a tile that shows the card already."""

    card_id: UUID
    company: GradingCompany
    currency: Currency
    raw_value: Calculated | None
    prices: list[GradePriceOut]
    population: int | None = None
    """All copies that the company graded. Null: not known."""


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


class SharesOut(BaseModel):
    """Of the copies that the company graded so far. No chance for one copy."""

    ten: Ratio
    nine: Ratio
    lower: Ratio
    graded: int


class WorthRow(BaseModel):
    price: PriceRow
    verdict: Verdict
    average: Result | None
    """The gain against selling raw over many copies, with fewer tens than were given so far."""
    average_return: Ratio | None
    """Of what selling raw would bring and grading costs, together."""
    needed_share: Ratio | None
    """The chance of a 10 at which both choices are equal, when every other copy gets a 9."""
    shares: SharesOut | None
    share_of_rate: Ratio
    """Of the company's rate of tens, what the average counts with."""
    cost: Result | None
    """Of grading one copy: the fee, both ways and what else the user counts."""


class WorthGrading(BaseModel):
    items: list[WorthRow]
    """Those worth sending, the best first, and after them those that wait for the shares."""
    counts: dict[Verdict, int]
    """Of all raw cards."""
    copies: int
    """Worth sending. Those that wait for the shares are not counted."""
    cost: Result | None
    """Of grading these copies."""
    currency: Currency


class GradeCount(BaseModel):
    grade: str
    """As on the label: 10 to 1, and Auth."""
    count: int


class PopulationDayOut(BaseModel):
    day: date
    ten: int
    nine: int
    total: int


class PopulationOut(BaseModel):
    grades: list[GradeCount]
    """Of the newest day, the best first. Empty: not known."""
    days: list[PopulationDayOut]


class WorthQuery(BaseModel):
    q: Annotated[str, Field(max_length=100)] = ""
    game: str | None = None
    sort: worth_list.Sort = "return"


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
        source=_source_name(),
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
    return GradedPrices.model_construct(
        items=_price_rows(db, actor, page), total=len(found), counts=dict(counts)
    )


@router.get("/graded-prices/cards")
def get_prices_of_cards(
    ids: Annotated[list[UUID], Query(min_length=1, max_length=100)],
    actor: CurrentActor,
    db: Db,
    settings: Config,
) -> list[CardPrices]:
    """The same for the cards of one page. What cannot be graded is left out."""
    currency = cast(Currency, actor.user.preferences.currency)
    found = recommendations.of_cards(db, actor, ids, currency)
    return [
        CardPrices.model_construct(
            card_id=row.item.card_id,
            company=row.item.company,
            currency=row.item.currency,
            raw_value=row.item.raw_value,
            prices=[GradePriceOut.model_validate(price) for price in row.prices],
            population=row.population,
        )
        for row in prices.rows_of(db, actor, settings, list(found.values()))
    ]


def _price_rows(db: Session, actor: Actor, rows: Sequence[prices.Row]) -> list[PriceRow]:
    cards = inventory.get_many(db, actor, [row.item.card_id for row in rows])
    return [
        PriceRow.model_construct(
            card=card,
            copies=row.item.copies,
            company=row.item.company,
            currency=row.item.currency,
            raw_value=row.item.raw_value,
            raw_net=row.item.advice.raw_net,
            needed=row.item.advice.needed_top_value,
            prices=[GradePriceOut.model_validate(price) for price in row.prices],
            population=row.population,
            state=row.state,
            why=row.why,
        )
        for card, row in zip(describe(db, actor, cards), rows, strict=True)
    ]


@router.get("/worth-grading")
def list_worth_grading(
    query: Annotated[WorthQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> WorthGrading:
    """The ungraded cards that pay after all costs, and only those."""
    currency = cast(Currency, actor.user.preferences.currency)
    found = worth_list.search(
        db,
        actor,
        settings,
        inventory.CardFilter(search=query.q, game=query.game),
        currency,
        sort=query.sort,
    )
    return WorthGrading.model_construct(
        items=_worth_rows(db, actor, found.picks),
        counts=dict(found.counts),
        copies=found.copies,
        cost=found.cost,
        currency=currency,
    )


def _worth_rows(db: Session, actor: Actor, picks: Sequence[worth_list.Pick]) -> list[WorthRow]:
    shown = _price_rows(db, actor, [pick.row for pick in picks])
    return [
        WorthRow.model_construct(
            price=price,
            verdict=pick.worth.verdict,
            average=pick.worth.average,
            average_return=pick.worth.average_return,
            needed_share=pick.worth.needed_share,
            shares=_shares(pick.row.graded),
            share_of_rate=pick.share_of_rate,
            cost=pick.row.item.advice.grading_cost,
        )
        for price, pick in zip(shown, picks, strict=True)
    ]


@router.get("/cards/{card_id}/worth")
def get_worth(card_id: UUID, actor: CurrentActor, db: Db, settings: Config) -> WorthRow:
    """One raw card against its top grades, by the same rules as the list."""
    currency = cast(Currency, actor.user.preferences.currency)
    [row] = _worth_rows(db, actor, [worth_list.of_card(db, actor, settings, card_id, currency)])
    return row


def _shares(graded: Graded | None) -> SharesOut | None:
    if graded is None or not graded.is_enough:
        return None
    ten, nine, lower = graded.shares
    return SharesOut.model_construct(ten=ten, nine=nine, lower=lower, graded=graded.total)


@router.get("/cards/{card_id}/population")
def get_population(card_id: UUID, actor: CurrentActor, db: Db) -> PopulationOut:
    """How many copies PSA has graded, now and since we began to ask."""
    card = inventory.get(db, actor, card_id)
    days = population.history(db, actor.workspace_id, card.variant_id)
    return PopulationOut(
        grades=[
            GradeCount(grade=grade, count=count)
            for grade, count in (population.by_grade(days[-1]) if days else [])
        ],
        days=[
            PopulationDayOut(
                day=found.day,
                ten=found.graded["ten"],
                nine=found.graded["nine"],
                total=found.graded["total"],
            )
            for found in days
        ],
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
