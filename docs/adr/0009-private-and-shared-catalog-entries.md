# 0009: Catalog entries are shared or private

Status: accepted, 2026-12-25

## Decision

Sets, definitions and variants have a nullable `workspace_id`. Null means shared: every
user can read it and the application cannot change it. Otherwise it was entered by that
workspace, by hand or through an import, and only that workspace sees it. Looking up a
card prefers the shared entry. Private entries that no copy uses any more are deleted.

## Why

There is no catalog source yet, and a user must be able to record any card today. One
shared table that anyone may write to would let one user's typing mistake, or a private
remark in a name, reach everybody. A review queue for each new card would block an
import of thousands.

## Alternatives

- **Only private entries.** Then market prices could not be stored once per printing.
- **Copies without a catalog entry until matched.** Every screen would need two ways to
  show and filter a card.

## Consequences

- When a provider brings shared entries, private ones must be matched to them. The same
  identity keys make the clear cases automatic. The others need a review.
- One set and number has one name within a workspace. A second name is refused and
  explained, because one of the two is wrong.
