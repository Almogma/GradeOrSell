from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query, status
from pydantic import BaseModel, ConfigDict, Field

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.money import Amount, Currency
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.api import CardOut, describe
from gradeorsell.modules.notifications import service
from gradeorsell.modules.notifications.models import Alert
from gradeorsell.modules.notifications.values import (
    DETAILS,
    AdviceChange,
    AlertSettings,
    Direction,
    GainMove,
    GradedMove,
    Group,
    HealthProblem,
    Kind,
    LateBackup,
    PriceMove,
    SilentSource,
    TargetReached,
    WatchReached,
    WorthThePrice,
)

router = APIRouter(prefix="/alerts", tags=["alerts"])
target_router = APIRouter(prefix="/cards", tags=["alerts"])


class AlertOut(BaseModel):
    """The field with the name of the kind has the details. The others are null."""

    id: UUID
    kind: Kind
    created_at: datetime
    is_read: bool
    card: CardOut | None
    """One copy of the printing. Null when the alert is about no card of the collection."""
    price: PriceMove | None
    graded: GradedMove | None
    gain: GainMove | None
    advice: AdviceChange | None
    source: SilentSource | None
    server: LateBackup | None
    target: TargetReached | None
    buy: WorthThePrice | None
    watch: WatchReached | None
    health: HealthProblem | None

    @classmethod
    def of(cls, alert: Alert, card: CardOut | None) -> "AlertOut":
        return cls.model_validate(
            {
                "id": alert.id,
                "kind": alert.kind,
                "created_at": alert.created_at,
                "is_read": alert.read_at is not None,
                "card": card,
                **dict.fromkeys(DETAILS),
                alert.kind: alert.details,
            }
        )


class AlertPage(BaseModel):
    items: list[AlertOut]
    total: int


class AlertQuery(BaseModel):
    group: Group | None = None
    kind: Kind | None = None
    unread: bool = False
    limit: Annotated[int, Field(ge=1, le=100)] = 50
    offset: Annotated[int, Field(ge=0)] = 0


class Unread(BaseModel):
    count: int
    """Of those that need an action."""
    updates: int


class ReadAlerts(BaseModel):
    ids: Annotated[list[UUID], Field(max_length=100)] | None = None
    """Null marks all of them."""
    group: Group | None = None
    """Null for both."""


@router.get("")
def list_alerts(query: Annotated[AlertQuery, Query()], actor: CurrentActor, db: Db) -> AlertPage:
    """From the newest."""
    alerts, total = service.search(
        db,
        actor,
        group=query.group,
        kind=query.kind,
        only_unread=query.unread,
        limit=query.limit,
        offset=query.offset,
    )
    card_ids = list({item.owned_card_id for item in alerts if item.owned_card_id is not None})
    cards = {card.id: card for card in describe(db, actor, inventory.get_many(db, actor, card_ids))}
    return AlertPage(
        items=[
            AlertOut.of(item, cards[item.owned_card_id] if item.owned_card_id else None)
            for item in alerts
        ],
        total=total,
    )


@router.get("/unread")
def count_unread(actor: CurrentActor, db: Db) -> Unread:
    return Unread(
        count=service.count_unread(db, actor, "action"),
        updates=service.count_unread(db, actor, "update"),
    )


@router.post("/read", status_code=status.HTTP_204_NO_CONTENT)
def mark_read(body: ReadAlerts, actor: CurrentActor, db: Db) -> None:
    service.mark_read(db, actor, body.ids, body.group)


@router.get("/settings")
def get_settings(actor: CurrentActor, db: Db) -> AlertSettings:
    return service.settings_of(db, actor)


@router.put("/settings")
def save_settings(body: AlertSettings, actor: CurrentActor, db: Db) -> AlertSettings:
    service.save_settings(db, actor, body)
    return body


class NewTarget(BaseModel):
    direction: Direction
    amount: Annotated[Amount, Field(gt=0)]
    """In the currency of the user."""


class Target(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    direction: Direction
    amount: Amount
    currency: Currency
    reached_at: datetime | None
    """Null while it is waited for."""


@target_router.get("/{card_id}/target")
def get_target(card_id: UUID, actor: CurrentActor, db: Db) -> Target | None:
    """The price that all ungraded copies of this printing wait for."""
    found = service.target_of(db, actor, card_id)
    return Target.model_validate(found) if found else None


@target_router.put("/{card_id}/target")
def set_target(card_id: UUID, body: NewTarget, actor: CurrentActor, db: Db) -> Target:
    return Target.model_validate(
        service.set_target(db, actor, card_id, body.direction, body.amount)
    )


@target_router.delete("/{card_id}/target", status_code=status.HTTP_204_NO_CONTENT)
def remove_target(card_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.remove_target(db, actor, card_id)
