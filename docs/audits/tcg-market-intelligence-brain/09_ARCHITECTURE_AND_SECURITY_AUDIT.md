# 09: Architecture and security of the market intelligence

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.
> Supervisor: SA-02 is the same defect as AR-01 in [08](08_AGENT_RELIABILITY_AUDIT.md) and counts as P1.

Commit 8dd7d15. Everything ran on one computer against its own database, with invented cards.

## Verdict

Access control, tenant isolation, input checks and escaping held against everything that was tried. The weak side is
not an intruder but the safety net: 43 of 66 deliberate faults passed the tests that belong to the module, among them
a basket that costs more than the budget, a missing $250 limit and selling without fees. A ranking of prices that are
60 days old is shown with today's date, and a source that is turned off goes on recommending. In shekels and
yen the page warns of import tax on cards that have none. Two findings were reported privately to the owner.

## Test matrix

| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| SA-01 | Tests of the rules | Breaking a rule fails a test | 43 of 66 mutants survive | Fail | P2 | Yes |
| SA-02 | Age of prices, `ranking.py:52` | Old prices are refused or dated | 60 days old, "ranked" today, 3 cards chosen | Fail | P2 | Yes |
| SA-03 | Tax warning, `reasons.ts:31` | Same answer in each currency | 10 of 13 cards wrongly warned in ILS and JPY | Fail | P2 | Yes |
| SA-04 | Source turned off | Nothing is recommended | `is_on` false, and 3 cards still chosen | Fail | P3 | Yes |
| SA-05 | `_records` | Work stays the same over time | 96,408 rows for each call after a year | Fail | P2 | Yes |
| SA-06 | First ranking of a new server | Ranks when prices are there | An empty ranking uses up the six hours | Fail | P3 | Yes |
| SA-07 | Kept ranking of a month | Holds all markets | Keeps what the first run had, 60 of 120 | Fail | P3 | Yes |
| SA-08 | `market_records`, "never changed" | The app role cannot change it | It can: 60 rows updated | Fail | P3 | Yes |
| SA-09 | `test_architecture.py` | Finds writes to other tables | Misses 3 of 7 planted violations | Fail | P3 | Yes |
| SA-10 | Constants and evidence table | One place for each | Copies in the web app and the backtest | Fail | P3 | Yes |
| SA-11 | Two workers rank at once | One wins, readers see all rows | So it is; the other fails and is not repeated | Pass | P4 | Yes |
| SA-12 | Not named here | - | Reported privately to the owner | Fail | private | Yes |
| SA-13 | Not named here | - | Reported privately to the owner | Fail | private | Yes |
| SA-14 | Sign-in | 401 without a valid session | 401 on all three routes, without and with four false cookies | Pass | - | Yes |
| SA-15 | Tenant isolation | Nothing of Ada in Bob's answer | Bob's whole answer did not change | Pass | - | Yes |
| SA-16 | Own share of tens in shared answers | Only the user's results | By workspace and row-level security, in code | Pass | - | Read only |
| SA-17 | Writing shared tables by a route | Not possible | No route reaches `ranking`; writes give 405 | Pass | - | Yes |
| SA-18 | Extreme input | 422 or a right answer | About 140 cases, no 500, none above 0.3 s | Pass | - | Yes |
| SA-19 | SQL injection | Parameters only | Bound parameters; quotes and `%` are harmless | Pass | - | Yes |
| SA-20 | Script in names and links | It does not run | JSON, escaped by React, blocked by the CSP | Pass | - | Partly |
| SA-21 | Prompt injection | No model reads this | The assistant has no lookup for it | Pass | - | Read only |
| SA-22 | Work of the basket | Bounded | 49 ms at most, for 1600 cards and any budget | Pass | - | Yes |
| SA-23 | Regular expressions on names | No blow-up | 5 ms at most, for names of 40,000 characters | Pass | - | Yes |
| SA-24 | N+1 queries, missing indexes | None | 16 queries for any size; indexes are right | Pass | - | Yes |
| SA-25 | Secrets | None in the repository | A pattern search of 370 commits found none | Pass | - | Yes |
| SA-26 | Python dependencies | No open flaw | Only the known, excused one in Pillow | Pass | - | Yes |
| SA-27 | Web dependencies | No open flaw | One moderate, in the linter only | Pass | P4 | Yes |
| SA-28 | Results depend on the page | They do not | Cards, amounts and scores come from the server | Pass | - | Read only |
| SA-29 | Async correctness | No blocking of the event loop | The routes are plain functions in threads | Pass | - | Read only |

## Findings

