"""Run background work at most once per idempotency key, and keep its history."""

from collections.abc import Callable
from datetime import timedelta
from uuid import UUID

import structlog
from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from gradeorsell.core.clock import utcnow
from gradeorsell.core.db import session_scope
from gradeorsell.core.ids import uuid7
from gradeorsell.modules.system.models import JobRun

log = structlog.get_logger("gradeorsell.jobs")

# A run older than this is assumed to have died with its worker. It must stay longer
# than Celery's hard time limit, or a slow run could be started twice.
ABANDONED_AFTER = timedelta(minutes=30)


def _claim(job: str, key: str, most_attempts: int | None) -> tuple[UUID, int] | None:
    with session_scope() as session:
        run_id = uuid7()
        inserted = session.scalar(
            insert(JobRun)
            .values(
                id=run_id,
                job=job,
                idempotency_key=key,
                status="running",
                attempts=1,
                started_at=utcnow(),
            )
            .on_conflict_do_nothing(index_elements=["idempotency_key"])
            .returning(JobRun.id)
        )
        if inserted is not None:
            return run_id, 1
        run = session.scalars(
            select(JobRun).where(JobRun.idempotency_key == key).with_for_update()
        ).one()
        if run.status == "succeeded":
            return None
        if run.status == "running" and run.started_at > utcnow() - ABANDONED_AFTER:
            return None
        if most_attempts and run.attempts >= most_attempts:
            return None
        run.status, run.attempts, run.started_at = "running", run.attempts + 1, utcnow()
        run.finished_at = run.summary = None
        return run.id, run.attempts


def _finish(run_id: UUID, attempt: int, status: str, summary: str) -> None:
    with session_scope() as session:
        run = session.get(JobRun, run_id, with_for_update=True)
        # A later attempt may have taken over; its outcome is the one to keep.
        if run is not None and run.attempts == attempt:
            run.status, run.summary, run.finished_at = status, summary, utcnow()


def run_once(
    job: str, key: str, work: Callable[[Session], str], *, most_attempts: int | None = None
) -> bool:
    """Return whether the work ran. Errors are recorded and raised again for the retry policy."""
    claim = _claim(job, f"{job}:{key}", most_attempts)
    if claim is None:
        log.info("job_skipped", job=job, key=key)
        return False
    run_id, attempt = claim
    try:
        with session_scope() as session:
            summary = work(session)
    except Exception as error:
        # Messages can contain private data, so only the type is stored.
        _finish(run_id, attempt, "failed", type(error).__name__)
        log.exception("job_failed", job=job, key=key, attempt=attempt)
        raise
    _finish(run_id, attempt, "succeeded", summary)
    log.info("job_succeeded", job=job, key=key, attempt=attempt, summary=summary)
    return True


def forget_runs(session: Session, job: str, key_prefix: str) -> None:
    """Let work run again, because its result was deleted."""
    session.execute(
        delete(JobRun).where(
            JobRun.job == job,
            JobRun.idempotency_key.startswith(f"{job}:{key_prefix}", autoescape=True),
        )
    )
