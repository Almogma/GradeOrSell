# 14. Remediation roadmap

Nothing here is done. The original findings stay as they are. Each step is an own story and pull request, and is
retested by the check in the last column, by someone who did not write the repair.

## Step 0: stop the harm
No repair, only honesty. Needs the owner's yes, because features disappear.

| Do | Because |
| --- | --- |
| Turn off "What the budget buys" and "Best opportunities", with a short reason on the page | TC-01, TC-02, MD-01 |
| Turn off "Daring" for 6 months | PO-01 |
| Remove the "Lost money" column and the One Piece ranges | PM-04, PM-05 |
| Mark the grading lists as an experiment, with the result at 40% beside that at 60% | GE-01, GE-02, MD-02 |

The list of cards that rose or fell and the owner's record of the ranking can stay.

## Step 1: right cards at right prices (all P0)
| Order | Work | Findings | Retest |
| ---: | --- | --- | --- |
| 1 | Character from the brackets for DON!! cards; owners, tag teams, forms, `Lv.X` | TC-01, TC-03, TC-04, TC-13 | Golden: Magellan. A list of 200 names judged by hand |
| 2 | Release date from the first price for groups that collect promos | TC-02 | Golden: Bonney, judge promo |
| 3 | Leave out tournament deck copies, jumbo cards and the like | TC-07 | Golden: Jirachi, Shaymin |
| 4 | A second source before a card up to 2016 can be recommended; else "not confirmed" | MD-01, MD-03 | Golden: Lugia, Lucario. A new random sample of 60 cards |
| 5 | Refuse prices older than 3 days, show their day, an alert for each market | AR-01, AR-02, AR-03, AR-08, AR-09 | Source off for 30 days in the lab: no basket |
| 6 | Mark or leave out a price that has not moved for 8 weeks | MD-04, MF-10 | Golden: Slugma |

Then run the backtest again and raise `METHOD`, because the score changes.

## Step 2: honest money (P1)
| Order | Work | Findings | Retest |
| ---: | --- | --- | --- |
| 7 | Postage to the buyer, batch size and PSA's postage in the usual costs | GE-02, GE-05 | `evidence/grading/oracle.py` with the new inputs |
| 8 | Chance of a 10 as a range; a card is listed only if it pays at the lower end; the same share on `/worth-grading` | GE-01, GE-04, GE-07, GE-08 | At 45% today's list is empty |
| 9 | Prices of cheap graded cards as an upper limit | MD-02 | Compare 30 cards under $75 with a second source |
| 10 | A least gain and a sale under the market in `is_worth` | PO-01, PO-05, PO-06 | $1,000 for 6 months keeps the money |
| 11 | Ranges from all weeks, by price class, with the number of periods; no range while the market is outside it | PM-03, PM-04, PM-05, PM-08, MF-07, MF-08 | Independent backtest, coverage by quarter |
| 12 | Limits on single changes, median of several weekly offers, a warning after an old jump | MM-01 to MM-07, MF-06 | The attacks of report 06 again |

## Step 3: keep it right (P2)
| Order | Work | Findings |
| ---: | --- | --- |
| 13 | Tests for the 43 planted faults that nobody noticed, first the budget sum and the fees | SA-01 |
| 14 | Correct sentences: a falling character, "few cheap copies", "in 8 of 10", why money is kept, import tax in shekels | MF-04, AI-02 to AI-06, UX-02 to UX-09, SA-03, PO-02, PO-04 |
| 15 | Order of the jobs, damaged archives, truncated answers, alerts when the ranking fails | AR-04 to AR-07, AR-10, AR-11 |
| 16 | A list, kept by hand, of reprints and bans | TC-08, TC-09, MM-11 |
| 17 | Damp the ranking, or show groups and no exact order | MF-05 |
| 18 | One file for constants and evidence, written by the backtest | SA-10, SA-05 |
| - | The two private findings: early, and independent of the rest | SA-12, SA-13 |

P3 and P4 findings are in [13](13_CRITICAL_FINDINGS.md) and can wait.

## What no code can repair
| Missing | How it could come |
| --- | --- |
| Separate years of prices | Time. The monthly record that the page keeps is the only untouched test; a first look makes sense in summer 2027 |
| The true chance of a 10 | The owner's own PSA results, from 20 cards on |
| Single raw sales with their condition | A source with a licence, such as eBay's sold items |
| Proof that the server monitors day and night | Four weeks of job records from the server |
| Advice for a falling market | A falling market in the data: English Pokémon fell in 1 of 107 weeks |

## When the page may advise again
After steps 0 to 2, a new audit of these parts by other reviewers, and all marks for known defects gone from
`test_golden_dataset.py`. Even then the one-year result stays an experiment until new periods exist.
