"""The database server of the local installation, and the programs that come with PostgreSQL."""

import os
import re
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from place import (
    APART,
    CLUSTER,
    DATA,
    DATABASE,
    DATABASE_PORT,
    IS_WINDOWS,
    OWNER,
    OWNER_PASSWORD,
    ProblemError,
    is_open,
)


def _installed() -> dict[int, Path]:
    """The folders with PostgreSQL's programs, by version."""
    if IS_WINDOWS:
        folders = Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "PostgreSQL"
    else:
        folders = Path("/usr/lib/postgresql")
    found = {
        int(folder.name): folder / "bin"
        for folder in (folders.iterdir() if folders.is_dir() else ())
        if folder.name.isdigit()
    }
    if on_path := shutil.which("initdb"):
        said = subprocess.run([on_path, "--version"], capture_output=True, text=True, check=True)
        if version := re.search(r"\d+", said.stdout):
            found.setdefault(int(version[0]), Path(on_path).resolve().parent)
    return found


def programs() -> Path:
    """Of the version that made the database, because another one cannot read its files."""
    installed = _installed()
    made_by = CLUSTER / "PG_VERSION"
    if made_by.exists():
        version = int(made_by.read_text().strip())
        if version not in installed:
            raise ProblemError(f"PostgreSQL {version} is not installed. The database needs it.")
        return installed[version]
    if not installed:
        raise ProblemError("Install PostgreSQL first: https://www.postgresql.org/download/")
    return installed[max(installed)]


def postgres(name: str, *arguments: object, sql: str | None = None, database: str = "") -> str:
    """Run one of PostgreSQL's programs as the owner of the database and return its answer."""
    done = subprocess.run(
        [str(programs() / name), *map(str, arguments)],
        input=sql,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        creationflags=APART,
        env={
            **os.environ,
            "PGHOST": "127.0.0.1",
            "PGPORT": str(DATABASE_PORT),
            "PGUSER": OWNER,
            "PGPASSWORD": OWNER_PASSWORD,
            "PGDATABASE": database or DATABASE,
            "PGCLIENTENCODING": "UTF8",
        },
    )
    if done.returncode:
        raise ProblemError(f"{name} failed: {done.stderr.strip()}")
    return done.stdout.strip()


def query(sql: str, database: str = "", **values: str) -> str:
    """Values go in as :'name', so psql puts the quotes."""
    given = [part for name, value in values.items() for part in ("-v", f"{name}={value}")]
    options = ("--no-psqlrc", "--quiet", "--tuples-only", "--no-align")
    return postgres("psql", *options, "-v", "ON_ERROR_STOP=1", *given, sql=sql, database=database)


def _control(*arguments: object) -> None:
    # Its own output would keep our pipes open for as long as the server runs.
    done = subprocess.run(
        [str(programs() / "pg_ctl"), "-D", str(CLUSTER), "-w", *map(str, arguments)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=APART,
    )
    if done.returncode:
        raise ProblemError(f"The database did not {arguments[-1]}: see {DATA / 'postgres.log'}")


def start() -> None:
    if not CLUSTER.exists():
        raise ProblemError("Nothing is installed here yet. Run scripts/local/install.py first.")
    if not is_open(DATABASE_PORT):
        _control("-l", DATA / "postgres.log", "start")


def stop() -> None:
    _control("-m", "fast", "stop")


@contextmanager
def running() -> Iterator[None]:
    """Leaves the server as it was: running, or stopped."""
    was_running = is_open(DATABASE_PORT)
    start()
    try:
        yield
    finally:
        if not was_running:
            stop()
