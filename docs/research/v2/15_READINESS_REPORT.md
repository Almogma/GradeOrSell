# 15. How ready version 2 is

Written by the author of version 2 on 2026-12-31. **It approves nothing.** That is for the [independent review](14_INDEPENDENT_VALIDATION.md) and
the owner.

## In short
- Version 2 draws fewer wrong conclusions than version 1. **It has not been shown to make money**, and at the costs of today
  nothing that can be tested did.
- Of the 15 critical and high findings none is untouched. The reviewer validated 13, and two in part.
- The last retest passed the engines, the backtest and the monitoring. It named six more findings about the lists to buy and the missing
  tests of the portfolios. They are repaired, and the reviewer runs the planted faults once more.
- **It recommends no card today.** Without single raw sales no card passes the gate for the price, and their source waits for the
  owner's yes. What it shows are prices, moves, costs, evidence and why a card does not pass.
- It has never run on the live server. Nothing here may be called continuous monitoring yet.

**Recommendation: do not turn the advice on.** Let the reviewer run the planted faults again. Then the branch can go live *with
the advice paused*, because it mends defects of pages that are live now, and because only running time can bring the proof that is
missing.

## Score
| Category | Weight | Audit of version 1 | Author on version 2 | Reviewer on version 2 | Why, and what holds it down |
| --- | ---: | ---: | ---: | ---: | --- |
| Market data integrity | 20% | 35 | 60 | 55 | Old, unconfirmed and contradicted prices are out (validated). Still no single raw sales, and cheap PSA prices have a gap |
| Mathematical accuracy | 15% | 70 | 85 | 88 | A second calculation from the text agrees. The limits are judgements |
| Grading intelligence | 15% | 45 | 60 | 58 | Three assumptions, postage and failures. The chance of a 10 is still not measured |
| Predictive accuracy | 10% | 35 | 45 | 45 | An honest backtest. It shows order, and no profit |
| Recommendation quality | 10% | 30 | 50 | 45 | Abstains, and says why. No recommendation has been tested yet |
| Risk management | 10% | 40 | 65 | 62 | Gates, traps, unusual rankings. Reprints and bans are not seen |
| Agent reliability | 5% | 50 | 70 | 65 | Notices late and failing work. Not proven on a server |
| Security | 5% | 75 | 80 | 85 | Two private findings are repaired and validated |
| Software architecture | 5% | 65 | 80 | 76 | Every planted fault is noticed now. Of the reviewer's 129 in the engines and after it was 74 at first |
| User experience | 5% | 60 | 70 | 72 | Evidence for each number. Nobody but the author has used it |
| **Total** | 100% | **47** | **65** | **63** | |

The weights and the way to score are the audit's. **What counts is the reviewer's 63**, given [before the last repairs](reviews/phase-5-to-8.md);
five points either way are possible. The author's 65 is an opinion about own work. Neither number says that the advice is right: none of it has
ever been tested.

## Findings
As of this page. The [tracker](01_AUDIT_REMEDIATION_TRACKER.md) is what counts.

| Severity | All | Mended | No longer in the application | Partly | Open | Validated | Validated in part |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| P0 | 3 | 3 | 0 | 0 | 0 | 3 | 0 |
| P1 | 12 | 6 | 4 | 2 | 0 | 10 | 2 |
| P2 | 72 | 46 | 19 | 7 | 0 | 62 | 9 |
| P3 | 46 | 29 | 11 | 6 | 0 | 40 | 6 |
| P4 | 7 | 4 | 2 | 1 | 0 | 6 | 1 |
| Private | 2 | 0 | 0 | 2 | 0 | 2 | 0 |

The retest of the engines added R4-01 to R4-08: one P1, three P2, three P3, one P4. All are mended and
validated. The last retest added R5-01 to R5-06: three P2, two P3, one P4. They are mended and not validated yet. The one finding of the audit that the
reviewer did not accept as mended is LF-06, "cheap is ordinary": see R5-02.

The two high ones that are mended only in part:
- **MD-02**, cheap PSA prices. No PSA 10 under $75 counts as sure any more. A better price was not found.
- **LF-02**, lists that advise while the advice is paused. The owner decided to keep them. They rest on the checked prices now.

What else stays unsolved: prints, bans and rotation are not seen (TC-08, TC-09); nobody knows the condition of the cheapest
offer (TC-12, PO-06); buying the best eight others of a character still moves 17% of One Piece cards (MM-03); two sources that
disagree cannot be told apart without single sales (MD-06).

## The acceptance gates of the audit
| Gate | Version 1 | Version 2 |
| --- | --- | --- |
| All P0 resolved | Not met | Met, validated |
| All P1 that affect reliability resolved | Not met | Met for advice that is off, by the reviewer. Cheap PSA prices (MD-02) stay partly open and are shut out below $75 |
| Critical calculations match independent results | Met | Met, by the reviewer |
| Budget holds in every test | Met, with a limit | Met, by the reviewer |
| Recommendations trace back to trustworthy evidence | Not met | Built: each card shows the sales it rests on. **Not established** with real raw sales |
| Forecasts validated or clearly disabled | Not met | Met: there is no forecast, and no gain of the past is shown |
| Confidence and uncertainty shown correctly | Not met | Met, by the reviewer |
| Old or thin data triggers safeguards | Not met | Met, by the reviewer |
| Required regression tests pass | Not met | Met in the author's run; the reviewer runs the faults again |
| Critical security findings resolved | Met | Met |
| Operation proven by the deployment | Not met | **Not met** |

