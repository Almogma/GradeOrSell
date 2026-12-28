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
  K -.->|Phase 3| M[Marketplace providers]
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
  core/            configuration, database, errors, logging, telemetry, security
  modules/
    identity/      users, sessions, workspaces, preferences      built
    collections/   a user's collections                          built (basic)
    audit/         append-only audit trail                       built
    inspection/    card photos and condition assessments         built
    system/        health, job history, admin status             built
    integrations/  state of each outside source, coverage        built
  worker/          Celery application and scheduled tasks        built
apps/web/src/
  app/             routes
  components/      interface components
  features/scan/   camera, photo checks, centering             built
  lib/             typed API client, formatting
  messages/        English and Hebrew text
```

A module contains `models.py` (tables), `service.py` (use cases), `api.py` (HTTP)
and, where there are rules worth isolating, plain-Python domain files.

Rules:

1. HTTP handlers parse input, call one service, and shape output. No queries.
2. Services own transactions' content and authorization, and never import FastAPI.
3. Financial and matching logic is pure: no database, no clock, no network. It
   takes values and returns values, so it can be tested exhaustively.
4. A module uses another module through its service, not its tables.
5. SQLAlchemy sessions are the unit of work. We add a repository class only where
   a query is shared or complex, not one per table by reflex.

### Planned modules

| Module | Responsibility | Phase |
| --- | --- | --- |
| `catalog` | Games, sets, cards, variants, canonical identity | 2 |
| `inventory` | Physical copies, acquisitions, disposals, images | 2 |
| `importing` | File parsing, mapping, preview, commit, export | 2 |
| `matching` | Confidence-scored matching and the review queue | 2, 3 |
| `marketplaces` | Provider interface, adapters, usage rights (built) | 3 |
| `pricing` | Estimates, matching and totals (built); sales, exchange rates, valuations | 3 |
| `grading` | Calculation engine, scenarios, simulator (built); submissions | 4 |
| `recommendations` | Explainable, versioned recommendations | 4 |
| `portfolio` | Aggregated value and performance | 2, 3 |
| `notifications` | Alerts in the app | 5 |
| `messaging` | Alerts by push, Telegram and email | 5 |
| `inspection` | Saved card photos and condition assessments. Measuring runs in the browser, in `features/scan` ([ADR 0011](adr/0011-measure-card-photos-in-the-browser.md)) | 6, started early |
| `assistant` | Answers questions from the user's records through read-only lookups. *Built* | 6 |

## Marketplace provider interface

**Built:** `PriceProvider` in `marketplaces/provider.py`, for sources that publish a list
of current estimates. See [ADR 0014](adr/0014-estimated-prices.md). The contract below is
the design for sources of individual sales and listings.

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
history starts with the first sync, and TCGCSV's archive fills in the time since March
2024.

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
- **Observability:** JSON logs with a request ID, OpenTelemetry traces when an
  endpoint is configured, Sentry when a DSN is configured.
- **Errors:** one JSON shape with a stable `code`; the web app translates codes.
- **Localization:** all interface text is in message files; layout uses logical
  properties, so Hebrew renders right to left without separate styles.

## Capacity

A personal instance (up to about 10,000 cards) should fit one server with 2 vCPU and
4 GB of memory. See the measured load in [DEPLOYMENT.md](DEPLOYMENT.md#measured-load). Main cost drivers will be marketplace data
licences, then image storage, then AI inference. Hosting is the small part.
