# 08. Grading economics, version 2

```
average = sum(chance of a grade * net resale at this grade) - total cost
```

The sum was right in version 1. Its chance was not known, and the page showed one number as if it were. PSA's rate of tens is of
copies that people chose to send, so it is an upper limit for a copy that is bought unseen.

## Three cases instead of one number
| Case | Chance of a 10 | Comes back without a grade | Price of a 10 |
| --- | --- | --- | --- |
| Careful | 40% of PSA's rate | 5% | Low end of its sales |
| Usual | 60% | 3% | Middle |
| Hopeful | 80% | 1% | High end |

In the careful case a 9 also brings no more than the raw card, because a 9 falls with the 10 and few buyers want one. Before version 3
only the 10 was lowered, and a card could "pay" $29 carefully and lose $65 with cheap nines ([R4-05](reviews/phase-4-engines.md)).

With 20 or more results of the user's own, their share takes the place of 60%, and the other two are one tenth and nine tenths
of what so few results allow. All six numbers of the table are judgements: PSA publishes neither the chance of an unseen copy
nor the share of returns without a grade.

Grading **pays** only when the careful case does, **depends** when only the hopeful one does, and **loses** otherwise. The budget
explorer takes nothing but the first.

## What it is most sensitive to
Beside the three cases stands the usual average with one assumption worse at a time: a 10 brings 40% less, five cards share the
postage instead of twenty, import tax is due on the way back, a 9 sells like a raw copy, and the careful chance. Also the
chance at which nothing is won, next to PSA's rate. The 40% are what a PSA 10 lost in the middle of [our own
sample](../BUYING_GRADED.md) from June to December 2026. It was one half year, and no forecast.

## What each finding of the audit became
| Finding | Now |
| --- | --- |
| GE-01, GE-07 | A range and a verdict by its careful end |
| GE-02 | $5 postage to the buyer in every sale |
| GE-05 | Import tax on the way back is one of the five changes. Whether it is due depends on how the parcel is declared |
| GE-10 | Copies without a grade cost the fee and sell as a card that somebody has refused |
| GE-03 | The question "keep raw or grade" for an owned card is no longer answered here with the purchase price in it |

## Gates
Besides [identity, price, freshness, confidence and risk](11_MODEL_GOVERNANCE.md), the price of a 10 has to be sure: no estimate, no
new set, no flood of tens. When it is not sure stands in [BUYING.md](../../BUYING.md#what-speaks-against-a-price):
the lists, the alerts and this engine have one rule (R5-04). What is not known closes the gate as well: no price of a 10, no release date, or
no growth of the tens (GE-11).
