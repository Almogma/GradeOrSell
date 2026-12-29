from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from gradeorsell.api_deps import AdminActor, Config, CurrentActor, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.queue import Enqueue, get_queue
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.price_updates import service
from gradeorsell.modules.price_updates.rules import EveryHours, next_round

router = APIRouter(prefix="/price-updates", tags=["price updates"])


class PriceUpdates(BaseModel):
    is_on: bool
    """Whether any source of prices is on."""
    every_hours: EveryHours
    last: datetime | None
    """When the sources were last asked. Null: never."""
    next: datetime | None
    can_change: bool


class IntervalInput(BaseModel):
    every_hours: EveryHours


def _state(db: Session, settings: Settings, *, is_admin: bool) -> PriceUpdates:
    is_on = bool(settings.enabled_price_providers or settings.enabled_graded_sources)
    last, every = service.last_round(db), service.interval(db)
    return PriceUpdates(
        is_on=is_on,
        every_hours=every,
        last=last,
        next=next_round(last, every, utcnow()) if is_on else None,
        can_change=is_admin,
    )


@router.get("")
def get_updates(actor: CurrentActor, db: Db, settings: Config) -> PriceUpdates:
    return _state(db, settings, is_admin=actor.is_admin)


@router.put("")
def choose_interval(
    body: IntervalInput, actor: AdminActor, db: Db, settings: Config
) -> PriceUpdates:
    """For the whole installation, because all users share the limits of the sources."""
    service.choose_interval(db, actor, body.every_hours)
    return _state(db, settings, is_admin=True)


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def update_now(actor: AdminActor, db: Db, queue: Annotated[Enqueue, Depends(get_queue)]) -> None:
    """Start a round now. What a source has already told for this hour is not asked again."""
    audit.record(db, "job.started", actor_user_id=actor.user.id, details={"job": service.JOB})
    queue(service.JOB, service.NOW)
