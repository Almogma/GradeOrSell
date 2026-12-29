# 0043. Rounds of prices, and the population by day

Status: accepted, 2026-12-29. Builds on [0037](0037-collected-graded-sales.md)

## Context

The owner asked for something that checks the prices every so often and updates them. Each source
already had its own hourly task, but nobody could see that, choose how often, or start all of them.
The owner also asked for PSA's population of each grade, and for a chart of it like other apps have.

## Decision

- **One round, `prices.update`, asks every source.** It starts the price lists, the medians and the
  graded sales. Each of them still keeps to the limits of its source and skips what is not new.
- **The interval is 1, 3, 6, 12 or 24 hours**, and an hour until somebody chooses. An administrator
  chooses it for the installation, because all users share the limits of the sources. Below an hour
  nothing would be gained: price lists change once a day.
- **The scheduler looks each hour whether a round is due.** The worker also looks when it starts, so
  a computer that was off catches up at once.
- **Everybody sees when prices were last checked and when they will be again.**
- **`population_days` keeps the counts of all grades per printing and day** on which they were read,
  because the source tells only what they are now. The chart starts with the first answer. When a
  printing gets another entry, its counts go, since they were of another card.

## Consequences

- A long interval also slows down the first collecting of graded sales, which takes a part of the
  source's limit each hour.
- Counts are read again about once a week for each printing.
