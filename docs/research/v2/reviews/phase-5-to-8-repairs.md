# Retest of the last repairs

Retest of pull request 267 at commit `717704a`, on 2026-12-31, by the same reviewer as [before](phase-5-to-8.md). It is no external validation: author and
reviewer are models of the same family.

**Verdict: R5-01 to R5-06 are repaired. The lists to buy and the shadow portfolios pass.**
- The reviewer has nothing against version 2 on the live site **with the advice off**. The owner decides.
- **The advice stays off.** `IS_PAUSED` stays, and every engine stays "experimental". This retest is about whether the code does what it says. Whether its
  advice is any good, nobody knows yet.
- The score stays **63 of 100**. The repairs add less than a point. What is missing is data and time, not code.

| Id | Verdict | Checked by |
| --- | --- | --- |
| R5-01 | Repaired | All 68 faults of this round in the author's script are noticed, among them the 17 that were not. 8 new ones in the repaired lines: 7 noticed, see R5-07 |
| R5-02 | Repaired as far as it can be | 10.8% of 1,272 real sales would be called a bargain, 18.3% before. The page and [BUYING.md](../../../BUYING.md) say so themselves |
| R5-03 | Repaired | 11 cards of 345 are held back by the rule of one day, and none of the busiest. A price pushed far above the months before is still not sure |
| R5-04 | Repaired | One rule for the lists, the watches and the engine: without three sales in the months before, no price is sure |
| R5-05 | Repaired | The test fails with the old fault now |
| R5-06 | Repaired | All nine titles are refused. "Magnetic case" and "gem mint" still pass, as they should |

## New
| Id | Severity | Finding |
| --- | --- | --- |
| R5-07 | P4 | No test notices when the counted sales of the 10 are used for the price of the 9. It needs no repair before `main` |

## The author's doubts
- **The limit of 360 sales.** Chance alone puts more than half of ten sales on one day in 5% of cases at 180 sales a quarter, 18% at 270 and 39% at 359. Such
  a card is unsure on some days and sure on others, so a watch comes late and is not lost. Acceptable.
- **Cards that are new to the source are unsure for watches too.** Right: their price is the easiest to make up. The page says that it is not sure enough.
  How many cards this concerns could not be counted, because the sample has no months.

## Not run again
The faults of earlier rounds. The reviewer ran 138 of them on `a9cf6bb`, and the author those that touch the changed files on this commit.

Scripts and output: [evidence](../evidence/phase-5-to-8-repairs).
