# 0077: Strategies prove themselves with money that does not exist

Status: accepted, 2026-12-31, for version 2 of the market intelligence.

## Context

The first version judged its score by the past, which its authors had seen. The audit found that the proof leaned on dropped
prices and on weeks that were counted twice. No later look can repair that. Only days that nobody knew yet can.

## Decision

- **Every week each strategy chooses cards for nine budgets**, and nobody buys them. All that was known then is stored.
- **The database refuses every change** of these records, by the trigger of `market_records`.
- **No foreign key to the product**, so that a card which the source drops stays in the record and counts as a loss.
- **All candidates are priced later, not only the chosen ones.** That gives a fair comparison, and lets a later version choose
  again from the same information, marked as such.
- **Results count what a sale would leave**, and say nothing before their time has passed.
- **The cards of a round are shown a week later**, so that they are no advice.

## Alternatives

- Only the chosen cards: a tenth of the rows, but no whole market to compare with and no second version.
- Results calculated when the page is opened: a change of a rule would silently rewrite the past.
- To wait for the retest of the engines first: the weeks until then would be lost for good.

## Consequences

- Nothing can be said for months. That is the price of a proof.
- Some 750,000 small rows a year.
- A mistake in a record stays there. A mended rule gets a new version, and both are shown.
