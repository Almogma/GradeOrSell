#!/bin/sh
# Dumps the database once a day into /backups and deletes dumps older than KEEP_DAYS.
# Photos from /photos, if mounted, are mirrored to /backups/photos. A photo deleted in the
# application stays there for KEEP_DAYS, so that every dump still finds its photos.
# With the argument "once" it makes one dump and stops.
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

if [ "${1:-}" = once ]; then
  backup
  exit
fi
while true; do
  # In a subshell with its own exit code, so one failure does not end the loop.
  if (set -e; backup); then sleep 86400; else echo "backup FAILED, retrying in 10 minutes" >&2; sleep 600; fi
done
