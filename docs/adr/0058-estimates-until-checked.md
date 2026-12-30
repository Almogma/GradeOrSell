# 0058: Show cards with the source's estimate until their sales are checked

Status: accepted, 2026-12-30. Changes the order of work of [0057](0057-the-gain-of-a-ten.md).

## Context

The owner wants the whole pool of cards, not a few of them. Every card needed a request of its own
before it was shown, and the source allows few, so the pool took more than a week to fill.

## Decision

- **Whole sets first.** One request shows about sixty printings with the source's estimate of a PSA
  10. What is left of an hour goes to single cards.
- **An estimate is shown as one.** It has a mark, no colour of a gain and no average over the grades.
  Such cards come after those that were checked, unless another order is chosen.
- **Sales replace it.** A checked card never goes back to the estimate, also when its sales say that it
  does not pay.

## Consequences

- The pool is complete in days instead of weeks, and exact cards come first in it.
- About a quarter of the estimated cards turn out to bring less than 50%: see
  [BUYING.md](../BUYING.md).
