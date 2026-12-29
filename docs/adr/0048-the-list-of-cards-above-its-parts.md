# 0048: The list of cards is a module above its parts

Status: accepted, 2026-12-29. Builds on [0046](0046-one-calculation-for-a-page.md)

## Context

The list of cards shows what each card would gain as a PSA 9 and as a PSA 10, and could not be
ordered or filtered by it. That number is calculated from prices, costs and exchange rates and is
stored nowhere, so the query of the inventory cannot know it. The inventory also must not know the
modules that calculate it, because they are built on the inventory.

## Decision

- **A module of its own, `card_list`,** answers `GET /cards` and `GET /cards/ids`. It asks the graded
  prices for the numbers and the inventory for the cards. The addresses stay the same.
- **The inventory takes card ids**: `only` these cards, or these `first`, in this order. Its filters,
  search and pages go on working in the database, together with that.
- **The numbers are always calculated for the whole collection.** That calculation is shared between
  requests, so another search or filter does not repeat it.
- **Nothing is stored.** A stored number would be wrong after every new price, cost or rate.
- **The same rules as on the tile.** A gain at a doubtful price is not shown as a gain, so it fits no
  limit and comes after all that is sure. The answer says how many copies that leaves out, and
  `with_unsure` lets them in. Cards without a graded price come last.

## Consequences

- Only a request that uses these numbers pays for them.
- The first one after a change calculates again.
