set -e
P=postgresql://gos_owner:owner@localhost:5432
for d in gos_test_reliability gos_reliability; do
 psql -q $P/postgres -c "drop database if exists $d" -c "create database $d"
 psql -q $P/$d -v app_password=app -f /home/user/GradeOrSell/infrastructure/docker/postgres/roles.sql >/dev/null
done
. /home/user/audit/lab/reliability/env.sh
cd /home/user/GradeOrSell/apps/api && uv run alembic upgrade head 2>&1 | tail -2
