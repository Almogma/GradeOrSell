from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from gradeorsell.api_deps import Config, CurrentActor, Db, RedisClient
from gradeorsell.core.errors import NotFoundError
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.graded_sales import collect, service
from gradeorsell.modules.graded_sales.assetra import Assetra
from gradeorsell.modules.graded_sales.models import SaleLink
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe
from gradeorsell.modules.inventory.models import OwnedCard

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
