import re
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, field_validator

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.modules.catalog import service
from gradeorsell.modules.catalog.games import GAMES, CardSize, Trait

router = APIRouter(prefix="/catalog", tags=["catalog"])


class RarityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    name: str


class GameOut(BaseModel):
    """What is special about a game. The values are suggestions, and others are allowed."""

    model_config = ConfigDict(from_attributes=True)

    slug: str
    name: str
    mark: str
    hue: int
    number_example: str
    set_in_number: str
    """A pattern whose first group is the set's code. Empty if numbers do not hold it."""
    languages: list[str]
    rarities: list[RarityOut]
    """From the most common to the rarest."""
    editions: list[str]
    finishes: list[str]
    artworks: list[str]
    traits: list[Trait]
    card_size: CardSize

    @field_validator("set_in_number", mode="before")
    @classmethod
    def write(cls, pattern: re.Pattern[str] | None) -> str:
        return pattern.pattern if pattern else ""


class CardSetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


@router.get("/games")
def list_games(_: CurrentActor) -> list[GameOut]:
    return [GameOut.model_validate(game) for game in GAMES]


@router.get("/sets")
def list_sets(game: str, _: CurrentActor, db: Db) -> list[CardSetOut]:
    return [CardSetOut.model_validate(item) for item in service.list_sets(db, game)]
