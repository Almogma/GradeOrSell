# Reliability of the monitoring behind Market Intelligence

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.

Commit 8dd7d15, tested 2026-12-30 with the real Celery worker and beat, a separate database and an invented price
source on 127.0.0.1. "Agent" here means scheduled jobs: there are no LLM agents, and this report invents none.

## Verdict

The jobs run, survive kills and outages, and do not duplicate work. What is missing is the one check that matters:
**the ranking never asks how old its prices are.** With prices that are 30 days old it still writes today's date, full
scores and a filled basket, and neither the page nor its API answer says so. An alert exists elsewhere after three
days, but it looks at the newest price of the whole source, so one market can go stale without any alert. The monthly
record, called "the only test" by the page, can be made from old or half-loaded data and is then permanent.

## Test matrix

| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| AR-01 | Ranking, source down 30 days | Withheld or marked stale | Today's date, 2,219 scores, basket of 11, no mark | Fail | P1 | Yes |
| AR-02 | `jumped` guard in an outage | Unknown, not false | 26 flags became 0; 7 such cards became pickable | Fail | P2 | Yes |
| AR-03 | One market stale | Noticed | 960 products 10 days old, 0 alerts | Fail | P2 | Yes |
| AR-04 | Truncated answer of a part | Refused | 24 of 960 products, job "succeeded" | Fail | P2 | Yes |
| AR-05 | Order of jobs at a worker start | Prices, then ranking | Ranking first, slot used up for up to 6 h | Fail | P2 | Yes |
| AR-06 | Record of the month | From fresh, whole data | Kept from 30-day-old prices, for ever | Fail | P2 | Yes |
| AR-07 | One damaged archive | Skipped, rest filled | All older days blocked, for ever for a 1st | Fail | P2 | Yes |
| AR-08 | Source of prices switched off | "No price source is on" | Old ranking and basket still shown | Fail | P2 | Yes |
| AR-09 | Product gone from the source | Not ranked | 91 gone cards ranked at their last price | Fail | P2 | Yes |
| AR-10 | History missing | Said on the page | Basket of 12; only a caution per card | Fail | P2 | Yes |
| AR-11 | Ranking fails again and again | Somebody is told | On the System page only, no alert | Fail | P2 | Yes |
| AR-12 | "91 days ago", new installation | 13 weeks | 119 days on 2026-12-30; 91 to 121 in 2026 | Fail | P3 | Yes |
| AR-13 | METHOD changed in a month | Records told apart | Not mixed in a month, but listed without a label | Fail | P3 | Yes |
| AR-14 | Heartbeat while sources are slow | Alive | Reported missing although two processes work | Fail | P3 | Yes |
| AR-15 | Child killed while ranking | Runs again | Old ranking stays whole; skipped until next slot | Fail | P3 | Yes |
| AR-16 | All prices times 4, or a quarter | Refused | Accepted; the limit is 5 times | Fail | P3 | Yes |
| AR-17 | Clock was ahead, then corrected | Rounds go on | No round until the wrong time is reached | Fail | P4 | Yes |
| AR-18 | Source: 503, 403, HTML, null, cents, empty | Refused, old data stay | As expected, failure recorded | Pass | | Yes |
| AR-19 | Two workers, 8 copies of each job | Once | One run, 8 parts, 0 duplicate snapshots | Pass | | Yes |
| AR-20 | Two rankings under two keys | One result | One wins, one IntegrityError, data whole | Pass | | Yes |
| AR-21 | Whole worker SIGKILL and restart | Recovers | Skipped for 30 minutes, then taken over (time simulated) | Pass | | Yes |
| AR-22 | Database down | Fails, recovers | Fails, not recorded, works at the next task | Pass | | Yes |
| AR-23 | Redis down 20 s, or flushed | Recovers | Worker and beat reconnect; waiting tasks lost | Pass | | Yes |
| AR-24 | Alert for a silent source | Once per outage | Once, not again at the second check | Pass | | Yes |
| AR-25 | Load, full size | Small | 82,368 products: 3.9 s, 235 MB | Pass | | Yes |
| AR-26 | Passwords in logs | None | None in 0.5 MB of logs; Redis URL is masked | Pass | | Yes |
| AR-27 | Dead letter queue | - | Does not exist | Fail | P4 | Yes |
| AR-28 | Expired credentials of raw prices | - | TCGCSV has none; 403 was tested as AR-18 | Pass | | Yes |
| AR-29 | Expired mail, Telegram, eBay, Assetra keys | Told | Not run | Unverified | | |
| AR-30 | The live server | Running | No evidence available | Unverified | | |

