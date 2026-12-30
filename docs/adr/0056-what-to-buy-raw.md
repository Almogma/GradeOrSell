# 0056: What to buy raw

Status: accepted, 2026-12-29. The ranking, the held back cards and the share of the requests are
replaced by [0057](0057-the-gain-of-a-ten.md). Builds on [0037](0037-collected-graded-sales.md) and
[0040](0040-which-cards-are-worth-sending.md). Changes how the requests to Assetra are shared.

## Context

The application judged only cards that somebody owns. The owner asked for a way to find raw cards
worth buying in order to grade them.

## Decision

- **The answer is a price and not a score.** "Pay up to $41" can be used at a shop and on eBay. A
  score of 87 cannot.
- **PSA's rate of tens is cut**, to 60% at first. The full rate is what copies got that their owners
  thought worth sending. The cut is named on the page and can be changed.
- **The odds that it takes stand beside the odds that are assumed**, so that a user who disagrees
  with the cut can still use the list.
- **New sets and fast growing populations are held back.** Their prices look best on the day when
  the fewest copies are graded, and the buyer sells half a year later.
- **Shared tables without a workspace.** They say nothing about a user, and each set is read once for all.
- **Only sure matches**, by the rules of owned cards. Two of our printings on one entry are both dropped.
- **Its own share of the requests**: 45 an hour and 180 a day. Owned cards keep 105 and 320.

## Rejected

- **Ranking by the ratio of PSA 10 to raw.** It puts cards first of which one in ten gets a 10.
- **Putting asking prices from eBay in the list.** Its licence does not allow using them that way. The
  list links to a search with the highest price filled in.
- **Counting a card below a 9 as nothing**, as the list of what to send does. Together with
  the cut it would count the same risk twice.

## Consequences

- The first round over owned cards takes longer, by about a third.
- Several hundred sets are waiting, so the list grows over weeks. What was never read comes first.
- Games and printings that Assetra does not know, such as Naruto Kayou, never appear.
- `purge-graded-sales` deletes these tables too.
