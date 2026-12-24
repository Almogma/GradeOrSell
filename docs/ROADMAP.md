# Roadmap

A milestone is complete only when its acceptance criteria pass in automated tests
and its limitations are written down.

## Phase 0: Discovery and architecture

- [x] Repository analysis: it was empty, so there was nothing to preserve
- [x] Architecture, database design, grading calculation spec and decision records
- [x] [Marketplace feasibility](https://claude.ai/artifact/3hmWFj22yEDVV1Unkv1nng). The
      provider order it recommends waits for the owner's approval
- [ ] Inspect the owner's collection spreadsheet: waiting for the file

## Phase 1: Application foundation

Acceptance criteria:

- [x] One command starts the full application locally
- [x] A user can register, sign in, sign out and manage preferences
- [x] A user can never read or change another workspace's data, proven at the API
      and again directly at the database
- [x] Migrations apply to an empty database, reverse, and match the models
- [x] The interface works in English and Hebrew (right to left), dark and light,
      and on a phone
- [x] Health, readiness, worker heartbeat and job history are visible to an admin
- [x] CI runs linting, types, tests, builds and dependency scans

## Phase 2: Collection management

Order of work, each a usable slice:

1. **Catalog.** Games, sets, definitions and variants, with canonical identity.
   *Accept:* two variants differing in one identity attribute never collide, and
   the same variant entered twice always does.
2. **Physical copies.** Add, edit, filter and sort; card page; images in object storage.
   *Accept:* 10,000 copies filter in under 300 ms at the API.
3. **Import.** XLSX and CSV, header detection, column mapping, preview, validation,
   duplicates, conflict resolution, report, undo, export.
   *Accept:* importing the same file twice changes nothing; nothing is overwritten
   without a choice; export then import gives the same collection.
4. **Portfolio foundation.** Invested capital and composition from real records only.

Column handling is **provisional** until the owner's spreadsheet is available. It
is built from the field list in the product brief.

## Phase 3: Market intelligence

1. **Sales ledger.** Completed sales entered by hand or from CSV. Needs no provider.
2. **Provider interface** with usage rights and purge, then the first approved provider.
3. **Matching** and the review queue.
4. **Exchange rates, valuations with confidence, price history.** Daily snapshots start
   on the first day, because no recommended source supplies past prices.

*Accept:* asking prices cannot enter a valuation, by test; replaying a sync
creates no duplicates; purging a provider leaves the ledger intact; a labelled matching set shows zero cross-language or
cross-variant automatic matches.

Depends on: the owner's choice of providers, and the accounts and subscriptions only
the owner can open.

## Phase 4: Grading intelligence

Calculation engine, simulator, recommendations, opportunities, submissions.

*Accept:* the worked example in the spec passes exactly; property tests cover
probability sums, monotonicity and break-even; every recommendation can be
reproduced from its stored inputs.

The calculation engine and simulator need no market data, so they can be moved
ahead of Phase 3 if provider approval is slow.

## Phase 5: Automation

Scheduled syncs by card value and activity, alerts, in-app then Telegram and email
delivery, integration health.

*Accept:* killing a worker mid-job loses and duplicates nothing.

## Phase 6: AI capabilities

Assistant over real records, card identification, centering measurement, then
condition research. No grade prediction ships until it is validated against
official results.

The card scanner was moved forward at the owner's request:

1. [x] **Capture and measure**, on the device: guided camera, photo quality checks,
   outline, centering with error margin, light spots on dark edges.
   *Accept:* borders of generated cards are measured within 0.12 mm in tilted photos;
   full art reports no border instead of a number; every step can be corrected by hand.
2. [ ] **Save** photos and assessments with a physical copy.
3. [ ] **Identify** the card from its printed number, confirmed by the owner.
4. [ ] **Compare** assessments with official grades once enough exist.

Still to check: measurements against real cards measured with a caliper.

## Phase 7: Production and commercial readiness

External security review, load tests, restore drills, staging, plans and limits.

## Risks

| Risk | Response |
| --- | --- |
| No open official source of graded completed sales (confirmed) | Sales ledger first, provider estimates labelled as such, simulator before Phase 3 if needed |
| Provider licence forbids commercial use (PriceCharting) | Personal use first; obtain a commercial licence before other users see the data |
| Naruto has thin price coverage | "Insufficient data" as a normal result |
| Wrong variant matched, giving a wrong value | Identity vetoes, review queue, no silent matches |
| Few sales for rare cards | "Insufficient data" is a normal result with its own design |
| Spreadsheet differs from assumptions | Mapping is user-controlled; the original row is kept |
| Terms forbid storing or showing data | Licence terms are data that the pipeline enforces |
