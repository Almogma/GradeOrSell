# Retest of the repairs of phase 2

Retest of pull request 239 at commit `cb9af38`, on 2026-12-31, by the auditor who wrote [phase-2.md](phase-2.md). The author of the
repair took no part. It is no external validation: both are models of the same family.

**Verdict: phase 2 passes, with one condition.** R2-06 below has to be mended before this branch reaches `main`.

| Finding | Verdict | Why |
| --- | --- | --- |
| R2-01 | mended | The three refused release days go through whole, and so do two others with five days missing |
| R2-02 | mended | All six planted faults are noticed now, each by a test that goes through the ranking |
| R2-03 | mended | The three rules have a test each. The lock has none, which is accepted |
| R2-04 | partly | 12 of 36 cards still rise at -10% (before: 14). The tracker says why, and the reason holds |
| R2-05 | mended | All four points |

So AR-16, MM-10, MD-04, MM-01 and MF-03 are validated. MD-03, MM-03 and MF-09 stay partly, as the tracker says.

## What was done
**Real days through the application's own `sync`**, with a database, all sets of the game in the order of the source:

| Game | Last answer | Next answer | Held back |
| --- | --- | --- | ---: |
| Pokémon | 2026-07-16 | 2026-07-17, Pitch Black | 0 sets |
| Pokémon | 2026-09-15 | 2026-09-16, 30th Celebration | 0 |
| One Piece | 2026-02-19 | 2026-02-20, EB03 | 0 |
| Pokémon | 2026-11-05 | 2026-11-11, Delta Reign | 0 |
| One Piece | 2026-08-26 | 2026-09-01, OP17 | 0 |
| One Piece | 2026-08-26 | 2026-08-27, one set at a hundred times its price | that set only |

**Planted faults.** 19, of which 17 are noticed: [planted.txt](../evidence/phase-2-repairs/planted.txt). The two others are the lock
and `bad > good` beside `GIVE_UP`. The second only matters when over 1,000 prices of new sets are refused before the first good one.

**All tests.** The six checks of the pull request are green. They were not run a second time here.

## Finding
### R2-06 After four days without an answer, a wrong set is taken at once (P2)
- **Where:** `pricing/sync.py`, `_was_held_for_days`.
- **Seen:** the three days are counted from the last time the set was seen, and not from the first time it was held back. After an outage
  every set was last seen days ago. One set at a hundred times its price, four days after the last answer, was saved in the first
  sync: "7316 products, 3685 price changes", and nothing about a set held back.
- **Weight:** it needs an outage and a mistake of the source together. Then wrong prices reach the owner's own cards. The ranking leaves the
  set out, because it jumped.
- **Repair:** remember when a set was first held back, or ask that two answers with some days between them agree.
- **Test:** all products last seen four days ago, one set of 21 at a hundred times its price, the rest as before. It has to be held.

## What was not checked
- The backtest, the page in a browser, the live server, and anything of the later phases. The advice on the page stays paused.
