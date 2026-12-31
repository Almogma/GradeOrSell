# Contributing

One person owns this project, and coding agents do much of the work. Instructions for agents are in
[AGENTS.md](AGENTS.md). Report a fault or an idea as an
[issue](https://github.com/Almogma/GradeOrSell/issues/new/choose), and a vulnerability as
[SECURITY.md](SECURITY.md) says. Open an issue before a pull request.

## Setup

```sh
# PostgreSQL and Redis for development and tests
docker run -d --name gos-dev-db -p 5432:5432 \
  -e POSTGRES_USER=gos_owner -e POSTGRES_PASSWORD=owner -e POSTGRES_DB=gos_dev postgres:17-alpine
docker run -d --name gos-dev-redis -p 6379:6379 redis:8-alpine

# Once the database is up: a test database, and the restricted role in both
docker exec gos-dev-db createdb -U gos_owner gos_test
for db in gos_dev gos_test; do
  docker exec -i gos-dev-db psql -U gos_owner -d $db -v app_password=app \
    < infrastructure/docker/postgres/roles.sql
done

# API on http://localhost:8000, with documentation at /api/docs
cd apps/api
export GOS_MIGRATION_DATABASE_URL=postgresql+psycopg://gos_owner:owner@localhost/gos_dev
export GOS_DATABASE_URL=postgresql+psycopg://gradeorsell_app:app@localhost/gos_dev
export GOS_LOG_JSON=false
uv run alembic upgrade head
uv run uvicorn gradeorsell.main:create_app --factory --reload

# Web on http://localhost:3000, in another terminal
cd apps/web && pnpm install && pnpm dev
```

## Checks

These run everything. For a change, run only what belongs to it, as CI does:
[what is tested, and when](docs/WORKFLOW.md#what-is-tested-and-when).

| Where | Command |
| --- | --- |
| `apps/api` | `uv run ruff format . && uv run ruff check . && uv run mypy && uv run pytest` |
| Documents | `python3 scripts/check_docs.py` |
| `apps/web` | `pnpm lint && pnpm typecheck && pnpm test` |
| `apps/web` | `pnpm e2e`, against `GOS_REGISTRATION_MODE=open GOS_REGISTRATIONS_PER_HOUR=1000 docker compose up --build` |

[TESTING.md](docs/TESTING.md) says where each feature is tested, and what to add for a new page, list or
feature. The page of the system is only tested with an administrator, whom CI makes as well:

```sh
export E2E_ADMIN_EMAIL=admin@example.com E2E_ADMIN_PASSWORD="correct horse battery"
echo "$E2E_ADMIN_PASSWORD" | docker compose exec -T api \
  python -m gradeorsell.cli create-user "$E2E_ADMIN_EMAIL" --name Admin --admin
```

### After changing the API

```sh
cd apps/api && uv run python -m gradeorsell.cli export-openapi > openapi.json
cd ../web && pnpm api:types
```

## Conventions

- Issues, branches, labels, pull requests and versions follow [WORKFLOW.md](docs/WORKFLOW.md).
  Commit subjects are imperative: "Add card import preview".
- Follow the module rules in [ARCHITECTURE.md](docs/ARCHITECTURE.md#code-structure).
- A new private table needs `workspace_id`, a row-level security policy in its
  migration, and an isolation test. A test fails if a table has neither a policy nor
  an entry in the list of exceptions. Refer to another private table with
  `within_workspace`, never by its id alone.
- A new route that takes an id is tried with the id of another user by
  `tests/test_other_peoples_ids.py`. Add its valid input there.
- Money is `Decimal` in Python, `numeric` in SQL and a string in JSON. Never `float`.
- Market data in tests must be obviously invented and live in test fixtures.
- Interface text goes in both `messages/en.json` and `messages/he.json`. Use logical
  classes (`ms-`, `pe-`, `text-start`), not left and right.
- Record a decision that is costly to reverse as an [ADR](docs/adr/README.md).
- What a user notices goes into [CHANGELOG.md](CHANGELOG.md) under "Unreleased".
- Never commit secrets, collection files or database dumps.