## Findings

### AR-01 (P1) Old prices are recommended under today's date
`intelligence/ranking.py`, `_products` and `_row`. The query has no condition on `seen_at`, and `ranked_on` is
`now.date()`. Method: complete installation, then every `seen_at` and snapshot moved back 30 days, the source answers
503, and the real worker runs `prices.update` and `intelligence.rank`.

| | Fresh | Source down for 30 days |
| --- | --- | --- |
| `ranked_on` | 2026-12-30 | 2026-12-30 |
| Newest price | 2026-12-30 | 2026-11-30 |
| Cards ranked / basket of $1,000 | 2,219 / 11 cards, $606 | 2,219 / 11 cards, $579 |
| Middle change in a month, English Pokémon | +4.9% | 0.0% |
| Cards that rose or fell, week and month | 5 / 5 / 5 | 0 / 0 / 0 |

- Nothing in the answer of `GET /api/v1/market-intelligence` gives the age of a price. The last point of a card's
  `history` is from November, but a price that did not change looks the same. The page prints "ranked on {date}".
- 0.0% is shown as a quiet market. It should be "not known".
- `GET /price-updates` made it worse: `last` was the current minute ("Last checked"), because it is the time of
  asking.
- After 91 days without prices the character part has no information (change 0 for all cards) but counts as known, so
  the Careful profile, which asks for four known parts, still accepts the cards.
- What does say it: the System page (job failed), the integrations page ("failing", last delivery) and one alert after
  3 days (`SILENT_AFTER`). `DEPLOYMENT_AND_OPERATIONS.md` admits that "the ranking goes on with old ones". A user who
  opens only this page is not told.

What it costs, on real prices: the app's own `rank()` on TCGCSV's archive (135 weeks), with a list that is 4 weeks old
against the list of the day:

| | One Piece en | Pokémon en | Pokémon ja |
| --- | --- | --- | --- |
| Cards scored 80+ that no longer are | 51% | 40% | 44% |
| Of the old 80+: price is off by more than 10% | 38% | 23% | 11% |
| Of these 80+: now more than 10% dearer | 23% | 20% | 8% |

So after a month four to five in ten of the "best opportunities" are other cards. The buyer still sees the real price
at the shop, which limits the loss; the choice and the promised range are what is wrong.
**Remedy:** rank only products with `seen_at` within 3 days (the constant exists), store the oldest and newest price
date with the ranking, return it, and show a warning or no basket above the limit.

### AR-02 (P2) An outage and missing history both switch off the `jumped` guard
`signals.py`, `rank`: `jumped = month_ago is not None and price > month_ago * 1.25`. The app says cards did worse
after a jump and excludes them. 26 cards had jumped 20 days ago. When the last price is 14 days old or older, the
price of "30 days ago" is after the jump, and the flag is 0 for all. At 30 days 7 of the 26 score 80+ and pass
`_price_to_pay`. With only the last 29 days of history, or none, 4 of the 26 pass.
**Remedy:** three states (yes, no, unknown), and no purchase advice on unknown.

### AR-03 (P2) One stale market raises no alert
`pricing/service.py`, `last_seen` = `max(seen_at)` of the provider, used by `notifications/service.py`,
`_source_alert`. English Pokémon (part 3) down, the other six parts fine, its 960 products not seen for 10 days: 0
alerts, 895 stale cards ranked beside 1,324 fresh ones. The same with an empty part. The part's error is on the System
page.
**Remedy:** the age per part, or per game and language.

### AR-04 (P2) A truncated part is a success
`pricing/sync.py`, `_plausible`, compares only products that are in the answer. The source listed 1 of 40 sets: `3 |
succeeded | 24 products, 0 price changes`. 936 products kept their old price, no error anywhere, no alert (AR-03). The
run's key contains the version of the source, so the part is not asked again until the source has a new version.
**Remedy:** compare the number of products with the number stored for that part, and refuse less than half, as
`has_lost_most` does for prices.

