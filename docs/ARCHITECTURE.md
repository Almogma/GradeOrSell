# Architecture

GradeOrSell is a modular monolith: one Python codebase that runs as an API
process and as worker processes, plus one Next.js web application. Decisions and
their trade-offs are recorded in [`adr/`](adr/).

"Built" below means present in this repository. Everything else is design, and
[ROADMAP.md](ROADMAP.md) says when it arrives.

## Runtime view

```mermaid
flowchart LR
  B[Browser] -->|one origin| P[Caddy reverse proxy]
  P -->|/api| A[API: FastAPI]
  P -->|everything else| W[Web: Next.js]
  W -->|session check| A
  A --> PG[(PostgreSQL)]
  A --> R[(Redis)]
  S[Scheduler: Celery beat] --> R
  R --> K[Workers: Celery]
  K --> PG
  K --> M[Marketplace providers]
  A --> O[(Photo directory)]
  K --> O
```

- The browser sees one origin, so session cookies stay first-party and no CORS
  configuration exists to get wrong.
- The proxy and the web application share a network with the API only. PostgreSQL and Redis
  are on another one, without a way to the internet.
- PostgreSQL is the only source of truth. Redis holds rate-limit counters, the
  task queue and heartbeats, all of which can be lost and rebuilt.
- API and worker processes are stateless and use the same image, so either can
  be scaled by adding containers.

## Code structure

```
apps/api/src/gradeorsell/
  core/       configuration, database, errors, logging, telemetry, security
  modules/    one directory for each part of the product
  worker/     Celery application and scheduled tasks
apps/web/src/
  app/        routes, thin
  features/   one directory for each part of the product: queries, rules, components
  components/ interface components without knowledge of the product
  lib/        typed API client, formatting
  messages/   English and Hebrew text
```

A module contains `models.py` (tables), `service.py` (use cases), `api.py` (HTTP)
and, where there are rules worth isolating, plain-Python domain files. A feature of the web
application does the same: calculations stand in `.ts` files with tests beside them, and
components only show the result.

Rules. The first four are checked by `tests/test_architecture.py`:

1. HTTP handlers parse input, call a service, and shape output. No queries. Nothing else
   knows about HTTP.
2. Financial and matching logic is pure: no database, no clock, no network, not even through
   another file. It takes values and returns values, so it can be tested exhaustively.
3. A module writes only its own tables. Another module's tables may be read in a join, because
   filtering 25,000 cards by price takes one query. What is written goes through the service
   that guards it. Bulk imports and the deletion of an account are the named exceptions.
4. A new exception is a change to that test, so it is seen in review.
5. Services own the content of transactions and authorization. SQLAlchemy sessions are the unit
   of work. We add a repository class only where a query is shared or complex.

### Modules

| Module | Responsibility |
| --- | --- |
| `identity` | Users, sessions, workspaces, preferences, two-step sign-in |
| `plans` | Limits and feature switches for accounts |
| `audit` | Append-only audit trail |
| `own_data` | Download of everything a user has, and deleting an account |
| `catalog` | Games, sets, cards, printings, canonical identity |
| `collections`, `inventory` | A user's collections and physical copies |
| `card_list` | The list of cards by everything that is known about them ([ADR 0048](adr/0048-the-list-of-cards-above-its-parts.md)) |
| `checklists` | How much of each set is here, and what is missing |
| `importing` | Files: reading, mapping, preview, commit, undo, export |
| `marketplaces` | Provider interface, adapters, usage rights |
| `pricing` | Estimates, matching, history, recorded sales, totals, analysis |
| `currencies` | Exchange rates |
| `lookups` | Answers about one card at eBay, PSA and PriceCharting, never stored |
| `grading` | Calculation engine, scenarios, simulator |
| `recommendations` | Explainable, versioned advice |
| `purchases` | Copies without a known cost, and totals that were paid for several of them ([ADR 0054](adr/0054-one-price-for-several-cards.md)) |
| `selling` | Copies that were sold and what they earned, which raw cards to sell, and the text of an offer |
| `submissions` | Grading batches, expected and actual results |
| `inspection` | Card photos and condition assessments. Measuring runs in the browser, in `features/scan` ([ADR 0011](adr/0011-measure-card-photos-in-the-browser.md)) |
| `notifications`, `messaging` | Alerts, and their way to a phone, Telegram and email |
| `daily_summary` | One message a day: what moved, and what is worth selling or grading ([ADR 0055](adr/0055-one-summary-each-morning.md)) |
| `saved_filters` | Names for the filters of a list |
| `graded_sales` | Finds a printing at the sources of PSA 9 and 10 prices, collects them in the background, and lists what they mean for each card |
| `buying` | Looks through whole sets for raw cards worth buying, and says the most to pay ([BUYING.md](BUYING.md)) |
| `watchlist` | Prices that a user waits for, of cards that need not be owned ([ADR 0071](adr/0071-prices-that-a-user-waits-for.md)) |
| `intelligence` | Values cards by real sales, says what moves, what is cheap and what pays to grade, and puts every answer behind checks ([ADR 0075](adr/0075-four-questions-behind-gates.md)) |
| `assistant` | Answers from the user's records through read-only lookups |
| `integrations`, `system` | State of each outside source, coverage, health, jobs, storage |

**Another game** is one `GameProfile` in `catalog/games.py`: its rarities in order, languages,
editions, finishes, how its numbers look and its colour. The import, the forms, the filters and
the game's page follow from it ([ADR 0036](adr/0036-one-profile-per-game.md)). The migration
that adds its row to `games`, and its category in `marketplaces/tcgcsv.py`, are the only other
steps.

