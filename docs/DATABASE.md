# Database design

PostgreSQL 16 or later. Tables marked **built** exist in migrations today; the
rest is the target design, refined when its phase starts.

## Conventions

- Primary keys are UUIDv7: safe to expose, and ordered by time so indexes stay compact.
- Money is `numeric(19,4)` next to a `char(3)` ISO 4217 currency. Exchange rates are
  `numeric(20,10)`. No floating point anywhere near an amount.
- Times are `timestamptz` in UTC. The user's time zone is applied on display only.
- Enumerations are `text` with a `CHECK`, which can be changed inside a transaction.
- History tables are append-only. A correction is a new row pointing to the old one.
- Every private row has `workspace_id`, and row-level security enforces it
  ([ADR 0002](adr/0002-workspace-tenancy-with-row-level-security.md)).

## Overview

```mermaid
erDiagram
  users ||--o{ workspace_members : joins
  workspaces ||--o{ workspace_members : has
  workspaces ||--o{ collections : owns
  collections ||--o{ owned_cards : contains
  games ||--o{ card_sets : has
  card_sets ||--o{ card_definitions : has
  card_definitions ||--o{ card_variants : "printed as"
  card_variants ||--o{ owned_cards : "copies of"
  owned_cards ||--o{ card_transactions : "bought and sold"
  card_variants ||--o{ market_observations : "observed as"
  marketplace_providers ||--o{ raw_records : returned
  raw_records ||--o| market_observations : "normalized to"
  card_variants ||--o{ valuations : "valued at"
  grading_submissions ||--o{ grading_submission_items : contains
  owned_cards ||--o{ grading_submission_items : "submitted as"
  owned_cards ||--o{ recommendations : receives
```

## Identity and platform (built)

| Table | Purpose | Notes |
| --- | --- | --- |
| `users` | Login identity and platform role | Unique on lower-case email |
| `user_sessions` | Server-side sessions | Stores a hash of the token, never the token |
| `user_preferences` | Currency, locale, time zone, theme | One per user |
| `workspaces` | The tenant boundary | One is created per user |
| `workspace_members` | User to workspace, with a role | `owner`, `editor`, `viewer` |
| `collections` | Named groups of cards | Workspace-private; name unique per workspace |
| `audit_logs` | Security and data-change trail | The application role can only insert and read |
| `job_runs` | Background job history | Unique idempotency key |

## Catalog (Phase 2, shared by all workspaces)

| Table | Key columns |
| --- | --- |
| `games` | `slug`, `attribute_schema` (which attributes identify a variant in this game) |
| `card_sets` | `game_id`, `code`, `name`, `region`, `released_on`; unique `(game_id, code, region)` |
| `card_definitions` | `set_id`, `number`, `name`; one designed card within a set |
| `card_variants` | `definition_id`, `language`, `rarity`, `edition`, `finish`, `artwork`, `promo_code`, `is_reprint`, `attributes jsonb`, `canonical_key` unique |
| `card_aliases` | Alternative names and reviewer decisions, by source |

`card_variants` is the unit that has a price. An English manga rare, its Japanese
printing and the standard art are three variants. `canonical_key` is a normalized
string of all identity attributes, so the database itself rejects a duplicate.
Game-specific attributes go in `attributes`, described by the game's
`attribute_schema`. Adding a game means adding rows, not columns.

"Naruto" is at least four separate card games (Kayou, the older Bandai game, Mythos,
and the new Bandai game), so each is its own row in `games`.

## Inventory (Phase 2, private)

| Table | Notes |
| --- | --- |
| `owned_cards` | One row per **physical copy**: condition, or grading company, grade and certification number; status; notes. `variant_id` may be null until matched |
| `card_transactions` | `acquisition` or `disposal`: date, amount, currency, counterparty, fees, the exchange rate at the time |
| `card_images` | Object storage key, side, checksum, dimensions |
| `import_jobs` | File checksum, column mapping, state, report |
| `import_rows` | The original row exactly as read, parsed values, issues, chosen resolution, resulting copies |

A spreadsheet row with quantity 3 becomes three copies linked to one import row,
because each may later be graded or sold separately. `import_rows` keeps the
original forever, and `(workspace_id, file_checksum)` plus a row fingerprint make
repeating an import safe.

## Market data (Phase 3, shared)

| Table | Notes |
| --- | --- |
| `marketplace_providers` | Capabilities, usage rights, enabled state, quota |
| `raw_records` | Payload as received, when terms allow; unique `(provider_id, external_id, content_hash)`; partitioned by month |
| `market_observations` | `kind`, `variant_id`, price bucket, amount, currency, `occurred_at`, `match_confidence`, `verification`; unique `(provider_id, external_id)` |
| `match_reviews` | Ambiguous matches waiting for a person |
| `exchange_rates` | Unique `(base, quote, rate_date, source)` |
| `valuations` | Append-only: bucket, value, low, high, sample size (nullable: unknown is not zero), newest sale, confidence, method version |

The same sale can reach us through two providers. `duplicate_of_id` links the
copies so that it counts once, and both source rows are kept.

Every row in this group leads back to a `provider_id`, so one provider's data can be
purged when its licence ends. This is the one exception to append-only history, and
the purge itself is audited. Sales a user enters by hand belong to their workspace
and are private.

Main index: `market_observations (variant_id, bucket, occurred_at desc)` where the
kind is a real sale with a known price and is not a duplicate.

## Grading (Phase 4)

`grading_companies`, `grading_grades` and `grading_fee_schedules` (with validity
dates, so old submissions keep the prices they were planned with) are shared.
`grading_submissions`, `grading_submission_items`, `grading_scenarios` and
`recommendations` are private. A recommendation stores its complete inputs,
method version and explanation.

## Later

`alert_rules`, `notifications`, `notification_deliveries` (Phase 5) and
`condition_assessments`, `condition_findings`, `model_versions` (Phase 6).
`feature_flags` arrives with the first feature that needs one, `plans` and
`usage_counters` with commercial use (Phase 7).

## Changing the schema

Every change is an Alembic migration. CI applies all migrations to an empty
database, checks that models and migrations agree, and runs down and up again.
Changes that would break the running version are split: add, backfill, switch,
remove later. The migration role owns the tables; the application role cannot
alter them.
