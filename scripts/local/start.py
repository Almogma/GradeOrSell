"""Runs GradeOrSell on this computer without Docker, and backs it up every day.

Stop with Ctrl+C or the stop button. The database and the photos are in .local: do not delete it.
"""

import signal
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from datetime import UTC, datetime
from typing import NoReturn

import backup
import database
import place
import web
from children import Children
from place import (
    API,
    API_PORT,
    DATA,
    HERE,
    OWNER,
    OWNER_PASSWORD,
    PYTHON,
    REDIS_PORT,
    TOOLS,
    URL,
    WEB,
    WEB_PORT,
    ProblemError,
    database_url,
    environment,
    in_environment,
    is_open,
    program,
    run_as_script,
    say,
)

CHECK_BACKUP_EVERY = 600  # seconds


def show_in_browser() -> None:
    if "--no-browser" not in sys.argv:
        webbrowser.open(URL)


def back_up_if_due() -> None:
    """A failure is shown and tried again. It must not keep the application from running."""
    try:
        if not backup.is_empty() and backup.is_due(datetime.now(UTC)):
            say(f"Backup complete: {backup.make()}")
    except ProblemError as problem:
        say(f"\n  {problem}\n")


def keep_backing_up() -> None:
    while True:
        time.sleep(CHECK_BACKUP_EVERY)
        back_up_if_due()


def prepare(env: dict[str, str]) -> None:
    owner = database_url(OWNER, OWNER_PASSWORD)
    subprocess.run(
        [PYTHON, "-m", "alembic", "upgrade", "head"],
        cwd=API,
        check=True,
        env={**env, "GOS_MIGRATION_DATABASE_URL": owner},
    )
    subprocess.run([program("node"), "scripts/copy-ocr-assets.mjs"], cwd=WEB, check=True)
    web.build_if_changed(env)


def wait_for(address: str, seconds: int, children: Children) -> None:
    deadline = time.monotonic() + seconds
    while True:
        children.must_run()
        try:
            with urllib.request.urlopen(address, timeout=30):
                return
        except OSError:
            if time.monotonic() > deadline:
                raise ProblemError(f"No answer from {address}") from None
            time.sleep(0.5)


def run(children: Children) -> NoReturn:
    quotas = DATA / "quotas.json"
    redis = (in_environment(TOOLS, "python"), HERE / "redis_server.py", REDIS_PORT, quotas)
    children.start("redis", DATA, *redis)
    while not is_open(REDIS_PORT):
        children.must_run()
        time.sleep(0.2)
    serve = ("uvicorn", "gradeorsell.main:create_app", "--factory", "--host", "127.0.0.1")
    # Next keeps its connections to the API. The API has to keep them longer than Next does, or
    # a request can meet one that is just being closed.
    keep = ("--timeout-keep-alive", "130")
    children.start("api", API, PYTHON, "-m", *serve, "--port", API_PORT, *keep)
    here = ("-H", "127.0.0.1", "-p", WEB_PORT)
    children.start("web", WEB, program("node"), web.NEXT, "start", *here)
    celery = (PYTHON, "-m", "celery", "-A", "gradeorsell.worker.app")
    # Celery's usual pool of processes does not work on Windows.
    children.start("worker", API, *celery, "worker", "--pool", "threads", "--concurrency", "2")
    children.start("scheduler", API, *celery, "beat", "--schedule", DATA / "schedule")
    wait_for(f"http://127.0.0.1:{API_PORT}/api/health/ready", 240, children)
    wait_for(f"http://127.0.0.1:{WEB_PORT}/login", 240, children)
    threading.Thread(target=keep_backing_up, daemon=True).start()
    phone = place.phone_address(place.settings())
    on_phone = f"\n  On your phone: {phone}" if phone else ""
    say(f"\n  GradeOrSell is ready: {URL}{on_phone}")
    say(f"  Backups: {backup.folder()}\n  Stop with Ctrl+C.\n")
    show_in_browser()
    while True:
        children.must_run()
        time.sleep(1)


def main() -> None:
    ports = [is_open(port) for port in (WEB_PORT, API_PORT, REDIS_PORT)]
    if all(ports):
        say(f"GradeOrSell is already running: {URL}")
        show_in_browser()
        return
    if any(ports):
        raise ProblemError(
            f"Another program uses port {WEB_PORT}, {API_PORT} or {REDIS_PORT}. Close it first."
        )
    env = environment()
    # The same as Ctrl+C, so that the database is closed properly.
    signal.signal(signal.SIGTERM, signal.default_int_handler)
    if sys.platform == "win32":
        signal.signal(signal.SIGBREAK, signal.default_int_handler)
    database.start()
    children = Children(env)
    try:
        # Before anything changes the database for a new version.
        back_up_if_due()
        prepare(env)
        run(children)
    except KeyboardInterrupt:
        say("Stopping")
    finally:
        children.stop()
        database.stop()


if __name__ == "__main__":
    run_as_script(main)
