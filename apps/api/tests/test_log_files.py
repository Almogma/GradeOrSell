import json
import logging
import multiprocessing
import os
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
import structlog
from fastapi.testclient import TestClient

from gradeorsell import cli
from gradeorsell.core import log_files, telemetry
from gradeorsell.core.config import Settings
from gradeorsell.core.ids import uuid7
from gradeorsell.core.log_files import WeeklyFileHandler
from gradeorsell.modules.messaging.channels import ChannelError
from gradeorsell.worker import app as worker


@pytest.fixture(autouse=True)
def no_file_stays_open(settings: Settings) -> Iterator[None]:
    yield
    settings.log_directory = ""
    telemetry.configure_logging(settings, "api")


def on(monkeypatch: pytest.MonkeyPatch, day: str) -> None:
    now = datetime.fromisoformat(day).replace(tzinfo=UTC)
    monkeypatch.setattr(log_files, "utcnow", lambda: now)


def write(handler: logging.Handler, text: str) -> None:
    handler.emit(logging.LogRecord("test", logging.INFO, "", 0, text, None, None))


def names(directory: Path) -> list[str]:
    return sorted(path.name for path in directory.iterdir())


def show(monkeypatch: pytest.MonkeyPatch, *arguments: str) -> None:
    monkeypatch.setattr("sys.argv", ["gradeorsell", "logs", *arguments])
    cli.main()


