"""The HTTP application."""

import gc
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import cache

import structlog
from fastapi import APIRouter, FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DataError
from starlette.exceptions import HTTPException

from gradeorsell import models  # noqa: F401
from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.db import role_bypasses_row_security, session_scope
from gradeorsell.core.errors import AppError, RateLimitedError
from gradeorsell.core.middleware import RequestContextMiddleware, SameOriginMiddleware
from gradeorsell.core.telemetry import configure_logging, configure_telemetry
from gradeorsell.modules.assistant.api import router as assistant_router
from gradeorsell.modules.buying.api import router as buying_router
from gradeorsell.modules.card_list.api import router as card_list_router
from gradeorsell.modules.catalog.api import router as catalog_router
from gradeorsell.modules.checklists.api import router as checklists_router
from gradeorsell.modules.collections.api import router as collections_router
from gradeorsell.modules.daily_summary.api import router as daily_summary_router
from gradeorsell.modules.graded_sales.api import router as graded_sales_router
from gradeorsell.modules.graded_sales.registry import check_graded_sources
from gradeorsell.modules.grading.api import costs_router as grading_costs_router
from gradeorsell.modules.grading.api import router as grading_router
from gradeorsell.modules.identity.api import router as identity_router
from gradeorsell.modules.identity.two_factor_api import router as two_factor_router
from gradeorsell.modules.importing.api import router as imports_router
from gradeorsell.modules.importing.results_api import router as result_imports_router
from gradeorsell.modules.importing.sales_api import router as sale_imports_router
from gradeorsell.modules.inspection.api import router as inspection_router
from gradeorsell.modules.integrations.api import router as integrations_router
from gradeorsell.modules.intelligence.api import router as intelligence_router
from gradeorsell.modules.intelligence.monitoring_api import router as monitoring_router
from gradeorsell.modules.intelligence.shadow_api import router as shadow_router
from gradeorsell.modules.inventory.api import router as cards_router
from gradeorsell.modules.lookups.api import router as lookups_router
from gradeorsell.modules.market_sales.registry import check_market_sales
from gradeorsell.modules.marketplaces.registry import check_providers
from gradeorsell.modules.messaging.api import router as messaging_router
from gradeorsell.modules.notifications.api import router as alerts_router
from gradeorsell.modules.notifications.api import target_router
from gradeorsell.modules.own_data.api import router as own_data_router
from gradeorsell.modules.plans.api import router as plans_router
from gradeorsell.modules.price_updates.api import router as price_updates_router
from gradeorsell.modules.pricing.api import portfolio_router
from gradeorsell.modules.pricing.api import router as pricing_router
from gradeorsell.modules.pricing.sales_api import router as sales_router
from gradeorsell.modules.purchases.api import router as purchases_router
from gradeorsell.modules.recommendations.api import router as recommendations_router
from gradeorsell.modules.saved_filters.api import router as saved_filters_router
from gradeorsell.modules.selling.api import router as selling_router
from gradeorsell.modules.selling.listing_api import router as listing_router
from gradeorsell.modules.selling.worth_api import router as worth_selling_router
from gradeorsell.modules.submissions.api import router as submissions_router
from gradeorsell.modules.system.api import admin_router, health_router
from gradeorsell.modules.watchlist.api import router as watchlist_router

log = structlog.get_logger("gradeorsell")


class FieldProblem(BaseModel):
    field: str
    problem: str


class ErrorDetail(BaseModel):
    code: str
    message: str
    fields: list[FieldProblem] = []
    context: dict[str, str] = {}
    """Values that an explanation can mention, such as the name that is already taken."""


class ErrorResponse(BaseModel):
    error: ErrorDetail


def _error(
    status: int,
    code: str,
    message: str,
    fields: list[FieldProblem] | None = None,
    headers: dict[str, str] | None = None,
    context: dict[str, str] | None = None,
) -> JSONResponse:
    body = ErrorResponse(
        error=ErrorDetail(code=code, message=message, fields=fields or [], context=context or {})
    )
    return JSONResponse(body.model_dump(), status_code=status, headers=headers)


