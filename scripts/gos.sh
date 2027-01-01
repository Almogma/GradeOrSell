#!/bin/bash
# "gos" runs docker compose with the right files, from any directory. scripts/install-server.sh and
# each update copy this to /usr/local/bin/gos.
set -euo pipefail
[ "$(id -u)" = 0 ] || exec sudo "$0" "$@"
cd /opt/gradeorsell
case ${1:-} in
  update | connect | receive)
    script=scripts/$1.sh
    shift
    exec bash "$script" "$@"
    ;;
esac
exec docker compose -f docker-compose.yml \
  -f infrastructure/deployment/docker-compose.production.yml --env-file .env "$@"
