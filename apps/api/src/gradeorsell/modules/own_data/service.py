"""Everything the application holds about one user: taking it out, and deleting it."""

import json
from collections.abc import Iterator, Mapping
from io import RawIOBase
from typing import Any
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile, ZipInfo

from sqlalchemy import Table, delete, func, select, text
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import Base, bind_workspace, session_scope
from gradeorsell.core.errors import AppError
from gradeorsell.core.storage import ObjectStorage
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.identity.models import User, Workspace, WorkspaceMember
from gradeorsell.modules.identity.service import Actor
from gradeorsell.modules.importing.exporting import write_xlsx
from gradeorsell.modules.inspection.models import CardImage
from gradeorsell.modules.inventory import service as inventory

_ONE_MOMENT = text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
_ROWS_AT_ONCE = 1000
_README = """\
Your data from GradeOrSell, as it was on {date}.

account.json    Your name, email address and settings.
cards.xlsx      Your cards, one row for each copy. It can be imported again.
photos/         The photos you saved. The names start with the id of the card.
records/        Every record of your account, one file for each kind.

Prices of other companies are not part of your data and are not included.
"""


class LastAdministratorError(AppError):
    status = 409
    code = "last_administrator"
    message = "Other users still need an administrator. Create another one first."


class _Pipe(RawIOBase):
    """Lets ZipFile write to a download: `take` returns what was written since the last time."""

    def __init__(self) -> None:
        self._written = bytearray()

    def writable(self) -> bool:
        return True

    def write(self, data: Any) -> int:
        self._written += data
        return len(data)

    def take(self) -> bytes:
        taken = bytes(self._written)
        self._written.clear()
        return taken


def private_tables() -> list[Table]:
    """Found by their column, so that a new kind of record cannot be forgotten here."""
    return [table for table in Base.metadata.sorted_tables if "workspace_id" in table.columns]


def download(actor: Actor, storage: ObjectStorage) -> Iterator[bytes]:
    """A ZIP file, piece by piece, so that its size does not matter.

    It has its own database session, because the one of the request ends before the
    response starts. All records are from the same moment.
    """
    pipe = _Pipe()
    with session_scope() as session, ZipFile(pipe, "w", ZIP_DEFLATED) as archive:
        session.execute(_ONE_MOMENT)
        bind_workspace(session, actor.workspace_id)
        archive.writestr("README.txt", _README.format(date=utcnow().date().isoformat()))
        archive.writestr("account.json", _json(_account(actor.user)))
        archive.writestr("cards.xlsx", write_xlsx(inventory.list_all(session, actor)))
        yield pipe.take()
        for table in private_tables():
            yield from _write_records(archive, pipe, session, table, actor)
        yield from _write_photos(archive, pipe, session, storage, actor)
    # Closing the archive writes its table of contents.
    yield pipe.take()


def _account(user: User) -> dict[str, Any]:
    preferences = user.preferences
    return {
        "id": user.id,
        "email": user.email,
        "display_name": user.display_name,
        "role": user.role,
        "created_at": user.created_at,
        "currency": preferences.currency,
        "language": preferences.locale,
        "time_zone": preferences.time_zone,
        "theme": preferences.theme,
    }


def _write_records(
    archive: ZipFile, pipe: _Pipe, session: Session, table: Table, actor: Actor
) -> Iterator[bytes]:
    # Row-level security also shows records that all users share. Those are not this user's.
    own = select(table).where(table.c.workspace_id == actor.workspace_id)
    rows = session.execute(own.execution_options(yield_per=_ROWS_AT_ONCE)).mappings()
    with archive.open(f"records/{table.name}.json", "w") as file:
        separator = "[\n"
        for row in rows:
            file.write(f"{separator}{_json(row)}".encode())
            separator = ",\n"
            if chunk := pipe.take():
                yield chunk
        file.write(b"[]\n" if separator == "[\n" else b"\n]\n")
    yield pipe.take()


def _write_photos(
    archive: ZipFile, pipe: _Pipe, session: Session, storage: ObjectStorage, actor: Actor
) -> Iterator[bytes]:
    images = select(CardImage).where(CardImage.workspace_id == actor.workspace_id)
    for image in session.scalars(images.order_by(CardImage.id)).all():
        content = storage.get(image.storage_key)
        if content is None:
            continue
        name = f"photos/{image.owned_card_id}-{image.side}-{image.id}.jpg"
        entry = ZipInfo(name, image.created_at.timetuple()[:6])
        # JPEG is compressed already.
        entry.compress_type = ZIP_STORED
        archive.writestr(entry, content)
        yield pipe.take()


def _json(value: Mapping[Any, Any]) -> str:
    # Dates, decimals and ids become text. A decimal must not be rounded to a float.
    return json.dumps(dict(value), default=str, ensure_ascii=False)


def delete_account(session: Session, actor: Actor) -> None:
    """Delete the user and every record. Photos go with the daily removal of unclaimed files."""
    user = actor.user
    if user.role == "admin" and _is_last_administrator(session, user):
        raise LastAdministratorError
    others = select(func.count()).where(
        WorkspaceMember.workspace_id == actor.workspace_id, WorkspaceMember.user_id != user.id
    )
    if session.scalars(others).one() == 0:
        session.execute(delete(Workspace).where(Workspace.id == actor.workspace_id))
    session.execute(delete(User).where(User.id == user.id))
    session.info.clear()
    # Only the id, which leads to nobody any more.
    audit.record(session, "user.deleted", subject_type="user", subject_id=user.id)


def _is_last_administrator(session: Session, user: User) -> bool:
    """A server with nobody else on it may lose its administrator."""
    others = select(User.role).where(User.id != user.id, User.is_active)
    roles = session.scalars(others.distinct()).all()
    return bool(roles) and "admin" not in roles
