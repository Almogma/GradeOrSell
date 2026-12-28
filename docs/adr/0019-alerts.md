# 0019: Alerts compare with what the user was last told

Status: accepted, 2026-12-25

## Decision

- **One check per workspace, every hour**, in one transaction under a lock. It compares the
  present with what earlier checks stored. A check that dies leaves nothing behind, and one
  that runs twice adds nothing.
- **Prices** are compared with a week ago, or with the last alert when that is newer. So one
  jump gives one alert, and another one only after another large move. The limits are the
  user's: 20% and a value of 5 to start with.
- **Advice** is stored whenever it changes, with the scenario, all facts the rules used and
  the method version, so it can be worked out again. It becomes an alert only when the
  market caused it. A change after the user edited costs, odds or a scan, or after the rules
  changed, is stored without an alert.
- **Graded values and expected gains** (added later) are compared with the kept advice, or
  with the last alert when that is newer, and only while the user's own numbers are the same.
  A new advice already says it, so it gives no second alert.
- **A target price** (added 2026-12-28) is the one rule for a single card, because only its owner
  knows it. There is one for each printing, in the owner's currency. It is told once, also when
  alerts about prices are off, and then waits for a new target.
- **Not told**: a change to "not enough data" or "watch the price". There is nothing to do.
- **A source** that brought no prices for three days gives one alert for each outage.
- **One alert per printing**, linked to one of its copies.
- **Alerts are read per workspace**, not per person.

## Alternatives

- **Check right after each sync.** It would miss a source that stopped, which is the case
  where no sync succeeds.
- **A rule per card.** More control, and hundreds of rules to keep. Only a target price can be
  set for one card.

## Consequences

- Alerts also leave the application: see [ADR 0027](0027-messages-outside-the-application.md).
- Alerts about new sales need a source that has them. Sales are entered by hand for now, so
  their owner already knows.
- An alert is up to an hour late, on top of the one day of the price source.
