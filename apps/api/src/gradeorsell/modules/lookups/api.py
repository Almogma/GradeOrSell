from datetime import datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict

from gradeorsell.api_deps import AdminActor, Config, CurrentActor, Db, RedisClient
from gradeorsell.core.money import Amount
from gradeorsell.core.rate_limit import Limit, enforce
from gradeorsell.modules.inventory import service as inventory
from gradeorsell.modules.inventory.values import Grade
from gradeorsell.modules.lookups import service
from gradeorsell.modules.lookups.source import Kind, WantedGrade

router = APIRouter(tags=["lookups"])

LOOKUPS_PER_USER = Limit("lookups-user", 120, 3600)
CERTIFICATES_PER_USER = Limit("certificates-user", 40, 24 * 3600)
"""PSA allows 100 a day for the whole server, so one user must leave some for the others."""


class LookupPlace(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str


class Lookups(BaseModel):
    places: list[LookupPlace]
    """Where a card can be looked up on this server. Empty without any key."""
    has_certificates: bool
    """Whether PSA can be asked about a certification number."""


class FoundOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    kind: Kind
    title: str
    url: str
    amount: Amount
    currency: str
    grade: str
    """Empty for a raw card, or when the title says it."""
    at: datetime | None


class CertificateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: str
    subject: str
    set_name: str
    card_number: str
    variety: str
    year: str
    grade: Grade | None
    grade_text: str
    population: int | None
    population_higher: int | None
    is_same_grade: bool
    """Whether the grade is the one that was recorded with the copy."""


class ConnectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    is_on: bool
    settings_needed: list[str]
    used_today: int
    calls_per_day: int | None


@router.get("/lookups")
def get_lookups(_: CurrentActor, settings: Config) -> Lookups:
    return Lookups(
        places=[LookupPlace.model_validate(item) for item in service.available(settings)],
        has_certificates=service.has_certificates(settings),
    )


@router.get("/cards/{card_id}/lookups/{source}")
def look_up(
    card_id: UUID,
    source: str,
    actor: CurrentActor,
    db: Db,
    redis: RedisClient,
    settings: Config,
    grade: Annotated[WantedGrade, Query()] = "raw",
) -> list[FoundOut]:
    """What the source shows now. Nothing of it is kept or used in a calculation."""
    card = inventory.get(db, actor, card_id)
    enforce(redis, LOOKUPS_PER_USER, str(actor.user.id))
    found = service.look_up(redis, settings, source, card, grade)
    return [FoundOut.model_validate(item) for item in found]


@router.get("/cards/{card_id}/certificate")
def get_certificate(
    card_id: UUID, actor: CurrentActor, db: Db, redis: RedisClient, settings: Config
) -> CertificateOut:
    card = inventory.get(db, actor, card_id)
    enforce(redis, CERTIFICATES_PER_USER, str(actor.user.id))
    found = service.certificate(redis, settings, card)
    return CertificateOut.model_validate(
        {**vars(found), "is_same_grade": found.grade == (card.grade or Decimal(-1))}
    )


@router.get("/admin/connections")
def list_connections(_: AdminActor, redis: RedisClient, settings: Config) -> list[ConnectionOut]:
    return [ConnectionOut.model_validate(item) for item in service.connections(redis, settings)]
