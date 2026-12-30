"""The list of owned cards, with every way to choose and order them."""

from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from gradeorsell.api_deps import Config, CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.modules.card_list import service
from gradeorsell.modules.card_list.service import NINE, TEN, Sort
from gradeorsell.modules.currencies import service as currencies
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inspection import photos
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import (
    MOST_AT_ONCE,
    CardOut,
    Language,
    Movement,
    describe,
)
from gradeorsell.modules.inventory.models import OwnedCard
from gradeorsell.modules.pricing import history
from gradeorsell.modules.pricing import service as pricing

router = APIRouter(prefix="/cards", tags=["cards"])

Return = Annotated[Decimal, Field(ge=-1, le=1000, allow_inf_nan=False)]


class CardPage(BaseModel):
    items: list[CardOut]
    total: int
    unsure: int | None = None
    """Copies that fit everything else and reach the least gain only at a price that is not sure.
    They are left out unless `with_unsure` asks for them. Null without a least gain."""


class WhichCards(BaseModel):
    q: Annotated[str, Field(max_length=100)] = ""
    collection: UUID | None = None
    game: str | None = None
    language: Language | None = None
    set: Annotated[str | None, Field(max_length=160)] = None
    """The name of a set, or its code where it has no name."""
    rarity: Annotated[str | None, Field(max_length=60)] = None
    artwork: Annotated[str | None, Field(max_length=60)] = None
    state: inventory.State | None = None
    price: inventory.PriceState | None = None
    cost: inventory.CostState | None = None
    min_return_9: Return | None = None
    min_return_10: Return | None = None
    """The least that grading must gain at this grade, as in `rate` of the graded prices: 0.2 is
    20% of selling raw and the costs of grading together. With both, a card must reach both."""
    with_unsure: bool = False
    """Also the cards that reach it only at a price that is not sure."""

    def filter(self) -> inventory.CardFilter:
        return inventory.CardFilter(
            search=self.q,
            collection_id=self.collection,
            game=self.game,
            language=self.language,
            set_name=self.set,
            rarity=self.rarity,
            artwork=self.artwork,
            state=self.state,
            price=self.price,
            cost=self.cost,
        )

    def limits(self) -> service.Limits:
        wanted = {NINE: self.min_return_9, TEN: self.min_return_10}
        return service.Limits(
            {grade: least for grade, least in wanted.items() if least is not None},
            with_unsure=self.with_unsure,
        )


class CardQuery(WhichCards):
    sort: Sort = "added"
    descending: bool = True
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    offset: Annotated[int, Field(ge=0)] = 0


@router.get("")
def list_cards(
    query: Annotated[CardQuery, Query()], actor: CurrentActor, db: Db, settings: Config
) -> CardPage:
    found = service.search(
        db,
        actor,
        settings,
        query.filter(),
        query.limits(),
        sort=query.sort,
        descending=query.descending,
        limit=query.limit,
        offset=query.offset,
    )
    cards = found.cards
    items = describe(db, actor, cards)
    fronts = photos.newest_fronts(db, actor, [card.id for card in cards])
    for item in items:
        item.photo_id = fronts.get(item.id)
    _add_movements(db, actor, cards, items)
    return CardPage.model_construct(items=items, total=found.total, unsure=found.unsure)


def _add_movements(
    db: Session, actor: Actor, cards: Sequence[OwnedCard], items: Sequence[CardOut]
) -> None:
    matches = pricing.matches(db, actor, [card.variant_id for card in cards])
    products = {key: product for key, (_, product) in matches.items() if product}
    days = inventory.MOVEMENT_DAYS
    earlier = history.earlier_prices(db, list(products.values()), [days], utcnow())
    rates, wanted = currencies.latest(db), actor.user.preferences.currency
    for card, item in zip(cards, items, strict=True):
        product = products.get(card.variant_id)
        before = earlier.get(product.id, {}).get(days) if product else None
        if not product or not product.amount or before is None or item.estimate is None:
            continue
        before_now = before * product.counted
        converted = rates.convert(before_now, product.currency or "", wanted)
        item.movement = Movement.model_construct(
            days=days,
            before=before_now if converted is None else converted,
            fraction=product.amount / before - 1,
        )


@router.get("/ids")
def list_ids(
    query: Annotated[WhichCards, Query()], actor: CurrentActor, db: Db, settings: Config
) -> list[UUID]:
    """Of the cards that fit, as many as can be changed at once."""
    return list(service.ids_of(db, actor, settings, query.filter(), query.limits(), MOST_AT_ONCE))
