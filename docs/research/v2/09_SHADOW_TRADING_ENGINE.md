# 9. Shadow portfolios and the laboratory

A strategy is worth nothing until it has been right about days that nobody knew. So every week ten strategies choose cards for
nine budgets, with money that does not exist, and the application writes down what becomes of them. Nothing here can order, pay
or send anything.

**State on 2026-12-31:** built and tested, and run for a few weeks of invented price changes in a scratch database. It has not
run on the live server, so **there is no result of any strategy**. The first one comes 7 days after it is deployed, and three
separate periods of 90 days take nine months.

## A round
Made after the first ranking of a week, from all cards that could be ranked: a sound, fresh price of $20 or more, and somebody
who offers the card. Stored for good:

| What | Where |
| --- | --- |
| Day and time, versions of all calculations, costs of buying and selling, how many cards each gate stopped | `shadow_rounds` |
| Each card that could be bought: identity, market price, cheapest offer, time of the price, link, value from sales, confidence, sales in 90 days, closed gates, heat, score, result of grading | `shadow_candidates` |
| What each strategy and version chose for each budget, the best first, with the cost | `shadow_portfolios` |
| That the prices were looked at after 1, 7, 30, 90, 180 or 365 days, and on which day | `shadow_looks` |
| Price of every candidate on that day, also of those that nobody chose | `shadow_marks` |
| The result of each portfolio, by the version of the rules in `laboratory.py` | `shadow_results` |

The database refuses to change or delete any of these rows, also for the application itself. A card that the price source drops
stays in the record, so losers cannot vanish.

## The strategies

| Name | Chooses | Gates | Means to keep |
| --- | --- | --- | --- |
| Market heat | "Emerging" cards, the strongest rise first | no | 90 days |
| Below real sales | A careful sale leaves something after all costs | yes | 90 days |
| Below real sales, unchecked | The same | no | 90 days |
| Raw to graded | Grading brings something on average | yes | 180 days |
| Raw to graded, unchecked | The same | no | 180 days |
| Long term | A score of 80 or more | no | 365 days |
| Spread out | In turn from heat, below sales and long term; at most 15% in one card and 2 of a set | no | 365 days |
| By chance | Any card, by a seed that is the same everywhere | no | 365 days |
| The whole market | The same part of the money in every card | no | |
| Money kept | Nothing | | |

The last three are what the others have to beat. The gates are tested too: if the checked strategies do no better than the
unchecked ones, the gates are worth nothing. Without a source of single raw sales no card passes the gates today, so the two
checked strategies keep their money, and that is what they are meant to do.

## Buying
1. A card is taken to cost its market price, or its cheapest offer if that is dearer. The cheapest offer alone is mostly a
   played copy.
2. It is bought a day later. If nobody offers it then, or it costs over 5% more, it is not bought.
3. Otherwise the **dearer** price of both days counts, with shipping and import tax. If the cards before it became dearer and
   the money is gone, it is not bought.

## Selling
- **After all costs**: every card is sold on that day at 5% below its market price, less fees and postage. A card without a price
  on that day brings nothing.
- **At market prices** stands beside it and is what nobody can take home.
- A graded card counts what all grades leave together, at the prices of that day, and never before 180 days.
- The budget is always the whole one, so unused money counts as neither gained nor lost.

## What the laboratory shows
For each strategy, version, budget and period: change after costs with the lowest and the highest, change at market prices,
distance to the same money in the whole market (what was kept stays kept there too, or an idle portfolio would shine whenever cards lose), share of rounds that won, share of cards that lost (each a wrong choice), money used, share of
fees, deepest fall between the looks, cards that could not be bought or had no price, sales of the middle card in 90 days, and how
much of a portfolio the next round chooses again. The page shows how many cards the gates turned away.

- **A period that has not passed has no number**, only the day on which the first one comes.
- **Rounds of nearby weeks move together.** Only periods that do not overlap are counted, and below three of them the page says
  that nothing can be concluded.
- A look has to be made within 3 days of its day. A later one would measure something else, so it is never made, and the page
  counts it as missed. When fewer than 80% of the cards have a price that day, the source is late and the look waits.
- **No calibration of forecasts**: there is no forecast to calibrate.

## Another version on the same information
A strategy only sees what a round stored. When its version is raised, the new one chooses for all earlier rounds too, from
what was known then, and its results stand beside those of the old one. It is marked "chosen afterwards", because
its author could have known what came later. Only its own weeks count as proof.

## Limits
- **5% below the market price, 5% for a card that became dearer, a day until buying and 180 days for grading are judgements.** No
  source here says how long a sale takes, so the page shows what a strategy means to keep a card for and no holding time.
- The condition of an offer is unknown, and one copy of a card is always taken to be there if anybody offers one.
- A raw card is measured by the market price. If this price is wrong on both days, so is the result.
- Whether a graded copy gets a 10 is not simulated: all grades count by their chance, which is an assumption
  ([08](08_GRADING_ECONOMICS_V2.md)).
- About 2,100 cards a week and six looks make some 750,000 rows a year.

Code: `intelligence/shadow.py` (what is chosen), `laboratory.py` (what counts), `shadow_trading.py` (the weekly work),
`shadow_report.py` (the page). Tests: `test_shadow.py`, `test_shadow_trading.py`. Decision: [ADR 0077](../../adr/0077-proof-before-advice.md).
