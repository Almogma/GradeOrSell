# 0080: Alerts lead with what needs an action

Status: accepted, 2027-01-01. Extends [0019](0019-alerts.md), [0027](0027-messages-outside-the-application.md)
and [0055](0055-one-summary-each-morning.md)

## Context

The bell counted everything that was unread. A large collection has dozens of price moves and changed
recommendations in a day, so it stood at 99+ and nobody saw the few alerts that ask for something.

## Decision

- **Two groups.** An alert needs an action when the user waits for it (a target, the watchlist, a price
  to buy) or when something is broken (a silent source, the server, the data). Price moves, graded
  values, expected gains and changed recommendations are updates.
- **Only the first group is counted** by the bell and on the first page, and only it sends messages.
- **The daily summary counts the updates** since the summary before, by kind, with a link to each.
- **A price to buy becomes an update after a week.** It is probably gone by then.
- **A new kind needs an action** until somebody decides otherwise, so that none is overlooked.
- **The group is worked out when it is asked for**, and not stored. So it holds for old alerts too,
  none is marked as read, and no migration is needed.

## Alternatives

- **Higher limits for a price move.** Fewer alerts, but a dear card that moves would be lost as well.
- **Marking updates as read by themselves.** The user could no longer see which ones are new.

## Consequences

- Who turns the daily summary off gets updates only in the application. The setting says so.
- A broken source stays in the count until it is read, also when it works again.
