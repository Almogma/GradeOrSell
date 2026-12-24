"""Where uploaded files live. The database holds their keys; this holds their bytes."""

import os
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Protocol
from uuid import uuid4

from gradeorsell.core.config import get_settings


@dataclass(frozen=True)
class StoredObject:
    key: str
    modified_at: datetime


class ObjectStorage(Protocol):
    """Keys are paths with forward slashes, such as `<workspace>/<image>.jpg`.

    Small enough that an S3-compatible bucket can implement it without changing callers.
    """

    def put(self, key: str, content: bytes) -> None: ...

    def get(self, key: str) -> bytes | None:
        """None when there is no such object."""

    def delete(self, key: str) -> None:
        """Deleting an object that is not there is not an error."""

    def list(self) -> Iterator[StoredObject]: ...


class FileStorage:
    """Files under one directory, which a single server mounts as a volume."""

    def __init__(self, root: Path) -> None:
        self._root = root.resolve()

    def put(self, key: str, content: bytes) -> None:
        path = self._path(key)
        path.parent.mkdir(parents=True, exist_ok=True)
        # A name appears only once its content is complete.
        partial = path.with_name(f".{uuid4().hex}.partial")
        try:
            with partial.open("wb") as file:
                file.write(content)
                file.flush()
                os.fsync(file.fileno())
            partial.replace(path)
        finally:
            partial.unlink(missing_ok=True)

    def get(self, key: str) -> bytes | None:
        try:
            return self._path(key).read_bytes()
        except FileNotFoundError:
            return None

    def delete(self, key: str) -> None:
        self._path(key).unlink(missing_ok=True)

    def list(self) -> Iterator[StoredObject]:
        for path in self._root.rglob("*"):
            if path.is_file():
                modified = datetime.fromtimestamp(path.stat().st_mtime, UTC)
                yield StoredObject(path.relative_to(self._root).as_posix(), modified)

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        if path == self._root or not path.is_relative_to(self._root):
            raise ValueError("storage key leaves the storage directory")
        return path


@lru_cache
def get_storage() -> ObjectStorage:
    return FileStorage(get_settings().photo_directory)
