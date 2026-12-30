"""Structured logs, traces and error reports. Nothing leaves the server unless configured."""

import logging
import re
import sys
from pathlib import Path
from typing import Any

import sentry_sdk
import structlog
from fastapi import FastAPI
from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from sentry_sdk.types import Breadcrumb, BreadcrumbHint
from structlog.tracebacks import ExceptionDictTransformer
from structlog.typing import ExcInfo, Processor

from gradeorsell.core.config import Settings
from gradeorsell.core.db import get_engine
from gradeorsell.core.log_files import WeeklyFileHandler

_PLACES = ExceptionDictTransformer(show_locals=False)


def _where_and_what(exc_info: ExcInfo) -> list[dict[str, Any]]:
    """The places in the code, and of each message its first line: the kind of the error.

    The values of the variables, and the further lines of the database and of a failed validation,
    repeat what someone typed.
    """
    stacks = _PLACES(exc_info)
    _shorten(stacks)
    return stacks


def _shorten(stacks: list[dict[str, Any]]) -> None:
    for stack in stacks:
        stack["exc_value"] = stack["exc_value"].partition("\n")[0]
        for group in stack["exceptions"]:
            _shorten(group)


_KIND = re.compile(r"(?:Retry [^:(]*: )?[\w.]+")


def _tidy(record: logging.LogRecord) -> bool:
    """Leave out the sign of life of each minute, and what Celery repeats of an error's values."""
    if not record.name.startswith("celery"):
        return True
    if record.levelno <= logging.INFO and "system.heartbeat" in record.getMessage():
        return False
    if isinstance(record.args, dict) and "exc" in record.args:
        kind = _KIND.match(str(record.args["exc"]))
        record.args = {**record.args, "exc": kind.group() if kind else "error"}
    return True


def configure_logging(settings: Settings, service: str) -> None:
    shared: list[Processor] = [
        structlog.contextvars.merge_contextvars,
        structlog.stdlib.add_logger_name,
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso", utc=True),
    ]
    as_json: list[Processor] = [
        structlog.processors.ExceptionRenderer(_where_and_what),
        structlog.processors.JSONRenderer(),
    ]
    for_people: list[Processor] = [
        structlog.dev.ConsoleRenderer(exception_formatter=structlog.dev.plain_traceback)
    ]
    outputs: list[tuple[logging.Handler, list[Processor]]] = [
        (logging.StreamHandler(sys.stdout), as_json if settings.log_json else for_people)
    ]
    if settings.log_directory:
        files = WeeklyFileHandler(Path(settings.log_directory), service, settings.log_keep_weeks)
        outputs.append((files, as_json))
    for handler, renderer in outputs:
        handler.addFilter(_tidy)
        handler.setFormatter(
            structlog.stdlib.ProcessorFormatter(
                foreign_pre_chain=shared,
                processors=[structlog.stdlib.ProcessorFormatter.remove_processors_meta, *renderer],
            )
        )
    logging.basicConfig(
        handlers=[handler for handler, _ in outputs], level=settings.log_level, force=True
    )
    for name in ("uvicorn", "uvicorn.error"):
        logging.getLogger(name).handlers.clear()
        logging.getLogger(name).propagate = True
    # Every readiness check would otherwise log two lines.
    logging.getLogger("alembic.runtime.migration").setLevel("WARNING")
    # A price sync makes hundreds of requests.
    logging.getLogger("httpx2").setLevel("WARNING")
    # Our own middleware logs requests, without query strings.
    logging.getLogger("uvicorn.access").disabled = True
    structlog.configure(
        processors=[*shared, structlog.stdlib.ProcessorFormatter.wrap_for_formatter],
        logger_factory=structlog.stdlib.LoggerFactory(),
        cache_logger_on_first_use=True,
    )


def _without_requests(crumb: Breadcrumb, _: BreadcrumbHint) -> Breadcrumb | None:
    """The address of a request can contain a key, such as that of the Telegram bot."""
    return None if crumb.get("type") == "http" else crumb


def configure_telemetry(settings: Settings, service: str, app: FastAPI | None = None) -> None:
    if settings.sentry_dsn:
        sentry_sdk.init(
            dsn=settings.sentry_dsn.get_secret_value(),
            environment=settings.environment,
            before_breadcrumb=_without_requests,
            # Version 3 collects almost everything unless told otherwise.
            data_collection={
                "user_info": False,
                "cookies": {"mode": "off"},
                "http_headers": {"request": {"mode": "off"}},
                "http_bodies": [],
                "url_query_params": {"mode": "off"},
                "database_query_data": False,
                "queues": False,
                "stack_frame_variables": False,
            },
        )
    if settings.otlp_endpoint:
        provider = TracerProvider(resource=Resource.create({"service.name": service}))
        exporter = OTLPSpanExporter(endpoint=f"{settings.otlp_endpoint.rstrip('/')}/v1/traces")
        provider.add_span_processor(BatchSpanProcessor(exporter))
        trace.set_tracer_provider(provider)
        SQLAlchemyInstrumentor().instrument(engine=get_engine())
        if app is not None:
            FastAPIInstrumentor.instrument_app(app)
