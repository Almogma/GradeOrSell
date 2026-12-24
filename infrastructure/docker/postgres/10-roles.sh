#!/bin/sh
# Runs once, when the database volume is created.
set -eu
psql -v ON_ERROR_STOP=1 -v app_password="$APP_DATABASE_PASSWORD" \
  --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" -f /roles.sql
