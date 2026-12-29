from datetime import datetime

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from gradeorsell.api_deps import AdminActor, Config, Db
from gradeorsell.core.clock import utcnow
from gradeorsell.modules.integrations import service
from gradeorsell.modules.integrations.rules import State
from gradeorsell.modules.integrations.service import SourceKind
from gradeorsell.modules.pricing import service as pricing

router = APIRouter(prefix="/admin/integrations", tags=["administration"])


class PastDays(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    filled: int
    wanted: int


class SourceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    key: str
    name: str
    kind: SourceKind
    state: State
    delivered_at: datetime | None
    records: int | None
    """Null for records that are private to each user."""
    errors: list[str]
    past_days: PastDays | None


class CoverageOut(BaseModel):
    """Ungraded copies of one game and language, by what the price source knows of them."""

    model_config = ConfigDict(from_attributes=True)

    game: str
    language: str
    copies: int
    priced: int
    review: int


class Integrations(BaseModel):
    sources: list[SourceOut]
    coverage: list[CoverageOut]
    """Of the workspace of the person who asks. Empty while no price source is on."""


@router.get("")
def get_integrations(actor: AdminActor, db: Db, settings: Config) -> Integrations:
    return Integrations(
        sources=[
            SourceOut.model_validate(item) for item in service.sources(db, settings, utcnow())
        ],
        coverage=[CoverageOut.model_validate(item) for item in pricing.coverage(db, actor)],
    )
