"""The web application, built once for each version, as a server runs it."""

import hashlib
import os
import subprocess
from collections.abc import Iterator
from pathlib import Path

from place import WEB, ProblemError, program, say

NEXT = Path("node_modules/next/dist/bin/next")
# Next empties this folder before it builds, so a build of another kind also removes the mark.
MARK = Path(".next/local-version")
SOURCES = ("src", "public/icons", "package.json", "pnpm-lock.yaml", "next.config.ts")


def build_if_changed(env: dict[str, str], web: Path = WEB) -> None:
    mark = web / MARK
    version = version_of(web, env["API_INTERNAL_URL"])
    if mark.exists() and mark.read_text(encoding="utf-8") == version:
        return
    say("Preparing this version. That takes a minute or two, once.")
    # The address of the API becomes a part of the build.
    forwarding = {**env, "NODE_ENV": "production", "FORWARD_API": "true"}
    built = subprocess.run([program("node"), NEXT, "build"], cwd=web, env=forwarding)
    if built.returncode != 0:
        raise ProblemError("The web application could not be prepared. The lines above say why.")
    mark.write_text(version, encoding="utf-8")


def version_of(web: Path, api: str) -> str:
    """Changes with every file that the build is made from."""
    found = hashlib.sha256(api.encode())
    for file in _files(web):
        found.update(file.relative_to(web).as_posix().encode())
        found.update(hashlib.sha256(file.read_bytes()).digest())
    return found.hexdigest()


def _files(web: Path) -> Iterator[Path]:
    for source in SOURCES:
        path = web / source
        if path.is_file():
            yield path
        for folder, folders, names in os.walk(path):
            folders.sort()
            yield from (Path(folder, name) for name in sorted(names))
