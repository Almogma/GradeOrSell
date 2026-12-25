from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from gradeorsell.core.errors import AppError, NotFoundError
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.saved_filters.models import SavedFilter

MOST = 50


class FilterNameTakenError(AppError):
    status = 409
    code = "filter_name_taken"
    message = "You already saved filters with this name."


class TooManyFiltersError(AppError):
    status = 409
    code = "too_many_filters"
    message = f"At most {MOST} filters can be saved. Delete one first."


def list_all(session: Session, actor: Actor) -> Sequence[SavedFilter]:
    return session.scalars(
        select(SavedFilter)
        .where(SavedFilter.workspace_id == actor.workspace_id)
        .order_by(func.lower(SavedFilter.name))
    ).all()


def save(session: Session, actor: Actor, *, of_list: str, name: str, query: str) -> SavedFilter:
    actor.require_editor()
    if len(list_all(session, actor)) >= MOST:
        raise TooManyFiltersError
    saved = SavedFilter(workspace_id=actor.workspace_id, list=of_list, name=name, query=query)
    session.add(saved)
    try:
        session.flush()
    except IntegrityError as error:
        raise FilterNameTakenError from error
    return saved


def remove(session: Session, actor: Actor, filter_id: UUID) -> None:
    actor.require_editor()
    saved = session.scalar(
        select(SavedFilter).where(
            SavedFilter.id == filter_id, SavedFilter.workspace_id == actor.workspace_id
        )
    )
    if saved is None:
        raise NotFoundError
    session.delete(saved)
