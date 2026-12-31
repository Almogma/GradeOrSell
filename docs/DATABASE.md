# Database design

PostgreSQL 16 or later. Tables marked **built** exist in migrations today; the
rest is the target design, refined when its phase starts.

## Conventions

- Primary keys are UUIDv7: safe to expose, and ordered by time so indexes stay compact.
- Money is `numeric(19,4)` next to a `char(3)` ISO 4217 currency. Exchange rates are
  `numeric(18,8)`. No floating point anywhere near an amount.
- Times are `timestamptz` in UTC. The user's time zone is applied on display only.
- Enumerations are `text` with a `CHECK`, which can be changed inside a transaction.
- History tables are append-only. A correction is a new row pointing to the old one.
- Every private row has `workspace_id`, and row-level security enforces it
  ([ADR 0002](adr/0002-workspace-tenancy-with-row-level-security.md)). A reference from one to
  another is over `(id, workspace_id)`, so it cannot leave the workspace
  ([ADR 0031](adr/0031-limits-between-users.md)).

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
  owned_cards ||--|| card_acquisitions : "bought for"
  owned_cards ||--o| card_disposals : "sold for"
  owned_cards ||--o{ purchase_shares : "cost a part of"
  purchases ||--|{ purchase_shares : "divided into"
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
| `two_factor` | Two-step sign-in of a user | The secret is encrypted with a key outside the database; recovery codes are hashes |
| `user_preferences` | Currency, locale, time zone, theme | One per user |
| `workspaces` | The tenant boundary | One is created per user |
| `workspace_members` | User to workspace, with a role | `owner`, `editor`, `viewer` |
| `collections` | Named groups of cards | Workspace-private; name unique per workspace |
| `audit_logs` | Security and data-change trail | The application role can only insert and read |
| `job_runs` | Background job history | Unique idempotency key |

## Catalog (built)

| Table | Key columns |
| --- | --- |
| `games` | `slug`, `name`. What is special about each game is in `catalog/games.py`. Read-only for the application |
| `card_sets` | `game_slug`, `code`, `name` |
| `card_definitions` | `set_id`, `kind` (`card` or `sealed`), `number`, `name`; one designed card within a set |
| `card_variants` | `definition_id`, `language`, `rarity`, `edition`, `finish`, `artwork`, `detail`, `is_promo`, `is_reprint` |

`card_variants` is the unit that has a price. An English manga rare, its Japanese
printing and the standard art are three variants. Each of the three lower tables has an
`identity_key`, a normalized string of what identifies the row, and a unique index on
it, so the database itself rejects a duplicate.

`workspace_id` is null for a shared entry and set for one that a user entered. See
[ADR 0009](adr/0009-private-and-shared-catalog-entries.md).

"Naruto" is at least four separate card games (Kayou, the older Bandai game, Mythos,
and the new Bandai game), so each is its own row in `games`.

## Inventory (built, private)

| Table | Notes |
| --- | --- |
| `owned_cards` | One row per **physical copy**: condition, or grading company, grade, label and certification number; notes |
| `purchases`, `purchase_shares` | What several copies cost together, how it was divided, and which values it filled in. The price of the copy stays in `card_acquisitions`, see [ADR 0054](adr/0054-one-price-for-several-cards.md) |
| `card_disposals` | What a sold copy brought: date, price, fees, currency, buyer. `owned_cards.sold_on` keeps it out of every list and total, see [ADR 0033](adr/0033-sold-copies-stay.md) |
| `card_acquisitions` | What a copy cost: date, price, expenses, currency, source. Null is unknown, not free |
| `import_jobs` | File checksum, how to read it, state, report |
| `import_rows` | The original row exactly as read, what became of it, and the values it changed |

A spreadsheet row with quantity 3 becomes three copies linked to one import row,
because each may later be graded or sold separately.
[ADR 0010](adr/0010-spreadsheet-import.md) explains what makes repeating an import safe.

A null condition means that nobody assessed the card. Sales arrive in Phase 3.

## Inspection (built, private)

| Table | Notes |
| --- | --- |
| `card_images` | One stored photo of a copy: side, storage key, checksum, size |
| `condition_assessments` | One examination of a copy: method version, what the owner saw on corners, edges and surface, notes |
| `assessed_sides` | Border widths of one side in millimetres, and the evidence behind them as JSON |

An assessment is added, never changed, so the history can later be compared with the
official grade of the same copy. It does not set `owned_cards.condition`; the owner does.
Photo files live in the photo directory and are found through `storage_key`. A daily job
removes files that no row refers to.

After a large import the application calls `refresh_card_statistics()`. Without fresh
statistics PostgreSQL plans for almost empty tables and a search takes seconds.

## Estimated prices (built)

| Table | Notes |
| --- | --- |
| `price_products` | Shared. A printing in a source's catalog, with its newest estimate and when we last saw it. `sold` is the median of what raw copies sold for, and counts instead when the estimate is far above it. `fault` is why the last ranking of the market would not rely on the price. `card_key` is the same for all printings of a card, `traits` holds its colour, type and so on, and `picture_url` is where the source has its picture |
| `price_offers` | Shared. The cheapest offer of each followed card on the first look of a week, kept for a year. An asking price, never a sale |
| `price_snapshots` | Shared, append-only. One row for each change of an estimate. A null amount means that the source had no price |
| `price_matches` | Private. Which product a card variant is, and whether a person decided it. One row for each variant, so only one source counts |
| `price_choices` | Private. What a person decided at each source, also one that is not in use now |

[ADR 0014](adr/0014-estimated-prices.md) explains the matching. `refresh_price_statistics()`
runs after a sync, for the same reason as after an import.

## Exchange rates (built)

`exchange_rates` is shared and append-only: how much of a currency one euro bought on a
day. See [ADR 0020](adr/0020-exchange-rates.md).

## Recorded sales (built, private)

`sales` holds completed sales that a user found, for one printing and either a raw
condition or a grade. A check constraint allows only finished sales. Values are not
stored. See [ADR 0016](adr/0016-recorded-sales.md).

`sale_imports` remembers the name of each file with sales. Its sales point to it, so
removing it takes back exactly what the file added. The file itself is not kept. See
[ADR 0023](adr/0023-sales-from-a-file.md).

## Assistant (built, private)

`assistant_questions` holds each question with its answer, the lookups behind it, the numbers
that no record supports, the model and its token counts. Questions with the same
`conversation_id` belong together. Only the user who asked can read them. See
[ADR 0024](adr/0024-assistant-over-real-records.md).

## Provider sales and valuations (planned)

| Table | Notes |
| --- | --- |
| `marketplace_providers` | Capabilities, usage rights, enabled state, quota |
| `raw_records` | Payload as received, when terms allow; unique `(provider_id, external_id, content_hash)`; partitioned by month |
| `market_observations` | `kind`, `variant_id`, price bucket, amount, currency, `occurred_at`, `match_confidence`, `verification`; unique `(provider_id, external_id)` |
| `valuations` | Append-only: bucket, value, low, high, sample size (nullable: unknown is not zero), newest sale, confidence, method version |

The same sale can reach us through two providers. `duplicate_of_id` links the
copies so that it counts once, and both source rows are kept.

Every row in this group leads back to a `provider_id`, so one provider's data can be
purged when its licence ends. This is the one exception to append-only history, and
the purge itself is audited. Sales a user enters by hand belong to their workspace
and are private.

Main index: `market_observations (variant_id, bucket, occurred_at desc)` where the
kind is a real sale with a known price and is not a duplicate.

## Grading scenarios (built, private)

`grading_scenarios` holds what a user assumed about grading one copy: costs, values and
odds, as one document that the API checks. Results are not stored. See
[ADR 0015](adr/0015-grading-scenarios.md).

`grading_costs` holds the usual costs of a workspace, for cards without a scenario.
Recommendations are worked out on request, see
[ADR 0017](adr/0017-rule-based-recommendations.md).

## Grading submissions (built, private)

`grading_submissions` holds a batch for one company. `grading_submission_items` holds its
cards, what was expected when they were sent, and what came back. An item keeps its
printing when the card is removed. See [ADR 0018](adr/0018-grading-submissions.md).

## Alerts and past advice (built, private)

`recommendations` stores each advice that differs from the one before it, with the
scenario, all facts the rules used, and the method version. `alerts` holds what the hourly
check found, with details that depend on the kind. `alert_preferences` says what a
workspace wants to hear about, and `price_targets` the prices that single cards wait for. See [ADR 0019](adr/0019-alerts.md).
`daily_summaries` keeps what each daily summary said for 30 days, and which printings were on its
lists. See [ADR 0055](adr/0055-one-summary-each-morning.md).
`plans` holds limits and feature switches. `users.plan_id` is null for the default plan.
`price_checks` holds answers from before graded prices were collected. Nothing reads or writes it.

`sale_choices` keeps what a person decided at each source of graded sales. `sale_links` says which entry of a source of graded sales a printing is, who decided that, and the
entries it could be. The sales themselves are in `sales`, with the source in `provider`. A
collected sale that a user removes leaves a row in `dismissed_sales`, so that it does not come
back. `graded` holds how many copies PSA graded, and how many got a 10 or a 9. See [ADR 0037](adr/0037-collected-graded-sales.md). `graded_set_lists` keeps what PSA has registered
for a set, and `graded_medians` the medians of a source by product. Both hold public data without
anything of a user, so all workspaces share them. See
[ADR 0039](adr/0039-graded-prices-that-appear-by-themselves.md).

`market_sets` and `market_cards` keep what was looked up for cards that anybody could buy, by product of the
price source. They hold public data only, so they have no workspace. See
[ADR 0056](adr/0056-what-to-buy-raw.md), [ADR 0057](adr/0057-the-gain-of-a-ten.md) and
[ADR 0058](adr/0058-estimates-until-checked.md).

`market_offers` holds the newest round of PSA 10 copies for sale: printing, title, asking price and link. A new round replaces it.
It is public data without a workspace. See [ADR 0070](adr/0070-graded-copies-below-real-sales.md).

`watches` holds the prices that a user waits for, of any printing of the market, raw or with a PSA 10, and when one was reached.
It is private to its workspace. See [ADR 0071](adr/0071-prices-that-a-user-waits-for.md).

`market_sales` holds single completed sales of raw and graded copies, each with the record of its source, and the reason when
one does not count. `market_sale_searches` says when a card was last asked about. See
[ADR 0074](adr/0074-a-value-needs-sales.md).

`market_rankings` says for each day and market which prices were ranked and how many cards were left out for which reason, and
whether it changed more than any did before ([ADR 0078](adr/0078-an-unusual-ranking-recommends-nothing.md)).
`market_signals` holds how each card stood in the last ranking of its market, and `market_records` the first ranking
of every month, which is never changed. Both are public data without a workspace. See
[ADR 0068](adr/0068-a-ranking-that-was-tested.md).

`market_heat` holds how the price of each followed card changed in a day, a week, a month and a quarter, its place in its
market and the state that follows from it. It is replaced with every ranking. See
[ADR 0075](adr/0075-four-questions-behind-gates.md).

`shadow_rounds`, `shadow_candidates`, `shadow_portfolios`, `shadow_looks`, `shadow_marks` and `shadow_results` hold what
strategies chose with money that does not exist, and what became of it. No row is ever changed, and none belongs to a
workspace. See [ADR 0077](adr/0077-proof-before-advice.md).

`saved_filters` holds the filters of a list under a name, as they stand in its address.
`message_destinations` holds where a user gets alerts outside the application, with the address
encrypted. See [ADR 0027](adr/0027-messages-outside-the-application.md).

## Later

`model_versions` (Phase 6).
`feature_flags` arrives with the first feature that needs one, `plans` and
`usage_counters` with commercial use (Phase 7).

## Changing the schema

Every change is an Alembic migration. CI applies all migrations to an empty
database, checks that models and migrations agree, and runs down and up again. A pull request
with a new migration also has to update a database that the tests of `main` filled: no private
row may be lost, and every list has to open afterwards (`apps/api/tests/upgrade.py`).
Changes that would break the running version are split: add, backfill, switch,
remove later. The migration role owns the tables; the application role cannot
alter them.
