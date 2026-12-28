#!/bin/bash
# Runs when the codespace starts, also after a pause. Without changes the build comes from
# the cache.
set -euo pipefail

# Docker starts at the same time as this and may not answer yet.
if ! timeout 60 bash -c 'until docker info > /dev/null 2>&1; do sleep 1; done'; then
  tail -n 30 /tmp/dockerd.log
  exit 1
fi
docker compose up --build --detach --wait --wait-timeout 300