### AR-05 (P2) At a start the ranking runs before the prices, and uses up its slot
`worker/app.py`, `_first_heartbeat` queues `update_prices` and `rank_the_market` together. The key is method, day and
`hour // 6`. New installation: ranking at 21:38:16.75, "0 cards ranked", first prices at 21:38:17.7. The page then
says "The first ranking is on its way" until 0:47. After a pause of 30 days: ranking at 21:42:50.36, new prices from
21:42:51. 1,481 of 2,145 ranked cards had another price than the list, dated today, until the next slot.
**Remedy:** start the ranking when a part of the prices succeeded, and put the source's version into the key.

### AR-06 (P2) The record of the month keeps whatever came first
`ranking.py`, `_keep_first_of_month`: any row of the month blocks another. In the restart above the record was made
from prices of 30 days ago. English and Japanese Pokémon had moved meanwhile, and the record showed **+25% on day 0**
(exactly the invented move), which later counts as the result of the score. The same happens on a new installation:
the record was made with 5 of 45 past days, all 2,219 cards without the character part. The other end is as weak:
`_records` compares with `price_products.amount` of any age. After an outage of 40 days it reported `high 0, all 0`
for 2,219 cards, which reads as "no difference" and is no measurement. Products that are gone count as 0% too.
**Remedy:** keep a record only when the prices are fresh and all markets and 91 days are there; store the date of the
prices; leave out cards without a current price and say how many.

### AR-07 (P2) One damaged archive stops the filling of all earlier days
`pricing/history.py`, `fill`: the newest missing day comes first and an exception leaves the loop. The archive of
2026-12-20 was damaged: three runs, `failed | 3 | Bad7zFile`, and no earlier day was fetched. Result: 0 jumped, 2,219
without month and character, and a basket of 12 cards. The day drops out of the window after 12 weeks if it is a
Sunday, and never if it is the first of a month. Existing installations with full history are not hurt.
**Remedy:** go on with the next day after an error, and raise at the end.

### AR-08 (P2) Switching the source off leaves the recommendations
`refresh` returns "no source is on" without deleting, `service.look` does not ask `is_available`, and
`market-view.tsx` shows "off" only when `ranked_on` is null. With `GOS_PRICE_PROVIDERS` empty the API answered `is_on:
false`, `ranked_on: 2026-12-30`, 11 cards for $606. `DEPLOYMENT_AND_OPERATIONS.md` says "without a source of near mint
prices the page says so": false once a ranking exists. It then stays with its old date.
**Remedy:** return an empty answer when no source is on.

### AR-09 (P2) Cards that the source no longer lists stay for sale
`sync.py`, `save`, only touches products that are in the answer. 104 of 2,496 products were removed from the lists and
had not been seen for 10 days: 91 of them were ranked. Products that are listed *without* a price are handled well
(left out). Rare in practice: the backtest document counts 0.12% of price lines. The condition of AR-01 repairs this
too.

### AR-10 (P2) A market without history looks complete
With 1 or 5 past days the API fills the basket: 12 cards, $690, "usual" gain $239. Balanced and Daring need three
known parts, and character is the only one missing. The market strip leaves the month out without a word; each card
has a caution "Not known, and counted as average". Careful buys nothing then (by the code, not run), which is right.
The past ranges come from scores with all parts, so they do not describe this ranking.
**Remedy:** say on the page how many days of history there are.

### AR-11 (P2) Repeated failures and a dead worker reach nobody
Three failing rankings: `failed | 3 | RuntimeError`, the ranking stays at the day before (good), the page shows it
with the old date and no warning, and `notifications.check` added 0 alerts. `rank_the_market` has no retry; the next
try is the next slot. All alerts are made *by* the worker, so a dead worker or scheduler can never be reported by it,
and `/api/health/ready`, which DEPLOYMENT.md recommends for an outside check, answers 200 without a worker. Sentry
would catch exceptions, but it is optional.
**Remedy:** put the age of the heartbeat into an endpoint for the outside check, and an alert for a job that failed
twice.

