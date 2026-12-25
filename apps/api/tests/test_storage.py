"""Both places for photos behave the same. The bucket is a small pretend S3 service."""

import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import ClassVar
from urllib.parse import parse_qs, unquote, urlsplit
from xml.sax.saxutils import escape

import pytest
from pydantic import SecretStr

from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import Settings
from gradeorsell.core.storage import BucketStorage, FileStorage, ObjectStorage, copy_missing

PER_PAGE = 2


class _Bucket(BaseHTTPRequestHandler):
    objects: ClassVar[dict[str, bytes]]
    signatures: ClassVar[set[str]]

    def _key(self) -> str:
        return unquote(urlsplit(self.path).path).removeprefix("/cards/")

    def _answer(self, status: int, body: bytes = b"") -> None:
        self.signatures.add(self.headers.get("Authorization", "").partition("/")[0])
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_PUT(self) -> None:
        self.objects[self._key()] = self.rfile.read(int(self.headers["Content-Length"]))
        self._answer(200)

    def do_DELETE(self) -> None:
        self.objects.pop(self._key(), None)
        self._answer(204)

    def do_GET(self) -> None:
        query = parse_qs(urlsplit(self.path).query)
        if "list-type" in query:
            self._answer(200, self._page(int(query.get("continuation-token", ["0"])[0])))
        elif (content := self.objects.get(self._key())) is None:
            self._answer(404, b"<Error><Code>NoSuchKey</Code></Error>")
        else:
            self._answer(200, content)

    def _page(self, start: int) -> bytes:
        keys = sorted(self.objects)
        end = start + PER_PAGE
        modified = utcnow().strftime("%Y-%m-%dT%H:%M:%S.000Z")
        items = "".join(
            f"<Contents><Key>{escape(key)}</Key><LastModified>{modified}</LastModified>"
            f"<Size>{len(self.objects[key])}</Size></Contents>"
            for key in keys[start:end]
        )
        more = f"<NextContinuationToken>{end}</NextContinuationToken>" if end < len(keys) else ""
        cut = str(end < len(keys)).lower()
        return (
            '<ListBucketResult xmlns="http://s3.amazonaws.com/doc/2006-03-01/">'
            f"<IsTruncated>{cut}</IsTruncated>{more}{items}</ListBucketResult>"
        ).encode()

    def log_message(self, *_: object) -> None:
        pass


@pytest.fixture
def bucket(monkeypatch: pytest.MonkeyPatch) -> Iterator[BucketStorage]:
    # Requests to this machine do not go through a proxy.
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")

    class Bucket(_Bucket):
        objects: ClassVar[dict[str, bytes]] = {}
        signatures: ClassVar[set[str]] = set()

    with ThreadingHTTPServer(("127.0.0.1", 0), Bucket) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield BucketStorage(
            Settings(
                photo_bucket="cards",
                s3_endpoint=f"http://127.0.0.1:{server.server_address[1]}",
                s3_key_id="pretend",
                s3_key=SecretStr("pretend"),
            )
        )
        server.shutdown()
        assert Bucket.signatures == {"AWS4-HMAC-SHA256 Credential=pretend"}


@pytest.fixture(params=["directory", "bucket"])
def storage(request: pytest.FixtureRequest, tmp_path: Path) -> ObjectStorage:
    if request.param == "directory":
        return FileStorage(tmp_path)
    found: ObjectStorage = request.getfixturevalue("bucket")
    return found


def test_objects_come_back_and_go(storage: ObjectStorage) -> None:
    keys = [f"one/{number} é.jpg" for number in range(5)]
    for number, key in enumerate(keys):
        storage.put(key, bytes([number]) * 1000)
    assert storage.get(keys[3]) == b"\x03" * 1000
    assert storage.get("one/9.jpg") is None
    found = list(storage.list())
    assert sorted(item.key for item in found) == keys
    assert all(abs((utcnow() - item.modified_at).total_seconds()) < 60 for item in found)
    storage.delete(keys[0])
    storage.delete(keys[0])
    assert storage.get(keys[0]) is None


def test_photos_move_into_a_bucket(bucket: BucketStorage, tmp_path: Path) -> None:
    files = FileStorage(tmp_path)
    files.put("a/1.jpg", b"one")
    files.put("a/2.jpg", b"two")
    assert copy_missing(files, bucket) == 2
    files.put("a/3.jpg", b"three")
    assert copy_missing(files, bucket) == 1
    assert bucket.get("a/3.jpg") == b"three"
