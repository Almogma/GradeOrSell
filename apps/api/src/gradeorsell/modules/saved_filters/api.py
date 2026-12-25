from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, StringConstraints

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.modules.saved_filters import service

router = APIRouter(prefix="/saved-filters", tags=["saved filters"])


class NewFilter(BaseModel):
    list: Literal["cards", "opportunities"]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    query: Annotated[str, StringConstraints(min_length=1, max_length=1000, pattern=r"^\S+$")]
    """The part of the page's address after the question mark."""


class SavedFilterOut(NewFilter):
    model_config = ConfigDict(from_attributes=True)

    id: UUID


@router.get("")
def list_filters(actor: CurrentActor, db: Db) -> list[SavedFilterOut]:
    return [SavedFilterOut.model_validate(item) for item in service.list_all(db, actor)]


@router.post("", status_code=status.HTTP_201_CREATED)
def save_filter(body: NewFilter, actor: CurrentActor, db: Db) -> SavedFilterOut:
    saved = service.save(db, actor, of_list=body.list, name=body.name, query=body.query)
    return SavedFilterOut.model_validate(saved)


@router.delete("/{filter_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_filter(filter_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.remove(db, actor, filter_id)
