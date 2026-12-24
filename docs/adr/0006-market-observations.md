# 0006: Market data keeps its kind and its origin

Status: accepted, 2026-12-24

## Decision

All market data is stored as observations with a required kind: completed sale,
auction result, confirmed or unknown best offer, active listing, or provider
estimate. Only kinds on an allow-list can influence a valuation. Raw payloads are
kept when the provider's terms permit. A mixed grade, such as "9, PSA or BGS", is
stored as exactly that.

## Why

A single `prices` table is how asking prices end up averaged with sales. Keeping raw
records lets an improved parser be applied to history without buying it again.

## Consequences

- More storage and a two-step pipeline.
- Some cards will show no value even though listings exist. That is intended.
- Usage rights and purge are per provider, because licences differ and can end.
- Provider choice awaits the owner's decision on the feasibility assessment, and gets
  its own record.