`inventory` and `pricing` read each other's tables: cards are listed by price, and prices are
summed over cards. They would have to become one service if the application were ever split.

## Marketplace provider interface

**Built:** `PriceProvider` in `marketplaces/provider.py`, for sources that publish a list
of current estimates, and `SalesSource` and `MedianSource` in `graded_sales/source.py`. See
[ADR 0014](adr/0014-estimated-prices.md) and [ADR 0067](adr/0067-sources-that-can-be-replaced.md), and
[SOURCES.md](SOURCES.md) for how to replace one. The contract below is the first design.

Every provider implements one small contract. The rest of the system only ever
sees normalized observations.

```python
class MarketplaceProvider(Protocol):
    key: str
    capabilities: ProviderCapabilities   # observation kinds, games, languages, grades
    rights: ProviderRights               # what the licence lets us do with the data

    def fetch(self, query: ProviderQuery, cursor: str | None) -> ProviderPage: ...
    def normalize(self, record: RawRecord) -> Observation | Rejected: ...
```

- `fetch` only does I/O and returns raw records. `normalize` is pure, so stored
  raw records can be reprocessed when a parser improves.
- Rate limits, retries, backoff and quota accounting live in one shared client.
- `rights` holds the licence terms as data that the pipeline enforces: may store, may
  show to others, may combine with other sources, may use for pricing, maximum
  display age, and delete on termination.
- Everything from one provider, including snapshots and derived values, can be purged
  without touching the manual sales ledger. PriceCharting's terms require this when a
  subscription ends.
- `capabilities` makes a gap visible as "not covered" instead of a zero.
- Grades are stored as the provider defines them. PriceCharting's grade 9 mixes PSA
  and BGS, so it is its own bucket and never PSA 9.
- Adapters share one contract test suite run against recorded or labelled fixtures.

### Observation kinds

| Kind | May feed a market value? |
| --- | --- |
| `completed_sale` | Yes |
| `auction_result` | Yes, once payment status is known or the source is trusted |
| `best_offer_confirmed` | Yes |
| `best_offer_unknown` | No. A sale happened, the price is unknown. Counts to volume only |
| `active_listing` | No. Shown as an asking price |
| `provider_estimate` | No. Shown separately and labelled with the provider |

The kind is a required database column with no default. The valuation query takes
an allow-list of kinds, so a new kind is excluded until someone includes it.

A valuation also needs the provider's right to use its data for pricing. eBay's
licence bars using listings to suggest or model prices, so eBay listings stay out
even if the kind rule ever changes.

### What providers can supply today

The [feasibility assessment](https://claude.ai/artifact/3hmWFj22yEDVV1Unkv1nng)
found no official source, open to a new developer, for individual completed sales
with grades. The owner chose free sources first: TCGCSV and Cardmarket's daily files
(built), and a manual and CSV sales ledger. TCGdex, PriceCharting, the PSA certificate API
and eBay Browse may follow.

The consequence is that most values will first be `provider_estimate`. They are
useful, and the simulator can start from them, but they are shown as "estimate" with
the name of its source beside, never inside, our own sales-based value. Our own
history starts with the first sync. Older installations also hold past prices since March
2024 from TCGCSV's archive, which was taken down on 2026-12-31.

## Valuation

A value belongs to one **price bucket**: a card variant plus either a raw
condition or a grading company and grade. PSA 10, BGS 10 and CGC 10 are different
buckets and are never merged.

Each stored valuation carries its method version, sources, window, number of
comparable sales, date of the newest sale and confidence. The number can be unknown
for provider data, and unknown lowers confidence; it is not treated as zero. Too few comparable
sales gives "insufficient data", not a guess. Outliers are flagged and
down-weighted with a visible reason; they are never deleted.

The grading calculations are specified in
[GRADING_ECONOMICS.md](GRADING_ECONOMICS.md).

## Card matching

An incoming title or spreadsheet row is parsed to attributes, then compared with
candidates that share the game and set. Attributes that change identity (language,
variant, edition, promotional status) are **vetoes**: a contradiction rejects the
candidate however well the name matches. An unknown identity attribute caps
confidence below the automatic threshold and sends the row to manual review.
Reviewer decisions are stored as aliases, so the same question is asked once.

## AI boundary

Language models may explain, summarize and choose which calculation to run. They
receive numbers from deterministic code and never produce a financial figure.
Condition assessment stores model name, version and confidence with every result
and links to the eventual official grade, so accuracy is measured before any
prediction influences a recommendation.

## Cross-cutting

- **Configuration:** environment variables, validated at start. Production
  refuses to start with unsafe settings.
- **Observability:** JSON logs with a request ID, also in files for each week
  ([DEPLOYMENT.md](DEPLOYMENT.md#log-files)), OpenTelemetry traces when an
  endpoint is configured, Sentry when a DSN is configured.
- **Errors:** one JSON shape with a stable `code`; the web app translates codes.
- **Localization:** all interface text is in message files; layout uses logical
  properties, so Hebrew renders right to left without separate styles.

## Capacity

A personal instance (up to about 10,000 cards) should fit one server with 2 vCPU and
4 GB of memory. See the measured load in [DEPLOYMENT.md](DEPLOYMENT.md#measured-load). Main cost drivers will be marketplace data
licences, then image storage, then AI inference. Hosting is the small part.
