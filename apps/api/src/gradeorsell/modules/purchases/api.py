from datetime import date, datetime, timedelta
from typing import Annotated, Literal, Self, cast
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.core.money import Amount, Currency, Result
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe
from gradeorsell.modules.purchases import service
from gradeorsell.modules.purchases.split import Method

router = APIRouter(prefix="/purchases", tags=["purchase prices"])

MOST_TOGETHER = 5000
RECENT = 20
EXAMPLES = 3


class MissingQuery(BaseModel):
    q: Annotated[str, Field(max_length=100)] = ""
    collection: UUID | None = None
    game: str | None = None
    set: Annotated[str | None, Field(max_length=160)] = None
    state: inventory.State | None = None

    def filter(self) -> inventory.CardFilter:
        return inventory.CardFilter(
            search=self.q,
            collection_id=self.collection,
            game=self.game,
            set_name=self.set,
            state=self.state,
        )


class MissingPageQuery(MissingQuery):
    limit: Annotated[int, Field(ge=1, le=100)] = 25
    offset: Annotated[int, Field(ge=0)] = 0


class MissingRow(BaseModel):
    card: CardOut
    """One of them."""
    ids: list[UUID]
    """All copies of the same printing, grade and currency of expenses."""
    value: Result | None
    """What one of them sells for today: an estimate, or sales of its grade."""


class MissingPage(BaseModel):
    items: list[MissingRow]
    total: int
    copies: int
    """All that fit the search, with and without a price."""
    without_cost: int
    value: Result
    value_with_cost: Result
    """How much of the value belongs to copies whose price is known."""
    currency: Currency


class NewPurchase(BaseModel):
    """Copies that were bought together, and what all of them cost."""

    ids: Annotated[set[UUID], Field(min_length=1, max_length=MOST_TOGETHER)]
    total: Amount
    currency: Currency
    acquired_on: date | None = None
    source: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] = ""
    method: Method

    @model_validator(mode="after")
    def check(self) -> Self:
        # One day of slack, because the user can be ahead of UTC.
        if self.acquired_on and self.acquired_on > utcnow().date() + timedelta(days=1):
            raise ValueError("the purchase date is in the future")
        return self

    def terms(self) -> service.Terms:
        return service.Terms(self.total, self.currency, self.acquired_on, self.source, self.method)


class Example(BaseModel):
    name: str
    number: str
    amount: Amount


class PurchasePreview(BaseModel):
    lowest: Amount | None
    highest: Amount | None
    """Null when it cannot be divided this way."""
    examples: list[Example]
    """The copies that get the most."""
    without_value: list[UUID]
    """Copies that nothing is known about, so that nothing can be divided by value."""


class PurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    total: Amount
    currency: Currency
    acquired_on: date | None
    source: str
    method: Literal["value", "equal"]
    copies: int
    created_at: datetime


@router.get("/missing")
def list_missing(
    query: Annotated[MissingPageQuery, Query()], actor: CurrentActor, db: Db
) -> MissingPage:
    """Copies whose price is not known, equal ones together, the most valuable first."""
    found = service.missing(db, actor, query.filter())
    page = found.groups[query.offset : query.offset + query.limit]
    cards = describe(db, actor, inventory.get_many(db, actor, [group.ids[0] for group in page]))
    return MissingPage.model_construct(
        items=[
            MissingRow.model_construct(card=card, ids=group.ids, value=group.value)
            for card, group in zip(cards, page, strict=True)
        ],
        total=len(found.groups),
        copies=found.copies,
        without_cost=found.without_cost,
        value=found.value,
        value_with_cost=found.value_with_cost,
        currency=cast(Currency, actor.user.preferences.currency),
    )


@router.get("/missing/ids")
def list_missing_ids(
    query: Annotated[MissingQuery, Query()], actor: CurrentActor, db: Db
) -> list[UUID]:
    """Every copy in that list, up to what one purchase can hold."""
    groups = service.missing(db, actor, query.filter()).groups
    return [card_id for group in groups for card_id in group.ids][:MOST_TOGETHER]


@router.post("/preview")
def preview_purchase(body: NewPurchase, actor: CurrentActor, db: Db) -> PurchasePreview:
    """What each copy would get. Nothing is saved."""
    division = service.preview(db, actor, body.ids, body.terms())
    ordered = sorted(division.parts.items(), key=lambda item: (-item[1], item[0]))
    copies = inventory.get_many(db, actor, [card_id for card_id, _ in ordered[:EXAMPLES]])
    return PurchasePreview(
        lowest=ordered[-1][1] if ordered else None,
        highest=ordered[0][1] if ordered else None,
        examples=[
            Example(
                name=copy.variant.definition.name,
                number=copy.variant.definition.number,
                amount=division.parts[copy.id],
            )
            for copy in copies
        ],
        without_value=division.without_value,
    )


@router.post("", status_code=status.HTTP_201_CREATED)
def record_purchase(body: NewPurchase, actor: CurrentActor, db: Db) -> UUID:
    """Give each copy its part of the total. A price that is known is never replaced."""
    return service.record(db, actor, body.ids, body.terms())


@router.get("")
def list_purchases(actor: CurrentActor, db: Db) -> list[PurchaseOut]:
    """The latest ones."""
    return [PurchaseOut.model_validate(item) for item in service.recent(db, actor, RECENT)]


@router.get("/of-card/{card_id}")
def purchase_of_card(card_id: UUID, actor: CurrentActor, db: Db) -> PurchaseOut | None:
    """Null when its price is not a part of a larger amount."""
    origin = service.origin_of(db, actor, card_id)
    return PurchaseOut.model_validate(origin) if origin else None


@router.delete("/{purchase_id}", status_code=status.HTTP_204_NO_CONTENT)
def undo_purchase(purchase_id: UUID, actor: CurrentActor, db: Db) -> None:
    """The prices it gave are unknown again, except those that were changed since."""
    service.undo(db, actor, purchase_id)
