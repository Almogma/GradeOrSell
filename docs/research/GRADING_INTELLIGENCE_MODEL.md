# Grading intelligence

The rules exist already for [What to buy](../BUYING.md) and are used again: `modules/buying/rules.py`. A second model would give two
answers to one question. The page takes the cards that fit the budget with all costs, whose price of a 10 is sure and
which pay on average.

```text
paid      = raw price + shipping + import tax + grading fee and postage
result(g) = price(g) x (1 - selling rate) - fixed fee - paid
average   = P(10) result(10) + P(9) result(9) + P(lower) result(lower)
needed    = P(10) at which the average is 0
```

Best, usual and worst case are the results of a 10, a 9 and a lower grade. The page shows all of them, because one copy gets one grade
and never the average.

## The chance of a 10

PSA's population is of copies that somebody found good enough to send. **It is no chance for a copy that is bought
unseen.** P(10) is therefore 60% of PSA's share of tens, a judgement, until 20 of the user's own results replace it. The
page prints the chance that was assumed.

## What the known cards look like

601 cards had been checked on 2026-12-30, 592 of them with at least 30 graded copies.

| | Middle | Range |
| --- | --- | --- |
| Share of tens at PSA | 67% | 25 to 91% in 8 of 10 cards |
| Sales of a PSA 10 in 90 days | 8 | a quarter have 2 or fewer |
| Growth of the number of tens in 30 days | 2% | 45% and more in a tenth of them |
| Price of a 9 against a 10 | 30% | |
| Spread of the newest sales of a 10 | 9% | |

These cards were chosen because a 10 could pay, so they do not stand for all cards. One conclusion holds: a 9 is
worth a third of a 10, so nearly all depends on the chance of a 10.

## Not tested, and said so

No past prices of graded cards exist here before 2026-12-29. Half a year can be read card by card, and it [fell](BUYING_GRADED.md). Whether the
grading list makes money is **not backtested**. It is arithmetic on today's sales. After a year of kept sales it can
be tested.

## Condition by photo

A scan of a photo exists in the application (`modules/inspection`). It can say “inspect this” and does not change a
probability, because nobody measured how its findings relate to grades. The place to connect it is `share_of_rate`
in `Terms`: a chance for one copy instead of the usual one.
