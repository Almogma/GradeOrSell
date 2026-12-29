from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, StringConstraints

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.core.money import Amount
from gradeorsell.modules.checklists import service

router = APIRouter(prefix="/checklists", tags=["checklists"])

Text = Annotated[str, StringConstraints(min_length=1, max_length=160)]


class OwnedSet(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    code: str
    language: str
    released_on: date | None
    cards: int | None
    """How many cards the set has. Null when no source lists it."""
    have: int
    copies: int


class Printing(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    finish: str
    amount: Amount | None
    currency: str | None
    url: str
    picture_url: str
    """Empty when the source has none."""
    copies: int
    """Only of the copies whose exact printing is known."""


class ListedCard(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    number: str
    name: str
    rarity: str
    traits: dict[str, list[str]]
    copies: int
    card_id: UUID | None
    printings: list[Printing]


class Checklist(BaseModel):
    name: str
    code: str
    language: str
    released_on: date | None
    cards: list[ListedCard]


@router.get("/sets")
def list_sets(game: Annotated[Text, Query()], actor: CurrentActor, db: Db) -> list[OwnedSet]:
    """The sets of a game that you have a card of, and how much of each."""
    return [OwnedSet.model_validate(item) for item in service.sets(db, actor, game)]


@router.get("/set")
def get_set(
    game: Annotated[Text, Query()],
    language: Annotated[Text, Query()],
    name: Annotated[Text, Query()],
    actor: CurrentActor,
    db: Db,
) -> Checklist:
    """Every card of a set, with those that you have. Prices are the source's estimates."""
    found = service.checklist(db, actor, game=game, language=language, set_name=name)
    return Checklist(
        name=name,
        code=found.set.code,
        language=language,
        released_on=found.set.released_on,
        cards=[ListedCard.model_validate(card) for card in found.cards],
    )
