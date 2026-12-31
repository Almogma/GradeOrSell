# Retest of phase 3: what is a raw card worth?

Retest of [05](../05_MARKET_VALUATION_MODEL.md) and of single sales in [04](../04_TRANSACTION_LEVEL_ARCHITECTURE.md) at commit `1105c35`, on
2026-12-31, by the auditor who found the defects. The author of this phase took no part. It is no external validation: both are
models of the same family.

**Verdict: not passed yet.** The rules of a value are sound, and refusing to give a number without sales is right. What feeds them is
not: one odd answer stops the collecting, sales of dearer editions pass as ordinary copies, and nothing in the application uses the
valuation yet. No user sees any of it today, because the source of raw sales is off.

No finding of the audit was called mended by this phase, so the tracker's column stays as it is.

## What was done
**Tests.** The 45 tests of the two new files pass, and the checks of pull request 235 are green. The whole suite was not run here.

**The range.** Counted exactly for 11 sizes from 5 to 80 sales, it holds the middle of the market in 93% to 100% of cases. The
document promises nine of ten.

**One Piece on real numbers**, the 614 ranked cards with OnePrice's medians of the same day:

| Result | Cards |
| --- | ---: |
| A value | 329, of these 103 with medium and 226 with low confidence |
| No sales known | 179 |
| Contradicted by the market price | 68 |
| Too few sales | 38 |

**Planted faults.** 31, of which 18 were noticed: [planted.txt](../evidence/phase-3-retest/planted.txt).

## Findings
### R3-01 One odd answer stops all raw sales for good (P2)
- **Where:** `market_sales/collect.py`, `collect`.
- **Seen:** two cards are wanted, and the answer for the first has another shape. The run ends with `SourceUnavailableError`, and since nothing
  was noted, the next run starts with the same card. After three runs the first card was asked three times and the second one never.
- **Repair:** note the failed card and go on, and give up after a few in a row, as `buying/collect.py` does.

### R3-02 Dearer editions and played copies count as ordinary ones (P2)
- **Where:** `market_sales/checking.py`, `mismatch`, and `pokeinvest.py`, `_transaction`.
- **Seen:** for Charizard 4/102 of Base Set, these titles count without a reason: "1st Edition", "Shadowless", "signed by Arita", "altered art",
  "Heavy play", "Moderate Play", "PL", "EX condition". The first two are other cards at other prices. The rules for titles were made for offers that a person
  looks at before paying.
- **Also:** a condition at TCGplayer that is not in the list, such as "Moderately Played Holofoil", becomes "not stated" and counts. Whether the source
  ever writes this is not known. A condition that is there and not understood should hold the sale back.
- **Repair:** hold back a title that names an edition the printing does not have, and one of these words about its state.

### R3-03 The valuation is not connected, and what gathers its evidence never says that a price is at fault (P2)
- **Where:** `intelligence/evidence.py`, `gather`.
- **Seen:** no code outside the tests calls `valuation()`. The ranking uses only `paid_for`. `Evidence.fault` is never set, so the refusal `price_fault` cannot
  happen: a card whose price was 40 days old got a value of medium confidence. There is no page that shows the evidence.
- **Repair:** `gather` sets the fault, with a test through stored products, before the engines build on it.

### R3-04 Thirteen faults that no test notices (P2)
It is the third phase with this gap. The worst ones:
- Sales that are held back count all the same. The test compares a set, and the sale held back has the price of another one.
- Sales of graded copies count as raw. PSA 9 and 10 sales now go into the same table, so this one filter keeps them out.
- A sale of unknown condition counts as near mint.
- A source that forbids passing its prices on stays on where strangers can register.
- "Try again later" is not obeyed, a sale that the source calls not counted counts, and a web address is not checked.
- The day of a graded sale, a sale in the future, the currency of a median, `moved_on`, the order of `to_confirm`, and a standing price.

### R3-05 Smaller points (P3)
- A median of the first and the corrected print together is kept out by a flag that `count_sales` clears once the median is 30 days old. The median
  itself counts for 45. With a median read 35 days ago the mixed one was used.
- A second source with three or four sales no longer speaks against a price. In One Piece 16 cards that were left out for being
  over 25% away are ranked again. If this is meant, [04](../04_TRANSACTION_LEVEL_ARCHITECTURE.md) should say it.

## What was not checked
- PokeInvest itself. It needs the owner's yes, so nobody was asked, and the shape of its answers is taken from the author's tests.
- How far a value lies from later sales. No single raw sale has been collected yet.
- The change of the check of updates, which now waits longer and does not wait for the disk.
- The repair of R2-06, which was not merged at this commit.

The scripts are in [evidence/phase-3-retest](../evidence/phase-3-retest), as they were run. They need the lab of the audit.
