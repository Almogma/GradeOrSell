"""Proves that the local installation starts, backs itself up and restores. For CI.

It works in a folder and on ports of its own, but it installs packages into apps/.
"""

import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from http.cookiejar import CookieJar
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PORTS = {"DATABASE": 5441, "REDIS": 6391, "API": 8001, "WEB": 3001}
ACCOUNT = {"email": "ada@example.com", "password": "correct horse battery"}


def script(name: str, *arguments: str) -> None:
    subprocess.run([sys.executable, HERE / name, *arguments], check=True)


class Browser:
    def __init__(self) -> None:
        cookies = urllib.request.HTTPCookieProcessor(CookieJar())
        self._opener = urllib.request.build_opener(cookies)

    def ask(self, path: str, body: dict[str, Any] | None = None) -> Any:
        origin = f"http://localhost:{PORTS['WEB']}"
        request = urllib.request.Request(
            f"{origin}/api/v1{path}",
            data=None if body is None else json.dumps(body).encode(),
            headers={"content-type": "application/json", "origin": origin},
        )
        with self._opener.open(request, timeout=60) as response:
            return json.loads(response.read() or "null")


@contextmanager
def application(log: Path) -> Iterator[None]:
    # On Windows only a group of its own can get the Ctrl+Break that stands for Ctrl+C here.
    apart = 0x200 if sys.platform == "win32" else 0
    with log.open("a", encoding="utf-8") as output:
        process = subprocess.Popen(
            [sys.executable, HERE / "start.py", "--no-browser"],
            stdout=output,
            stderr=subprocess.STDOUT,
            creationflags=apart,
        )
        try:
            said = ""
            for _ in range(300):
                said = log.read_text(encoding="utf-8", errors="replace")
                if process.poll() is not None:
                    break
                if "GradeOrSell is ready" in said:
                    yield
                    return
                time.sleep(1)
            sys.exit(f"It did not start:\n{said[-5000:]}")
        finally:
            if process.poll() is None:
                if sys.platform == "win32":
                    process.send_signal(signal.CTRL_BREAK_EVENT)
                else:
                    process.send_signal(signal.SIGINT)
                process.wait(timeout=90)


def names(browser: Browser) -> list[str]:
    return sorted(item["name"] for item in browser.ask("/collections"))


def main() -> None:
    # Not mkdtemp, which on Windows keeps the database out: see install.py.
    folder = Path(tempfile.gettempdir()) / f"gradeorsell-check-{os.getpid()}"
    folder.mkdir()
    os.environ.update(
        GOS_LOCAL_FOLDER=str(folder / "installation"),
        GOS_LOCAL_BACKUP_FOLDER=str(folder / "backups"),
        # Nothing is fetched from anywhere for this.
        GOS_PRICE_PROVIDERS="",
        GOS_GRADED_SALES="",
        GOS_EXCHANGE_RATES="false",
        **{f"GOS_LOCAL_{name}_PORT": str(port) for name, port in PORTS.items()},
    )
    script("install.py")
    photo = folder / "installation" / "photos-gradeorsell" / "ab" / "photo.jpg"
    with application(folder / "first.log"):
        browser = Browser()
        browser.ask("/auth/register", {**ACCOUNT, "display_name": "Ada"})
        browser.ask("/collections", {"name": "Before"})
        photo.parent.mkdir(parents=True)
        photo.write_bytes(b"stands in for a photo")
        script("backup.py")
        browser.ask("/collections", {"name": "After"})
        assert names(browser) == ["After", "Before"]
        assert browser.ask("/admin/system")["backup_is_recent"]
    photo.unlink()
    script("restore.py", "--newest")
    assert photo.read_bytes() == b"stands in for a photo"
    with application(folder / "second.log"):
        browser = Browser()
        browser.ask("/auth/login", ACCOUNT)
        assert names(browser) == ["Before"]
    # Started again on the same day, it makes no second backup.
    assert len(list((folder / "backups").glob("20*"))) == 1
    print("It starts, backs itself up and restores.")


if __name__ == "__main__":
    main()
