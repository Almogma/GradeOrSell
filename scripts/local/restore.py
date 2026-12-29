"""Brings the collection back from a backup.

Nothing is deleted: the database as it is now stays beside the restored one under another name.
"""

import sys
from datetime import datetime
from pathlib import Path

import backup
import database
from place import DATABASE, PHOTOS, ProblemError, must_be_stopped, run_as_script, say


def restore(chosen: Path) -> str:
    """Return the name under which the present database stays."""
    moment = datetime.now().astimezone().strftime("%Y%m%d_%H%M%S")
    new, old = f"{DATABASE}_restored_{moment}", f"{DATABASE}_before_{moment}"
    # Into a new database first. If the backup turns out to be damaged, nothing has changed.
    database.postgres("createdb", new, database="postgres")
    try:
        database.postgres(
            "pg_restore", f"--dbname={new}", "--exit-on-error", chosen / backup.DUMP, database=new
        )
    except ProblemError:
        database.postgres("dropdb", new, database="postgres")
        raise
    backup.copy_photos(backup.photos_of(chosen), backup.folder() / "photos", PHOTOS)
    # Both or neither.
    database.query(
        f'BEGIN; ALTER DATABASE "{DATABASE}" RENAME TO "{old}";'
        f'ALTER DATABASE "{new}" RENAME TO "{DATABASE}"; COMMIT;',
        database="postgres",
    )
    return old


def choose(found: list[Path]) -> Path:
    if "--newest" in sys.argv:
        return found[0]
    for number, item in enumerate(found, 1):
        size = (item / backup.DUMP).stat().st_size / 1_000_000
        say(f"{number:3}. {backup.made_at(item):%Y-%m-%d %H:%M}   {size:.1f} MB")
    answer = input("Which one? Type its number, or press Enter to stop: ").strip()
    if not answer:
        raise ProblemError("Nothing was changed.")
    if not answer.isdigit() or not 1 <= int(answer) <= len(found):
        raise ProblemError("There is no backup with this number. Nothing was changed.")
    return found[int(answer) - 1]


def main() -> None:
    must_be_stopped()
    found = backup.backups()
    if not found:
        raise ProblemError(f"There are no backups in {backup.folder()}")
    chosen = choose(found)
    with database.running():
        old = restore(chosen)
    say(f"Restored the backup of {backup.made_at(chosen):%Y-%m-%d %H:%M}. Start GradeOrSell again.")
    say(f"What was there before is still in the database '{old}'.")


if __name__ == "__main__":
    run_as_script(main)
