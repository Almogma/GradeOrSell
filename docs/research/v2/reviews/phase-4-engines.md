# Retest of phase 4: engines, gates and budget

Retest of pull request 250 (story 229) at commit `2d289ee`, on 2026-12-31, by the auditor of the
[original audit](../../../audits/tcg-market-intelligence-brain/00_EXECUTIVE_AUDIT_REPORT.md). The author took no part. It is no external
validation: both are models of the same family. The faults were planted on `story/231-planted-faults` (`0ce1d80`), because the author said
that the tests against them are there.

**Verdict: not passed yet.** The rules are right, and on the real market they gave no advice that is wrong. But half of the faults planted in
the code that feeds the gates go unnoticed (R4-01), and the mode "validated" shows cards that nobody validated (R4-02). The pause stays.

## What holds
- **R3-03 is closed.** `assessment.py` asks `valuation()` for every card, and a page of its own shows the sales behind it.
- **The real market** of 2026-12-29 (2,028 ranked cards, medians of OnePrice, 555 cards with graded sales):

| | Pokémon | One Piece |
| --- | --- | --- |
| Ranked | 1,500 | 528 |
| With a value from sales | 0 | 329 |
| Every gate open | 0 | 50 |
| Leave anything after all costs | 0 | 0 |

  Of 507 cards with known grades 451 lose with every assumption, 56 depend on them, and none pays. The explorer was empty and said why.
  Version 1 filled a basket from the same prices. An empty page is the better answer.
- The gains of the past, the holding periods, the risk levels and the sentences beside a card are gone from the interface, from the texts and
  from the calculation.
- The words of the last retest that still passed for an ordinary copy are held back.

## Findings
| Id | Severity | Finding |
| --- | --- | --- |
| R4-01 | P1 | 38 of 67 planted faults go unnoticed. Four of them change no result, and one more hardly any. The other 33 are described below |
| R4-02 | P2 | With only the grading engine validated, the mode "validated" shows cards of the resale engine, marked experimental, in the list and in the budget. A card without any grades counts as verified for grading, so it passes the filter |
| R4-03 | P2 | Five near mint sales at $100 give a value of $100, also when OnePrice has a median of $45 from 60 sales, or 30 sales of unstated condition lie at $45. No gate closes and no warning appears. Document 11 says that a second source that contradicts closes the risk gate |
| R4-04 | P2 | Five sales of a PSA 10 on one day, all at $1,000, count as a sure price, and grading "pays" with the careful assumptions. For raw cards the same is refused as `one_day`. An unknown growth of tens and an unknown release date raise no caution either (GE-11). On `story/252-readiness` earlier months are compared, but with fewer than five sales in them it still passes |
| R4-05 | P3 | The careful case lowers the 10 and leaves the 9 at its full price. An invented card at $60 with a 10 at $210 and a 9 at $185 "pays" $29 carefully, and loses $65 when a 9 sells like a raw copy. "A 10 falls" means 20%, while our own [sample](../../BUYING_GRADED.md) fell by about 40% in half a year |
| R4-06 | P3 | During the pause the evidence page hides the grading numbers and still says "Grading: High" among the scores, which means "pays" |
| R4-07 | P3 | With a median as its value no offer can ever pass: the low end is 25% below, the costs take the rest, and an offer under 60% is refused. OnePrice is the only source of raw sales that is on, so the list "Below what sales bring" is empty by construction. The page says that hardly any card has a value. It should say that none can appear |
| R4-08 | P4 | "Sales that count" lists all of a year. Only those of 90 days and of one kind of condition are in the value |

### The highest offer that passes, in percent of the value (R4-07)
| Low end below the value | $30 | $50 | $75 | $100 | $200 | $500 | $2,000 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 0% | none | 65 | 72 | 70 | 68 | 71 | 73 |
| 10% | none | none | 64 | 67 | 61 | 64 | 65 |
| 15% | none | none | none | 63 | none | 60 | 62 |
| 25% (every median) | none | none | none | none | none | none | none |

### What no test notices (R4-01)
All lines are in [planted.txt](../evidence/phase-4-retest/planted.txt). The ones that matter the most:

- **`assessment.py`, where facts become warnings.** Nobody notices when a fall, a flood of tens or a mixed print is never reported, when
  odd products or cards without a number pass, when old sales of a 10 count, when the postage is left out of grading, or when the state of one
  engine is read for the other. The gates are tested well, and what reaches them is not.
- **`service.py`.** A card that loses at the low end of its value can enter the budget (`explore: pays`). Both lists can be in the wrong order.
- **`gates.py`.** A fall can stop being serious. A caution about a 10 can open the four other gates for grading.
- **`registry.py`.** An engine can count as validated while the values under it are not.
- **`api.py`.** The low end can show the middle, a cost can stay in dollars, and the pause can show the grading numbers.
- **`grading_range.py`.** The size of a fall, the tax on the way back, the worst case and the range by own results can change.

## What was done
1. All changed code and documents were read.
2. [real_market.py](../evidence/phase-4-retest/real_market.py): the engines on the whole market of one day.
3. [questions.py](../evidence/phase-4-retest/questions.py) and [through_the_interface.py](../evidence/phase-4-retest/through_the_interface.py):
   invented cards that should not pass.
4. [planted_faults.py](../evidence/phase-4-retest/planted_faults.py): 67 faults that the author's own list does not have, each against 555 tests.

The four faults without an effect: the reasons `one_day` (twice) and `contradicted` already close another gate, and an empty explorer in the
mode "validated" is empty before that line. `assess: fault to the value` changes only the reason that is shown.

## What was not checked
- The page in a browser. Its texts and components were read, and `market.spec.ts` ran in the checks of pull request 250.
- Single raw sales from a real source: none is on.
- The lists for buying, the shadow portfolios, the backtest and the monitoring. They come next, once they are merged.
