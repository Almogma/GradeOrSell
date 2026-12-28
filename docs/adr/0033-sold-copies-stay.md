# 0033. A sold copy stays, outside every list and total

Status: accepted, 2026-12-28

## Context

The application says when to sell, but a card that was sold could only be removed. What it cost,
its photos, its grade and its place in a grading submission lost their meaning with it, and
nothing said what was earned. The product asks for a transaction history of each copy.

## Decision

- `owned_cards.sold_on` says that a copy is gone. The row stays, so photos, scans and grading
  results stay with it. `card_disposals` holds the price, the fees, the currency and the buyer,
  as `card_acquisitions` holds the start.
- **A query must say whether sold copies count.** `held_by` leaves them out and is for all that
  lists, counts, values or alerts. `ever_held_by` includes them and is for a copy that is named by
  its id, and for imports: an old file still lists a sold card, and must not bring it back. A test
  fails when a query compares the workspace of a copy without one of the two.
- Profit is the price without fees, less what was paid for the copy and its share of the grading
  submissions that it came back from. Each amount is converted at the rate of its own day.
- A cost that nobody entered makes the profit unknown. The page says what is missing, and how many
  copies the total covers. It never takes an unknown cost as zero.
- A sale can be taken back, unless the same certificate was bought again.
- A copy that waits in a submission cannot be sold before it is taken out or has a result.

## Rejected

- **Moving the copy to a table of its own.** No query could forget it, but photos, scans and
  submission results would have to move too, and back when a sale is undone.
- **Adding the user's sale to the completed sales by itself.** Those give a printing its value. A
  quick sale to a friend is no market price, so the user records it there if it is one.

## Consequences

- An earlier release does not know the column. After a rollback it shows sold copies as owned, until
  the update is installed again. Nothing is lost, unless the migration itself is reversed.
- A collection cannot be deleted while a sold copy belongs to it. The message says so.
