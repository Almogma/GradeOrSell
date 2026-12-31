# 14. For the independent reviewer

Whoever wrote version 2 does not approve it. This page is for somebody from outside: a person who knows the market or statistics, or
a model of another family. So far one auditor has looked at all phases. It is a model of the same family as the
author, and it says itself that this is no external validation.

## State of the review
| Phase | What | Verdict | Review |
| --- | --- | --- | --- |
| 1 | Who and what a card is | Passed after repairs | [1](reviews/phase-1.md) |
| 2 | Whether a price is sound | Passed after repairs | [2](reviews/phase-2.md), [repairs](reviews/phase-2-repairs.md) |
| 3 | Sales and the value from them | Passed after repairs | [3](reviews/phase-3.md), [repairs](reviews/phase-3-repairs.md) |
| 4 | Four engines and gates | Passed after repairs | [4](reviews/phase-4-engines.md), [last retest](reviews/phase-5-to-8.md) |
| 4 | Lists to buy | Not passed yet. R5-01 to R5-06 are repaired, and the planted faults will be run again | [last retest](reviews/phase-5-to-8.md) |
| 5 | Planted faults of the engines | Passed | [last retest](reviews/phase-5-to-8.md) |
| 6 | Shadow portfolios and laboratory | The numbers are right. Not passed yet, because of missing tests (R5-01), which are written now | [last retest](reviews/phase-5-to-8.md) |
| 7 | New backtest | Passed | [last retest](reviews/phase-5-to-8.md) |
| 8 | Monitoring | Passed, except for the missing tests of R5-01 | [last retest](reviews/phase-5-to-8.md) |

`IS_PAUSED` in `intelligence/service.py` stays on until the reviewer of phase 4 takes it off. The owner decides about `main`.

## What to try to break
Each claim stands with the cheapest way to prove it wrong.

| Claim | How to attack it |
| --- | --- |
| The score can be rebuilt from the [document](../MARKET_SCORING_FORMULAS.md) alone | Write a third version without reading the code or `test_formula_document.py`, and compare on real prices |
| A card that passes the gates really is the card that was sold | Take 50 stored sales, open their links, and look at the picture |
| No card passes without five fitting sales | Feed titles of played, foreign, first edition and fake copies to `market_sales/checking.py` |
| "Below real sales" leaves something after costs | Take ten such cards, find ten real sales of the days after, and count again by hand |
| Grading says "pays" only when it does with careful assumptions | Compare with real submissions: PSA's result, days, fees and the sale |
| A portfolio of the past cannot be changed | Connect with the account of the application and with that of the owner of the tables, and try |
| The laboratory counts no result twice | Give it one card that multiplies, and see how often it comes back in the means |
| The [backtest](10_BACKTESTING_METHODOLOGY.md) sees nothing of the future | Shift one week of prices, or shuffle the later ones. Nothing chosen before may change |
| No attack within reason lifts a card into a list | Start from [12](12_ADVERSARIAL_TEST_RESULTS.md) and buy, offer or invent differently |
| Old, broken or contradicting data takes the advice away | Stop the worker, stop the source, give prices of another currency, and read the page |

## How to run it
```
git clone https://github.com/Almogma/GradeOrSell && cd GradeOrSell
git checkout feature/tcg-intelligence-brain-v2
cd apps/api && uv sync
```
[CONTRIBUTING.md](../../../CONTRIBUTING.md) says how to start the database. Then:

| For | Run |
| --- | --- |
| Rules alone, without a database, in seconds | `pytest --noconftest tests/test_engines.py tests/test_valuation.py tests/test_market_signals.py tests/test_price_integrity.py tests/test_card_identity.py tests/test_formula_document.py` |
| Planted faults | `python scripts/research/plant_faults.py`; add your own to the list |
| Past prices, backtest, past portfolios | The three lines at the end of [10](10_BACKTESTING_METHODOLOGY.md) |
| Attacks on the score | `scripts/research/attacks.py` |
| Real cards with a known answer | `tests/test_golden_dataset.py` and `docs/audits/tcg-market-intelligence-brain/golden` |

Prices of TCGCSV are downloaded one file after another, 8 seconds apart, and are not passed on.

## Where to read
| Question | Code | Document |
| --- | --- | --- |
| Which card is it? | `intelligence/identity.py`, `species.py`, `characters.py` | [02](02_CANONICAL_CARD_IDENTITY.md) |
| Is the price sound? | `intelligence/integrity.py`, `marketplaces/plausible.py` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) |
| What do copies sell for? | `market_sales/`, `intelligence/valuation.py`, `evidence.py` | [05](05_MARKET_VALUATION_MODEL.md) |
| What moves? | `intelligence/heat.py` | [06](06_MARKET_HEAT_INTELLIGENCE.md) |
| What costs less than it brings? | `intelligence/undervalued.py`, `trading.py` | [07](07_UNDERVALUED_CARD_ENGINE.md) |
| What pays to grade? | `intelligence/grading_range.py`, `buying/rules.py` | [08](08_GRADING_ECONOMICS_V2.md) |
| What may be shown? | `intelligence/gates.py`, `registry.py`, `assessment.py` | [11](11_MODEL_GOVERNANCE.md) |
| Was it right? | `intelligence/shadow.py`, `laboratory.py`, `shadow_trading.py` | [09](09_SHADOW_TRADING_ENGINE.md), [10](10_BACKTESTING_METHODOLOGY.md) |
| Does it still work? | `intelligence/watching.py`, `monitoring.py` | [13](13_PRODUCTION_MONITORING.md) |

## What the author doubts most
Start here, it saves time.

1. **The limits are judgements.** Three days, eight weeks, 25%, five sales, 60% of the sales as "too cheap": each has a reason in its
   document, and none was found by a test on unseen data.
2. **Names are read by rules.** A new kind of title or card name can pass for an ordinary one. 206 of 210 new names were read
   rightly in the first retest, so about 2% are not.
3. **No single raw sale has gone through the whole chain in earnest.** Its source is built and off, so everything after it was tested
   with invented sales and a few dozen real ones of two cards.
4. **The chance of a PSA 10 is not measured.** Three assumptions in place of one make the doubt visible. They do not remove it.
5. **Two of the four parts of the score say little** in the new backtest. They stayed, because dropping them now would be choosing
   by the same weeks again.

## What to hand back
A file `reviews/<phase>-<who>.md`: the commit, what was run, each claim with "holds", "does not hold" or "not established", and new
findings with a severity and the way to repeat them. The column "Validated" of the [tracker](01_AUDIT_REMEDIATION_TRACKER.md) belongs to the
reviewer. The author does not write there.
