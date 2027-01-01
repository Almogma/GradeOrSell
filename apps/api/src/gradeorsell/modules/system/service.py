from collections.abc import Sequence
from datetime import datetime, timedelta
from pathlib import Path

from alembic.config import Config as AlembicConfig
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from redis import Redis
from redis.exceptions import RedisError
from sqlalchemy import BigInteger, ColumnElement, func, literal_column, select, text
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.storage import ObjectStorage
from gradeorsell.modules.system.models import JobRun

HEARTBEAT_KEY = "gos:worker:heartbeat"
HEARTBEAT_SECONDS = 180
BACKUP_JOB = "system.backup"
OFFSITE_JOB = "system.offsite_backup"
"""Both are written by scripts/backup-loop.sh, which runs beside the application."""
UPDATE_JOB = "system.update"
"""Written by scripts/update.sh, which runs on the server itself."""
BACKUP_OVERDUE_AFTER = timedelta(hours=36)
"""Backups are daily, so this allows for one that is late but not for one that is missing."""
_ALEMBIC_INI = Path(__file__).resolve().parents[4] / "alembic.ini"


def schema_is_current(revision: str | None) -> bool:
    """False when migrations are missing.

    A revision this code does not know comes from a newer release. Migrations stay
    compatible with the previous release, so the old version keeps serving during a
    rolling deployment.
    """
    scripts = ScriptDirectory.from_config(AlembicConfig(_ALEMBIC_INI))
    if revision is None:
        return False
    known = {script.revision for script in scripts.walk_revisions()}
    return revision == scripts.get_current_head() or revision not in known


def current_revision(session: Session) -> str | None:
    return MigrationContext.configure(session.connection()).get_current_revision()


def database_is_ready(session: Session) -> bool:
    """The database answers and has the schema this version of the code expects."""
    try:
        return schema_is_current(current_revision(session))
    except SQLAlchemyError:
        return False


def redis_is_ready(redis: Redis) -> bool:
    try:
        return bool(redis.ping())
    except RedisError:
        return False


def beat(redis: Redis) -> None:
    redis.set(HEARTBEAT_KEY, utcnow().isoformat(), ex=HEARTBEAT_SECONDS)


def last_heartbeat(redis: Redis) -> datetime | None:
    """None means no worker has reported in the last three minutes."""
    try:
        value = redis.get(HEARTBEAT_KEY)
    except RedisError:
        return None
    return datetime.fromisoformat(str(value)) if value else None


def last_success(session: Session, job: str) -> datetime | None:
    return session.scalars(
        select(func.max(JobRun.finished_at)).where(JobRun.job == job, JobRun.status == "succeeded")
    ).one()


def last_run(session: Session, job: str) -> datetime | None:
    return session.scalars(select(func.max(JobRun.started_at)).where(JobRun.job == job)).one()


def last_run_failed(session: Session, job: str) -> bool:
    return (
        session.scalar(
            select(JobRun.status)
            .where(JobRun.job == job)
            .order_by(JobRun.started_at.desc())
            .limit(1)
        )
        == "failed"
    )


def was_tried(session: Session, job: str) -> bool:
    return session.scalar(select(JobRun.id).where(JobRun.job == job).limit(1)) is not None


def backup_is_recent(finished_at: datetime | None, now: datetime | None = None) -> bool:
    return finished_at is not None and (now or utcnow()) - finished_at < BACKUP_OVERDUE_AFTER


def database_bytes(session: Session) -> int:
    size = func.pg_database_size(func.current_database(), type_=BigInteger)
    return session.scalars(select(size)).one()


def largest_tables(session: Session, limit: int = 6) -> list[tuple[str, int]]:
    """With their indexes."""
    rows = session.execute(
        text(
            "SELECT relname, pg_total_relation_size(oid) AS bytes FROM pg_class "
            "WHERE relkind = 'r' AND relnamespace = 'public'::regnamespace "
            "ORDER BY bytes DESC, relname LIMIT :limit"
        ),
        {"limit": limit},
    )
    return [(name, size) for name, size in rows]


def stored_files(storage: ObjectStorage) -> tuple[int, int]:
    """How many, and their bytes together."""
    sizes = [found.byte_size for found in storage.list()]
    return len(sizes), sum(sizes)


def recent_jobs(session: Session, limit: int = 20) -> Sequence[JobRun]:
    return session.scalars(select(JobRun).order_by(JobRun.started_at.desc()).limit(limit)).all()


def failed_jobs(session: Session, *, days: int = 7, limit: int = 20) -> Sequence[JobRun]:
    """Work that failed and has not succeeded since. A retry replaces its earlier run."""
    return session.scalars(
        select(JobRun)
        .where(JobRun.status == "failed", JobRun.started_at > utcnow() - timedelta(days=days))
        .order_by(JobRun.started_at.desc())
        .limit(limit)
    ).all()


def _is_of(job: str, subject: str) -> ColumnElement[bool]:
    key = f"{job}:{subject}:" if subject else f"{job}:"
    return JobRun.idempotency_key.startswith(key, autoescape=True)


def current_errors(session: Session, job: str, subject: str = "") -> list[str]:
    """The errors of parts whose newest run failed.

    Keys are `job:when`, or `job:subject:part:when` for work that is done in parts.
    """
    # Written out, because DISTINCT ON and ORDER BY must be the same to PostgreSQL.
    part = func.split_part(JobRun.idempotency_key, literal_column("':'"), literal_column("3"))
    newest = (
        select(JobRun.status, JobRun.summary)
        .where(JobRun.job == job, _is_of(job, subject))
        .ext(distinct_on(part))
        .order_by(part, JobRun.started_at.desc())
        .subquery()
    )
    return [
        error or ""
        for error in session.scalars(
            select(newest.c.summary).where(newest.c.status == "failed").distinct()
        )
    ]


def succeeded(session: Session, job: str, subject: str) -> int:
    return session.scalars(
        select(func.count())
        .select_from(JobRun)
        .where(JobRun.job == job, _is_of(job, subject), JobRun.status == "succeeded")
    ).one()
