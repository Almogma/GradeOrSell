# 0078: A ranking that changes too much recommends nothing

Status: accepted, 2026-12-31, for version 2 of the market intelligence.

## Context

Every check looked at one price. A mistake in the code or in a whole set of prices would pass them and turn the ranking around, and
its cards would be recommended the same hour. Failed jobs were only seen by who opened the System page.

## Decision

- **Each ranking is compared with the last one of another day.** The limits lie beyond everything in three years of past prices.
- **Beyond them the risk gate closes for the whole market** until the ranking of another day agrees.
- **The comparison is stored with the ranking**, so that anybody can see later why nothing was recommended.
- **Alerts of a new kind, `health`**, for administrators: an unusual ranking, work that is overdue, a long queue, contradictions.
- **One page says how far the data can be trusted.** Everybody sees it. The services are for administrators.

## Alternatives

- To keep the ranking of the day before: it would look current and be old.
- To wait for a person to approve: nobody is there every day, and the owner's answer would say nothing about the data.
- A service from outside for all of this: it sees whether the server answers, not whether its numbers make sense. For the server
  itself it is still needed.

## Consequences

- After a real upheaval of the market nothing is recommended for a day.
- The first ranking after a change of METHOD has nothing to be compared with.
- A worker that stops cannot report itself.