### SA-01: most safeguards can be removed without a failing test (P2)

**Method.** `evidence/security/mutate.py` changes one rule in a private copy and runs `test_market_signals`,
`test_market_intelligence`, `test_worth_buying`, `test_own_share`, `test_economics` and `test_architecture`. 23 of 66
were noticed. Four early results came from two runs that overlapped by mistake; they were thrown away and measured
again.

**Survivors that matter most**

| Broken rule | What a user would get |
| --- | --- |
| `basket.py:117` budget sum times 2 | A basket of up to twice the budget, with negative "left" |
| `service.py:213` no `DEAREST` limit, or `outlook.py:17` at $2000 | Cards for which no past result exists |
| `service.py:212` pays the market price, not the dearer offer | Costs that are too low |
| `appraisal.py:28` no selling fee | About 13% of the sale too much gain |
| `outlook.py:109` every score gets the best band | Too good a range for lower bands |
| `outlook.py:76` one wrong number in the table | 0.95 in place of 0.59 for One Piece after a year |
| `api.py:207` budget not converted | A budget of 500 shekels buys for 500 dollars |
| `service.py:207` offer allowed up to 1.5 times the price | Cards outside of what was tested |
| `buying/service.py:51` tax from $150 | No import tax between $75 and $150 |

**All others that survive**

- Service: known parts always four; the game filter; the language filter; grading picks that lose money; grading picks
  of another language; movers above +300%; risers sorted the wrong way round; a week shown as a month; owned copies
  always 0; records from one day on; the "high" record taken from all cards.
- Signals: `NEAR` 1.12; `SETTLED` 0 days; `JUMP` 32%; a card counted in its own character's mean; one other card is
  enough; breadth switched off; breadth reversed; `COMPARED` $20; `FOLLOWED` $20.
- Ranking: 30 days in place of 91; the month taken from the quarter; sealed products ranked; products of another
  source.
- Basket: more than 25 cards; no limit for one card; no aversion to loss; no exchange step; only 12 cards considered;
  the low sum taken from the middle; the high sum taken from the low.
- Two that count less: tax of 8% is noticed by chance, by the test of the API description. Without the score check in
  `service.py:144` nothing changes, because `is_worth` checks again, so this is no gap.

**Noticed:** `jumped`, an offer at ten times the price, `is_above_sales`, `OLD_ENOUGH`, unknown = 50 (as 0 and as
100), limits for a character, a set and a market, horizon, caution and budget of grading picks, `fitting`, the signs
of offers and comparables, `FEWEST_PEERS`, `DRAWN_TO_ZERO`, shipping, tax switched off, keeping one ranking a month.

**Whole suite.** 38 survivors were broken together: 1242 tests passed and 4 failed. Two of the four are the API
description (the tax rate) and a file that the private copy lacks. The other two are of this module and pass with each
fault alone. Five faults exclude others and were not run against the whole suite: `NEAR` 1.12, reversed breadth,
`DEAREST` in the service, tax from $150, and offers up to 1.5 times.

**Why the budget slips through.** `test_a_budget_buys_whole_cards_with_all_costs` checks `cost + left == 200`, which
is also true when `left` is negative. The comparison with all baskets asks `_fits` itself what is allowed.

**Remedy.** Assert `0 <= left`; check every limit of a basket in the test without `_fits`; test one appraisal with
numbers worked out by hand; one test each for `DEAREST`, currency, filters, owned copies, movers and the 91 days;
compare the table of `outlook.py` with a file that the backtest writes.

### SA-02: old prices are ranked as if they were of today (P2)

- **Where:** `ranking.py:49`, `_products`, does not look at `seen_at`; `_row` writes `now.date()` as `ranked_on`.
- **Method:** all `seen_at` set back 60 days, then `refresh`. **Seen:** "60 cards ranked", `ranked_on` today, 3
  chosen.
- The same holds for one card that a source no longer lists: `sync.save` only touches what is in the answer, so its
  last price stays and is ranked. In the other direction, a ranking of 45 days ago still gives a basket; there the
  page does show the old date.
- **Why it matters:** when the source stops, 30-day changes go to zero, `jumped` cannot fire, and the buyer sees
  "ranked today". It needs an outage, so it is not P1.
- **Remedy:** rank only prices seen in the last three days or so; keep the day of the prices beside the day of the
  ranking and show it; choose nothing when it is older than a week.

### SA-03: the warning of import tax compares other currencies with 75 dollars (P2)

