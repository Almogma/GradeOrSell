# Retest of the repairs of phase 3

Retest of pull requests 243 and 247 at commit `f341951`, on 2026-12-31, by the auditor who wrote [phase-3.md](phase-3.md). The author of
the repairs took no part. It is no external validation: both are models of the same family.

**Verdict: phase 3 passes, and the condition of phase 2 is met.** This holds for that commit. The engines still have to show that they use the
valuation.

| Finding | Verdict | Why |
| --- | --- | --- |
| R2-06 | mended | On the real file of One Piece, one set at a hundred times its price is held back after four days without an answer too |
| R3-01 | mended | The odd card waits a day, and the next one is asked in the same run |
| R3-02 | mended | All eight titles of the last retest are held back now, and so is a condition in unknown words |
| R3-03 | partly | A price of 40 days ago gives no value now. Nothing calls `valuation()` yet: that is story 229, and will be retested there |
| R3-04 | mended | All 13 faults that nobody noticed are noticed |
| R3-05 | mended | A mixed median never counts, and three or four sales can deny a price |

AR-16 and MM-10 are validated without a reservation.

## What was done
**Planted faults.** 43: the 31 of the last retest and 12 new ones in the repairs. All 43 were noticed:
[planted.txt](../evidence/phase-3-repairs/planted.txt). It is the first phase without a gap.

**The scenarios of the last retest**, run again unchanged, and 21 more titles.

## Smaller point (P4)
Some words still pass for an ordinary copy: "EX", "EX-NM", "Good", "inked", "used", "1. Edition", "no shadow", "4th print UK". The middle of
at least five sales carries a few of them. Worth another look once real titles have been collected.

## What was not checked
- The whole suite here: it runs in the checks of pull request 247, and two of its six were still running.
- PokeInvest itself, which stays off until the owner agrees.
