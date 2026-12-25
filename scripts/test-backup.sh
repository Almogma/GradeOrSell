#!/bin/sh
# Proves that a backup of the running local stack can be restored, with its data,
# row-level security and the application role's limits intact.
set -eu
cd "$(dirname "$0")/.."
directory=$(mktemp -d)
database="restore_test_$$"
sql() { docker compose exec -T postgres psql -U gradeorsell_owner -At -d "$1" -c "$2"; }
trap 'sql gradeorsell "DROP DATABASE IF EXISTS $database" > /dev/null; rm -rf "$directory"' EXIT

docker compose run --rm --no-deps -T -v "$directory:/backups" \
  -v "$PWD/scripts/backup-loop.sh:/backup-loop.sh:ro" --entrypoint /bin/sh \
  -e PGHOST=postgres -e PGUSER=gradeorsell_owner -e PGPASSWORD=owner \
  -e PGDATABASE=gradeorsell -e KEEP_DAYS=1 postgres \
  -c "sh /backup-loop.sh once && chown $(id -u) /backups/*.dump" # dumps are readable by root only
scripts/restore.sh "$directory"/gradeorsell-*.dump "$database"

facts="SELECT (SELECT count(*) FROM users), (SELECT count(*) FROM audit_logs),
  (SELECT count(*) FROM pg_policies),
  has_table_privilege('gradeorsell_app', 'collections', 'INSERT'),
  has_table_privilege('gradeorsell_app', 'audit_logs', 'DELETE')"
original=$(sql gradeorsell "$facts")
restored=$(sql "$database" "$facts")
echo "original: $original"
echo "restored: $restored"
[ "$original" = "$restored" ]

recorded=$(sql gradeorsell "SELECT count(*) FROM job_runs WHERE job = 'system.backup'
  AND status = 'succeeded' AND finished_at > now() - interval '10 minutes'")
echo "recorded in the job history: $recorded"
[ "$recorded" = 1 ]
