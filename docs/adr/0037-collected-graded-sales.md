# 0037. Collect sales of graded cards

Status: accepted, 2026-12-29. Builds on [0032](0032-look-up-graded-prices-in-order.md),
extended by [0039](0039-graded-prices-that-appear-by-themselves.md): sets are matched at once, and the numbers
below about pace and pages changed

## Context

Advice needs what a card sells for as PSA 10 and PSA 9. Until now a person had to look that up for
every card. Assetra publishes completed sales through a public interface without a key. Its terms
allow applications to use it with a link back, and forbid reselling the data. It allows 60
requests a minute, 200 an hour and 600 a day.

It names cards by the label on the slab. Those labels are often vague about the artwork: an
alternate art can be listed as "Base", or twice.

## Decision

- **Off by default, and refused where anyone can register.** Assetra does not say how it gets
  the sales or how long they may be kept. That is acceptable for one's own collection, not for a product.
- **Only completed sales of one card in a PSA 9 or 10 slab count.** Asking prices, lots and other
  graders are left out.
- **Only a sure match is used.** Game, language, set, number, name and artwork have to agree, and
  no other entry may fit as well. Otherwise the printing waits, and a person chooses the entry
  or says that there is none. That choice is remembered and never replaced.
- **A result that cannot be right waits too.** When a PSA 10 usually sells for much less than the
  raw estimate, the entry is probably another card.
- **The sales go to the sales ledger**, with their source. Everything that reads sales works as
  before. The same sale is stored once. One that a user removes does not come back.
- **Cards for which grading can pay most easily come first**, after the PSA 9 and 10 cards that are owned.
  A printing is asked again after a week, and one that was not found after a month.
- **One budget for all of it**, counted in Redis, below the limits of the source, with a part
  kept for people who press "Check now". When the source asks us to wait, everything waits.

## Rejected

- **Reading the marketplaces' own pages.** They forbid it.
- **Taking the best match with a score.** A wrong artwork can differ in price a hundred times,
  and the advice would look just as sure.
- **Following the links to the marketplace** to check a sale. For the same reason as the first.

## Consequences

- The first round over 2,400 printings takes about ten days.
- The source sends the newest 25 sales for each grade. More pages are not requested.
- Part of the cards will never be found, mostly newer or rare Japanese ones.
- `purge-graded-sales` deletes everything from the source and leaves what users recorded.
- Another source needs a file and a line in a registry: see [ADR 0067](0067-sources-that-can-be-replaced.md).
