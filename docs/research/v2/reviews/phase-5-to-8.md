# Last retest: repairs of the engines, lists to buy, shadow portfolios, backtest, monitoring

Retest of commit `a9cf6bb` (pull requests 253 to 259 and 263), on 2026-12-31, by the auditor of the
[original audit](../../../audits/tcg-market-intelligence-brain/00_EXECUTIVE_AUDIT_REPORT.md). The author took no part. It is no external
validation: both are models of the same family.

**Verdict.**
- **Phase 4 (engines) passes.** All eight findings are repaired.
- **The backtest and the monitoring pass.**
- **The shadow portfolios and the lists to buy do not pass yet:** R5-01 to R5-03. Each is a small repair. They have to be done
  before the branch goes to `main`, because R5-01 is about records that can never be corrected, and R5-03 would silence alerts that work today.
- **The advice stays off.** `IS_PAUSED` stays, and every engine stays "experimental". Nothing here shows that any of them earns money. In the
  backtest the cards of the score lost over three and six months. The English ones won over a year, but in only two periods that do not overlap, which proves nothing.
- **Score: 63 of 100**, against 47 for version 1. The sum hides the point that matters: no advice of it has ever been tested.

## What holds
- **Every older fault is noticed now.** The 84 of the engines (38 of 67 went unnoticed in the [last retest](phase-4-engines.md)), and the 54 of the original audit and of the architecture whose rule still exists.
- **The backtest is right.** From prices that the reviewer had downloaded alone, sections 1 to 6 came out the same to the last digit. The money
  was then counted again with [own code](../evidence/phase-5-to-8-retest/one_cell_of_the_backtest.py), from the files and without the author's functions:

| Ten cards by the score, 13 weeks | Days | Author | Reviewer |
| --- | ---: | ---: | ---: |
| Pokémon, English | 124 | -29.2% | -29.2% |
| One Piece, English | 90 | -27.2% | -27.2% |

- **The laboratory counts right.** One round with 2,028 real cards, looked at after 1, 7 and 30 days with invented prices, 40 cards gone: 144
  results were worked out again by own code, and none differs. A second run adds nothing. The role of the application can neither change nor
  delete a record, empty the table, or switch off the rule.
- **The real market.** 2,028 ranked cards: nothing passes the gates. Of 507 cards with known grades 453 lose with every assumption, 54 depend on
  them, and none pays.
- **The monitoring says what is broken.** Faults on ranked cards, lost rankings, half of the signals gone and prices from the future were each
  counted. When nearly every price came from the future, all three markets were called unusual.
- **The pages.** Read in a browser with the real market: the market, the data health, the shadow portfolios and one card. No error, and no text
  that promises a gain. The withdrawn advice says why it is gone.
- **The two private findings are repaired.** Both were attacked in an own copy, and neither works any more.

## Findings
| Id | Severity | Finding | Repair |
| --- | --- | --- | --- |
| R5-01 | P2 | 17 of 62 new planted faults go unnoticed. Four of them would write wrong numbers into records that nobody can correct later | A test for each line below |
| R5-02 | P2 | LF-06 is not mended: 18% of ordinary sales would still be called a bargain. The new rule only brought it down from 22%. [BUYING.md](../../../BUYING.md) says that it ended this | Say beside each offer how many of the last sales were as low, or take none as low instead of a fifth (11%). Correct the text |
| R5-03 | P2 | "More than half on one day is not sure" (R4-04) hits the busiest cards for good. The source names ten sales, and of a card with 400 to 1,500 sales a quarter these are of one or two days. 20 of 507 cards in the sample, among them Mega Charizard X ex with 1,494 sales. A watch on a PSA 10 of such a card never goes off, and nothing says so | The counted sales of the quarter are stored. Where they make ten sales in two days normal, the rule says nothing about one seller |
| R5-04 | P3 | A price of a 10 with fewer than three sales in the months before is sure for the lists and the watches, while it closes the gate of the engine. Six invented sales of ten then make a sure price of $200 for a card worth $100. New cards are the ones without a past | The same rule in both places, or a warning beside the offer |
| R5-05 | P3 | The test named for the targets in LF-07 proves nothing. The price of the sales it sets is gone before it is looked at, so it passes with the old fault. The repair itself works | Set the sales after the new price |
| R5-06 | P4 | Titles that still pass as a PSA 10: "read description", "(OC)", "pre-order", "slab guard for", "break spot", "art print", "tribute", "magnet", "AI art" | Most are invented. "OC" is a real qualifier of PSA, so start with it |

