from datetime import date, datetime
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, Field

from gradeorsell.api_deps import Config, CurrentActor, Db
from gradeorsell.core.money import Amount, Currency
from gradeorsell.modules.intelligence.api import RankedPrinting, printing_of
from gradeorsell.modules.watchlist import service
from gradeorsell.modules.watchlist.service import Direction, Grade, Now, Watched

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


class PriceNow(BaseModel):
    amount: Amount
    is_sure: bool
    """No alert rests on a price that is not sure."""
    sales: int | None
    """That it rests on. Null: the market price of a raw copy."""
    at: datetime | None
    """When it was read at the source."""
    last_sold_on: date | None
    """The newest of the sales."""


class NewWatch(BaseModel):
    product_id: UUID
    """Of the price source, as in the pages about the market."""
    grade: Grade
    direction: Direction
    amount: Annotated[Amount, Field(gt=0)]
    """In the currency of the user."""


class WatchOut(BaseModel):
    id: UUID
    printing: RankedPrinting
    grade: Grade
    direction: Direction
    amount: Amount
    currency: Currency
    created_at: datetime
    reached_at: datetime | None
    """Null while it is waited for."""
    now: PriceNow | None
    """In the currency of the watch. Null: not known yet."""
    is_unknown: bool
    """The source of graded sales has no such card. Nothing will come of waiting."""


class MarketCardOut(BaseModel):
    printing: RankedPrinting
    raw: PriceNow | None
    ten: PriceNow | None


class Watchlist(BaseModel):
    items: list[WatchOut]
    most: int
    """How many prices can be watched."""
    currency: Currency
    """Of a new one. An earlier one keeps its own."""


@router.get("")
def list_watches(actor: CurrentActor, db: Db) -> Watchlist:
    return Watchlist(
        items=[_watch(found) for found in service.list_all(db, actor)],
        most=service.MOST,
        currency=cast(Currency, actor.user.preferences.currency),
    )


@router.post("", status_code=status.HTTP_204_NO_CONTENT)
def watch(body: NewWatch, actor: CurrentActor, db: Db, settings: Config) -> None:
    """Waits for a price of a card, raw or with a PSA 10. It replaces the last one of the same."""
    service.watch(db, actor, settings, body.product_id, body.grade, body.direction, body.amount)


@router.get("/cards")
def search_cards(
    actor: CurrentActor,
    db: Db,
    settings: Config,
    q: Annotated[str, Query(max_length=100)] = "",
) -> list[MarketCardOut]:
    """Cards of the market, whether or not they are in the collection. None for a single letter."""
    currency = cast(Currency, actor.user.preferences.currency)
    return [
        MarketCardOut(printing=printing_of(found.product), raw=_now(found.raw), ten=_now(found.ten))
        for found in service.search(db, settings, q, currency)
    ]


@router.delete("/{watch_id}", status_code=status.HTTP_204_NO_CONTENT)
def stop_watching(watch_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.remove(db, actor, watch_id)


def _watch(found: Watched) -> WatchOut:
    item = found.watch
    return WatchOut(
        id=item.id,
        printing=printing_of(item.product),
        grade=cast(Grade, item.grade),
        direction=cast(Direction, item.direction),
        amount=item.amount,
        currency=cast(Currency, item.currency),
        created_at=item.created_at,
        reached_at=item.reached_at,
        now=_now(found.now),
        is_unknown=found.is_unknown,
    )


def _now(found: Now | None) -> PriceNow | None:
    if found is None:
        return None
    return PriceNow(
        amount=found.amount,
        is_sure=found.is_sure,
        sales=found.sales,
        at=found.at,
        last_sold_on=found.last_sold_on,
    )
