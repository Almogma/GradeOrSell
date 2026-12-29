# 0047: When a raw card is worth selling

Status: accepted, 2026-12-29. Builds on [0040](0040-which-cards-are-worth-sending.md)

## Context

The application answered which cards to send, and left the rest at "not enough data". In a test
copy of a real collection, where graded prices were still being collected, 97 of 100 cards had no
advice, because the price of their top grade or of the raw card was not known. But most questions about selling need no graded price: what the sale leaves after the
fees, what the price did, and whether there is a second copy.

## Decision

- **A list of its own**, `GET /worth-selling`. The advice of a card and its method stay as they are,
  because stored advice is compared with it.
- **It separates "sell" from "consider".** Sell needs a known answer that grading does not pay. While
  that is open, a card is only on the list when something speaks for selling, and it says that
  grading is open.
- **A doubtful price is no reason.** An old, jumping or motionless estimate gets a state of its own,
  whatever else speaks for selling. A rising price is kept, as in the advice.
- **The limits of a rise, a fall and a doubt are those of the advice**, from the same function.
- **"Near its high" needs a whole year of prices that moved**, or every steady card would be at its
  high every day.
- **Copies that wait for a grade do not count**, neither to sell nor as a spare.
- **Every state is counted and added up**, so that nothing disappears without being named.

## Consequences

- The fees are those of the user's usual costs. Shipping to the buyer counts only if it is in them.
- The limits are judgement. They can be tested once enough cards were sold.
- Estimates are for near mint cards. A worn copy sells for less than the list says.
