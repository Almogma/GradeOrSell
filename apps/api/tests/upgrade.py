"""Takes a database that an older version filled to the version in this directory.

    python tests/upgrade.py origin/main

The other tests migrate an empty database, where a migration that breaks on existing rows
passes. The owner of a server finds out during an update. Here the tests of the older version
fill the test database: nothing is cleared between them, so what they save piles up. Many of
them fail in such a database, which does not matter. Then this version migrates it, no private
row may be missing, and every list has to open for every kind of account.
"""

import os
import re
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, func, inspect, make_url, select, table, text

from conftest import ALEMBIC, OWNER_URL, PASSWORD
from gradeorsell.core.redis import get_redis
from gradeorsell.main import create_app
from gradeorsell.modules.own_data.service import private_tables

API = Path(__file__).parents[1]
MIGRATIONS = "migrations/versions"
LEAST_FILLED = 0.7
"""Of the private tables. With fewer, the older tests no longer do what this file counts on."""
MOST_ACCOUNTS = 25
KEEP = """

@pytest.fixture(autouse=True)
def clean_state(owner_engine: Engine) -> None:
    with owner_engine.begin() as connection:
        connection.execute(text(
            "UPDATE users SET email = id || '@kept.example' WHERE email NOT LIKE '%@kept.example'"
        ))
        connection.execute(text(
            "UPDATE job_runs SET idempotency_key = id::text WHERE idempotency_key <> id::text"
        ))
        # Otherwise each round of prices seems to have lost what the tests before it saved.
        connection.execute(text(
            "UPDATE price_products SET seen_at = now() - interval '60 days' "
            "WHERE seen_at > now() - interval '60 days'"
        ))
    get_redis().flushdb()
"""


def _run(*arguments: str, cwd: Path = API, check: bool = True) -> str:
    # Its own environment, not the one that this script runs in.
    own = {name: value for name, value in os.environ.items() if name != "VIRTUAL_ENV"}
    done = subprocess.run(arguments, cwd=cwd, env=own, text=True, stdout=subprocess.PIPE)  # noqa: S603
    if check and done.returncode:
        raise SystemExit(f"{' '.join(arguments)}\n{done.stdout}")
    return done.stdout


@contextmanager
def _older(revision: str) -> Iterator[Path]:
    with tempfile.TemporaryDirectory() as directory:
        _run("git", "worktree", "add", "--detach", directory, revision)
        try:
            yield Path(directory) / "apps" / "api"
        finally:
            _run("git", "worktree", "remove", "--force", directory)


def _fill(older: Path) -> None:
    tests = older / "tests"
    with (tests / "conftest.py").open("a") as conftest:
        conftest.write(KEEP)
    for file in tests.glob("test_*.py"):
        # Some tests also clear the prices that all accounts share, and the matches with them.
        code = file.read_text(encoding="utf-8")
        file.write_text(
            re.sub(r"TRUNCATE price_products[\w, ]*", "SELECT 1", code), encoding="utf-8"
        )
    result = _run("uv", "run", "--locked", "pytest", "-q", "--tb=no", cwd=older, check=False)
    print("The older tests:", result.splitlines()[-1])


def _rows(engine: Engine) -> dict[str, int]:
    with engine.connect() as connection:
        existing = set(inspect(connection).get_table_names())
        return {
            item.name: connection.scalar(select(func.count()).select_from(table(item.name))) or 0
            for item in private_tables()
            if item.name in existing
        }


def _open_everything(engine: Engine) -> int:
    """Return how many answers were looked at."""
    with engine.connect() as connection:
        # Those with the most in them.
        emails = connection.scalars(
            text(
                "SELECT email FROM users ORDER BY (SELECT count(*) FROM owned_cards c "
                "JOIN workspace_members m USING (workspace_id) WHERE m.user_id = users.id) DESC, "
                "id LIMIT :most"
            ),
            {"most": MOST_ACCOUNTS},
        ).all()
    app = create_app()
    paths = [
        path
        for path, methods in app.openapi()["paths"].items()
        if "get" in methods and "{" not in path
    ]
    broken = []
    answers = 0
    for email in emails:
        get_redis().flushdb()
        with TestClient(app, raise_server_exceptions=False) as browser:
            login = {"email": email, "password": PASSWORD}
            if browser.post("/api/v1/auth/login", json=login).status_code != 200:
                continue
            for path in paths:
                status = browser.get(path).status_code
                answers += 1
                if status >= 500 and status != 503:
                    broken.append(f"{path}: {status}")
    if broken:
        raise SystemExit("Broken after the update:\n" + "\n".join(sorted(set(broken))))
    return answers


def main(revision: str) -> None:
    assert "test" in (make_url(OWNER_URL).database or ""), "refusing to fill a real database"
    if not _run("git", "diff", "--name-only", f"{revision}...HEAD", "--", MIGRATIONS):
        print("No migration is new.")
        return
    engine = create_engine(OWNER_URL)
    command.downgrade(ALEMBIC, "base")
    with _older(revision) as older:
        _fill(older)
    before = _rows(engine)
    empty = sorted(name for name, count in before.items() if not count)
    print(f"{sum(before.values())} private rows. Empty: {', '.join(empty) or 'none'}")
    assert len(empty) <= len(before) * (1 - LEAST_FILLED), "too little to say anything"

    command.upgrade(ALEMBIC, "head")
    check(engine, before)


def check(engine: Engine, before: dict[str, int]) -> None:
    after = _rows(engine)
    lost = {name: (count, after.get(name, 0)) for name, count in before.items()}
    lost = {name: (old, new) for name, (old, new) in lost.items() if new < old}
    assert not lost, f"rows are missing: {lost}"
    answers = _open_everything(engine)
    assert answers, "no account could sign in"
    print(f"Updated. {answers} pages of data opened.")


if __name__ == "__main__":
    main(sys.argv[1])
