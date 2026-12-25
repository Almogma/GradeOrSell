"""Where uploaded files live. The database holds their keys; this holds their bytes."""

import os
import shutil
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path
from typing import Any, Protocol
from uuid import uuid4

from gradeorsell.core.config import Settings, get_settings


@dataclass(frozen=True)
class StoredObject:
    key: str
    modified_at: datetime
    byte_size: int


class ObjectStorage(Protocol):
    """Keys are paths with forward slashes, such as `<workspace>/<image>.jpg`.

    Small enough that an S3-compatible bucket can implement it without changing callers.
    """

    def put(self, key: str, content: bytes) -> None: ...

    def get(self, key: str) -> bytes | None:
        """None when there is no such object."""

    def delete(self, key: str) -> None:
        """Deleting an object that is not there is not an error."""

    def free_bytes(self) -> int | None:
        """None when there is no fixed limit."""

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

    def free_bytes(self) -> int | None:
        # The directory is made with the first file.
        there = next(path for path in (self._root, *self._root.parents) if path.exists())
        return shutil.disk_usage(there).free

    def list(self) -> Iterator[StoredObject]:
        for path in self._root.rglob("*"):
            if path.is_file():
                found = path.stat()
                modified = datetime.fromtimestamp(found.st_mtime, UTC)
                key = path.relative_to(self._root).as_posix()
                yield StoredObject(key, modified, found.st_size)

    def _path(self, key: str) -> Path:
        path = (self._root / key).resolve()
        if path == self._root or not path.is_relative_to(self._root):
            raise ValueError("storage key leaves the storage directory")
        return path


class BucketStorage:
    """A bucket of any service that speaks Amazon's S3 protocol."""

    def __init__(self, settings: Settings) -> None:
        # Loaded only where it is used, because it takes tens of megabytes of memory.
        import boto3
        from botocore.config import Config

        self._bucket = settings.photo_bucket
        self._client: Any = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint or None,
            region_name=settings.s3_region,
            aws_access_key_id=settings.s3_key_id,
            aws_secret_access_key=settings.s3_key.get_secret_value(),
            config=Config(
                connect_timeout=5,
                read_timeout=30,
                retries={"mode": "standard", "max_attempts": 3},
                # Newer checksums that only Amazon's own service understands.
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
            ),
        )

    def put(self, key: str, content: bytes) -> None:
        self._client.put_object(Bucket=self._bucket, Key=key, Body=content)

    def get(self, key: str) -> bytes | None:
        try:
            answer = self._client.get_object(Bucket=self._bucket, Key=key)
        except self._client.exceptions.NoSuchKey:
            return None
        content: bytes = answer["Body"].read()
        return content

    def delete(self, key: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=key)

    def free_bytes(self) -> int | None:
        return None

    def list(self) -> Iterator[StoredObject]:
        for page in self._client.get_paginator("list_objects_v2").paginate(Bucket=self._bucket):
            for found in page.get("Contents", []):
                yield StoredObject(found["Key"], found["LastModified"], found["Size"])


def copy_missing(source: ObjectStorage, target: ObjectStorage) -> int:
    """Can be repeated: objects never change, so what is there already is right."""
    there = {found.key for found in target.list()}
    copied = 0
    for found in source.list():
        content = None if found.key in there else source.get(found.key)
        if content is not None:
            target.put(found.key, content)
            copied += 1
    return copied


@lru_cache
def get_storage() -> ObjectStorage:
    settings = get_settings()
    return (
        BucketStorage(settings) if settings.photo_bucket else FileStorage(settings.photo_directory)
    )