### AR-12 (P3) "13 weeks" is up to 17 on a new installation
`tcgcsv.past_days` gives the first of each month and the Sundays of 84 days; 91 days are always outside these Sundays.
On 2026-12-30 at noon the target is 2026-09-30, the archived days around it are 1 September and 1 October, so the
price is of **2026-09-01: 119 days**, 17 weeks. (30 days: 2026-11-29, right. 7 days: 2026-12-20, 9 days.) For
installations on each day of 2026: 91 to 121 days, median 106; over 98 days on 269 of 365. It heals: after 8 days in
the median and 14 at most the price is at most 98 days old. On the real archive 17 instead of 13 weeks changes 10 to
13% of the cards scored 80+, and scores by 1.2 to 2.8 points in the median. The page says "13 weeks" meanwhile, and
AR-06 keeps this ranking as the first record.
**Remedy:** `WEEKLY_FOR` of 14 weeks. That is two more files.

### AR-13 (P3) Records of two methods stand side by side
With METHOD 2 in the same month the signals changed and the record stayed with method 1; next month's was method 2. So
one month is never mixed, but the new method has no record until then. `Record`, the API and the page have no method,
so rows of two formulas look like one series. IMPLEMENTATION_ROADMAP.md step 4 says that raising METHOD avoids this.
Not yet visible, because there is only one method.

### AR-14 (P3) A busy worker looks dead
The heartbeat is a task in the one queue, expires after 55 s, and the worker has two processes. With a source that
takes 4 s per file both were busy with parts 3 and 68: the last heartbeat was of 21:51:25, the key vanished after 3
minutes and System would say that no worker is there, while seven tasks waited. A price round on a slow day is enough.
**Remedy:** write the heartbeat from the worker's main process.

### AR-15 (P3) After a killed child the run is given up until the next slot
SIGKILL between INSERT and COMMIT: the old ranking stayed whole. Celery delivered the task again after 0.6 s,
`run_once` saw "running" for less than 30 minutes, skipped it, and the task was acknowledged. Status stays `running`,
so it is not in the failed jobs either. The same when the database goes away during a ranking (`_finish` fails too).
The next slot repairs it, at most 6 hours later. Realistic cause: out of memory.

### AR-16 (P3) and AR-17 (P4) Limits of two guards
All prices times 4 were stored (2,496 changes); all cards were then `jumped`, so nothing was advised. A quarter of the
price was stored too, and 880 cards ranked. The limit of 5 is a choice; a warning at 2 would cost nothing. And
`is_due` with a last round 5 days in the future is false: after a corrected clock no prices come for that long.

### AR-27 (P4) No dead letter queue
Failed tasks are in the table `job_runs`, which serves the purpose for jobs under `run_once`. Errors before it (for
example a database that is down) are only in the log.

## What holds

- **The transaction.** SIGKILL, a lost database and two rankings at once never left a half or doubled ranking.
- **`run_once`.** 16 tasks to two workers gave one ranking, one round and one run for each of 8 keys.
- **Refusal of bad answers.** 503, 403, HTML, no prices, cents and an empty part changed 0 of 2,496 amounts, and the
  good parts went on. The name of the error is stored, not its text.
- **Alert once per outage**, checked twice in a row. The API and 64 tests of the project passed on a separate
  database.
- **Reconnection.** Redis away for 20 s: worker and beat went on by themselves; the flush lost only waiting tasks.
- **Cost.** No paid service and no LLM in these jobs. The ranking asks nobody outside.
- **Load.** 3.9 s and 235 MB for 82,368 products and 1.9 million past prices (the documents say 2.6 s and 160 MB).

## Limitations

- The live server was not available: whether worker, scheduler, alerts or Sentry run there is **Unverified**.
- Time was simulated by moving stored dates or by passing another `now`; the system clock was not changed.
- The worker ran through a small wrapper (`labapp.py`) that points TCGCSV to the invented source, and can hold or fail
  the ranking just before its commit. The rest is the app's code. "Next slot" means that the run of this slot was
  deleted.
- Prices of the lab are invented, so its scores say nothing about the market. The tables under AR-01 and AR-12 use
  real archive prices, downloaded by another reviewer and still arriving; the percentages can move a little.
- No request went to any outside source. Graded sales, exchange rates and message channels were off.
- The page was read as code and texts, not opened in a browser. Two schedulers at once were not run.

Scripts: `evidence/reliability/` (`setup.sh`, `fresh.sh`, `ctl.sh`, `modes.sh`, `stale.sh`, `sweep.py`,
`variants.py`, `days91.py`, `real_prices.py`, `race.py`, `last.py`, `load.py`).
