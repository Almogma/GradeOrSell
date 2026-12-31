# 0073: A price has to be sound before anything is concluded from it

Status: accepted, 2026-12-31, for version 2 of the market intelligence. Changes [0068](0068-a-ranking-that-was-tested.md).

## Context

The [audit](../audits/tcg-market-intelligence-brain/13_CRITICAL_FINDINGS.md) found that the ranking took every price as
true: prices of 30 days ago (AR-01), prices that had not moved for half a year (MD-04), and near mint prices of old
Pokémon cards that sell for a third of it (MD-01). One bought offer lifted a third of the cards over the limit (MM-01).

## Decision

- **A card is left out until its price is sound**, and the reason is counted. The checks are in
  `intelligence/integrity.py`: seen within 3 days, in dollars, moved within 8 weeks, a price of a month ago, and
  for sets before 2017 a second source within 25%. What cannot be answered counts as failed.
- **A price without a market is no witness either.** Stale and standing prices, and cards that just jumped, do not
  speak for the others of their character or their kind.
- **Middles instead of means**, and at least five other cards. One wrong price moves nothing.
- **Offers are remembered.** The part “offers” uses the lower middle of the first looks of four weeks, so one buyer
  cannot change it before the third week. Below half of the price an offer says nothing.
- **Records cannot be changed.** A trigger in the database refuses it, also to the application.
- The ranking runs when prices came, not at fixed hours, and an outage of one game is told as such.

## Consequences

- On 2026-12-29 it ranked 2,139 cards instead of 7,161. 4,532 English and 783 Japanese Pokémon cards wait for a second
  source, which needs the owner's yes ([providers](../research/v2/03_DATA_PROVIDER_EVALUATION.md)).
- A new server knows no weekly offers for two weeks. That part is unknown until then.
- The numbers are choices with a reason, not results of a fit. What they do is in
  [the integrity layer](../research/v2/04_TRANSACTION_LEVEL_ARCHITECTURE.md) and
  [the attacks](../research/v2/12_ADVERSARIAL_TEST_RESULTS.md).