### What no test notices (R5-01)
| Where | What can break |
| --- | --- |
| **Records of the shadow portfolios** | A price that a second source contradicts is believed. A graded card counts as its gain, not as what it leaves. The margin is taken from the middle of the value, not from its low end. Chance draws with the same seed every week |
| Shadow portfolios | "Spread out" uses the usual limits, not its own. Cards of any round are asked about first |
| The page of them | The cards are shown before their seven days are over, so somebody can take them for advice. The mildest fall is shown as the deepest. Results by older rules are mixed in |
| Monitoring | Silent prices are late after 20 days, not 2. Two high cards are enough to call a ranking unusual. The odd cards stand in the wrong order |
| Lists and watches | Half of the sales may be as low as a "bargain", not a fifth. The price of a watched PSA 10 is not converted to the user's currency. A target goes by the sales (R5-05). `/worth-grading` takes PSA's full rate of tens (the rule is tested, its use on the page is not) |
| Backtest | The sale is a week early |

Three of them change little: the seed, the order of the odd cards and the cards asked about first.

## How often an ordinary sale looks like a bargain (R5-02)
1,224 real sales of a PSA 10 with a sure price from $75, each judged by the application's own function with the sales before it.

| At most so many of the last sales as low | Called a bargain |
| --- | ---: |
| No such rule | 22.5% |
| A fifth, as now | 18.3% |
| None | 10.9% |

There are at most nine sales before each here, against ten in use, and prices fell in these months, which makes later sales look cheap.

## The author's doubts
1. *Busy cards and one day.* Justified, see R5-03.
2. *A 10 without a past closes the gate and is sure for the lists.* Justified, see R5-04.
3. *Near mint against unstated condition refuses some right values.* True and acceptable. A refusal costs nothing, a wrong value does.
4. *The fall of 40% comes from half a year of a small sample.* True. It is a careful assumption and is called one.

## Known limits, not findings
- When fewer than 80% of the cards have a price for three days, a look is never made. The page counts these as missed. If prices vanish *because* the
  market broke down, the worst weeks are missing from the record. Read the count of missed looks before any mean.
- After a day with fewer than 20 high cards the unusual ranking has nothing to compare with.
- By chance alone, a watch at 10% below still goes off within 30 days in 4.6% of cases (23% before), counted again on 248 cards.

## Score
By the weights of the audit. Judgements, and five points either way are possible.

| Category | Weight | Version 1 | Author on version 2 | **Reviewer on version 2** | Why |
| --- | ---: | ---: | ---: | ---: | --- |
| Market data integrity | 20% | 35 | 60 | **55** | Doubtful prices are out. Still not one single raw sale, and PSA prices under $75 cannot be used |
| Mathematical accuracy | 15% | 70 | 85 | **88** | Values, ranges, results and the backtest were each counted again and agree |
| Grading intelligence | 15% | 45 | 60 | **58** | Honest about its assumptions. The chance of a 10 is still not measured |
| Predictive accuracy | 10% | 35 | 45 | **45** | A sound backtest. It shows losses up to half a year, and too few periods beyond |
| Recommendation quality | 10% | 30 | 50 | **45** | It abstains, and says why. The one list that is left calls ordinary prices cheap (R5-02) |
| Risk management | 10% | 40 | 65 | **62** | Gates and warnings work. Reprints and bans are not seen |
| Agent reliability | 5% | 50 | 70 | **65** | Notices what fails. Never ran on a server |
| Security | 5% | 75 | 80 | **85** | Both private findings are repaired |
| Software architecture | 5% | 65 | 80 | **76** | Clear parts. New code again came with holes in its tests |
| User experience | 5% | 60 | 70 | **72** | Each number has its evidence and its day |
| **Total** | 100% | **47** | **65** | **63** | |

## The acceptance gates of the audit
| Gate | Verdict |
| --- | --- |
| All P0 resolved | Met |
| All P1 that affect reliability resolved | Met for advice that is off. MD-02 (cheap PSA prices) stays partly open and is shut out by the limit of $75 |
| Critical calculations match independent results | Met |
| Budget holds in every test | Met |
| Recommendations trace back to trustworthy evidence | Not established: there is no single raw sale yet |
| Forecasts validated or clearly disabled | Met: disabled |
| Confidence and uncertainty shown correctly | Met |
| Old or thin data triggers safeguards | Met |
| Required regression tests pass | Not met until R5-01 is done |
| Critical security findings resolved | Met |
| Operation proven by the deployment | Not met: never deployed |

## What may happen next
1. The author repairs R5-01 to R5-03. The reviewer runs the planted faults again and does nothing else.
2. After that the reviewer has nothing against version 2 on the live site **with the advice off**. It mends defects of pages that are live now. The owner decides.
3. The advice needs three things that no code can bring: single raw sales, 90 days of shadow portfolios, and a look by a person who knows
   the market or by a model of another family ([14](../14_INDEPENDENT_VALIDATION.md)).

## What was done
All scripts and their output are in [evidence](../evidence/phase-5-to-8-retest). The planted faults are in
[planted_faults.py](../evidence/phase-5-to-8-retest/planted_faults.py) (55) and
[planted_in_the_backtest.py](../evidence/phase-5-to-8-retest/planted_in_the_backtest.py) (6). One more was planted by hand into `worth_list.py`.

Not checked: section 7 of the backtest (against version 1), the pages on a phone and in Hebrew, and anything on the live server.
