# 0018: Grading submissions keep what was expected

Status: accepted, 2026-12-25

## Decision

- **Expectations are frozen when the cards leave.** While a submission is being put
  together, the expected gain follows the user's numbers and the current prices. When its
  status says that it was sent, each card keeps its complete scenario, with every value
  that was used. Without that, later price changes would make every forecast look right.
- **The actual gain uses the value of the grade**: the median of recorded sales, else the
  value that was assumed. It is not a sale, and the page says so. The cost is the card's
  share of what was paid, once that is filled in.
- **A result also changes the card**, which becomes a graded card with its certification
  number. Taking a result back restores the raw card and its condition.
- **An edit made by hand is never overwritten.** If the card no longer has the grade that
  was recorded here, saving another result is refused as a whole.
- **A card waits in one submission at a time.** Copies that are waiting are not offered
  for another one.
- **Results outlive the card.** They stay in the user's own share of 10s after the card is
  sold and removed. Companies are never added together.
- **The budget planner takes the best risk-adjusted gain per unit of cost first**, only
  among cards that the rules call worth grading.

## Alternatives

- **An exact optimum for the budget** gains little when costs are alike, and nobody could
  follow why a card was left out.
- **Fixed order of statuses.** People skip steps and correct mistakes, so any order is
  allowed. Only going back to planning is refused while grades are recorded.

## Consequences

- Own results do not change any odds yet. That needs enough of them, and a rule for how
  many is enough.
- The cost of grading is not added to what the card cost, so profit on a graded card still
  leaves it out.
