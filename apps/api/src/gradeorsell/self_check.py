"""Opens every list with the real data, as each user would: `gradeorsell.cli check-pages`.

The health check says that a version has started. A calculation that fails on one card of a real
collection is only seen by who opens the list with that card. scripts/update.sh asks this after
each update, and goes back to the version before when something here does not open.
"""

from collections.abc import Callable
from uuid import UUID

from fastapi import FastAPI
from fastapi.testclient import TestClient

from gradeorsell.api_deps import Db, current_actor
from gradeorsell.core.db import bind_workspace, session_scope
from gradeorsell.main import create_app
from gradeorsell.modules.identity import service
from gradeorsell.modules.identity.service import Actor

MOST_ACCOUNTS = 25
CARDS = "/api/v1/cards"
OF_A_CARD = ("", "/price", "/grading", "/advice", "/worth", "/listing")
"""What the page of a card needs. Not the lookups, which ask other services."""
SWITCHED_OFF = 503
"""The answer of a part that this server does not use."""


def lists(app: FastAPI) -> list[str]:
    """Addresses that can be opened without knowing the id of something."""
    return [
        path
        for path, methods in app.openapi()["paths"].items()
        if "get" in methods and "{" not in path
    ]


def broken_pages() -> tuple[int, list[str]]:
    """How many answers were looked at, and the addresses that failed. Nothing of the answers."""
    app = create_app()
    with session_scope() as session:
        workspaces = sorted(service.workspace_ids(session))[:MOST_ACCOUNTS]
    opened = 0
    broken: set[str] = set()
    with TestClient(app, raise_server_exceptions=False) as browser:
        for workspace_id in workspaces:
            # No session of the user is made for this, so none shows in their list of devices.
            app.dependency_overrides[current_actor] = _as_owner(workspace_id)
            pages = {path: path for path in lists(app)} | _first_card(browser)
            for name, path in pages.items():
                status = browser.get(path).status_code
                opened += 1
                if status >= 500 and status != SWITCHED_OFF:
                    broken.add(f"{name}: {status}")
    return opened, sorted(broken)


def _as_owner(workspace_id: UUID) -> Callable[[Db], Actor]:
    def actor(db: Db) -> Actor:
        bind_workspace(db, workspace_id)
        return service.owner_of(db, workspace_id)

    return actor


def _first_card(browser: TestClient) -> dict[str, str]:
    """Its addresses, under names without its id."""
    answer = browser.get(CARDS)
    cards = answer.json()["items"] if answer.is_success else []
    return {
        f"{CARDS}/{{card_id}}{part}": f"{CARDS}/{card['id']}{part}"
        for card in cards[:1]
        for part in OF_A_CARD
    }
