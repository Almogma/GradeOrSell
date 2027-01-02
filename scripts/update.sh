#!/bin/bash
# Installs the newest version, checks it, and goes back to the version before when it does not
# work. Use it as:
#   gos update                                    now
#   gos update nightly on 04:30 Europe/Berlin     every night at this time, without anybody there
#   gos update nightly off
#   gos update nightly status
# See docs/DEPLOYMENT.md, "Updating", and ADR 0079.
set -euo pipefail

NOTES=/var/lib/gradeorsell-update
UNITS=/etc/systemd/system
IMAGES="api web backup"
# Without "migrate": the version before does not know the newer state of the database.
EVERYTHING="postgres redis api worker scheduler web proxy backup"
# In GB.
LEAST_SPACE=5

state=nothing
doing="starting"
previous=""
target=""

say() { printf '==> %s\n' "$*"; }
fail() { printf 'ERROR: %s\n' "$*" >&2; exit 1; }
short() { git rev-parse --short "$1"; }

# Not the command "gos", which an update can replace.
compose_with_input() {
  timeout "${LIMIT:-1800}" docker compose -f docker-compose.yml \
    -f infrastructure/deployment/docker-compose.production.yml --env-file .env "$@"
}
compose() { compose_with_input "$@" < /dev/null; }

# One row a day, the newest result. The System page shows it, and a failure becomes an alert.
record() { # status, summary
  LIMIT=60 compose_with_input exec -T postgres psql --quiet --no-psqlrc -U gradeorsell_owner -d gradeorsell \
    -v ON_ERROR_STOP=1 -v status="$1" -v summary="$2" -v started="$started" << 'SQL' \
    || echo "The result could not be recorded." >&2
INSERT INTO job_runs (id, job, idempotency_key, status, attempts, started_at, finished_at, summary)
VALUES (gen_random_uuid(), 'system.update',
        'system.update:' || to_char(:'started'::timestamptz AT TIME ZONE 'UTC', 'YYYY-MM-DD'),
        :'status', 1, :'started', now(), :'summary')
ON CONFLICT (idempotency_key) DO UPDATE
SET status = excluded.status, attempts = job_runs.attempts + 1, started_at = excluded.started_at,
    finished_at = excluded.finished_at, summary = excluded.summary;
SQL
}

fetch() {
  local try
  for try in 1 2 3; do
    if timeout 300 git fetch --quiet; then return; fi
    if [ "$try" != 3 ]; then sleep 30; fi
  done
  return 1
}

# The script of the new version does the work. A mistake in this one could otherwise keep the server
# from ever getting its repair.
use_newest_script() {
  if [ -n "${GOS_NEWEST_SCRIPT:-}" ]; then return; fi
  git show "$target:scripts/update.sh" > "$NOTES/update.sh"
  trap - EXIT
  GOS_NEWEST_SCRIPT=yes exec bash "$NOTES/update.sh" "$@"
}

# What runs now keeps a second name, so that going back needs neither a build nor the network.
keep_images() {
  local name container image
  for name in $IMAGES; do
    container=$(compose ps --all --quiet "$name" | head -n 1)
    image=gradeorsell-$name:latest
    if [ -n "$container" ]; then image=$(docker inspect --format '{{.Image}}' "$container"); fi
    # Each build has a new id, also without a change. Docker then leaves the container alone, and the
    # id that it was started with can be gone. The newest image has the same content.
    docker tag "$image" "gradeorsell-$name:previous" 2> /dev/null ||
      docker tag "gradeorsell-$name:latest" "gradeorsell-$name:previous"
  done
}

site_answers() {
  local domain address
  domain=$(sed -n 's/^GOS_DOMAIN=//p' .env | tail -n 1 | tr -d "'\"")
  for _ in $(seq 24); do
    # On this server itself, whatever the name leads to. So the certificate says nothing here.
    for address in /api/health/ready /login; do
      curl --fail --silent --insecure --max-time 10 --output /dev/null \
        --resolve "$domain:443:127.0.0.1" "https://$domain$address" || { sleep 5; continue 2; }
    done
    return 0
  done
  return 1
}

