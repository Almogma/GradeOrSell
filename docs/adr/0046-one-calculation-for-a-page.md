# 0046: One calculation for a page

Status: accepted, 2026-12-29

## Context

The overview asks several questions about all raw cards at the same moment: what to do with each,
and which are worth sending. Both start from the same advice for every card, which is a calculation
in Python. One process does one of them at a time, so they also slowed down every other request of
the page. With a real collection the page took about six seconds on a home computer.

## Decision

- **Requests that arrive together share one calculation** (`core/shared.py`). The second one waits
  for the first instead of doing the same work beside it.
- **A result counts only while nothing was saved in the database.** PostgreSQL gives every state of
  the database a snapshot, and any saved change gives another one. The snapshot is read before and
  after the calculation and with every request. So nothing has to remember to clear anything, and
  nobody sees an old answer after a change. A transaction with changes of its own never shares.
- **For ten minutes at most**, because the age of a price depends on the clock. It counts whole
  days, so the pages after the overview can use the same answer.
- **The key names the workspace**, the currency, the sources that are on, and the filter.
- **The value over time adds up what each new price changed**, and does not look up every price
  again for each of the 31 points.
- **The garbage collector skips the code that was loaded at the start.**

## Consequences

- While something is saved all the time, such as during a sync of prices, requests calculate for
  themselves again. That is as slow as before, and never wrong.
- Each API process keeps its own results, for 50,000 cards together at most.
