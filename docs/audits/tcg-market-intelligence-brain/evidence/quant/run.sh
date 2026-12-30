#!/bin/bash
cd /home/user/GradeOrSell/apps/api; source /home/user/audit/lab/env.sh
[ -n "$DBN" ] && export GOS_MIGRATION_DATABASE_URL=postgresql+psycopg://gos_owner:owner@localhost/$DBN GOS_DATABASE_URL=postgresql+psycopg://gradeorsell_app:app@localhost/$DBN GOS_REDIS_URL=redis://localhost:6379/10
PYTHONDONTWRITEBYTECODE=1 uv run --no-sync --with pandas,pyarrow,scipy python "$@"