# The worker reports itself every minute. What it said before the update does not count.
workers_work() {
  local scheduler
  compose exec -T redis redis-cli DEL gos:worker:heartbeat > /dev/null
  for _ in $(seq 36); do
    if [ "$(compose exec -T redis redis-cli EXISTS gos:worker:heartbeat | tr -dc 01)" = 1 ]; then
      scheduler=$(compose ps --all --quiet scheduler | head -n 1)
      [ "$(docker inspect --format '{{.State.Status}}' "$scheduler")" = running ]
      return
    fi
    sleep 5
  done
  return 1
}

open_pages() { # file for what does not open
  LIMIT=900 compose exec -T api python -m gradeorsell.cli check-pages > "$1" 2>&1
}

# Every list, with the real data. What did not open before the update is no reason to go back.
pages_open() {
  local try new
  for try in 1 2; do
    if open_pages "$NOTES/after"; then return 0; fi
    new=$(grep '^/api/' "$NOTES/after" | grep -vxFf "$NOTES/before" || true)
    if [ -z "$new" ] && [ "$pages_before" != fine ]; then return 0; fi
    # Right after the start the server has much to do. Once more, before it counts.
    if [ "$try" = 1 ]; then sleep 60; fi
  done
  printf '%s\n' "${new:-The check itself failed.}" >&2
  return 1
}

# Each step depends on the one before: "set -e" has no effect inside a tested command.
go_back() {
  local name
  git reset --quiet --keep "$previous" || return
  for name in $IMAGES; do
    docker tag "gradeorsell-$name:previous" "gradeorsell-$name:latest" || return
  done
  if [ "$state" = switched ]; then
    # shellcheck disable=SC2086
    LIMIT=600 compose up --detach --no-build --no-deps --wait $EVERYTHING && site_answers
  fi
}

# Runs however the script ends: an error, a signal or success.
finish() {
  local result=$?
  trap - EXIT
  trap '' INT TERM HUP
  set +e
  if [ "$result" = 0 ]; then exit; fi
  echo "The update failed while $doing." >&2
  if [ "$state" = nothing ]; then
    record failed "failed while $doing; nothing was changed"
    exit "$result"
  fi
  # Only a version that ran and did not work. A build can fail because the network did.
  if [ "$state" = switched ]; then echo "$target" > "$NOTES/failed"; fi
  say "Going back to $(short "$previous")"
  if go_back; then
    rm -f "$NOTES/unfinished"
    record failed "$(short "$target") failed while $doing; $(short "$previous") runs again"
    echo "The version before, $(short "$previous"), runs again. No data was removed." >&2
  else
    record failed "$(short "$target") failed while $doing, and so did going back"
    echo "GOING BACK FAILED TOO. Look at: gos ps, and gos logs --tail 50" >&2
  fi
  exit "$result"
}

