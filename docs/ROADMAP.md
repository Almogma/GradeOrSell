# Roadmap

What was built and how it was accepted. Work that is open or planned is in the
[issues](https://github.com/Almogma/GradeOrSell/issues), see [WORKFLOW.md](WORKFLOW.md).

A milestone is complete only when its acceptance criteria pass in automated tests
and its limitations are written down.

## Phase 0: Discovery and architecture

- [x] Repository analysis: it was empty, so there was nothing to preserve
- [x] Architecture, database design, grading calculation spec and decision records
- [x] [Marketplace feasibility](https://claude.ai/artifact/3hmWFj22yEDVV1Unkv1nng). The
      provider order it recommends waits for the owner's approval
- [x] Inspect the owner's collection spreadsheet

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

1. [x] **Catalog.** Games, sets, definitions and variants, with canonical identity.
   *Accept:* two variants differing in one identity attribute never collide, and
   the same variant entered twice always does.
2. [x] **Physical copies.** Cards and sealed products: add, edit, filter and sort; card page.
   *Accept:* 10,000 copies filter in under 300 ms at the API.
3. [x] **Import.** XLSX and CSV, header detection, column mapping, preview, validation,
   duplicates, conflict resolution, report, undo, export.
   *Accept:* importing the same file twice changes nothing; nothing is overwritten
   without a choice; export then import gives the same collection.
4. [x] **Card images.** Own photos from the scanner, and product pictures for everything else
   ([ADR 0035](adr/0035-product-pictures.md)).
5. [x] **Portfolio foundation.** Invested capital and composition from real records only,
   value over time and the largest moves
   ([ADR 0021](adr/0021-value-over-time.md)).

Known limits:

- A PSA certificate can be checked once the server has a token. Other companies' are only stored.
- An import reads the first sheet of a workbook.
- A card that was removed here is added again when an old file still lists it.

## Phase 3: Market intelligence (in progress)

1. **Sales ledger.** Completed sales entered by hand or from a file. *Built.*
2. **Provider interface** with usage rights and purge, and the first source of estimates.
   *Built:* TCGCSV and Cardmarket.
3. **Matching** and the review queue. *Built.*
4. **Price history.** *Built*, with past prices since March 2024.
5. **Japanese One Piece cards.** *Built* for booster sets, starter decks and closed products,
   from Cardmarket. Single promos and box toppers have no price: the source does not say which
   version is which ([ADR 0063](adr/0063-japanese-decks-and-promos.md)).
6. **Exchange rates.** *Built.*
7. **Market analysis** of recorded sales, with confidence. *Built.*
8. **Look-ups of single cards** at eBay, PSA and PriceCharting. *Built*, off without keys and
   not tried with real ones yet ([ADR 0030](adr/0030-look-up-one-card-at-a-time.md)).

*Accept:* asking prices cannot enter a valuation, by test; replaying a sync
creates no duplicates; purging a provider leaves the ledger intact; a labelled matching set shows zero cross-language or
cross-variant automatic matches.

9. **Completed PSA 9 and PSA 10 sales**, collected in the background from a free source. *Built*
   ([ADR 0037](adr/0037-collected-graded-sales.md)). Until then no free source had them.

The owner prefers free sources.

## Phase 4: Grading intelligence (in progress)

1. **Calculation engine and simulator.** *Built.*
2. **Recommendations** with reasons, and the opportunities page. *Built.*
3. **Submissions**, with expected and actual results. *Built*, with a budget planner.

*Accept:* the worked example in the spec passes exactly; property tests cover
probability sums, monotonicity and break-even; every recommendation can be
reproduced from its stored inputs.

## Phase 5: Automation (in progress)

1. **Alerts in the app** on prices, advice and a silent price source, and stored past
   advice. *Built.*
2. **Integration health** on the system page, with coverage by game and language. *Built.*
3. **Push notifications, Telegram and email.** *Built.* Telegram and email start working once
   the server has a bot token and a mail account.
4. **Scheduled syncs by card value and activity**, once a source needs to be asked card by
   card. The current one publishes everything once a day.
5. **What needs attention** on the first page. *Built.*

*Accept:* killing a worker mid-job loses and duplicates nothing.

## Phase 6: AI capabilities

**Assistant over real records.** *Built*, off without a key from Anthropic. It has not been
tried with the real model yet, so check its answers to a set of known questions first.

Card identification, centering measurement, then condition research. No grade prediction ships until it is validated against
official results.

The card scanner was moved forward at the owner's request:

1. [x] **Capture and measure**, on the device: guided camera, photo quality checks,
   outline, centering with error margin, light spots on dark edges.
   *Accept:* borders of generated cards are measured within 0.12 mm in tilted photos;
   full art reports no border instead of a number; every step can be corrected by hand.
2. [x] **Save** photos and assessments with a physical copy.
   *Accept:* another workspace cannot reach a photo; location data is removed; an
   assessment never changes the card's condition; deleted photos leave no file behind.
3. [x] **Identify** the card from its printed number, confirmed by the owner. Read on the
   device, then searched in the collection.
   *Accept:* a number printed on a generated card finds its copy without typing; an
   unreadable number is said to be unreadable. Naruto (Kayou) numbers are not covered yet.
4. [x] **Link** assessments with official grades. A scanned card that is graded later is
   shown with its last scan, and centering is checked against the company's published limit.
   *Accept:* counts only, never a rate or a prediction; a small number of cards is said to
   be too few.
5. [ ] **Evaluate** the scanner once at least 30 cards could be checked.

Outlines and number reading were checked on public photos of real cards, see
[ADR 0011](adr/0011-measure-card-photos-in-the-browser.md). Still to check: a physical phone,
and centering against real cards measured with a caliper.

## Phase 7: Production and commercial readiness

Done:

- Speed measured with 25,000 cards and with 30 people at once, and the slowest pages improved.
- Production start, backup, restore and rollback to the previous release practised.
- The System page warns when a backup is missing, shows storage and starts failed work again.
  Administrators get an alert when backups stop.
- Optional two-step sign-in with an authenticator app.
- Download of all own data, and deleting an account.
- Plans with limits and feature switches for accounts, without payments.
- Encrypted copies of backups away from the server, and photos in a bucket.

Still open:

- An external security review, a staging server, and payments if this becomes a product.

## Next: useful on the first day, for any collector

Found on 2026-12-28 by walking through the application as a new user with a real collection of
2,472 items and real estimates. In order of value:

1. [x] **Prices to look up.** 2,083 cards said "not enough data" and nothing said where to begin
   ([ADR 0032](adr/0032-look-up-graded-prices-in-order.md)).
   *Accept:* the card that needs the smallest rise is first; an answer takes one tap, can be
   undone, and comes back when it no longer holds.
2. [x] **First steps.** A new account sees an empty page. It should lead from the first cards to
   the first advice, and disappear when done.
   *Accept:* every step is ticked by what is in the account, not by a click.
3. [x] **Lists on a phone.** Filters fill the first screen, and copies of one printing repeat.
   *Accept:* the first card is visible without scrolling; copies can be shown as one line.
4. [x] **Frozen estimates.** A card showed $3,998 for more than 90 days without any change and was
   called steady. An estimate that stands still means that nothing sells.
   *Accept:* it is said beside the estimate, and the advice does not call it a steady market.
5. [x] **Structure that is checked.** The rules in ARCHITECTURE.md are followed by agreement only.
   *Accept:* a test fails when a rule reaches the database or a module writes another's tables.
6. [x] **A card page to read.** Twenty form fields were always open between the price and the
   grading calculation.
   *Accept:* the page says what is recorded; the form opens on request and returns to the page.
7. [x] **Sold cards.** A card that was sold could only be deleted, and nothing said what it earned
   ([ADR 0033](adr/0033-sold-copies-stay.md)).
   *Accept:* it leaves every total and keeps its history; an unknown cost is never zero; an old
   file does not bring it back.
8. [x] **Background work under test.** Every scheduled task runs in the tests, twice in a row.
9. [x] **What cards cost, from a spreadsheet.** 2,447 of 2,472 items had no price, and prices that
   were filled in in an export were ignored ([ADR 0034](adr/0034-changing-cards-from-an-export.md)).
   *Accept:* a price reaches the copy its row came from; a known value is replaced only on
   request; every change is shown first and can be undone.
10. [x] **Each game as its own.** Every game had the same form, filters and list
   ([ADR 0036](adr/0036-one-profile-per-game.md)).
   *Accept:* a game has a page with its value and sets; a set says what is missing and what it
   costs to complete; form and filters follow the game; another game is one definition.
11. [x] **A target price for a card.** Alerts were only about large moves, the same for all cards.
   *Accept:* one alert when the estimate reaches the price, in the user's currency, also when
   other price alerts are off; a new target waits again.

12. [x] **Graded sales without typing.** Advice waited for sales that a person had to look up
   ([ADR 0037](adr/0037-collected-graded-sales.md)).
   *Accept:* a card is never matched by a guess; what does not surely fit waits for a person; the
   source's limits hold over restarts; everything from it can be deleted.
13. [x] **Grading costs without typing.** Nothing was calculated until a fee was filled in, and one fee
   does not fit every card ([ADR 0038](adr/0038-the-price-list-of-the-grading-company.md)).
   *Accept:* a new account gets advice with PSA's level for each card; source and date are shown;
   estimates are named so; every number can be replaced; a sent submission does not change.
14. [x] **Graded prices that appear by themselves.** Nobody wants to look up prices card by card
   ([ADR 0039](adr/0039-graded-prices-that-appear-by-themselves.md)).
   *Accept:* no card asks for anything; each shows its prices or why it has none; two sources are
   never mixed into one number; a wrong price is worse than a missing one.
15. [x] **Only what is worth sending** ([ADR 0040](adr/0040-which-cards-are-worth-sending.md)).
   *Accept:* every card on the list pays after all costs, sending included; the shares are named as
   what they are; no price that is not sure brings a card onto it.
16. [x] **One interface** ([ADR 0045](adr/0045-one-design-system.md), [design system](DESIGN_SYSTEM.md)).
   *Accept:* every page is built from the same tokens and components, in light and dark; no page
   scrolls sideways from 390 to 2560 px; axe finds nothing by WCAG 2.2 AA; the numbers and their
   rules are the same as before.
17. [x] **What to sell.** There was a list of cards worth sending and none of cards worth selling, and
   most cards had no advice because the price of their top grade is not known
   ([ADR 0047](adr/0047-when-a-raw-card-is-worth-selling.md)).
   *Accept:* every card says what a sale leaves after fees, and why now; a doubtful price is never a
   reason; nothing predicts a price.
18. [x] **From advice to an offer.** Title, description and price of a raw card, to copy into eBay
   ([ADR 0050](adr/0050-an-offer-to-copy-into-ebay.md)).
   *Accept:* the text says only what is recorded about the copy; a doubtful price is never suggested;
   nothing is sent to eBay or read from it.
19. [x] **One summary each morning.** Alerts were about single cards, and nobody said how the
   collection did ([ADR 0055](adr/0055-one-summary-each-morning.md)).
   *Accept:* one message a day at the chosen hour; no move is told twice; a doubtful price never
   leads; only what is new on a list is named.
20. [x] **What to buy** ([ADR 0056](adr/0056-what-to-buy-raw.md),
   [ADR 0057](adr/0057-the-gain-of-a-ten.md), [BUYING.md](BUYING.md)).
   *Accept:* a scale chooses what a PSA 10 has to bring after all costs; every card says the most to pay
   for it, how often PSA gives a 10 and what is left with a 9; an unsure price has to be asked for.
21. [x] **Market intelligence** ([ADR 0068](adr/0068-a-ranking-that-was-tested.md),
   [research](research/TCG_MARKET_INTELLIGENCE_BRAIN.md)).
   *Accept:* the ranking is tested on past prices at what a buyer can pay; a budget may stay unspent;
   every card says what speaks against it; nothing forecasts a price. Demand is counted sales
   of graded copies ([ADR 0069](adr/0069-demand-is-counted-sales.md)) and stays out of the score. A PSA 10
   for sale is shown when it costs less than others paid ([ADR 0070](adr/0070-graded-copies-below-real-sales.md)).
   Any card, raw or with a PSA 10, can be watched for a price ([ADR 0071](adr/0071-prices-that-a-user-waits-for.md)).

Security and the separation of accounts are reviewed on their own.

## Risks

| Risk | Response |
| --- | --- |
| No open official source of graded completed sales (confirmed) | Sales ledger first, provider estimates labelled as such, simulator before Phase 3 if needed |
| Provider licence forbids commercial use (PriceCharting) | Personal use first; obtain a commercial licence before other users see the data |
| Naruto has thin price coverage | "Insufficient data" as a normal result |
| Wrong variant matched, giving a wrong value | Identity vetoes, review queue, no silent matches |
| Few sales for rare cards | "Insufficient data" is a normal result with its own design |
| Another spreadsheet differs from assumptions | Mapping is user-controlled; the original row is kept |
| Terms forbid storing or showing data | Licence terms are data that the pipeline enforces |
