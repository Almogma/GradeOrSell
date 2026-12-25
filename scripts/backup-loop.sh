#!/bin/sh
# Dumps the database once a day into /backups and deletes dumps older than KEEP_DAYS.
# Photos from /photos, if mounted, are mirrored to /backups/photos. A photo deleted in the
# application stays there for KEEP_DAYS, so that every dump still finds its photos.
# With the argument "once" it makes one dump and stops.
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

# One row a day. A later failure does not hide a backup that was made the same day.
record() { # status, start time, summary
  psql --quiet --no-psqlrc -v ON_ERROR_STOP=1 -v status="$1" -v started="$2" -v summary="$3" <<'SQL' \
    || echo "the backup result could not be recorded" >&2
INSERT INTO job_runs (id, job, idempotency_key, status, attempts, started_at, finished_at, summary)
VALUES (gen_random_uuid(), 'system.backup',
        'system.backup:' || to_char(:'started'::timestamptz AT TIME ZONE 'UTC', 'YYYY-MM-DD'),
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

attempt() {
  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  # A separate process, because "set -e" has no effect inside a tested command.
  if sh "$0" dump; then
    record succeeded "$started" "$(du -h "$(ls -t /backups/gradeorsell-*.dump | head -n 1)" | cut -f 1)"
  else
    echo "backup FAILED" >&2
    record failed "$started" "see the log of the backup service"
    return 1
  fi
}

case ${1:-} in
  dump) backup; exit ;;
  once) attempt; exit ;;
esac
while true; do
  if attempt; then sleep 86400; else echo "retrying in 10 minutes" >&2; sleep 600; fi
done