- **Where:** `reasons.ts:31`: `cost / pay > 1.12 && cost > 75`. `cost` is in the user's currency, 75 is in dollars.
- **Method:** the same market at invented rates of 3.7 (ILS) and 150 (JPY), the rule applied to the API's answer.
  **Seen:** 10 of 13 opportunities warned without any tax, 0 of 13 in dollars. Example: pay 129.50, cost 148.00
  shekels. That is $35 and $5 shipping.
- By calculation only: at about 0.75 (GBP) the opposite happens, and taxed cards of $89 to $100 get no warning. At rates
  near 1 (EUR) and up to 1.5 (CAD, AUD) the rule gives the right answer.
- **Why it matters:** the text says "Import tax takes a large part. Two cheaper cards in two orders avoid it." The
  reader drops a good card or splits an order for nothing. The tax itself is calculated right on the server.
- **Remedy:** the server knows it: send `is_taxed` with the card, and drop both numbers from the page.

### SA-04: a source that is off goes on recommending (P3)

- **Where:** `ranking.py:30` returns early and leaves the rows; `service.look` does not ask `is_available`;
  `market-view.tsx` uses `is_on` only when there is no ranking.
- **Seen:** `price_providers` empty, `refresh` says "no source is on", the answer has `is_on: false` and 3 chosen
  cards.
- **Remedy:** return an empty answer when no source is on. Signals should also name their source, so that changing the
  source does not show the old one for up to six hours.

### SA-05: the record of the page reads a year of rows to print twelve lines (P2)

- **Where:** `service.py:291`, `_records`, loads every row of a year and takes medians in Python.
- **Method:** 8034 ranked cards and 12 kept rankings. **Seen:** 96,408 rows for 12 lines on the page. In the first month it is nothing, so nobody will notice it at release.
- **Remedy:** work out the records once in `refresh`, or with `percentile_cont` in SQL. Load only the columns that are shown.

### SA-06: a new server can stay without a ranking for six hours (P3)

- **Where:** `worker/app.py:154` and `:277`. The start of a worker asks for the ranking while the prices are still
  loading.
- **Seen:** with no products the job is stored as `succeeded, 0 cards ranked`, and its key counts for the six hours.
  Another start does not help. The page says "The server ranks all cards every six hours, and once after each start".
- **Remedy:** start the ranking after a sync, or treat zero cards as not done.

### SA-07: the ranking that is kept for a month can miss a market (P3)

- **Where:** `ranking.py:108`. Any row of the month stops further keeping.
- **Seen:** the first run had one market, the second had two: 120 cards ranked, 60 kept.
- **Why it matters:** the page's own proof would then rest on one game for that month, without saying so.
- **Remedy:** ask for each market whether it is kept already.

### SA-08: the kept rankings can be rewritten by the application role (P3)

- **Where:** migration 0046 gives no special rights; `models.py:47` says "Never changed".
- **Seen:** as `gradeorsell_app`, `UPDATE market_records SET score = 99` changed 60 rows (rolled back).
- No route does this, so it is no hole today. But this table is the only honest test of the ranking, and `audit_logs`
  is protected by `REVOKE UPDATE, DELETE` for the same reason.
- **Remedy:** the same `REVOKE` for `market_records`. `market_signals` needs its rights, because the worker uses this
  role.

### SA-09: the architecture tests hold for the module, with three gaps (P3)

Planted in the private copy. Noticed: SQLAlchemy in `basket.py`, the clock in `outlook.py`, a model in `signals.py`,
`delete(PriceProduct)` in `ranking.py`. **Not noticed:** `product.amount = None` in `service.py`, `text('delete from
price_products')` in `ranking.py`, and `db.query(PriceProduct).delete()` in `api.py`.

The module itself is clean: nobody imports it, and its four rule files reach nothing outside. It imports seven other
modules. One of them, `buying`, belongs to a circle of 22 modules that import each other, directly or not; no test
speaks of circles. `appraisal.py` takes `Terms` and `left` from `buying`, which are about buying in general and could
move out.

**Remedy:** also refuse assignments to attributes of foreign models, `text()` with a writing statement, and `.query(`
in `api.py`.

### SA-10: rules and results that stand in several places (P3)

| What | Where | Checked by a test |
| --- | --- | --- |
| Shipping 5, tax 18% from 75 | `buying/service.py:51`, `backtest.py:29` | No |
| Fee 13.25% and 0.40 | `grading/scenario.py:122`, `backtest.py:29` | No |
| 75 and 1.12 | `reasons.ts:9` and `:31` | Only in dollars, see SA-03 |
| Evidence table | `market-view.tsx:26`, typed from `BACKTESTING_RESULTS.md` | No |
| 36 ranges of past results | `outlook.py:41`, typed from the backtest | Only their order |
| Markets | `outlook.py`, `choices.ts:11`, `panel.py`, `backtest.py`, `tcgcsv.py` | No |
| 1.1 for `NEAR` | `signals.py`, `backtest.py:57` | No |

