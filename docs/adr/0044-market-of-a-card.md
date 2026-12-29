# 0044: The market of a card

Status: accepted, 2026-12-29. Builds on [0042](0042-tiles-in-a-gold-frame.md) and [0043](0043-rounds-of-prices.md).
Its look was replaced by [0045](0045-one-design-system.md)

## Context

The page of a card showed its raw price, its sales and its graded prices in separate boxes.
The owner asked for one place with a switch between raw, graded and population, a period and
a table of grades, in the look of the vault.

## Decision

- The head of the page and a panel "The market" are in the vault look. The panel has three
  views: the raw estimate, the sales of a PSA 10 and a PSA 9, and how many copies got them.
- One chart draws all three. A price and a count are valid until the next one, so they are
  steps. A sale stands alone, so it is a mark, and no line joins the marks.
- An older price reaches into the chosen period, because it was still valid. An older sale
  does not.
- The change beside the price belongs to the chosen period. It is counted from the first
  price in it, also when prices are known for a part of the period only.
- What is not known says so. A grade without a price has a dash, counts that were never read
  are not zero, and the history of the counts begins on the day of the first reading.
- The share of tens is of all graded copies. It is no chance for one copy, and advice does not
  use it from here.
- Links lead to eBay's own page with sold items. Nothing is read from it.

## Consequences

The rules are pure functions in `features/market/series.ts`. Another company or another grade
is one more series there. The panel "Estimated value" keeps the source, past prices and the
choice of the product, without a chart of its own.
