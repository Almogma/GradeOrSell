"""Logs in files, a new one each week. Old ones are deleted.

The week is in the name, so nothing is renamed: several processes, also of different containers,
can write to the same file and change to the next one without knowing of each other.
"""

import heapq
import json
import logging
import os
import re
import sys
from collections import deque
from collections.abc import Iterator
from contextlib import suppress
from dataclasses import dataclass
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from gradeorsell.core.clock import utcnow

PART_BYTES = 50 * 1024 * 1024
"""A week with more than this goes on in another file."""
MOST_PARTS = 10
"""Of one service, whatever their weeks. It keeps a flood of requests from filling the disk."""
PROBLEMS = {"warning", "error", "critical"}

_NAME = re.compile(r"(?P<service>[a-z]+)-(?P<week>\d{4}-\d{2}-\d{2})(?:\.(?P<part>\d+))?\.log")
_APPEND = os.O_WRONLY | os.O_CREAT | os.O_APPEND | getattr(os, "O_BINARY", 0)


@dataclass(frozen=True, order=True)
class LogFile:
    week: date
    """Its Monday, in UTC."""
    part: int
    service: str

    @property
    def name(self) -> str:
        part = f".{self.part}" if self.part > 1 else ""
        return f"{self.service}-{self.week}{part}.log"


def _this_week() -> date:
    today = utcnow().date()
    return today - timedelta(days=today.weekday())


def log_files(directory: Path) -> list[LogFile]:
    """From the oldest to the newest. Files that are not ours are left out."""
    found = []
    for path in directory.iterdir():
        if match := _NAME.fullmatch(path.name):
            with suppress(ValueError):
                week = date.fromisoformat(match["week"])
                found.append(LogFile(week, int(match["part"] or 1), match["service"]))
    return sorted(found)


class WeeklyFileHandler(logging.Handler):
    def __init__(self, directory: Path, service: str, keep_weeks: int) -> None:
        super().__init__()
        self._directory = directory
        self._service = service
        self._keep_weeks = keep_weeks
        self._file: LogFile | None = None
        self._descriptor = -1
        self._is_failing = False

    def emit(self, record: logging.LogRecord) -> None:
        try:
            line = self.format(record).encode("utf-8", "backslashreplace") + b"\n"
        except Exception:
            self.handleError(record)
            return
        try:
            self._choose_file()
            # One call for a whole line. The system adds it at the end, also when others write too.
            os.write(self._descriptor, line)
            self._is_failing = False
        except OSError as error:
            # Such as a full disk. The application goes on, and the next line tries again.
            if not self._is_failing:
                sys.stderr.write(f"Logs cannot be written to files: {error}\n")
            self._is_failing = True

    def close(self) -> None:
        self.acquire()
        try:
            self._close_file()
        finally:
            self.release()
        super().close()

    def _close_file(self) -> None:
        if self._descriptor >= 0:
            os.close(self._descriptor)
        self._descriptor, self._file = -1, None

    def _choose_file(self) -> None:
        week = _this_week()
        if self._file is not None and self._file.week == week:
            state = os.fstat(self._descriptor)
            if state.st_size < PART_BYTES and state.st_nlink:
                return
        self._close_file()
        self._directory.mkdir(parents=True, exist_ok=True)
        parts = [file.part for file in self._own_files() if file.week == week]
        part = max(parts, default=1)
        path = self._directory / LogFile(week, part, self._service).name
        if path.exists() and path.stat().st_size >= PART_BYTES:
            part += 1
        file = LogFile(week, part, self._service)
        self._descriptor = os.open(self._directory / file.name, _APPEND, 0o600)
        self._file = file
        self._delete_old(week)

    def _own_files(self) -> list[LogFile]:
        return [file for file in log_files(self._directory) if file.service == self._service]

    def _delete_old(self, week: date) -> None:
        files = self._own_files()
        oldest = week - timedelta(weeks=self._keep_weeks - 1)
        for file in files:
            if file.week < oldest or file in files[:-MOST_PARTS]:
                # Another process can be faster, and Windows keeps a file that is open.
                with suppress(OSError):
                    (self._directory / file.name).unlink()


def _entries(path: Path, text: str, *, only_problems: bool) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8", errors="replace") as lines:
        for line in lines:
            if text not in line:
                continue
            try:
                entry = json.loads(line)
            except ValueError:
                # Cut short, because the disk was full or the server lost its power.
                continue
            if not only_problems or entry.get("level") in PROBLEMS:
                yield entry


def read(directory: Path, *, last: int, text: str = "", only_problems: bool = False) -> list[str]:
    """The newest lines of all services, in the order of their time, for a person to read."""
    newest: list[tuple[str, str]] = []
    for file in log_files(directory):
        found = _entries(directory / file.name, text, only_problems=only_problems)
        lines = (
            (str(entry.get("timestamp", "")), _readable(file.service, entry)) for entry in found
        )
        newest = heapq.nlargest(last, [*newest, *deque(lines, maxlen=last)])
    return [line for _, line in reversed(newest)]


def _readable(service: str, entry: dict[str, Any]) -> str:
    rest = dict(entry)
    when, level, event = (str(rest.pop(key, "")) for key in ("timestamp", "level", "event"))
    stacks = rest.pop("exception", None)
    rest.pop("logger", None)
    parts = [when[:19].replace("T", " "), service, level.upper(), event]
    parts += [f"{key}={value}" for key, value in rest.items()]
    for stack in stacks if isinstance(stacks, list) else []:
        parts.append(f"| {stack.get('exc_type')}: {stack.get('exc_value')}")
        if frames := stack.get("frames"):
            place = frames[-1]
            parts.append(f"({place.get('filename')}:{place.get('lineno')})")
    # A visitor chooses the path of a request, which must not steer the terminal that shows it.
    return "".join(c if c.isprintable() else ascii(c)[1:-1] for c in " ".join(parts))
