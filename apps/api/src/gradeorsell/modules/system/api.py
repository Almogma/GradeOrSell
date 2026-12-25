from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel, ConfigDict

from gradeorsell.api_deps import AdminActor, Db, RedisClient
from gradeorsell.core.queue import Enqueue, get_queue
from gradeorsell.core.storage import ObjectStorage, get_storage
from gradeorsell.modules.audit import service as audit
from gradeorsell.modules.system import service

health_router = APIRouter(prefix="/health", tags=["health"])
admin_router = APIRouter(prefix="/admin", tags=["administration"])


class Live(BaseModel):
    status: Literal["ok"] = "ok"


class Ready(BaseModel):
    database: bool
    redis: bool


class JobRunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    job: str
    status: Literal["running", "succeeded", "failed"]
    attempts: int
    started_at: datetime
    finished_at: datetime | None
    summary: str | None


class OffsiteCopy(BaseModel):
    last: datetime | None
    is_recent: bool


class SystemStatus(BaseModel):
    database_ready: bool
    database_bytes: int
    schema_revision: str | None
    redis_ready: bool
    worker_last_seen: datetime | None
    last_backup: datetime | None
    backup_is_recent: bool
    offsite: OffsiteCopy | None
    """Of the backups, in another place. Null when none was ever tried."""
    failed_jobs: list[JobRunOut]
    """Of the last week, without those that succeeded later."""
    recent_jobs: list[JobRunOut]


class TableSize(BaseModel):
    name: str
    bytes: int


class StorageUse(BaseModel):
    tables: list[TableSize]
    """The largest ones."""
    photos: int
    photo_bytes: int
    free_bytes: int | None
    """On the server's disk. Null when photos are in a bucket."""


Runnable = Literal[
    "pricing.sync",
    "pricing.history",
    "pricing.match",
    "currencies.sync",
    "notifications.check",
    "identity.purge_expired_sessions",
    "inspection.remove_unclaimed_photos",
]
"""Tasks that are safe to start at any time: what is already done is not done again."""


class RunInput(BaseModel):
    job: Runnable


@health_router.get("/live")
def live() -> Live:
    """The process is running. Restart the container when this fails."""
    return Live()


@health_router.get("/ready", responses={503: {"model": Ready}})
def ready(response: Response, db: Db, redis: RedisClient) -> Ready:
    """Dependencies are usable. Stop sending traffic when this fails."""
    result = Ready(database=service.database_is_ready(db), redis=service.redis_is_ready(redis))
    if not (result.database and result.redis):
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return result


@admin_router.get("/system")
def system_status(_: AdminActor, db: Db, redis: RedisClient) -> SystemStatus:
    last_backup = service.last_success(db, service.BACKUP_JOB)
    last_copy = service.last_success(db, service.OFFSITE_JOB)
    return SystemStatus(
        database_ready=service.database_is_ready(db),
        database_bytes=service.database_bytes(db),
        schema_revision=service.current_revision(db),
        redis_ready=service.redis_is_ready(redis),
        worker_last_seen=service.last_heartbeat(redis),
        last_backup=last_backup,
        backup_is_recent=service.backup_is_recent(last_backup),
        offsite=OffsiteCopy(last=last_copy, is_recent=service.backup_is_recent(last_copy))
        if service.was_tried(db, service.OFFSITE_JOB)
        else None,
        failed_jobs=[JobRunOut.model_validate(run) for run in service.failed_jobs(db)],
        recent_jobs=[JobRunOut.model_validate(run) for run in service.recent_jobs(db)],
    )


@admin_router.get("/storage")
def storage_use(
    _: AdminActor, db: Db, storage: Annotated[ObjectStorage, Depends(get_storage)]
) -> StorageUse:
    """Apart from the status, because counting the files takes longer."""
    photos, photo_bytes = service.stored_files(storage)
    return StorageUse(
        tables=[TableSize(name=name, bytes=size) for name, size in service.largest_tables(db)],
        photos=photos,
        photo_bytes=photo_bytes,
        free_bytes=storage.free_bytes(),
    )


@admin_router.post("/jobs", status_code=status.HTTP_202_ACCEPTED)
def run_job(
    body: RunInput, actor: AdminActor, db: Db, queue: Annotated[Enqueue, Depends(get_queue)]
) -> None:
    """Start work now instead of at its next time. The result appears in the job history."""
    audit.record(db, "job.started", actor_user_id=actor.user.id, details={"job": body.job})
    queue(body.job)
