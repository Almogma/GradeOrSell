"""Moves the collection to a server, over SSH: the accounts, the cards and the photos.

The server needs GradeOrSell already: see docs/DEPLOYMENT.md. Nothing changes on this computer.
"""

import re
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path
from typing import IO, cast

import backup
import database
from place import ProblemError, must_be_stopped, run_as_script, say, settings

# No name that ssh could take for an option.
ADDRESS = re.compile(r"([a-z_][a-z0-9_-]*@)?[a-z0-9][a-z0-9.:-]*", re.IGNORECASE)
RECEIVE = "/usr/local/bin/gos receive"


def ssh() -> list[str]:
    found = shutil.which("ssh")
    if found is None:
        raise ProblemError(
            "'ssh' is missing. In Windows it is the optional feature OpenSSH Client."
        )
    return [found, "-o", "ServerAliveInterval=30"]


def login(address: str) -> str:
    address = address.strip()
    if not ADDRESS.fullmatch(address):
        raise ProblemError("That is not an address of a server, such as 203.0.113.7.")
    return address if "@" in address else f"root@{address}"


def send(chosen: Path, target: str) -> None:
    """One stream, so that the password is asked for once and nothing is left lying around."""
    photos = backup.folder() / "photos"
    with subprocess.Popen([*ssh(), target, RECEIVE], stdin=subprocess.PIPE) as process:
        try:
            with cast(IO[bytes], process.stdin) as pipe, tarfile.open(None, "w|", pipe) as stream:
                for name in backup.photos_of(chosen):
                    if (photos / name).exists():
                        stream.add(photos / name, f"photos/{name}")
                # The last one, because the server does nothing without it. So a stream that broke
                # off is never taken for all of it.
                stream.add(chosen / backup.DUMP, backup.DUMP)
        except OSError:
            # Mostly the server hung up. Its own words are on the screen already.
            process.kill()
    if process.returncode != 0:
        raise ProblemError("It did not work. The lines above say why. Nothing changed here.")


def main() -> None:
    must_be_stopped()
    if settings().get("GOS_SECRETS_KEY"):
        raise ProblemError(
            "This installation has a GOS_SECRETS_KEY of its own. It cannot move yet."
        )
    given = sys.argv[1] if len(sys.argv) > 1 else input("Address of the server: ")
    target = login(given)
    say(f"The collection of this computer will replace what is in GradeOrSell on {target}.")
    if input("Go on? [y/N] ").strip().lower() not in ("y", "yes"):
        raise ProblemError("Nothing was changed.")
    with database.running():
        if backup.is_empty():
            raise ProblemError("There is nothing to move yet.")
        chosen = backup.make()
    say("The password of the server comes next, if it asks. Nothing shows while you type it.")
    send(chosen, target)
    say("From now on use the server. What you change on this computer does not get there.")


if __name__ == "__main__":
    run_as_script(main)
