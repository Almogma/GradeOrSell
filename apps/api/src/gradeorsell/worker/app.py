"""Celery application. Start with `celery -A gradeorsell.worker.app worker` or `beat`."""

from typing import Any

from celery import Celery
from celery.schedules import crontab
from celery.signals import setup_logging, worker_process_init, worker_ready

from gradeorsell import models  # noqa: F401
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.core.redis import get_redis
from gradeorsell.core.storage import get_storage
from gradeorsell.core.telemetry import configure_logging, configure_telemetry
from gradeorsell.modules.identity.service import purge_expired_sessions
from gradeorsell.modules.inspection.service import remove_unclaimed_files
from gradeorsell.modules.system import service as system
from gradeorsell.modules.system.jobs import run_once

app = Celery("gradeorsell", broker=get_settings().redis_url.get_secret_value())
app.conf.update(
    task_ignore_result=True,
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1,
    task_time_limit=20 * 60,
    task_soft_time_limit=18 * 60,
    # Redis redelivers unacknowledged tasks after this time. It must exceed the time limit.
    broker_transport_options={"visibility_timeout": 60 * 60},
    broker_connection_retry_on_startup=True,
    task_default_queue="default",
    timezone="UTC",
    beat_schedule={
        "heartbeat": {
            "task": "system.heartbeat",
            "schedule": 60.0,
            "options": {"expires": 55},
        },
        "purge-expired-sessions": {
            "task": "identity.purge_expired_sessions",
            "schedule": crontab(minute="17"),
        },
        "remove-unclaimed-photos": {
            "task": "inspection.remove_unclaimed_photos",
            "schedule": crontab(hour="3", minute="40"),
        },
    },
)


@setup_logging.connect
def _logging(**_: Any) -> None:
    configure_logging(get_settings())


@worker_process_init.connect
def _telemetry(**_: Any) -> None:
    configure_telemetry(get_settings(), "gradeorsell-worker")


@worker_ready.connect
def _first_heartbeat(**_: Any) -> None:
    system.beat(get_redis())


@app.task(name="system.heartbeat")
def heartbeat() -> None:
    system.beat(get_redis())


@app.task(
    name="identity.purge_expired_sessions",
    autoretry_for=(Exception,),
    retry_backoff=30,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def purge_sessions(hour: str | None = None) -> None:
    key = hour or utcnow().strftime("%Y-%m-%dT%H")
    run_once(
        "identity.purge_expired_sessions",
        key,
        lambda session: f"removed {purge_expired_sessions(session, get_settings())}",
    )


@app.task(
    name="inspection.remove_unclaimed_photos",
    autoretry_for=(Exception,),
    retry_backoff=60,
    retry_backoff_max=1800,
    retry_jitter=True,
    max_retries=5,
)
def remove_unclaimed_photos(day: str | None = None) -> None:
    run_once(
        "inspection.remove_unclaimed_photos",
        day or utcnow().strftime("%Y-%m-%d"),
        lambda _: f"removed {remove_unclaimed_files(get_storage(), utcnow())}",
    )