def _app_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, AppError)  # noqa: S101
    headers = (
        {"Retry-After": str(error.retry_after)} if isinstance(error, RateLimitedError) else None
    )
    return _error(error.status, error.code, error.message, headers=headers, context=error.context)


def _validation_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, RequestValidationError)  # noqa: S101
    # FastAPI's default response repeats the submitted values, which can be passwords.
    fields = [
        FieldProblem(field=".".join(str(part) for part in item["loc"][1:]), problem=item["type"])
        for item in error.errors()
    ]
    return _error(422, "invalid_input", "Some values are not valid.", fields)


def _unstorable(_: Request, error: Exception) -> JSONResponse:
    """The database refused a value, such as a text with a zero character or a number too large."""
    assert isinstance(error, DataError)  # noqa: S101
    # Only the kind, because the message can repeat the value. Many of these mean a missing check.
    log.warning("unstorable_input", kind=type(error.orig).__name__)
    return _error(422, "invalid_input", "Some values are not valid.")


def _http_error(_: Request, error: Exception) -> JSONResponse:
    assert isinstance(error, HTTPException)  # noqa: S101
    code = "not_found" if error.status_code == 404 else "http_error"
    return _error(error.status_code, code, str(error.detail), headers=dict(error.headers or {}))


def _unexpected_error(request: Request, error: Exception) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "")
    log.error("unhandled_error", exc_info=error, request_id=request_id)
    headers = {"X-Request-ID": request_id}
    return _error(500, "internal_error", "Something went wrong on our side.", headers=headers)


def _check_database_role(settings: Settings) -> None:
    with session_scope() as session:
        if role_bypasses_row_security(session):
            message = "The database role bypasses row-level security. Use the application role."
            if settings.is_deployed:
                raise RuntimeError(message)
            log.warning("unsafe_database_role", message=message)


@cache
def _keep_what_is_loaded() -> None:
    """Once for a process. The code and its models stay, so the garbage collector can skip them.

    Otherwise it goes through all of them again and again while thousands of cards are
    calculated, which can take a third of the time.
    """
    gc.collect()
    gc.freeze()


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings, "api")
    check_providers(settings)
    check_graded_sources(settings)
    check_market_sales(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        await run_in_threadpool(_check_database_role, settings)
        _keep_what_is_loaded()
        yield

    docs = None if settings.is_deployed else "/api/docs"
    app = FastAPI(
        title="GradeOrSell API",
        version="0.1.0",
        lifespan=lifespan,
        docs_url=docs,
        redoc_url=None,
        openapi_url=None if settings.is_deployed else "/api/openapi.json",
        responses={"4XX": {"model": ErrorResponse}},
    )
    app.add_exception_handler(AppError, _app_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
    app.add_exception_handler(DataError, _unstorable)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(Exception, _unexpected_error)
    app.add_middleware(SameOriginMiddleware, origins=settings.origins)
    app.add_middleware(RequestContextMiddleware)

    v1 = APIRouter(prefix="/api/v1")
    for router in (
        identity_router,
        two_factor_router,
        own_data_router,
        plans_router,
        catalog_router,
        checklists_router,
        collections_router,
        saved_filters_router,
        # Before the cards, where /cards/ids would be read as the id of a card.
        card_list_router,
        cards_router,
        pricing_router,
        price_updates_router,
        portfolio_router,
        sales_router,
        lookups_router,
        grading_router,
        grading_costs_router,
        recommendations_router,
        graded_sales_router,
        buying_router,
        intelligence_router,
        monitoring_router,
        shadow_router,
        watchlist_router,
        purchases_router,
        selling_router,
        worth_selling_router,
        listing_router,
        result_imports_router,
        submissions_router,
        alerts_router,
        target_router,
        daily_summary_router,
        messaging_router,
        inspection_router,
        imports_router,
        sale_imports_router,
        admin_router,
        integrations_router,
        assistant_router,
    ):
        v1.include_router(router)
    app.include_router(v1)
    app.include_router(health_router, prefix="/api")
    configure_telemetry(settings, "gradeorsell-api", app)
    return app
