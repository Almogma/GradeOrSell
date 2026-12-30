"""Request logging and cross-site request protection."""

import logging
import re
import time
from collections.abc import Collection

import structlog
from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from gradeorsell.core.ids import uuid7

log = structlog.get_logger("gradeorsell.request")
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}
_NOTHING = "default-src 'none'; frame-ancestors 'none'"
_REQUEST_ID = re.compile(r"[A-Za-z0-9-]{8,64}")


class RequestContextMiddleware:
    """Give each request an ID, log its outcome, and mark API responses as not cacheable."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        supplied = Headers(scope=scope).get("x-request-id", "")
        request_id = supplied if _REQUEST_ID.fullmatch(supplied) else str(uuid7())
        # For the answer to an unexpected error, which is made outside of this.
        scope.setdefault("state", {})["request_id"] = request_id
        status = 500
        started = time.perf_counter()

        async def send_with_headers(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers.setdefault("Cache-Control", "no-store")
                headers["Cross-Origin-Resource-Policy"] = "same-origin"
                # An answer is data. Opened as a page, it may load and run nothing.
                if not scope["path"].startswith("/api/docs"):
                    headers["Content-Security-Policy"] = _NOTHING
            await send(message)

        with structlog.contextvars.bound_contextvars(request_id=request_id):
            try:
                await self.app(scope, receive, send_with_headers)
            finally:
                if not scope["path"].startswith("/api/health"):
                    log.log(
                        logging.ERROR if status >= 500 else logging.INFO,
                        "request",
                        method=scope["method"],
                        path=scope["path"],
                        status=status,
                        duration_ms=round((time.perf_counter() - started) * 1000, 1),
                    )


class SameOriginMiddleware:
    """Reject state-changing requests that a browser sent from another site.

    Together with SameSite cookies this replaces CSRF tokens. A request without an
    Origin header did not come from a modern browser's cross-site form or script.
    """

    def __init__(self, app: ASGIApp, origins: Collection[str]) -> None:
        self.app = app
        self.origins = origins

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] not in _SAFE_METHODS:
            headers = Headers(scope=scope)
            origin = headers.get("origin")
            cross_site = headers.get("sec-fetch-site") in ("cross-site", "same-site")
            if (origin is not None and origin not in self.origins) or (
                origin is None and cross_site
            ):
                response = JSONResponse(
                    {
                        "error": {
                            "code": "cross_origin",
                            "message": "This request came from another site.",
                            "fields": [],
                            "context": {},
                        }
                    },
                    status_code=403,
                )
                await response(scope, receive, send)
                return
        await self.app(scope, receive, send)
