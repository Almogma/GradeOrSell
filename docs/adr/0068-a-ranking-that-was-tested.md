# 0068: A ranking that was tested, and no forecast

Status: accepted, 2026-12-30.

## Context

The owner asked for an engine that says what to buy with a budget, with a score, forecasts and agents, and asked for the
proposed formulas to be tested first. The application has past raw prices, and no past sales, demand or graded prices.

## Decision

- **A score of four equal parts within each market**, chosen because it held in both halves of 151 weeks at prices that a
  buyer can pay. The proposed formula and learning models did not.
- **Past results instead of a forecast**: the range of cards that stood as high, from the weaker half.
- **The backtest runs the code of the application**, so the two cannot drift apart.
- **A basket may be empty.** Nothing is recommended to fill a list.
- **Rules and scheduled work, no language model** in any number.
- **The first ranking of a month is kept** and judged later, on the page.

## Alternatives

- **The proposed weights.** Good in one half, not in the other, and a third of them cannot be tested.
- **A learned model.** It foresees that a stale list price catches up, and loses money at real offers.
- **A paid source.** The owner's decision, and none found gives a licence for this with history.

## Consequences

- Most of the past gain came from a rising market. The page says so.
- Cards above $250, young sets and Japanese One Piece get no answer.
- Changing the score means running the backtest again and raising `METHOD`.

The research is in [docs/research](../research/TCG_MARKET_INTELLIGENCE_BRAIN.md).
