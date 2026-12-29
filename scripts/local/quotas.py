"""Remembers across a restart how many requests were made, which the stand-in for Redis forgets.

The limits are those of the sources, and they do not start again when GradeOrSell does.
"""

import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Protocol

KEYS = "gos:quota:*"
EVERY = 2
"""Seconds. GradeOrSell can be stopped without a warning."""


class Store(Protocol):
    def scan_iter(self, match: str) -> Iterator[bytes]: ...
    def get(self, name: bytes) -> Any: ...
    def pttl(self, name: bytes) -> Any: ...
    def set(self, name: str, value: str, *, px: int) -> Any: ...


def load(store: Store, file: Path, now: float) -> None:
    """What cannot be read is forgotten, as without this file."""
    try:
        kept = json.loads(file.read_text(encoding="utf-8"))
        entries = [(str(key), str(int(used)), float(until)) for key, (used, until) in kept.items()]
    except (OSError, ValueError, TypeError, AttributeError):
        return
    for key, used, until in entries:
        if until > now:
            store.set(key, used, px=max(1, int((until - now) * 1000)))


def snapshot(store: Store, now: float) -> dict[str, tuple[str, int]]:
    found = {}
    for key in sorted(store.scan_iter(match=KEYS)):
        used, left = store.get(key), store.pttl(key)
        if used is not None and left > 0:
            # Whole seconds, so that the same entry looks the same the next time.
            found[key.decode()] = (used.decode(), round(now + left / 1000))
    return found


def keep(store: Store, file: Path) -> None:
    """Never returns."""
    last: dict[str, tuple[str, int]] = {}
    while True:
        time.sleep(EVERY)
        current = snapshot(store, time.time())
        if current != last:
            partial = file.with_suffix(".partial")
            try:
                partial.write_text(json.dumps(current), encoding="utf-8")
                partial.replace(file)
            except OSError:
                # Another program can hold the file for a moment on Windows.
                continue
            last = current
