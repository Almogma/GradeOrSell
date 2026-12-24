from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, status
from pydantic import BaseModel, ConfigDict, StringConstraints

from gradeorsell.api_deps import CurrentActor, Db
from gradeorsell.modules.collections import service
from gradeorsell.modules.collections.models import Collection

router = APIRouter(prefix="/collections", tags=["collections"])


class CollectionInput(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)] = ""


class CollectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    description: str
    created_at: datetime
    updated_at: datetime


@router.get("", response_model=list[CollectionOut])
def list_collections(actor: CurrentActor, db: Db) -> list[Collection]:
    return list(service.list_all(db, actor))


@router.post("", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(body: CollectionInput, actor: CurrentActor, db: Db) -> Collection:
    return service.create(db, actor, name=body.name, description=body.description)


@router.get("/{collection_id}", response_model=CollectionOut)
def get_collection(collection_id: UUID, actor: CurrentActor, db: Db) -> Collection:
    return service.get(db, actor, collection_id)


@router.put("/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: UUID, body: CollectionInput, actor: CurrentActor, db: Db
) -> Collection:
    return service.update(db, actor, collection_id, name=body.name, description=body.description)


@router.delete("/{collection_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_collection(collection_id: UUID, actor: CurrentActor, db: Db) -> None:
    service.remove(db, actor, collection_id)
