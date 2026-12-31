# 00. Master plan of version 2

The audit gave the first version 47 of 100 and rejected it as a source of advice on what to buy. Version 2 repairs what it
found and rebuilds the parts that cannot be repaired. It is made to draw fewer wrong conclusions, not to recommend more.

| | |
| --- | --- |
| Branch | `feature/tcg-intelligence-brain-v2` |
| Started from | `d861ac18` on `main`, 2026-12-31 |
| Audited commit | `8dd7d15` |
| State of each finding | [01](01_AUDIT_REMEDIATION_TRACKER.md) |
| Work items | [feature 215](https://github.com/Almogma/GradeOrSell/issues/215) and its stories |

Nothing of this branch goes to `main` or to the server before the owner has approved it. Stories are merged into this
branch through pull requests with all checks.

## What changed after the audited commit
None of it has been looked at by the independent reviewer.

| Change | What it adds | Review here |
| --- | --- | --- |
| [205](https://github.com/Almogma/GradeOrSell/pull/205) | How often graded copies sell, by card and character | Phase 0 |
| [206](https://github.com/Almogma/GradeOrSell/pull/206) | Ready PSA 10 copies offered below real sales | Phase 0 |
| [207](https://github.com/Almogma/GradeOrSell/pull/207), [212](https://github.com/Almogma/GradeOrSell/pull/212) | Watchlist and its alerts | Phase 0 |
| [211](https://github.com/Almogma/GradeOrSell/pull/211) | Corrects the language of an offer that moved | Phase 0 |
| [214](https://github.com/Almogma/GradeOrSell/pull/214) | Takes the advice off the page; made by the audit's thread | Its own |

## Order
Each phase ends with a retest by the independent reviewer, who may reject it.

| Phase | Work | Findings |
| --- | --- | --- |
| 0 | No advice that is not validated: basket, lists, past returns, alerts | PO-01, PM-04, PM-05, GE-07 |
| 1 | Who and what a card is: character, date, printing, copies and jumbo; quarantine for what is unclear | TC-01 to TC-04, TC-07, TC-13 |
| 2 | Data integrity: fresh, moving and confirmed prices; providers; a record of single sales | MD, AR |
| 3 | Valuation with a range, or no valuation | MD-01, MD-02, PO-06 |
| 4 | Four engines, each with its own question: heat, undervalued, grading, long-term research | GE, MF, PM |
| 5 | Defence against manipulation, and the planted faults again | MM, SA-01 |
| 6 | Shadow portfolios and the laboratory that measures them | PM, PO |
| 7 | The backtest again, on repaired data | PM |
| 8 | Monitoring, pages, model registry, package for the reviewer | AR, UX, SA |

## Rules that hold everywhere
1. A card is shown in a validated list only if its identity, price, freshness, evidence and risk all pass. A gate that
   cannot be answered counts as failed, with the reason.
2. A sale, an offer, an estimate and a provider's value are different kinds of number and never mixed.
3. Opportunity and confidence are two numbers. No weight is made up: it comes from a test, or the parts stay separate.
4. A list is as long as the evidence. Empty is an answer.
5. Records of the past are never changed, also not by the owner of the database account that the application uses.
6. Whoever writes a repair does not validate it.

## What this branch cannot settle
| Missing | What it takes |
| --- | --- |
| A second price for raw Pokémon cards up to 2016 | A new source, with the owner's yes. See [the providers](../DATA_SOURCES_AND_RELIABILITY.md) |
| Single raw sales with their condition | A licensed source, such as eBay's sold items |
| The true chance of a PSA 10 | The owner's own results, from about 20 cards on |
| Proof of a year | A year. The shadow portfolios start to collect it |
| Proof of running day and night | 30 days of logs from the server, after a deployment |
