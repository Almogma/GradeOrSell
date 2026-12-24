#!/bin/sh
# Dumps the database once a day into /backups and deletes dumps older than KEEP_DAYS.
# With the argument "once" it makes one dump and stops.
set -eu
umask 077

backup() {
  name="/backups/gradeorsell-$(date -u +%Y%m%dT%H%M%SZ).dump"
  # A dump gets its final name only when complete, so a broken one is never mistaken for good.
  pg_dump --format=custom --file="$name.partial"
  pg_restore --list "$name.partial" > /dev/null
  mv "$name.partial" "$name"
  echo "backup complete: $name"
  find /backups -name 'gradeorsell-*.dump*' -mtime "+$KEEP_DAYS" -delete
}

if [ "${1:-}" = once ]; then
  backup
  exit
fi
while true; do
  # In a subshell with its own exit code, so one failure does not end the loop.
  if (set -e; backup); then sleep 86400; else echo "backup FAILED, retrying in 10 minutes" >&2; sleep 600; fi
done