## Checks by an independent calculation
| What | By whom | Result |
| --- | --- | --- |
| Score of version 1 | Auditor | Same 7,649 scores |
| Score of version 2 | Author, from the [document](../MARKET_SCORING_FORMULAS.md) without the code | Same scores and parts for 8 invented markets of 1,000 cards |
| Profit of grading, version 1 | Auditor | Same in 9,477 cases |
| Range of a value from sales | Auditor | Holds the middle of the market in 93 to 100% of cases |
| Engines of version 2 | Auditor, on 2,028 real cards | No wrong advice: nothing passes. Eight findings, repaired since |
| Portfolios and laboratory | Auditor, with own code | 144 results, none differs |
| Backtest | Auditor, with own prices and code | -29.2% and -27.2%, the same as here. The comparison with version 1 was not repeated |

## Planted faults
| | Version 1 | Version 2 |
| --- | ---: | ---: |
| The audit's 66 faults: noticed | 23 | 51 of the 51 whose rule still exists |
| New faults by the author: noticed | | 135 of 135 |
| Faults by the reviewer in the price engine: noticed | | 43 of 43 |
| Faults by the reviewer in the engines: noticed at first | | 29 of 67 |
| Faults by the reviewer in portfolios, lists, monitoring, backtest: noticed at first | | 45 of 62 |
| Both sets after the repair: noticed | | 126 of the 126 that can still be planted |

See [12](12_ADVERSARIAL_TEST_RESULTS.md#planted-faults) for how many were missed at first.

## How right the prices are, by market
Measured by the auditor on version 1, within 25% of real sales. Version 2 changes what is *left out*, not the source.

| Market | Agreed | What version 2 does |
| --- | --- | --- |
| One Piece, English | 28 of 32 | Kept. A second source over 25% away leaves the card out |
| Pokémon from 2017 | 12 of 28 | Kept in the ranking for research. No value without real sales, so no advice |
| Pokémon up to 2016 | 3 of 41 | Left out unless real sales confirm the price |
| Pokémon, Japanese | Not established | Ranked for research. No second source |
| One Piece, Japanese | Not ranked | |

How often a *recommendation* is right is not known for any market. The [shadow portfolios](09_SHADOW_TRADING_ENGINE.md) will be the first to say it.

## Version 1 and version 2 on past prices
Net after all costs, ten cards by the score. More in [10](10_BACKTESTING_METHODOLOGY.md).

| Weeks | Market | Version 1 | Version 2 | Could be bought, 1 | Could be bought, 2 |
| ---: | --- | ---: | ---: | ---: | ---: |
| 13 | Pokémon en | -28% | -29% | 66% | 78% |
| 13 | One Piece en | -32% | -27% | 75% | 81% |
| 13 | Pokémon ja | -51% | -38% | 51% | 65% |

The intervals overlap, so **version 2 is not shown to choose better**. More of what it names can be bought, and that is all this table proves.

## Operation
| | State on 2026-12-31 |
| --- | --- |
| Version 2 on the live server | Not deployed |
| Alerts, health page, stop at unusual rankings | Built and tested, see [13](13_PRODUCTION_MONITORING.md) |
| Running day and night | Not established. It takes 30 days of logs |
| Alarm when the whole server is down | Does not exist. An outside check is needed, and only the owner can set it up |
| Shadow portfolios | Built. No round has been made with real prices, so there is no result. First one 7 days after a deployment, 90 days after three months |

## Costs and licences
| Item | Cost | What it needs |
| --- | --- | --- |
| Everything in use now | $0 on top of the server | Personal use only; no prices passed on; a link to OnePrice where its numbers stand |
| Raw Pokémon sales, PokeInvest | $0 for 500 requests a month, about 16 cards a day. $29 a month for all ranked cards each week | The owner's yes, an account of their own, and "Prices by PokeInvest" with a link |
| Raw One Piece sales, single | No source found | |
| Opening the application to others | Not counted | Every price source allows personal use only. Each would need a licence first |

## Still an experiment
Every engine is: heat is a hypothesis, "below real sales" is a hypothesis, grading rests on an assumed chance, and the score is a
relationship. The [registry](11_MODEL_GOVERNANCE.md) holds what each of them has to show before it may be called more.

## What to decide, and who
| Who | What |
| --- | --- |
| Reviewer | The planted faults once more, after the repair of R5-01 to R5-06 |
| Owner | Whether version 2 goes to `main` and to the server, with the advice paused |
| Owner | Whether to use PokeInvest. Without it "below real sales" stays empty for Pokémon |
| Owner | A review by a person who knows the market, before any advice is turned on |
| Time | 7 and 90 days of shadow portfolios, the kept rankings from February 2027, the own PSA results |
