# Predictive analytics

**Decision: the application forecasts no price.** It shows how cards that stood as high in the ranking did in the past,
as a range, and calls it that.

## What was tried

Weekly prices of 151 weeks, trained on the past only, judged on later weeks.

| Method | Horizon | Result |
| --- | --- | --- |
| No change | all | The one to beat |
| Trend goes on, or returns to its mean | 4 weeks | Worse than no change |
| Gradient boosting (LightGBM) | 4 weeks | Error 0.99 of that of no change |
| Median by quantile regression | 4 weeks | 0.93 |
| Ridge and gradient boosting | 13 and 26 weeks | Error 13 to 21% smaller; rank correlation 0.41 to 0.47 |
| The same models, buying at prices one can pay, with costs | 13 weeks | **Lost 23 to 43%** |

The last two lines belong together. A market price is an average of past sales and stands still while the offers have
moved on. A model learns to foresee that it will catch up. That is real and worth nothing: the cheap copy is
gone. [Getmansky, Lo and Makarov](https://www.nber.org/papers/w9571) describe the same illusion in funds. Every
method therefore has to be judged by the price of a copy that is on offer.

These trials were made with exploratory scripts that are not kept in the repository. What is in use can be reproduced
with `scripts/research/backtest.py`.

## Ranges

Ranges meant to hold 80% held 72 to 79% of later results with quantile models. The simple table by market,
horizon and band held 76 to 78% in English Pokémon, 64 to 79% in One Piece and 70 to 78% in Japanese Pokémon. The table
won: it is as honest and anyone can read it. All of them are somewhat too narrow, and the page says that a falling
market is worse than the range. [Conformal quantile regression](https://arxiv.org/abs/1905.03222) could widen them properly once there
are enough periods that do not overlap.

## Bear, base and bull

The worst tenth, the middle and the best tenth of the past take that place, each from the lower half of the history. They
are no scenarios with probabilities for the future.

## When it says nothing

No range is given for a card above $250 or below $20, from a set younger than a year, without an offer near its price, after a jump, or in
another market. There are none for 7 to 30 days: costs are larger than nearly every change.

## When to look again

After twelve monthly records, or when a permitted source gives single sales with dates and conditions. A model has
to beat “no change” **and** make more than the score after costs, on weeks that were not used to choose it.
