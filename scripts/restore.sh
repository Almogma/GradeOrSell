#!/bin/sh
# Restores a dump into a NEW database beside the live one, which is not touched.
# Usage: scripts/restore.sh <file.dump> <new-database-name>
# Extra compose arguments, such as the production file, go in COMPOSE_ARGS.
set -eu
dump=$1
database=$2
case $database in
  *[!a-z0-9_]* | gradeorsell) echo "Use a new name with a-z, 0-9 and _ only." >&2; exit 2 ;;
esac
# shellcheck disable=SC2086
run() { docker compose ${COMPOSE_ARGS:-} exec -T postgres "$@"; }

# createdb fails if the database exists, so nothing is ever overwritten.
run createdb -U gradeorsell_owner "$database"
run pg_restore -U gradeorsell_owner -d "$database" --exit-on-error < "$dump"
echo "Restored into '$database'."
