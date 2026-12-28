#!/bin/bash
# Says where the application is, or why it is not there.
set -euo pipefail

address="https://${CODESPACE_NAME:?}-8080.${GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN:-app.github.dev}"
if curl -fsS -o /dev/null http://localhost:8080/api/health/ready; then
  printf '\nGradeOrSell is ready. Open:\n\n  %s\n\n' "$address"
else
  docker compose ps --all
  printf '\nGradeOrSell did not start. Try again with:\n\n  docker compose up --build --detach --wait\n\n'
fi