def test_each_week_has_its_file_and_old_weeks_go(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    others = {"notes.txt", "worker-2020-01-06.log"}
    for name in others:
        (tmp_path / name).touch()
    handler = WeeklyFileHandler(tmp_path, "api", keep_weeks=2)
    on(monkeypatch, "2026-12-27T23:59:59")
    write(handler, "sunday")
    on(monkeypatch, "2026-12-28T00:00:00")
    write(handler, "monday")
    on(monkeypatch, "2027-01-03T12:00:00")
    write(handler, "next year")
    assert (tmp_path / "api-2026-12-21.log").read_text() == "sunday\n"
    assert (tmp_path / "api-2026-12-28.log").read_text() == "monday\nnext year\n"

    on(monkeypatch, "2027-01-04T00:00:00")
    write(handler, "two weeks are kept")
    handler.close()
    assert set(names(tmp_path)) == {"api-2026-12-28.log", "api-2027-01-04.log"} | others


def test_a_flood_cannot_fill_the_disk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(log_files, "PART_BYTES", 20)
    monkeypatch.setattr(log_files, "MOST_PARTS", 3)
    on(monkeypatch, "2026-12-30")
    handler = WeeklyFileHandler(tmp_path, "api", keep_weeks=8)
    for number in range(120):
        write(handler, f"line {number:04}")
    handler.close()
    assert names(tmp_path) == [f"api-2026-12-28.{part}.log" for part in (58, 59, 60)]
    # A process that starts goes on where the one before it stopped.
    handler = WeeklyFileHandler(tmp_path, "api", keep_weeks=8)
    write(handler, "after a restart")
    handler.close()
    assert (tmp_path / "api-2026-12-28.61.log").read_text() == "after a restart\n"


def _write_many(directory: Path, process: int) -> None:
    log_files.PART_BYTES = 200_000
    handler = WeeklyFileHandler(directory, "api", keep_weeks=8)
    for number in range(300):
        write(handler, f"{process} {number} " + "x" * 2000)
    handler.close()


def test_processes_share_a_file_without_losing_a_line(tmp_path: Path) -> None:
    context = multiprocessing.get_context("spawn")
    processes = [context.Process(target=_write_many, args=(tmp_path, n)) for n in range(3)]
    for process in processes:
        process.start()
    for process in processes:
        process.join()
    lines = [line for file in tmp_path.iterdir() for line in file.read_text().splitlines()]
    assert sorted(lines) == sorted(
        f"{process} {number} " + "x" * 2000 for process in range(3) for number in range(300)
    )


def test_a_file_that_cannot_be_written_stops_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    handler = WeeklyFileHandler(tmp_path, "api", keep_weeks=8)
    working = os.write

    def full(*_: object) -> int:
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(os, "write", full)
    write(handler, "lost")
    write(handler, "lost too")
    assert capsys.readouterr().err.count("No space left on device") == 1
    monkeypatch.setattr(os, "write", working)
    write(handler, "there is room again")
    handler.close()
    (file,) = tmp_path.iterdir()
    assert file.read_text() == "there is room again\n"


def test_a_failed_request_is_found_by_its_id(
    settings: Settings,
    tmp_path: Path,
    new_client: Callable[[], TestClient],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def explode(*_: object) -> None:
        raise RuntimeError("a kind of error")

    monkeypatch.setattr("gradeorsell.modules.identity.service.registration_is_open", explode)
    settings.log_directory = str(tmp_path)
    settings.log_json = False
    client = new_client()
    asked = {"X-Request-ID": "request-that-failed"}
    answer = client.get("/api/v1/auth/options", headers=asked)
    assert answer.headers["X-Request-ID"] == "request-that-failed"
    client.get("/api/v1/%1b[2Jsteers-the-terminal")

    capsys.readouterr()
    show(monkeypatch, "--problems", "--find", "request-that-failed")
    shown = capsys.readouterr().out
    assert "ERROR unhandled_error" in shown
    assert "RuntimeError: a kind of error (" in shown
    assert "test_log_files.py" in shown
    assert "path=/api/v1/auth/options status=500" in shown

    show(monkeypatch, "--problems")
    assert "steers-the-terminal" not in capsys.readouterr().out
    show(monkeypatch, "--last", "1")
    shown = capsys.readouterr().out
    assert shown.count("\n") == 1
    assert "\\x1b[2Jsteers-the-terminal" in shown
    assert "\x1b" not in shown


def test_without_files_the_command_says_so(
    settings: Settings, monkeypatch: pytest.MonkeyPatch
) -> None:
    settings.log_directory = ""
    with pytest.raises(SystemExit, match="no log files"):
        show(monkeypatch)


def test_the_newest_lines_come_in_the_order_of_time(tmp_path: Path) -> None:
    def line(minute: int) -> str:
        return json.dumps({"timestamp": f"2026-12-30T10:0{minute}:00Z", "event": f"e{minute}"})

    (tmp_path / "api-2026-12-28.log").write_text(f"{line(1)}\n{line(4)}\n" + '{"cut sho')
    (tmp_path / "worker-2026-12-28.log").write_text(f"{line(2)}\n{line(3)}\n")
    shown = log_files.read(tmp_path, last=3)
    assert [text.split()[-1] for text in shown] == ["e2", "e3", "e4"]


def test_the_log_of_the_worker(
    settings: Settings, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Celery repeats the message of an error, which can hold what somebody typed."""
    settings.log_directory = str(tmp_path)
    telemetry.configure_logging(settings, "worker")

    def explode(*_: object) -> None:
        structlog.get_logger("gradeorsell").info("inside")
        raise ChannelError("a kind\nada@example.com")

    monkeypatch.setattr(worker, "match_all_workspaces", explode)
    monkeypatch.setattr("gradeorsell.modules.identity.notices.send", explode)
    worker.match_everything.apply()
    worker.send_notice.apply((str(uuid7()), "password_changed"))
    worker.heartbeat.apply()
    logging.getLogger("celery.beat").info("Scheduler: Sending due task %s", worker.heartbeat.name)

    (file,) = tmp_path.iterdir()
    assert file.name.startswith("worker-")
    logged = file.read_text()
    assert "ada@example.com" not in logged
    assert "system.heartbeat" not in logged
    entries = [json.loads(line) for line in logged.splitlines()]
    inside = next(entry for entry in entries if entry["event"] == "inside")
    assert inside["task"] == "pricing.match"
    assert inside["task_id"]
    assert any("raised unexpected: ChannelError" in entry["event"] for entry in entries)
    assert any("retry: Retry in " in entry["event"] for entry in entries)
