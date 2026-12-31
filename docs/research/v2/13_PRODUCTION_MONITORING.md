# 13. Watching the data and the work behind it

Built and tested, and **not running anywhere yet**: version 2 is on no server. Nothing here is a claim that the market is watched
around the clock. That can be said once the server's own record of its jobs shows it for 30 days.

The page is `/market-intelligence/health`. Everybody sees how far the data can be trusted. Only administrators see the services.

## Who does what
Ordinary jobs on a clock, no language models. Each has one record for each run in `job_runs`.

| Service of the brief | Job | Late after |
| --- | --- | --- |
| Market discovery, data | `pricing.sync` | 2 days |
| Transaction intelligence, raw | `market_sales.collect` | 1 day, when a source is on |
| Transaction intelligence, graded | `graded_sales.collect`, `graded_sales.medians` | 26 hours |
| Grading research | `buying.collect` | 6 hours |
| Data integrity, risk | `intelligence.rank`, which checks every price before it ranks | 2 days |
| Shadow trading, strategy evaluation | `intelligence.shadow` | 2 days |
| Exchange rates | `currencies.sync` | 1 day |
| Model governance | No job: `registry.py` and its tests, see [11](11_MODEL_GOVERNANCE.md) | |
| Quality supervisor | The checks below, once an hour with the alerts | |
| Independent audit | A person or another model, never a job of this application. See `reviews/` | |

A job is **off** (its source is), **waiting** (it never ran), **good**, **failing** (its last run failed and the last success is too
long ago) or **late** (nobody started it). One failure after a success is no news: the next run is minutes or hours away.

## A ranking that changes too much
In 327 pairs of past weeks (137 for English Pokémon, 137 for English One Piece, 53 for Japanese Pokémon):

| Measure | The worst week | Limit |
| --- | ---: | ---: |
| Cards at 80 or more that still were a week later | 35% | 30% |
| Number of ranked cards against the week before | 83% | 75% |

Whatever goes beyond is no market that has been seen in three years. Then the risk gate closes for **every card of that market**,
the page says so, and an administrator is told. The next ranking of another day is compared with this one: when it agrees, the gate
opens again. A mistake that stays for two days therefore gets through this check. The checks of single prices
([04](04_TRANSACTION_LEVEL_ARCHITECTURE.md)) are what stands against it.

## What contradicts itself
| Check | Must be |
| --- | --- |
| Ranked cards of a market and day without a ranking | 0 |
| Ranked cards whose price has a fault | 0 |
| Rankings with another number of cards than they say | 0 |
| Prices or sales of a day that has not come | 0 |

## Who is told
Administrators, as any other alert: in the application, and on the phone where that is set up. Once for each time that something
breaks. What has no known beginning (a queue over 500 tasks, a contradiction) is told once a week while it lasts.

| Asked for in the brief | Where |
| --- | --- |
| A provider stops, data too old | The alert about a silent source, for each market, after 3 days |
| Data unexpectedly incomplete | A set or an answer that breaks off is refused ([04](04_TRANSACTION_LEVEL_ARCHITECTURE.md)). A ranking with a quarter of its cards gone |
| A scheduled job fails repeatedly | The alert about work that did not succeed in time |
| A ranking changes abnormally | See above |
| A significant discrepancy | The checks above |

## Failing safely
| When | Then |
| --- | --- |
| A price is over 3 days old | Its card is not ranked and passes no gate |
| Nobody measured the moves for over 3 days | The page shows no movers and no heat |
| The daily ranking fails | Every price, sale and gate is judged anew when the page is opened, so the age of a price still counts |
| The ranking is unusual | No card of the market passes |
| There are no real sales | No value, no recommendation |
| The queue does not answer | The page says that nobody knows |

## What it does not see
- **If the worker or the whole server stops, nobody is told.** The alerts come from the worker itself. The page shows late jobs, but
  somebody has to open it. An outside check of `/api/health/ready` and of the worker's heartbeat is described in
  [the guide for the server](../../DEPLOYMENT.md), and it is the owner's to set up.
- That a source repeats an old price every day. The page shows the share of prices that moved within a week instead.
- A mistake that is small, or grows slowly.

## What it costs
Nothing new was bought. The jobs run on the server that is there. Each source has its limit, and the page shows what is used of it.

| Item | Cost |
| --- | --- |
| Prices: TCGCSV | Free |
| Graded sales: Assetra, OnePrice | Free within 600 and 45 requests a day |
| Raw sales: PokeInvest | Off. Free for 500 requests a month with a key, $29 a month for 10,000 |
| Room in the database | About 750,000 small rows a year for shadow portfolios |
