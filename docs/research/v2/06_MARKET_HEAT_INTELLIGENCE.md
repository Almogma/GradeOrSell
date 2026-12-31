# 06. What moves in the market

`intelligence/heat.py` describes what prices did. It forecasts nothing, and no result of it opens a gate. In the backtest of
version 1 cards did worse after a jump than cards of the same price, so a hot card is no reason to buy.

## Heat is one number with one meaning
The place of a card's change in 30 days among all cards of its market, 0 to 100. A market is one game in one language.
There is no mixture of price, volume and searches: nobody counts raw sales, and weights between them would be made up.
Equal changes share a place, and the order of the rows does not matter.

## States
The first rule that fits. Changes are of the market price of the price source, which is an estimate.

| State | Rule |
| --- | --- |
| `doubtful` | More than 3 times the price of a month ago, or less than a third. Counted, and on no list |
| `hype` | Over 25% in a month, over 15% in a week, or over 50% in 91 days |
| `falling` | 10% or more down in a month |
| `emerging` | 10% or more up in a month, not down in the last week, and at most 5% up in the two months before |
| `cooling` | 5% or more down in a month, after 10% or more up in the two months before |
| `steady` | Everything else with a price of a month ago |

The limits of `hype` are those at which the ranking withholds a card. The others are judgements that sort a list and decide
about no money. `doubtful` exists because of the first look at real prices: the top of the list was a promo at +59,900%,
which is a wrong price or one odd sale and no hype.

## Characters and markets
A character's change is the middle of all its followed cards, from 5 cards on. One card that triples moves it hardly at all,
and that is tested. A card with two characters speaks for both. The graded sales of a character stand beside it as a
count. Version 1 ordered characters by these counts, and so by which cards had been looked up (LF-11).

## What is missing, and why
| Wanted by the brief | State |
| --- | --- |
| Number of raw sales over time | No free source for all cards. [Single sales](04_TRANSACTION_LEVEL_ARCHITECTURE.md) of some Pokémon cards, once a source is allowed |
| Searches, social networks, news | No source with a licence for it is connected. Nothing is estimated in their place |
| Demand for graded copies | Counted only since June 2026. A test that does not see its own future is possible from summer 2027 |
