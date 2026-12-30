# 00. Executive audit report

**Verdict: rejected for production use as a source of buying advice. Score 47 of 100. Three critical findings are
open.** The calculations are mostly right. The data, the identity of cards and the evidence behind the advice are not
good enough for what the page says. The reasons are in [13](13_CRITICAL_FINDINGS.md), the direct answers to the
owner's twelve questions in [15](15_FINAL_PRODUCTION_READINESS_VERDICT.md), the order of repair in
[14](14_REMEDIATION_ROADMAP.md).

| | |
| --- | --- |
| Audited commit | `8dd7d1516d9e9607755c1b8e110aff735bf855bc` |
| Branch of the audit | `audit/tcg-market-intelligence-brain` |
| Day of the prices | 2026-12-29; outside sources 2026-12-30 |
| Not audited | The live server, and `ae773e0` (demand by counted sales) and `8c49d68` (ready PSA 10 copies), both merged during the audit |
| Changed in the application | Nothing. This branch adds documents, one dataset and one test file |

## In one page
- **What holds.** An independent rebuild gives the same 7,649 scores and the same profit in 9,477 grading cases. 306
  baskets in four currencies stayed within the budget to the cent. No user sees another's data. The score orders
  English cards better than chance.
- **What fails first.** The market price of older Pokémon cards is often not what copies sell for (3 of 41 agreed
  within 25%). Gold DON!! cards of all characters count as one character and fill 14 of the 20 top places in One
  Piece. Promos of 2026 pass as four years old. All three reach recommendations.
- **What the evidence allows.** Up to 13 weeks, ten top cards lost 11 to 28% after costs. Only the one-year result is
  good, and it holds two to three separate periods. That is not a validated forecast.
- **Grading.** Six cards are listed. All six leave the list if the chance of a 10 is 52% of PSA's rate and not the
  assumed 60%, which nobody has measured.
- **Old data.** After 30 days without prices the page still says "ranked" with today's date and fills a basket.

## Scorecard
| Category | Weight | Score | Points | Main reason |
| --- | ---: | ---: | ---: | --- |
| Market data integrity | 20% | 35 | 7.0 | MD-01, MD-02, TC-02; identity and language are right |
| Mathematical accuracy | 15% | 70 | 10.5 | Arithmetic exact; inputs unbounded, order mostly noise |
| Grading intelligence | 15% | 45 | 6.8 | Formula exact; odds and postage assumed |
| Predictive accuracy | 10% | 35 | 3.5 | Orders cards; no profit shown where it can be tested |
| Recommendation quality | 10% | 30 | 3.0 | TC-01, unstable, wrong products |
| Risk management | 10% | 40 | 4.0 | Withholds jumps; loss rate far too low |
| Agent reliability | 5% | 50 | 2.5 | Survives failures, does not notice old data |
| Security | 5% | 75 | 3.8 | Isolation held; two private findings |
| Software architecture | 5% | 65 | 3.3 | Clean layers; 43 of 66 planted faults pass the tests |
| User experience | 5% | 60 | 3.0 | Careful look, several wrong sentences |
| **Total** | 100% | | **47** | Does not override the open P0 findings |

The scores are the supervisor's judgement from the evidence and no measurement. Ten points either way in any line would
not change the verdict.

## Classification
| Component | Class | Why |
| --- | --- | --- |
| Raw prices, One Piece and Pokémon from 2017 | Conditionally approved | 28 of 32 and 12 of 28 agree; the second needs more evidence (MD-10) |
| Raw prices, Pokémon up to 2016 | Rejected | MD-01 |
| PSA 9 and 10 prices | Requires major remediation | MD-02 under $75; identity of 2,715 links is right |
| Score and ranking | Requires major remediation | TC-01, TC-02, MF-05, MF-06 |
| Ranges of past results, 13 weeks | Conditionally approved | Tested; says "keep the money" |
| Ranges of past results, 26 and 52 weeks | Experimental | PM-03, PM-05 |
| Basket, arithmetic of the budget | Production ready | PO-15, 16, 17 |
| Basket as advice | Rejected | Rests on the three P0 findings, PO-01, MM-06 |
| Grading list | Experimental | GE-01, GE-02 |
| `/worth-grading`, expected benefit | Requires major remediation | GE-04 |
| Fixed explanations | Requires major remediation | AI-02 to AI-06, MF-04 |
| Defence against manipulation | Rejected | MM-06 |
| Monitoring jobs, in the lab | Conditionally approved | Recover from all failures tried; AR-01 open |
| Continuous monitoring on the server | Unverified | AR-30: no access, so not called operational |
| Access control and input checks | Conditionally approved | SA-14 to SA-23 passed; two private findings are open |
| Page | Requires major remediation | UX-01 to UX-09 |
| Record of the page itself | Unverified | First entries are of December 2026 |

