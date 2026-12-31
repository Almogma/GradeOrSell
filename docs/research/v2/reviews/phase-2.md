# Retest of phase 2: is the price sound?

Retest of [04](../04_TRANSACTION_LEVEL_ARCHITECTURE.md) and [12](../12_ADVERSARIAL_TEST_RESULTS.md) at commit `9fb9b29`, on
2026-12-31, by the auditor who found the defects. The author of the repair took no part. It is no external validation: both are
models of the same family.

**Verdict: rejected.** The gate for prices works on the real market, and what phase 1 left open is done. But the
repair of AR-16 brings a new and worse defect: the release of an ordinary set can stop all prices of a game for good (R2-01).

| Finding | Verdict | Why |
| --- | --- | --- |
| TC-02, TC-03, TC-04 | validated | Both missing tests are there and notice the faults of the first retest. Persons on trainer cards are one each |
| TC-05, TC-11 | validated | No card is compared with itself, and the whole market is no substitute. 177 of 1,032 English cards now say "not known" |
| MD-01 | validated | As a gate: 4,480 English cards of sets before 2017 are left out. No better price was found for them |
| AR-02, AR-10 | validated | Without a price of a month ago nothing is ranked |
| AR-03, AR-05, AR-07, AR-08, AR-09, AR-11, AR-12, AR-14, AR-17 | validated | Each has a test that notices when the repair is undone |
| AR-04 | validated | The job fails when less than half came. From half on it still "succeeds", and what is missing is left out after 3 days |
| AR-06 | validated | No record from old prices. That each market keeps its own is not tested: R2-02 |
| MF-06, MF-10 | validated | Cards that jumped or stand still are no witnesses |
| MM-02, MM-04, MM-08, MM-09, MM-11 | validated | See the attacks below |
| SA-08 | validated | Update, delete and `TRUNCATE` are refused to the application. A record still goes with its product |
| AR-16, MM-10 | **no** | R2-01 |
| MD-04, MM-01 | not yet | Right on the real market, but nothing guards it: R2-02 |
| MF-03 | not yet | The order of rows changes no score, but no test holds the rounding: R2-03 |
| MF-09 | not yet | The score still rises in 14 of 36 cases: R2-04 |
| AR-01, AR-15, MM-06, MM-07 | partly | As the tracker says |
| MD-03, MM-03 | partly | As the tracker says, and see R2-02 and R2-03 |

## What was done
**All tests.** 1,705 pass. Ruff and mypy are clean.

**The real market again**, through `ranking.refresh` on the audit's database, with a clock that goes on and prices that do not:

| Prices are | Ranked | Left out as stale |
| --- | ---: | ---: |
| of today | 2,106 | 0 |
| 3 days old | 2,112 | 0 |
| 4 days old | 0 | 8,521 |
| 30 days old | 0 | all but those left out for another reason |

Straight through `rank` the numbers are 1,032, 614 and 490. [04](../04_TRANSACTION_LEVEL_ARCHITECTURE.md) says 1,035 for English
Pokémon. The three cards of difference were not looked into.

**One Piece with its second source**, which [04](../04_TRANSACTION_LEVEL_ARCHITECTURE.md) gives as "not run". 435 of the 614 ranked
cards have a median of raw sales at OnePrice. The rule of 25% leaves out 84 of them, all because the price is above the sales, and
4 of the 62 best. 530 stay. So the rule matters, and 179 cards pass without any second source.

**Attacks with a better target.** 20 cards for each market with a score from 60 to 80, and as the other card the most helpful of
eight. How many pass 80:

| Attack | One Piece | English Pokémon | Japanese Pokémon |
| --- | ---: | ---: | ---: |
| Cheapest offer bought, one weekly look | 15% | 10% | 10% |
| And again a week later | 15% | 10% | 20% |
| Best of eight others at three times its price | 10% | 10% | 5% |
| Three cheapest others +24%, held for a month | 10% | 15% | 5% |
| Two weekly looks and three others held | 25% | 25% | 30% |
| Own price -24% | 0% | 15% | 5% |
| Own offer at 51% of the price | 0% | 0% | 0% |

These are higher than the author's 0 to 5%, because the targets stand nearer to 80. With 20 cards each number is rough. One bought
offer lifted a third of the cards before, so the repair holds. A patient buyer with little money still moves one card in four.

**Planted faults.** 50 changes, each undoing a part of the repair, against the tests of that part. 40 were noticed, 10 were not:
[planted.txt](../evidence/phase-2-retest/planted.txt).

