# 0016: Completed sales are recorded by hand first

Status: accepted, 2026-12-25

## Decision

- **Users record the sales they found and checked.** No official source gives completed
  sales with grades to a new developer. This ledger is the only way to a value for a
  graded card that is based on real sales.
- **Only finished sales at a known price**: a completed sale, an auction result, or an
  accepted offer whose price is known. The database refuses any other kind, so an asking
  price or an estimate cannot get in ([ADR 0006](0006-market-observations.md)).
- **Sales are compared only with their equals**: the same printing, grading company, grade
  or raw condition, and currency.
- **A value is the median of the last year, from three sales on.** With fewer, the page
  says how many there are. Older sales stay visible and count in the range.
- **Sales are private** and stay when the last copy of the card is removed.
- In the grading simulator, a value that the user fills in comes first. An empty raw value
  uses the estimate, then recorded sales. An empty grade value uses recorded sales only.

## Alternatives

- **An average** moves a lot with one unusual sale. The median does not, so no sale has to
  be removed as an outlier.
- **Weights by date** make a value harder to explain and add little with a few sales.
- **One table for all observations**, as in the first design. Shared observations from a
  provider can still get their own table. Private sales would not belong in it.

## Consequences

- The same link is refused twice for one printing. Sales without a link can be recorded
  twice, and the user has to notice.
- The page opens eBay's own search for sold items, filled in for PSA 10, PSA 9 and ungraded, and
  the form beside it takes several sales at once. The application does not read eBay's pages:
  eBay gives sales data only to partners it selects, and its rules forbid collecting it.
- The average is shown beside the median, because people know it from eBay. The calculations use
  the median.
- Sales can also come from a file: see [ADR 0023](0023-sales-from-a-file.md).
