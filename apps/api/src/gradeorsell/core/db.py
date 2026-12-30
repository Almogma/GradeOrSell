"""Database engine, base model, and the workspace setting that row-level security reads."""

from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import datetime
from functools import lru_cache
from typing import Any
from uuid import UUID

from sqlalchemy import (
    ARRAY,
    ColumnElement,
    Connection,
    DateTime,
    Engine,
    ForeignKeyConstraint,
    MetaData,
    any_,
    create_engine,
    event,
    literal,
    text,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    InstrumentedAttribute,
    Session,
    SessionTransaction,
    sessionmaker,
)

from gradeorsell.core.config import get_settings

WORKSPACE_KEY = "workspace_id"
_SET_WORKSPACE = text("SELECT set_config('app.workspace_id', :workspace_id, true)")


class Base(DeclarativeBase):
    metadata = MetaData(
        naming_convention={
            "ix": "ix_%(table_name)s_%(column_0_N_name)s",
            "uq": "uq_%(table_name)s_%(column_0_N_name)s",
            "ck": "ck_%(table_name)s_%(constraint_name)s",
            "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
            "pk": "pk_%(table_name)s",
        }
    )
    type_annotation_map = {datetime: DateTime(timezone=True)}  # noqa: RUF012


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    return create_engine(
        settings.database_url.get_secret_value(),
        pool_size=settings.database_pool_size,
        pool_pre_ping=True,
        # An error otherwise repeats the values of the statement, which are someone's data.
        hide_parameters=True,
        connect_args={"connect_timeout": 5, "options": "-c timezone=utc"},
    )


@lru_cache
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(get_engine(), expire_on_commit=False)


@event.listens_for(Session, "after_begin")
def _apply_workspace(session: Session, _: SessionTransaction, connection: Connection) -> None:
    """The setting is local to a transaction, so each new transaction needs it again."""
    workspace_id: Any = session.info.get(WORKSPACE_KEY)
    if workspace_id is not None:
        connection.execute(_SET_WORKSPACE, {"workspace_id": str(workspace_id)})


def within_workspace(column: str, table: str, *, ondelete: str) -> ForeignKeyConstraint:
    """A reference to a private row of the same workspace.

    PostgreSQL checks foreign keys without row-level security. With the id alone, a bug could
    tie one user's record to another user's.
    """
    return ForeignKeyConstraint(
        [column, WORKSPACE_KEY], [f"{table}.id", f"{table}.{WORKSPACE_KEY}"], ondelete=ondelete
    )


def bind_workspace(session: Session, workspace_id: UUID) -> None:
    """Limit every private table in this session to one workspace."""
    session.info[WORKSPACE_KEY] = workspace_id
    if session.in_transaction():
        session.execute(_SET_WORKSPACE, {"workspace_id": str(workspace_id)})


def one_of(column: InstrumentedAttribute[Any], values: Iterable[Any]) -> ColumnElement[bool]:
    """Like `in_`, but sends one array. With thousands of values that is much faster."""
    return column == any_(literal(list(values), ARRAY(column.type)))


@contextmanager
def session_scope() -> Iterator[Session]:
    """Commit on success, roll back on any error."""
    with _session_factory()() as session:
        try:
            yield session
            session.commit()
        except BaseException:
            session.rollback()
            raise


def role_bypasses_row_security(session: Session) -> bool:
    return bool(
        session.scalar(
            text("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
        )
    )
