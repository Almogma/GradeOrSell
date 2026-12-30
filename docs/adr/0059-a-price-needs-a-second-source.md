# 0059: A dear price needs a second source

Status: accepted, 2026-12-30. Adds to [0039](0039-graded-prices-that-appear-by-themselves.md) and
[0053](0053-a-median-of-two-prints-is-not-sure.md).

## Context

The owner doubted the price of a card and was right. The page showed a PSA 10 at $1,375 and the raw
card at $1,342, with high confidence. The ten newest sales had a median of $1,212.50, and raw
copies had sold for about $1,119.

- The PSA 10 price was a median of a source that does not show its sales. For one of them it had a
  higher amount than the other source. It seems to count the asking price when a lower offer was
  accepted, which we cannot prove.
- The raw price was the market price of TCGplayer. Among 605 One Piece cards from $20 with at least
  three raw sales, the market prices add up to 22% more than the sales.
- The card had not been checked with the source that shows its sales, because cards that already had
  a median and did not pay were asked about last. These are the dearest ones.

Compared over 228 cards, the two sources agree in the middle (a ratio of 1.00), but for a third of
the cards they are more than 15% apart, in both directions. So no factor corrects it.

## Decision

- **Dear cards are checked first**: from $50, raw or as the top grade, the dearest first, and again
  after four days instead of seven. Their sales then replace the median.
- **A median that another source denies is not sure.** The lists of sets hold an estimate of a PSA 10
  for every card. At 15% or more from it, the median gets the doubt `sources_differ`.
- Until the other source has said anything about it, a median from $50 gets the doubt `one_source`
  (added with issue 185). The lists on a server can be a month old and come without the estimate, and
  then nothing was compared while the price looked sure.
- **A raw price far above the sales is not sure.** The median of raw sales is kept and shown beside
  the estimate. More than 15% above it gives the doubt `above_sales`, and "sell raw" becomes "watch
  the price". Nothing is said when the source mixes the foil and the plain card.

## Consequences

- The estimate still counts in the value of the collection. Raw sales are often of cards in an
  unknown condition, so replacing it is a choice for the owner.
- More prices are marked as not sure, and fewer gains are promised.
- Limits are judgement. The estimate that denies a median is a model, not a sale.
