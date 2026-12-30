# Buying a ready PSA 10

Researched in December 2026. The question was which cards to buy that have their PSA 10 already, instead of buying raw and grading.

## In short

1. **No ranking is possible yet.** A test like that of the [raw ranking](BACKTESTING_RESULTS.md) needs years of prices. Sales of a PSA 10
   are counted fully since June 2026, so there are two quarters.
2. **In these two quarters most prices of a PSA 10 fell, and by a lot.** Who bought at the usual price in June had lost about
   40% on the middle card in December, before any costs.
3. **What can be checked is whether a copy is cheap today**, against completed sales. That is what the page shows
   ([rules](../BUYING.md#buying-one-that-has-its-psa-10)).

## What became of the price of a PSA 10

252 printings were drawn at random from the sets of English and Japanese One Piece and Pokémon at Assetra. Each value rests on at least
three sales in the six weeks before the day, and was at least $30 at the start. Made with `scripts/research/held_tens.py` on
2026-12-30. The data is not in the repository.

| Cards | From | To | Counted | Middle | Half of them between | Fell |
| --- | --- | --- | --- | --- | --- | --- |
| All | 24 June | 23 September | 123 | -24% | -42% and -6% | 81% |
| All | 23 September | 23 December | 95 | -19% | -31% and -2% | 79% |
| All | 24 June | 23 December | 103 | **-40%** | -52% and -23% | 92% |
| One Piece | 24 June | 23 December | 67 | -48% | -59% and -39% | 100% |
| Pokémon | 24 June | 23 December | 36 | -23% | -34% and -4% | 78% |

What this does not say:

- **It is one half year.** It says that prices of a 10 can fall this much, and not that they go on falling.
- Only cards that sold at both dates are in it, and only from $30 up at the start. A price that was high by chance is counted
  there more often than one that was low by chance, so the true fall is somewhat smaller.
- The values are those of the source, which follow the newest sales. The sample draws printings, not money: dear and old cards
  are few in it.
- 36 cards of Pokémon are few.

## What follows

| For | Consequence |
| --- | --- |
| A ready 10 | Offers are compared with the lower one of the median of 90 days and of the newest five sales, so that a falling price counts as it is now. A warning stands beside those that fall |
| Buying raw to grade | The same risk, and it lasts the months until the card is back. The page “What to buy” says so. Its arithmetic takes today's price and forecasts nothing |
| The score | Nothing. The sales of a 10 stay out of it |

## Is buying raw and grading cheaper?

Each opportunity shows both ways: what a ready 10 may cost at most, and what a 10 costs on average when raw copies are graded until one gets
it and the others are sold again. The second number rests on the assumed chance of a 10
([grading intelligence](GRADING_INTELLIGENCE_MODEL.md)).

Selling costs, shipping and tax take about a third of a ready copy that is bought and sold at the same price. So a copy 10% below the sales is
a good buy for a collector and mostly a loss for somebody who sells it at once. The page shows that loss beside each offer.

## Next

With a year of whole months, in the summer of 2027, the rules of
[how a change is validated](IMPLEMENTATION_ROADMAP.md#how-a-change-is-validated) can be used on these prices.
