#!/bin/bash
# Takes over the collection of a local installation, which scripts/local/move.py sends here.
# Everything is prepared in a new database. Only when all of it worked do the two change
# places, and the old one stays under another name. Use it as "gos receive".
set -euo pipefail
umask 077

moment=$(date -u +%Y%m%d_%H%M%S)
NEW=gradeorsell_moved_$moment
OLD=gradeorsell_before_$moment
state=nothing

say() { printf '==> %s\n' "$*"; }
sql() { # database, statement
  gos exec -T postgres psql --no-psqlrc -U gradeorsell_owner -v ON_ERROR_STOP=1 -At -d "$1" -c "$2" \
    < /dev/null
}
rename() { # from, to, from, to: both or neither
  sql postgres "ALTER DATABASE $1 RENAME TO $2; ALTER DATABASE $3 RENAME TO $4" > /dev/null
}

undo() {
  local result=$?
  trap - EXIT
  set +e
  rm -rf "$folder"
  if [ "$result" = 0 ]; then exit; fi
  if [ "$state" = exchanged ]; then
    gos stop api worker scheduler backup
    rename gradeorsell "$NEW" "$OLD" gradeorsell
  fi
  if [ "$state" != nothing ]; then
    gos up --detach --wait
    sql postgres "DROP DATABASE IF EXISTS $NEW" > /dev/null
  fi
  echo "The collection was NOT moved. The server is as it was." >&2
  exit "$result"
}

backups=$(sed -n "s/^GOS_BACKUP_DIR=//p" .env | tail -n 1 | tr -d "'\"")
# Not in /tmp, which is in memory on some servers.
folder=$(mktemp -d "$backups/receiving.XXXXXX")
trap undo EXIT

say "Receiving"
tar -x -C "$folder" --no-same-owner --no-same-permissions
[ -s "$folder/collection.dump" ] || { echo "There is no collection in it." >&2; exit 1; }

say "Backing up what is here now"
gos exec -T backup sh /backup-loop.sh dump < /dev/null

say "Filling a new database"
state=prepared
sql postgres "CREATE DATABASE $NEW" > /dev/null
gos exec -T postgres pg_restore -U gradeorsell_owner -d "$NEW" --exit-on-error \
  < "$folder/collection.dump"
[ "$(sql "$NEW" 'SELECT count(*) FROM users')" != 0 ] || { echo "It has no account." >&2; exit 1; }
# The same commands as always, only for the other database. If the computer had a newer version
# than this server, the first one says that it does not know it: "gos update" helps.
# shellcheck disable=SC2016
gos run --rm --no-deps -T migrate sh -c \
  'GOS_MIGRATION_DATABASE_URL="${GOS_MIGRATION_DATABASE_URL%/*}/$0" exec alembic upgrade head' \
  "$NEW" < /dev/null
# shellcheck disable=SC2016
gos run --rm --no-deps -T api sh -c \
  'GOS_DATABASE_URL="${GOS_DATABASE_URL%/*}/$0" exec python -m gradeorsell.cli settle-in' \
  "$NEW" < /dev/null

if [ -d "$folder/photos" ]; then
  say "Copying the photos"
  tar -c -C "$folder/photos" . | gos run --rm --no-deps -T api \
    tar -x -C /var/lib/gradeorsell/photos --no-same-owner --no-same-permissions --no-overwrite-dir
fi

say "Changing over"
gos stop api worker scheduler backup
rename gradeorsell "$OLD" "$NEW" gradeorsell
state=exchanged
gos up --detach --wait

cards=$(sql gradeorsell 'SELECT count(*) FROM owned_cards')
say "Done: $cards entries in the collection. Sign in with the account from your computer."
echo "What was here before is still in the database $OLD."
