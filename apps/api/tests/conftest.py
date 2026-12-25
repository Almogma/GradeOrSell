"""Tests run against real PostgreSQL and Redis, as the restricted application role.

The defaults match the services in docker-compose.yml. The database named here is
wiped, so it must have "test" in its name.
"""

import os
import tempfile
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest

OWNER_URL = os.environ.get(
    "GOS_TEST_OWNER_URL", "postgresql+psycopg://gos_owner:owner@localhost:5432/gos_test"
)
os.environ["GOS_DATABASE_URL"] = os.environ.get(
    "GOS_TEST_APP_URL", "postgresql+psycopg://gradeorsell_app:app@localhost:5432/gos_test"
)
os.environ["GOS_REDIS_URL"] = os.environ.get("GOS_TEST_REDIS_URL", "redis://localhost:6379/15")
os.environ["GOS_MIGRATION_DATABASE_URL"] = OWNER_URL
os.environ["GOS_ENVIRONMENT"] = "test"
os.environ["GOS_REGISTRATION_MODE"] = "open"
os.environ["GOS_PHOTO_DIRECTORY"] = tempfile.mkdtemp(prefix="gos-photos-")
os.environ["GOS_PUBLIC_ORIGIN"] = "http://testserver"

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, make_url, text

from gradeorsell.core.config import Settings, get_settings
from gradeorsell.core.db import get_engine
from gradeorsell.core.redis import get_redis
from gradeorsell.main import create_app

PASSWORD = "correct horse battery"
ALEMBIC = Config(Path(__file__).parents[1] / "alembic.ini")
Register = Callable[[str], TestClient]


@pytest.fixture(scope="session")
def owner_engine() -> Iterator[Engine]:
    assert "test" in (make_url(OWNER_URL).database or ""), "refusing to wipe a non-test database"
    engine = create_engine(OWNER_URL)
    command.downgrade(ALEMBIC, "base")
    command.upgrade(ALEMBIC, "head")
    yield engine
    engine.dispose()
    get_engine().dispose()
    get_redis().close()


@pytest.fixture(autouse=True)
def clean_state(owner_engine: Engine) -> None:
    with owner_engine.begin() as connection:
        connection.execute(text("TRUNCATE users, workspaces, job_runs CASCADE"))
        connection.execute(text("DELETE FROM plans WHERE NOT is_default"))
    get_redis().flushdb()


@pytest.fixture
def settings() -> Iterator[Settings]:
    """The live settings, which a test may change. Changes are undone afterwards."""
    current = get_settings()
    original = current.model_copy()
    yield current
    for name in type(current).model_fields:
        setattr(current, name, getattr(original, name))


@pytest.fixture
def new_client() -> Iterator[Callable[[], TestClient]]:
    """Each client is a separate browser with its own cookies."""
    clients: list[TestClient] = []

    def make() -> TestClient:
        client = TestClient(create_app(), raise_server_exceptions=False)
        client.__enter__()
        clients.append(client)
        return client

    yield make
    for client in clients:
        client.__exit__(None, None, None)


@pytest.fixture
def client(new_client: Callable[[], TestClient]) -> TestClient:
    return new_client()


@pytest.fixture
def register(new_client: Callable[[], TestClient]) -> Register:
    def run(email: str) -> TestClient:
        browser = new_client()
        response = browser.post(
            "/api/v1/auth/register",
            json={"email": email, "password": PASSWORD, "display_name": email.split("@")[0]},
        )
        assert response.status_code == 201, response.text
        return browser

    return run
