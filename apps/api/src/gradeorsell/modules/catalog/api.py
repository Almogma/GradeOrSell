from typing import Self
from uuid import UUID

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.modules.catalog import service
from gradeorsell.modules.catalog.models import Game

router = APIRouter(prefix="/catalog", tags=["catalog"])


class GameOut(BaseModel):
    slug: str
    name: str
    rarities: list[str]
    editions: list[str]
    finishes: list[str]
    artworks: list[str]

    @classmethod
    def of(cls, game: Game) -> Self:
        return cls(slug=game.slug, name=game.name, **game.options)


class CardSetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str


@router.get("/games")
def list_games(_: CurrentActor, db: Db) -> list[GameOut]:
    return [GameOut.of(game) for game in service.list_games(db)]


@router.get("/sets")
def list_sets(game: str, _: CurrentActor, db: Db) -> list[CardSetOut]:
    return [CardSetOut.model_validate(item) for item in service.list_sets(db, game)]
