# 0007: Celery with job history in PostgreSQL

Status: accepted, 2026-12-24

## Decision

Celery on Redis runs background work. Every run is recorded in `job_runs`, with an
idempotency key for scheduled work. Tasks acknowledge after completion and must be
safe to run twice.

## Why

Celery is what the brief asked for and is mature. Redis can lose data, so it cannot
be the record of what happened; PostgreSQL is. A lost task is found by its missing
run, and the schedule recreates it.

Considered: a queue inside PostgreSQL, which removes Redis but handles rate limits
and separate queues less well.

## Consequences

- Exactly one scheduler may run. The idempotency key makes a second one harmless.
- Late acknowledgement means at-least-once execution, so idempotency is tested.