update() { # empty, or --nightly
  exec 9> "$NOTES/lock"
  flock --nonblock 9 || fail "Another update is running."
  if ! git symbolic-ref --quiet HEAD > /dev/null; then
    fail "This server was set to one version by hand. To update again: git checkout main"
  fi
  started=$(date -u +%Y-%m-%dT%H:%M:%SZ)
  trap finish EXIT
  trap 'exit 130' INT TERM HUP

  doing="asking for a new version"
  say "Looking for a new version"
  fetch
  target=$(git rev-parse '@{upstream}')
  use_newest_script "$@"
  previous=$(git rev-parse HEAD)
  # An update that was cut off, such as by a power cut, has the new files but not more.
  if [ -s "$NOTES/unfinished" ]; then previous=$(cat "$NOTES/unfinished"); fi
  if [ "${1:-}" = --nightly ]; then
    if [ "$target" = "$previous" ]; then
      say "$(short "$target") is the newest version, and runs already."
      record succeeded "$(short "$target") is the newest version"
      return
    fi
    if [ "$target" = "$(cat "$NOTES/failed" 2> /dev/null)" ]; then
      say "$(short "$target") did not work. Waiting for a newer one."
      return
    fi
  fi

  doing="looking for free space"
  if [ "$(df --output=avail --block-size=1G /var/lib/docker | tail -n 1)" -lt "$LEAST_SPACE" ]; then
    fail "Less than $LEAST_SPACE GB are free."
  fi
  doing="making a backup"
  say "Backing up"
  compose exec -T backup sh /backup-loop.sh once
  doing="checking the version before"
  pages_before=fine
  open_pages "$NOTES/before" || pages_before=broken
  # After one that was cut off, what runs now may be the new version already.
  if [ ! -s "$NOTES/unfinished" ]; then keep_images; fi

  say "Building $(short "$target")"
  doing="building"
  echo "$previous" > "$NOTES/unfinished"
  state=fetched
  git merge --quiet --ff-only "$target"
  compose build
  doing="starting"
  say "Starting"
  state=switched
  LIMIT=900 compose up --detach --no-build --wait
  say "Checking"
  doing="opening the site"
  site_answers
  doing="waiting for the worker"
  workers_work
  doing="opening the lists"
  pages_open

  state=nothing
  doing="tidying up"
  rm -f "$NOTES/unfinished" "$NOTES/failed"
  install -m 755 scripts/gos.sh /usr/local/bin/gos
  record succeeded "updated from $(short "$previous") to $(short "$target")"
  # With an update every night, what earlier ones left would fill the disk.
  docker image prune --force > /dev/null || true
  docker builder prune --force --filter until=240h > /dev/null || true
  say "Done: $(short "$target") runs."
}

nightly() { # on, off or status; then time and time zone
  case ${1:-status} in
    on)
      local when="*-*-* ${2:-04:30}${3:+ $3}"
      systemd-analyze calendar "$when" > /dev/null || fail "Not a time: $when"
      install -m 755 scripts/gos.sh /usr/local/bin/gos
      cat > "$UNITS/gradeorsell-update.service" << 'UNIT'
[Unit]
Description=Update GradeOrSell, and go back when the new version does not work
Wants=network-online.target
After=network-online.target docker.service

[Service]
Type=oneshot
Environment=HOME=/root
ExecStart=/usr/local/bin/gos update --nightly
TimeoutStartSec=3h
TimeoutStopSec=20min
# Only the script gets the signal. It still needs its commands to go back.
KillMode=mixed
UNIT
      cat > "$UNITS/gradeorsell-update.timer" << UNIT
[Unit]
Description=Update GradeOrSell every night

[Timer]
OnCalendar=$when
AccuracySec=1min

[Install]
WantedBy=timers.target
UNIT
      systemctl daemon-reload
      systemctl enable gradeorsell-update.timer
      # Also when it was on already, with another time.
      systemctl restart gradeorsell-update.timer
      echo "On. The next one:"
      systemctl list-timers --no-pager gradeorsell-update.timer
      ;;
    off)
      systemctl disable --now gradeorsell-update.timer || true
      rm -f "$UNITS"/gradeorsell-update.{timer,service}
      systemctl daemon-reload
      echo "Off. Update by hand with: gos update"
      ;;
    status)
      if [ ! -e "$UNITS/gradeorsell-update.timer" ]; then
        echo "Off. To turn it on: gos update nightly on 04:30 Europe/Berlin"
        return
      fi
      systemctl list-timers --no-pager gradeorsell-update.timer
      journalctl --unit gradeorsell-update.service --no-pager --lines 20
      ;;
    *) fail "Use: gos update nightly on|off|status" ;;
  esac
}

main() {
  [ "$(id -u)" = 0 ] || fail "Use it as: gos update"
  cd /opt/gradeorsell
  install -d -m 700 "$NOTES"
  case ${1:-} in
    "" | --nightly) update "$@" ;;
    nightly) shift; nightly "$@" ;;
    *) fail "Use: gos update, or gos update nightly on|off|status" ;;
  esac
}

# Everything is in functions, because the update replaces this file while it runs.
main "$@"