Today the copies agree; the four rows of the evidence table are those of "52 weeks, $500, with import tax". The danger
is the next change: a new tax rate changes what the app calculates and leaves the table that justifies it as it was.
The page shows the evidence as fixed text, also to someone with other costs.

The page also names every game that is not Pokémon "One Piece" (`market-view.tsx:291`). A fourth market would get that
name.

**Remedy:** let the backtest import the constants and write one JSON file. Read `outlook.py` and the evidence from it,
and send the evidence with the answer of the API.

### SA-11: two workers at once (P4)

Two `refresh` calls started together: one ranked 60 cards, the other failed with `UniqueViolation`. A reader never saw
fewer than 60 rows, because delete and insert are one transaction. The key of the job prevents this inside of six
hours; at a boundary it can happen. The loser is a failed job without a repeat, and the ranking stays complete. An
advisory lock would make it quiet.

### SA-12 and SA-13

Reported privately to the owner.

### SA-27: a moderate flaw in a development tool (P4)

`pnpm audit` names `minimatch` below 11.0.25 through `eslint` (GHSA-p9q2-3w37-w9wr). It is not in the built
application.

## What holds

- **Tenants.** Ada owned three copies of a card on the list. Her answer differed from before only in `owned`, 0 to 3.
  Bob's whole answer was equal to the one before. The rate of tens is asked for by workspace, under row-level
  security, and is written to no shared table. Answers carry `no-store`.
- **Shared tables.** Neither table has row-level security, on purpose, and the isolation test lists them. They hold no
  user. Only `ranking.py` writes them, and only the worker calls it.
- **Input.** `NaN`, `sNaN`, infinities, `1e999999`, `0.001`, 1000000.01 and empty text give 422. `1e6`, `1_000` and
  full-width digits are read as numbers, which is harmless. A repeated `budget`, also 5000 times, 5000 unknown names,
  a zero character, broken UTF-8 and a game of 60,000 characters do no harm.
- **Missing rates.** Without exchange rates a user with shekels gets 409, never a dollar amount with another sign.
- **Markup.** Names with tags and a right-to-left mark come back as JSON and are escaped by React. A `javascript:`
  address is replaced by React 19.3.1 (tried on the server renderer), and the policy of `proxy.ts` allows no inline
  script. Names stand in `<bdi>`, so the mark does not turn the text around it. Pictures come from one address only.
- **Basket.** Shares of up to 150 cards are tried; the most work was 3712 checks. A budget of a million is no slower
  than 10,000.
- **Separation.** Collecting (`sync`), ranking (`ranking`, `signals`), choosing (`basket`, `appraisal`) and showing
  (`api`, the page) are apart. The backtest runs the same `rank`, `appraise` and `choose` as the app. Only the reasons
  for and against a card are decided in the browser, with limits of 40, 60 and -5% of its own.
- **Weights.** The four parts count the same (`fmean`), so there are no hidden weights. The limits of the profiles are
  named constants in one place.
- **Queries.** Plans were read with `EXPLAIN ANALYZE`. All signals are read in each call, so full scans are right
  here. The index on `score` was not used for that and may be of no use. The history of the shown cards uses its
  primary key, under 2 ms.
- **Ranking.** 8034 cards from 13,200 products with a year of prices took 1.3 s.

## Limitations

- The market was invented. How many cards are ranked and graded on the real server is not known here, so shares of
  time are only a guide.
- The browser was not run. Escaping was tried with React's server renderer; the CSP was read and not tried.
- Real sources were not called. A changed answer was given to `parse_group` directly.
- Logs were read in code and from the test server at level ERROR: a path without its query and no values. A real log
  directory was not looked at. The search for secrets used patterns, not a special tool.
- SA-16, SA-21, SA-28 and SA-29 rest on reading the code.
- The live server, its proxy and its container limits were not looked at.
- Which mutants matter is a judgement; other changes of the same rules could be noticed.

## Sources

- [GHSA-p9q2-3w37-w9wr](https://github.com/advisories/GHSA-p9q2-3w37-w9wr), minimatch
- Databases of `pip-audit` and `pnpm audit`, asked on 2026-12-30
- Scripts: `mutate.py`, `survivors.py` and `graph.py` in `evidence/security/`. The others belong to the private findings.
