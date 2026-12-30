# Portfolio optimisation

Code: `modules/intelligence/basket.py`. It chooses whole cards for a budget, or none. It never buys.

## The problem

Maximise the sum of the values of the chosen cards, with one copy of each, under a budget and limits.

```text
value = (usual result + aversion x loss in the worst tenth) x score / 100     in money, after all costs
```

| Limit | Careful | Balanced | Daring |
| --- | --- | --- | --- |
| Lowest score | 90 | 80 | 80 |
| Parts of the score that must be known | 4 | 3 | 3 |
| Weight of a loss | 1 | 0.25 | 0 |
| Of the budget for one card | 15% | 25% | 50% |
| For one market | 60% | 70% | 100% |
| Cards of a character, of a set | 1, 2 | 1, 3 | 2, 4 |

A card up to $55 with shipping is allowed at every budget, or a small budget could buy nothing. A basket has at most 25 cards, since
each is one more to check, keep and sell. The limits are judgements, not results of a search for the best numbers.

## The method

Two greedy orders, by value for each dollar and by value, then adding or swapping one card as long as it helps. A result takes
well under a second. An exact solution by integer programming needs another library and would be exact only about
numbers that are not.

**Not used: mean-variance optimisation.** It needs a covariance of cards. From 151 stale weekly prices for thousands of cards that is
noise, and the optimiser would favour exactly the cards whose prices never move because nobody trades them. Limits per
character, set and market do the same job in a way that can be read.

## One dear card or several cheap ones

$500 for 52 weeks, with import tax, cards with a score of 80 and more:

| Cards | Worst tenth | Middle | Best tenth | Lost money |
| --- | --- | --- | --- | --- |
| 1 | −46% | −8% | +71% | 55% |
| 2 | −22% | +13% | +73% | 35% |
| 5 | +7% | +40% | +84% | 4% |
| 10 | +16% | +43% | +80% | 2% |

Two reasons: chance evens out, and dear cards did worse (and pay import tax above $75). Losing rarely also comes from a
market that rose. These draws share the same few years, so 4% is no probability for the next one.

## Keeping the money

Cards whose usual result is below zero after costs are left out, so for three months the basket is empty, and for six
months only the daring profile buys. What is left of the budget is shown as kept, and nothing is added to fill it up.

The range of a basket adds up all cards as if they did badly, or well, together. That is wider than independent cards would
be and near the truth, because cards of one game move together.
