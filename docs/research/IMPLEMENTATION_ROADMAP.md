# Implementation roadmap

## State

| Part | State |
| --- | --- |
| Ranking of English Pokémon, English One Piece and Japanese Pokémon | Ready, tested on past prices |
| Budget from 1 to 1,000,000 with presets, slider and own amount | Ready |
| Basket with three risk profiles and three periods, or keeping the money | Ready. Limits are judgements |
| Best opportunities with reasons, dangers, price line and links | Ready |
| Overview of markets, cards that rose and fell | Ready |
| Buy raw and grade, within the budget | Ready. Arithmetic on today's sales, **not backtested** |
| Monthly records and their results | Ready. First result four weeks after the first ranking |
| Result range | Past results, **no forecast** |
| Emerging cards, early score | Refused: no evidence |
| Forecast of prices | Refused: no evidence |
| Demand: counted sales of graded copies, by card and character | Ready, **shown and not in the score** ([DEMAND.md](DEMAND.md)) |
| Popularity by searches, sales of raw copies | Needs a source |
| Written research reports | Not built, see [AGENT_ARCHITECTURE.md](AGENT_ARCHITECTURE.md) |
| Watchlist and alerts for a ranked card | Not built. Alerts for What to buy exist ([ADR 0061](../adr/0061-an-alert-when-a-card-falls-to-its-price.md)) |
| PSA 10 to buy already graded | Ready: offers below real sales. **No ranking and no forecast** ([BUYING_GRADED.md](BUYING_GRADED.md)) |

No part uses invented data.

## Next

1. **Watch it.** Read the monthly records. If the cards with 90 and more do not beat all others after six months, say so
   on the page. After twelve, change or remove the score.
2. **A watchlist** with an alert when a card falls to a price, or loses its place.
3. **Backtest grading** once graded sales have been kept for a year.
4. **Test demand** in the summer of 2027, with a year of whole months. It has to pass the same test before it counts.
5. **Reprints and releases** as a list with sources that blocks a card.

## How a change is validated

1. Write down the idea before looking.
2. Run `scripts/research/backtest.py`. It has to help in both halves, in at least two markets, after costs, at the price of
   an offer.
3. Add the result to [BACKTESTING_RESULTS.md](BACKTESTING_RESULTS.md), also when it failed.
4. Raise `METHOD` in `signals.py`, so that records of different methods are not mixed up.
