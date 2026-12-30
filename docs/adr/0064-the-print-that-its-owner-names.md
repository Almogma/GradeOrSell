# 0064: The print of a card is the one that its owner names

Status: accepted, 2026-12-30. Adds to [ADR 0053](0053-a-median-of-two-prints-is-not-sure.md).

## Context

A few cards were printed again with a corrected text, and a PSA 10 of one print sells for several
times the other. ADR 0053 marks a median that holds both. Choosing the entry of a print brings its own
sales, but when these were few or old, the median of both prints still stood in for them.

## Decision

- Choosing an entry among the graded sales also says which print the card is. The match of the
  printing with its price keeps that (`price_matches.is_print_known`).
- From then on a median that holds both prints is left out everywhere: in the graded prices, in the
  advice and in the value of graded cards. With too few sales of the right print there is no value,
  which is better than the value of another card.
- “None of these” takes it back.

## Alternatives

- **A field of its own on each copy.** Two copies of one card can be of two prints. The sales are collected
  by printing, so this would need two of everything for a few cards. Such a copy can be entered with
  another edition, and is then a printing of its own.
- **Asking when the card is added.** Most people do not know that there are two prints.

## Consequences

- The price of an ungraded card still holds both prints, because its source has one product for them.