## Test evidence
239 checks are in the matrices of the reports: 140 failed, 85 passed, 14 could not be verified. 14 failures are the
same defect seen by a second reviewer. The remaining 126:

| P0 | P1 | P2 | P3 | P4 | Private |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 3 | 10 | 63 | 41 | 7 | 2 |

Really run by the supervisor as well: 115 existing tests of these modules (all passed), the project's own backtest on
a fresh download (same numbers as in its document), the counts behind TC-01, TC-02 and GE-03, and the new
[golden dataset](12_GOLDEN_DATASET_VALIDATION.md) (49 checks pass, 8 known defects are marked).

## Who reviewed
Nine reviewers worked separately, each with an own copy of the application and its database, and did not see each
other's reports: market data, quantitative model, grading economics, prediction, portfolio, card market, manipulation
and security, reliability, interface. The tenth, the supervisor, re-ran the severe findings, settled contradictions
and wrote files 00 and 12 to 15. All ten were AI agents of one model family, also used to build the application.
Shared blind spots are possible, and no outside person has reviewed this.

## How the data flows
```mermaid
flowchart TD
  T[TCGCSV: TCGplayer market price, lowest offer, set date] -->|prices.update, marketplaces/tcgcsv.py| P[(price_products, snapshots)]
  O[OnePrice: raw and graded medians] -->|owned One Piece only| M[(medians)]
  A[Assetra: PSA sales and population] -->|buying/collect.py| G[(market_cards)]
  P -->|intelligence.rank, every 6 hours| R[ranking.py and signals.py]
  R --> S[(market_signals, market_records)]
  S --> V[service.py look]
  M -->|is_above_sales| V
  B[Table typed from a backtest: outlook.py] --> C[appraisal.py]
  V --> C --> K[basket.py]
  G --> J[buying/rules.py judge]
  F[grading/fees.py, usual costs, share of tens] --> J
  K --> I[api.py GET /market-intelligence]
  J --> I
  V --> I
  I --> W[market-view.tsx, opportunity.tsx, reasons.ts]
```
Each step trusts the one before. Nothing after `prices.update` asks how old, how thin or how plausible a price is,
except the limits on the lowest offer, on a rise in 30 days, and on raw sales where they are known.

| Component | Decides | Audited in |
| --- | --- | --- |
| `marketplaces/tcgcsv.py`, `pricing/` | Price, offer, set date | [01](01_MARKET_DATA_INTEGRITY_AUDIT.md), [08](08_AGENT_RELIABILITY_AUDIT.md) |
| `intelligence/signals.py`, `ranking.py` | Score | [02](02_MATHEMATICAL_FORMULA_AUDIT.md), [06](06_MARKET_MANIPULATION_TESTING.md), [16](16_TCG_SPECIFICS.md) |
| `intelligence/outlook.py`, `appraisal.py` | Promised range, cost | [04](04_PREDICTIVE_MODEL_VALIDATION.md), [11](11_BACKTESTING_RESULTS.md) |
| `intelligence/basket.py`, `service.py` | What a budget buys | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| `buying/rules.py`, `grading/` | Buy raw and grade | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| `reasons.ts`, message files | Explanations | [07](07_AI_HALLUCINATION_AUDIT.md), [10](10_UI_AND_UX_AUDIT.md) |
| `system/jobs.py`, `worker/app.py` | Freshness | [08](08_AGENT_RELIABILITY_AUDIT.md), [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |

## Limits of this audit
- 101 of 186 sampled raw cards could be compared with an outside source. For Pokémon that source is mostly European.
- The live server was not opened. Its data, load and alerts are not covered.
- There are no records of single raw sales, no condition of the copies on offer, and no measured chance of a grade.
- 151 weeks of prices hold at most two to three separate years, all in a rising market for English Pokémon.
- The scripts of the reviewers are in [evidence](evidence/README.md). They need the price archive, which must not be
  published here, and some paths fit only the computer of the audit.
