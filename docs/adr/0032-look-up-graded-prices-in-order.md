# 0032. Look up graded prices in a useful order

Status: page and answers replaced by [0039](0039-graded-prices-that-appear-by-themselves.md),
2026-12-28. The same order serves [0037](0037-collected-graded-sales.md), which
collects some of these prices.

## Context

Advice needs a price for the top grade, and no source that we may use gives one. In a real
collection of 2,472 items every one of 2,083 ungraded printings said "not enough data". The list
was correct and useless: it did not say where to begin.

## Decision

A page asks about one printing at a time. The order needs only what is already known. Grading
pays when the top grade sells for more than `V*` (see [RECOMMENDATIONS.md](../RECOMMENDATIONS.md)),
so `V*` divided by the raw value says how far the price has to rise. The smallest rise comes
first. By default the page leaves out cards that need more than four times their raw value.
In the same collection, with invented costs, 464 printings remain, and 194 up to twice.

The user reads the sales at the marketplace and gives one of three answers:

- the sales, which go to the sales ledger as before;
- "it sells for less" than `V*`, which holds for 90 days. It stops holding earlier when `V*`
  falls by more than a fifth. A higher `V*` only confirms it;
- "nothing sold", which holds for 30 days.

An answer is a new row with the `V*` of that day, so it can be judged again and taken back.

## Consequences

- Most cards need one tap, because the usual answer is "no".
- An answer is not a price. It never enters a value or an advice.
- Nothing is read from the marketplace by the application, and nothing of its answers is kept.
- The limits (four times, a fifth, 90 and 30 days) are judgement. They can be tested once there
  are answers and sales.
