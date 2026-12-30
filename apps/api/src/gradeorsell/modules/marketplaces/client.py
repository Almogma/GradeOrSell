"""HTTP for price sources: slow on purpose, and patient with failures."""

import time
from collections.abc import Mapping
from types import TracebackType
from typing import Any, Self

import httpx2

RETRY_STATUS = {429, 500, 502, 503, 504}
_PATIENCE = 30
"""Seconds. A source that asks us to wait longer is left alone until then."""


class SourceUnavailableError(Exception):
    """The source did not answer properly, after several attempts."""


class NotThereError(SourceUnavailableError):
    """The source answered that it has no such file."""


class AskedToWaitError(SourceUnavailableError):
    """We asked for too much. The source says when to come back."""

    def __init__(self, path: str, seconds: int) -> None:
        super().__init__(f"{path}: asked to wait {seconds} seconds")
        self.seconds = seconds


class PoliteClient:
    def __init__(
        self,
        base_url: str,
        *,
        pause: float,
        attempts: int = 4,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        self._http = httpx2.Client(
            base_url=base_url,
            transport=transport,
            timeout=30,
            # Says what we are and nothing about who runs it.
            headers={"User-Agent": "trading-card-price-sync/1.0"},
        )
        self._pause = pause
        self._attempts = attempts

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        error: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self._http.close()

    def text(self, path: str) -> str:
        return self._get(path).text

    def content(self, path: str) -> bytes:
        return self._get(path).content

    def json(
        self,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> Any:
        try:
            return self._get(path, params=params, headers=headers).json()
        except ValueError as error:
            raise SourceUnavailableError(f"{path}: not JSON") from error

    def token(self, path: str, *, user: str, password: str, scope: str) -> str:
        """A short-lived key, by OAuth's "client credentials" grant."""
        try:
            response = self._http.post(
                path,
                auth=(user, password),
                data={"grant_type": "client_credentials", "scope": scope},
            )
            return str(response.raise_for_status().json()["access_token"])
        except (httpx2.HTTPError, ValueError, KeyError) as error:
            raise SourceUnavailableError(f"{path}: {type(error).__name__}") from None

    def last_modified(self, path: str) -> str:
        """When a file changed, without fetching it."""
        found = self._get(path, method="HEAD").headers.get("last-modified")
        if not found:
            raise SourceUnavailableError(f"{path}: no date")
        return str(found)

    def _get(
        self,
        path: str,
        *,
        method: str = "GET",
        params: Mapping[str, str] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> httpx2.Response:
        # Problems name the path only, because parameters can contain a key.
        problem = ""
        for attempt in range(self._attempts):
            # Waits before every request, so the source is never asked too fast.
            time.sleep(self._pause * (1 if attempt == 0 else 10 * 2**attempt))
            try:
                response = self._http.request(method, path, params=params, headers=headers)
            except httpx2.TransportError as error:
                problem = type(error).__name__
                continue
            if response.is_success:
                return response
            problem = str(response.status_code)
            if response.status_code == httpx2.codes.NOT_FOUND:
                raise NotThereError(f"{path}: {problem}")
            if response.status_code not in RETRY_STATUS:
                break
            wait = response.headers.get("retry-after", "")
            if wait.isdigit() and int(wait) > _PATIENCE:
                raise AskedToWaitError(path, int(wait))
            time.sleep(int(wait) if wait.isdigit() else 0)
        raise SourceUnavailableError(f"{path}: {problem}")