## Findings
### R2-01 The release of a set can stop the prices of a whole game for good (P1)
- **Where:** `marketplaces/plausible.py`, `MANY_TIMES`, changed from 5 to 2, and `Comparison.check`, which judges about one set at a time.
- **Seen:** prices before a release are guesses of few sellers, and they fall by half on the day itself. The application's own check
  was run on the source's real files of 10 releases of 2026, each beside the day before. It refuses three:

  | Day | Set | Prices that halved |
  | --- | --- | ---: |
  | 2026-02-20 | EB03 Heroines Edition | 44 of 86 |
  | 2026-07-17 | Pitch Black | 144 of 212 |
  | 2026-09-16 | 30th Celebration | 89 of 152 |

  Two more came near, with 46% and 42%. If a day or two are missing in between, it is more.
- **What follows:** the error ends the whole part, which is all sets of the game. The two Pokémon sets are the first ones that the
  source names, so none of the more than 200 others would have got a price either. The old prices stay as the measure, so the next day is
  refused too. Beside the last accepted week, every later week up to 2026-12-29 is refused: 24 of 24, 15 of 15 and 45 of 45. Only a
  person with `sync-prices --trust` ends it. After 3 days nothing of the game is ranked, and the owner's own cards keep old prices.
- **With the limit of before:** none of these days is refused at 5 times, nor at 3.
- **Repair:** judge the game as a whole and not each set, or leave out sets that are younger than some weeks. Refuse a set and go on with
  the others, instead of ending the part. And let a refusal end by itself, such as when several days in a row agree with each
  other. MM-10 asked for a price in another scale to be noticed. A real currency would give 0.86, 3.7 or 150 times,
  and the first of these no limit can see.
- **Test:** the days above, as shares and not as data: a new set halves, all others stay, and the game still gets its prices.

### R2-02 Facts about a price can get lost on the way without a test noticing (P1)
- **Where:** `intelligence/ranking.py`, `_rank` and `_listing`. It is the same gap as R1-01, one phase later.
- **Seen:** the tests of the reasons and of the page pass when
  - `second=` is left out, or the check of `sold_mixes_prints` (MD-03);
  - `moved_on` is always today (MD-04);
  - `currency` is left out (MM-10);
  - `weekly_lows` is four times the offer of today, which brings MM-01 back as it was;
  - the record of a month asks for any market instead of this one (AR-06).
- **Repair:** one test through `refresh` with stored products, one for each reason, that reads the reason from `market_rankings`.

### R2-03 Three rules of the score have no test (P2)
- **MM-03:** `_held_change` with the price of today instead of the lower one of the last month. The test for MM-03 lets
  the others rise by 29%, which the jump filter catches. The attack was 24%, to stay under it.
- **MF-06:** the mean instead of the middle of the others.
- **MF-03:** the rounding to nine digits.
- The lock that lets one ranking run at a time has none either. It is hard to test and small.

### R2-04 A falling price still lifts a card (P3)
- **Where:** `signals.py`, the parts "offers" and "comparables".
- **Seen:** of 36 cards, 14 score higher at -10% and 7 at -20%, by up to 12 points. The audit
  found all of 40. 13 of the 14 cost less a month or a quarter ago than today.
- **Repair:** say in the tracker that it is partly mended and why that is meant, or hold the price against its highest of the quarter.

### R2-05 Smaller points (P3)
- `usual_low` says that buying the cheapest copy changes nothing before the third week. It does when the offers of the last weeks differ:
  of 11, 12, 13 and 10 the middle is 11, and with 40 for the 10 it is 12. The test uses four equal offers.
- For the first three weeks after an update no card has weekly offers, so the score rests on three parts. The page should say so.
- When a source is switched off and on again on the same day, the ranking stays empty until new prices or the next day, because
  that key already ran. Read in the code, not run.
- "unconfirmed" is the reason for an old set and also for a rarity of that name. `left_out` counts both as one.

## What was not checked
- The live server. Weekly offers there begin with the update, so nobody has seen them on real weeks yet.
- The releases of other games and languages, and Cardmarket's prices, against the limit of R2-01.
- The effect of the new rules on past results: the backtest was not run again. The page in a browser neither.
- Anything of the later phases. The advice on the page stays paused, and this retest does not end that.

The scripts are in [evidence/phase-2-retest](../evidence/phase-2-retest), as they were run. They need the lab of the audit.
