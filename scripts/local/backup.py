"""Copies the collection out of the local installation: the database and the photos.

Each backup is a folder named after its time, with the database and the names of its photos.
The photos themselves are in one folder that all backups share, because they never change.
Run it to make a backup now. start.py makes one every day.
"""

import shutil
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import database
from place import DATABASE, PHOTOS, ProblemError, run_as_script, say, settings

DUMP, NAMES = "collection.dump", "photos.txt"
_TIME = "%Y-%m-%d %H%M%S"
EVERY = timedelta(hours=20)
"""Less than a day, so that using the application every evening gives one every evening."""


def folder() -> Path:
    """Outside the installation, so that deleting that does not delete this."""
    chosen = settings().get("GOS_LOCAL_BACKUP_FOLDER")
    base = Path(chosen).expanduser() if chosen else Path.home() / "GradeOrSell backups"
    return base if DATABASE == "gradeorsell" else base / DATABASE


def backups() -> list[Path]:
    """The complete ones, the newest first."""
    found = folder().glob("????-??-?? ??????") if folder().is_dir() else []
    return sorted((path for path in found if (path / DUMP).exists()), reverse=True)


def made_at(backup: Path) -> datetime:
    """In this computer's time zone, like the name."""
    return datetime.strptime(backup.name, _TIME).astimezone()


def is_due(now: datetime) -> bool:
    newest = next(iter(backups()), None)
    return newest is None or now - made_at(newest) >= EVERY


def to_keep(times: Iterable[datetime]) -> set[datetime]:
    """The last five, one for each of the last 14 days with any, and one for each of 12 months."""
    newest_first = sorted(times, reverse=True)
    by_day: dict[object, datetime] = {}
    by_month: dict[object, datetime] = {}
    for time in newest_first:
        by_day.setdefault(time.date(), time)
        by_month.setdefault((time.year, time.month), time)
    return {*newest_first[:5], *list(by_day.values())[:14], *list(by_month.values())[:12]}


def is_empty() -> bool:
    """True until the application ran for the first time."""
    return database.query("SELECT to_regclass('public.users') IS NULL") == "t"


def make() -> Path:
    """Needs the database to run. The application may run too."""
    started = datetime.now(UTC)
    try:
        backup = _make(started.astimezone())
    except (OSError, ProblemError) as problem:
        _record("failed", started, "see the window where the application runs")
        raise ProblemError(f"The backup failed: {problem}") from problem
    megabytes = (backup / DUMP).stat().st_size / 1_000_000
    _record("succeeded", started, f"{megabytes:.1f} MB")
    _remove_old()
    return backup


def _make(now: datetime) -> Path:
    base = folder()
    base.mkdir(parents=True, exist_ok=True)
    backup = base / now.strftime(_TIME)
    # It gets its name only when it is complete, so that a broken one is never taken for good.
    unfinished = base / "unfinished"
    shutil.rmtree(unfinished, ignore_errors=True)
    unfinished.mkdir()
    dump = unfinished / DUMP
    database.postgres("pg_dump", "--format=custom", f"--file={dump}")
    database.postgres("pg_restore", "--list", dump)
    # After the database, so that every photo it knows is there already.
    names = sorted(path.relative_to(PHOTOS).as_posix() for path in PHOTOS.rglob("*.jpg"))
    copy_photos(names, PHOTOS, base / "photos")
    (unfinished / NAMES).write_text("\n".join(names), encoding="utf-8")
    unfinished.rename(backup)
    return backup


def copy_photos(names: Iterable[str], source: Path, target: Path) -> int:
    """Copy what the target does not have. Return how many that were."""
    copied = 0
    for name in names:
        photo, copy = source / name, target / name
        # One can be deleted in the application while this runs.
        if copy.exists() or not photo.exists():
            continue
        copy.parent.mkdir(parents=True, exist_ok=True)
        partial = copy.with_suffix(".partial")
        shutil.copyfile(photo, partial)
        partial.replace(copy)
        copied += 1
    return copied


def photos_of(backup: Path) -> list[str]:
    return (backup / NAMES).read_text(encoding="utf-8").splitlines()


def _remove_old() -> None:
    times = {made_at(backup): backup for backup in backups()}
    for time in times.keys() - to_keep(times):
        shutil.rmtree(times[time])
    needed = {name for backup in backups() for name in photos_of(backup)}
    photos = folder() / "photos"
    for photo in list(photos.rglob("*.jpg")):
        if photo.relative_to(photos).as_posix() not in needed:
            photo.unlink()


def _record(status: str, started: datetime, summary: str) -> None:
    """In the job history, where the System page reads it. See also scripts/backup-loop.sh."""
    try:
        database.query(
            """
            INSERT INTO job_runs
              (id, job, idempotency_key, status, attempts, started_at, finished_at, summary)
            VALUES (gen_random_uuid(), 'system.backup',
              'system.backup:' || to_char(:'started'::timestamptz AT TIME ZONE 'UTC', 'YYYY-MM-DD'),
              :'status', 1, :'started', now(), :'summary')
            ON CONFLICT (idempotency_key) DO UPDATE
            SET status = excluded.status, attempts = job_runs.attempts + 1,
                started_at = excluded.started_at, finished_at = excluded.finished_at,
                summary = excluded.summary
            WHERE excluded.status = 'succeeded' OR job_runs.status <> 'succeeded';
            """,
            status=status,
            started=started.isoformat(),
            summary=summary,
        )
    except ProblemError as problem:
        say(f"The result of the backup could not be recorded. {problem}")


def main() -> None:
    with database.running():
        if is_empty():
            raise ProblemError("There is nothing to back up yet.")
        say(f"Backup complete: {make()}")


if __name__ == "__main__":
    run_as_script(main)
