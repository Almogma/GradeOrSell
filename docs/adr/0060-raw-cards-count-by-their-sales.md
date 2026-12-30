# 0060: Raw cards count by their sales when the price is far above them

Status: accepted, 2026-12-30. Settles what [0059](0059-a-price-needs-a-second-source.md) left open.

## Context

The market price of a raw card is often clearly more than people paid for it lately. The owner chose
to value the collection by the sales then.

## Decision

- **The value of a raw card is the median of its sales when the price is more than 15% above it.**
  Else it is the price. Totals, lists, sorting, price targets, joint purchases and the advice all use
  this one value (`PriceProduct.value`).
- **Sales count only when they are surely of this card**: at most 90 days old, from a source asked in
  the last 30 days, and for a product with one finish and one print.
- **More than twice the sales is no difference in price.** One of the two is then of another card.
  The price stays, gets a doubt, and no advice to sell follows from it.
- **Earlier values get the same part.** The line of the collection's value shows what the market did,
  without a step on the day that sales began to count. Changes in percent and price alerts follow the
  market price as before.
- **The market price stays visible** on the page of the card, beside the value.

## Consequences

- The value of the collection falls once, and is closer to what a sale brings.
- Raw sales are partly of cards in an unknown condition, so a near mint copy can bring more.
- "Sell raw" is given again for these cards, at the lower value. Method 6 of the advice.
