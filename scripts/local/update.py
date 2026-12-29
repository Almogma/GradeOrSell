"""Gets the newest version, after a backup."""

import subprocess
import sys

import backup
import database
from place import HERE, ROOT, must_be_stopped, program, run_as_script, say


def main() -> None:
    must_be_stopped()
    with database.running():
        if not backup.is_empty():
            say(f"Backup complete: {backup.make()}")
    subprocess.run([program("git"), "pull", "--ff-only"], cwd=ROOT, check=True)
    # The new version may need other packages. Its own installer knows.
    subprocess.run([sys.executable, HERE / "install.py"], check=True)


if __name__ == "__main__":
    run_as_script(main)
