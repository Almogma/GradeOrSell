# 17. Audit of what was added later

The first audit read the application at commit `8dd7d15`. This one covers what came after it: demand (#205), ready
PSA 10 (#206) and the watchlist (#207), with their repairs #211 and #212, and the texts of all alerts. It was done on
2026-12-31 on commit `d861ac1`, by the same auditor, who wrote none of these parts. Documents 00 to 16 are unchanged.

## Verdict
| Part | Verdict | Why |
| --- | --- | --- |
| Ready PSA 10 | **Rejected below $75**, conditional above | LF-01: below $75 our "usual" price is a median of 24% above a second source |
| Demand | Conditional | The counting is right. Three sentences say more than the counts can carry |
| Watchlist | Conditional | It keeps its promise to tell once. A raw price can be told as fallen when it rose |
| Alerts to buy | **Rejected while the advice is paused** | LF-02: they rest on the findings for which the page was paused |

No P0 was found, two P1, nine P2 and five P3. This is no external validation: the auditor is a model of the same
family as the author.

## P1
### LF-01 Below $75 a fair price is shown as a bargain
- **Where:** `buying/ready.py` `bargain_of`, with `rules.py` `careful_price`. The cause is MD-02: the source has hardly any
  sale just below $50, so the median of what is left is too high, and it still counts as sure.
- **Expected:** an offer at the price that a second source gives is no bargain.
- **Seen:** the PSA 10 prices of the golden market sample that OnePrice also has. An offer at exactly OnePrice's price
  would be listed as cheap, at the default costs:

| Our price | Cards | Ours against OnePrice, median | Listed as cheap | OnePrice below 60% of ours |
| --- | ---: | ---: | ---: | ---: |
| under $75 | 61 | 1.24 | 25 | 13 |
| $75 to $150 | 25 | 0.98 | 2 | 0 |
| from $150 | 34 | 0.96 | 0 | 1 |

- **Limit:** the sample does not say for which of these cards our price is "sure", and unsure ones are not listed.
  OnePrice is no proof either. But the error appears only where sales are missing.
- **Repair:** list nothing whose usual price is under $75, until a second source agrees.
- **Retest:** run `a_censor.py`; under $75 no card may be listed.

### LF-02 Alerts and lists still advise to buy while the advice is paused
- **Where:** `notifications/service.py` `_buy_alerts`, `messaging/texts.py` `buy`, the page "What to buy", and the list of
  ready PSA 10. The pause of #213 covers the basket and the opportunities only.
- **Seen, by reading:** the alert says "{card} fell to your price to buy … pay {most} at most". Its raw price is the market
  price of MD-01, its PSA 10 price can be the one of MD-02, and its average uses the assumed 60% of GE-01. None of the three
  is said in the message. `dropped` asks only that `caution` is empty, and no caution exists for them.
- **Repair:** pause these too, or let them pass the same checks as the ranking will.
- **Retest:** with the pause on, no alert of the kind `buy` is made.

## P2
| Id | Finding | Where | Evidence | Repair |
| --- | --- | --- | --- | --- |
| LF-03 | "At least 10% cheaper than others paid" is untrue around the tax limit. With a usual price of $56, an offer of $55 is shown as 16% cheaper, because only one of the two is taxed | `ready.py` `bargain_of`, text `readyNote` | `a_rest.py`, part 1 | Ask for 10% in the price itself too |
| LF-04 | Six sales at a false price make it "sure". Only the newest ten sales are kept: for 60 of 345 sure cards they are of one week. True price $100, six sales at $200: an offer of $125 is shown as 34% cheaper, without a warning | `careful_price`, `facts.py` | `a_rest.py`, part 2 | Compare with the monthly values, which are stored already; warn when they differ |
| LF-05 | Titles that deny the grade pass as fitting: "PSA 10 candidate raw", "not PSA 10", "case only", "label only", "mystery pack", "facsimile". 22 of 22 invented ones | `titles.py` `doubts_of` with `is_ten` | `a_rest.py`, last part | Leave out such words. The source's own grade is the only guard now |
| LF-06 | "Cheap" is ordinary. Of 1,981 past sales, each judged by the sales before it, 396 (20%) would have been listed | `LEAST_SAVING` | `a_ready.py` | Say how often a sale is that low, or compare with the lowest fifth of sales |
| LF-07 | An alert says that a raw price fell when it rose. At 1.15 times the sales, the price in use changes from the market to the sales. Market $114 to $116 with sales at $100: "fell to 105, it is now 100". Targets of owned cards use the same value | `pricing/models.py` `value`, `watchlist/service.py` `_raw` | `test_watch_probe.py` | Keep one kind of price for each watch, and say which one |
| LF-08 | A PSA 10 alert often comes without any change. Sales drawn again from a card's own ten sales reach -10% within 30 days in 23% of runs, -15% in 11%, -20% in 5%. The watch is then used up. Three low sales are enough | `watchlist/service.py` `_ten` | `a_rest.py`, 268 cards, 5,360 runs | Two looks in a row, or the median of all ten |
| LF-09 | A raw price counts as sure when the source was asked lately, however old the price is (MD-04) or wrong (MD-01). Two dialogs write `is_sure: true` themselves | `_raw`; `ready-tens.tsx`, `opportunity.tsx` | By reading | Use the checks of the repaired ranking |
| LF-10 | "No copy with a PSA 9 or 10 sold in 90 days" is not known. It is said of 39 of 156 cards with a PSA 10 estimate of $50 to $75, and of 2 of 169 from $150. Part of that is real; the gap of MD-02 is in it | text `wanted_hardly` | 555 cards of the lab | "The source knows of no sale" |
| LF-11 | "Whose graded cards sell the most" orders characters by which cards were looked up. For 21 of 28 one single card has more than half of the sales. Names follow TC-03 | `characters.py` `followings` | `a_demand.py` | Order by the middle card, or say that the list is of looked-up cards |

## P3
| Id | Finding | Repair |
| --- | --- | --- |
| LF-12 | The change of a character has no measure of chance. With the same true demand and 20 sales before, 52% of the changes are 20% or more; with 80 it is 21%. A new card alone made +143% in a test | From 80 sales on, and only cards that were there in both periods |
| LF-13 | The two counts of a card stand there without the market. For 40 famous cards together they fell 25% (3,711 to 2,784), so nearly any card seems to lose demand | Add the change of the whole game |
| LF-14 | A price that is there already when the watch is set is told as "fell to". | Say so in the dialog |
| LF-15 | "It is now" can rest on old sales: for 8 of 345 sure cards the newest is over 30 days old, for one over 60 | Show the day of the newest sale |
| LF-16 | "That starts once you watch it, and can take a few hours" is also said of cards that the source does not know or that cannot be matched. They wait for ever (by reading) | Say when the card was looked for and not found |

## What held
- Demand is in no score, and an unknown demand stays unknown instead of zero. No sentence forecasts a price.
- Asking prices are never counted as sales. An unsure PSA 10 price lists nothing and tells nothing.
- An offer below 60% of the sales, or below a raw copy, is left out. Another grade, company, language or version in the
  title is refused.
- The watchlist is private to its workspace, tells once, and survives eight presses at the same moment (#212).
- The 56 tests of the three parts pass. None of them covers a finding above.

## What was not checked
- Live offers: no request was made to the source, so nobody knows how often LF-05 happens.
- LF-07 on real cards: the copy of the market in the lab has no raw sales to compare with.
- The pages were read as code, not opened. The Hebrew texts were not compared one by one.
- The sales are of December 2026 and of 555 cards that the ranking chose. They are no random sample.

## Evidence
The scripts are in [evidence/later_features](evidence/later_features). They hold no sales data.
`test_watch_probe.py` runs from `apps/api/tests`; the others need the lab of the first audit.
