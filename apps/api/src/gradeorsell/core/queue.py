"""Hands work to the background worker without importing its tasks."""

from collections.abc import Callable
from functools import lru_cache

from celery import Celery

from gradeorsell.core.config import get_settings

QUEUE = "default"
"""The one queue that the worker reads."""

Enqueue = Callable[..., None]


@lru_cache
def _sender() -> Celery:
    return Celery(
        "gradeorsell-api",
        broker=get_settings().redis_url.get_secret_value(),
        set_as_current=False,
    )


def enqueue(task: str, *arguments: str) -> None:
    _sender().send_task(task, args=arguments, queue=QUEUE, ignore_result=True, retry=False)


def get_queue() -> Enqueue:
    return enqueue
