# 0054. One price for several cards bought together

Status: accepted, 2026-12-29. Extends [0034](0034-changing-cards-from-an-export.md)

## Context

Nearly every copy of a real collection of 2,472 items has no purchase price, so profit cannot be
calculated. Typing them all is not realistic, and most cards were not bought one at a time anyway:
the buyer remembers what a binder or a box cost, not what each card in it did.

## Decision

- The page **Purchase prices** lists only copies without a price, equal ones in one line, the most
  valuable first. A few prices at the top explain most of the value.
- Prices that are typed one after another are saved when the field is left. Lines stay in place
  until the list is loaded again, and the address holds how many lines came before, because page
  numbers would skip cards while the list gets shorter.
- A **purchase** is a total for several copies. The user enters it, and it is divided **by today's
  value** or **equally**. The parts are whole cents and always add up to the total.
- By value is the default. An equal part would show a loss on every common card and a huge gain on
  the one that the lot was bought for.
- A copy without a known value stops the division by value. The user leaves it out or divides
  equally; the application does not guess a value.
- Only what is unknown is filled in. A copy whose price is known cannot be part of a new purchase.
- The part of each copy is stored beside its price, so the page of the card says that its cost is a
  part of a total. That stops being shown once someone changes the price.
- Undoing takes back only what the purchase filled in and nobody changed since.

## Rejected

- **Filling in the market price of the purchase day.** That is an invented cost.
- **Keeping only the total, without a price for each copy.** Every figure of profit would need a
  second way to find a cost.

## Consequences

- Divided by value, all cards of one purchase show the same gain in percent on the day it is
  entered. They drift apart as their prices move.
- One purchase holds up to 5,000 copies.
