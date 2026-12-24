from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.collections.models import Collection
from gradeorsell.modules.identity.service import Actor


class CollectionNameTakenError(AppError):
    status = 409
    code = "collection_name_taken"
    message = "You already have a collection with this name."


class CollectionNotEmptyError(AppError):
    status = 409
    code = "collection_not_empty"
    message = "Move or remove the cards in this collection first."


def list_all(session: Session, actor: Actor) -> Sequence[Collection]:
    return session.scalars(
        select(Collection)
        .where(Collection.workspace_id == actor.workspace_id)
        .order_by(func.lower(Collection.name))
    ).all()


def get(session: Session, actor: Actor, collection_id: UUID) -> Collection:
    found = session.scalar(
        select(Collection).where(
            Collection.id == collection_id, Collection.workspace_id == actor.workspace_id
        )
    )
    if found is None:
        raise NotFoundError
    return found


def _save(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as error:
        raise CollectionNameTakenError from error


def create(session: Session, actor: Actor, *, name: str, description: str) -> Collection:
    actor.require_editor()
    collection = Collection(workspace_id=actor.workspace_id, name=name, description=description)
    session.add(collection)
    _save(session)
    _audit(session, actor, "collection.created", collection)
    return collection


def update(
    session: Session, actor: Actor, collection_id: UUID, *, name: str, description: str
) -> Collection:
    actor.require_editor()
    collection = get(session, actor, collection_id)
    collection.name, collection.description = name, description
    _save(session)
    _audit(session, actor, "collection.updated", collection)
    return collection


def remove(session: Session, actor: Actor, collection_id: UUID) -> None:
    actor.require_editor()
    collection = get(session, actor, collection_id)
    _audit(session, actor, "collection.deleted", collection)
    session.delete(collection)
    try:
        session.flush()
    except IntegrityError as error:
        raise CollectionNotEmptyError from error


def _audit(session: Session, actor: Actor, action: str, collection: Collection) -> None:
    audit.record(
        session,
        action,
        actor_user_id=actor.user.id,
        subject_type="collection",
        subject_id=collection.id,
        details={"name": collection.name, "description": collection.description},
    )
