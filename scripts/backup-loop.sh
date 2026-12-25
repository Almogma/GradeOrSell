#!/bin/sh
# Dumps the database once a day into /backups and deletes dumps older than KEEP_DAYS.
# Photos from /photos, if mounted, are mirrored to /backups/photos. A photo deleted in the
# application stays there for KEEP_DAYS, so that every dump still finds its photos.
# With RESTIC_REPOSITORY set, all of it is then copied there, encrypted.
# With the argument "once" it does this once and stops; with "offsite", only the last step.
# Every result goes into the job history, where the system page reads it.
set -eu
umask 077

mirror_photos() {
  mkdir -p /backups/photos
  # Photos never change after they are written, so only new ones are copied. Touching the
  # rest marks them as still in use.
  (cd /photos && find . -type f -name '*.jpg') | while IFS= read -r photo; do
    copy="/backups/photos/$photo"
    if [ -f "$copy" ]; then
      touch "$copy"
    else
      mkdir -p "$(dirname "$copy")"
      cp "/photos/$photo" "$copy.partial" && mv "$copy.partial" "$copy"
    fi
  done
  find /backups/photos -type f -mtime "+$KEEP_DAYS" -delete
  echo "photo mirror complete"
}

# One row a day. A later failure does not hide a success of the same day.
record() { # job, status, start time, summary
  psql --quiet --no-psqlrc -v ON_ERROR_STOP=1 -v job="$1" -v status="$2" -v started="$3" \
    -v summary="$4" <<'SQL' \
    || echo "the backup result could not be recorded" >&2
INSERT INTO job_runs (id, job, idempotency_key, status, attempts, started_at, finished_at, summary)
VALUES (gen_random_uuid(), :'job',
        :'job' || ':' || to_char(:'started'::timestamptz AT TIME ZONE 'UTC', 'YYYY-MM-DD'),
        :'status', 1, :'started', now(), :'summary')
ON CONFLICT (idempotency_key) DO UPDATE
SET status = excluded.status, attempts = job_runs.attempts + 1, started_at = excluded.started_at,
    finished_at = excluded.finished_at, summary = excluded.summary
WHERE excluded.status = 'succeeded' OR job_runs.status <> 'succeeded';
SQL
}

backup() {
  name="/backups/gradeorsell-$(date -u +%Y%m%dT%H%M%SZ).dump"
  # A dump gets its final name only when complete, so a broken one is never mistaken for good.
  pg_dump --format=custom --file="$name.partial"
  pg_restore --list "$name.partial" > /dev/null
  mv "$name.partial" "$name"
  echo "backup complete: $name"
  find /backups -maxdepth 1 -name 'gradeorsell-*.dump*' -mtime "+$KEEP_DAYS" -delete
  if [ -d /photos ]; then mirror_photos; fi
}

# Old dumps are the same files every day, so only what is new is sent.
copy_away() {
  : "${RESTIC_PASSWORD:?is needed to encrypt the copy}"
  known=0
  restic cat config > /dev/null 2>&1 || known=$?
  # 10 means that there is nothing at that place yet.
  if [ "$known" = 10 ]; then restic init; fi
  restic unlock
  restic backup /backups --host gradeorsell --exclude '*.partial'
  restic forget --host gradeorsell --keep-daily 14 --keep-weekly 8 --keep-monthly 12 --prune
  # Reads a part of the data back, so that a damaged copy is noticed.
  restic check --read-data-subset=5%
}

attempt_copy() {
  if [ -z "${RESTIC_REPOSITORY:-}" ]; then return; fi
  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  if sh "$0" copy; then
    echo "offsite copy complete"
    record system.offsite_backup succeeded "$started" ""
  else
    echo "offsite copy FAILED" >&2
    record system.offsite_backup failed "$started" "see the log of the backup service"
    return 1
  fi
}

attempt() {
  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  # A separate process, because "set -e" has no effect inside a tested command.
  if sh "$0" dump; then
    record system.backup succeeded "$started" "$(du -h "$(ls -t /backups/gradeorsell-*.dump | head -n 1)" | cut -f 1)"
  else
    echo "backup FAILED" >&2
    record system.backup failed "$started" "see the log of the backup service"
    return 1
  fi
}

case ${1:-} in
  dump) backup; exit ;;
  copy) copy_away; exit ;;
  offsite) attempt_copy; exit ;;
  # An outage elsewhere must not keep the server from being updated.
  once) attempt; attempt_copy || true; exit ;;
esac
while true; do
  until attempt; do echo "retrying in 10 minutes" >&2; sleep 600; done
  tries=1
  until attempt_copy || [ "$tries" = 6 ]; do
    echo "retrying in 10 minutes" >&2
    sleep 600
    tries=$((tries + 1))
  done
  sleep 86400
done
