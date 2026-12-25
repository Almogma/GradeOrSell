from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Response, status
from pydantic import BaseModel, ConfigDict

from gradeorsell.api_deps import AdminActor, Db, RedisClient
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
