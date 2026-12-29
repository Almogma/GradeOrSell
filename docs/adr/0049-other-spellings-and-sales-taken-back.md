# 0049: Other spellings of a product, sales that are taken back, and the value of graded cards

Status: accepted, 2026-12-29. Builds on [0039](0039-graded-prices-that-appear-by-themselves.md)

## Context

A real collection was rebuilt from its file and compared with the prices of the sources. No price
was that of another card, but three things made the numbers wrong all the same:

- Products had no price because a source spells them in another way: "Mega Evolution Promos" and
  "Mega Evolution Promo", "Horsea" and "Horsea - 031/101 (Delta Species)", or the same words in
  another order. A missing price of a booster box is a large hole in the total.
- The first reading of graded sales took the source's full ledger, with sales that the source itself
  leaves out of its values. Sales that it took back later, such as unpaid ones, stayed too.
- The portfolio value has no graded cards in it, and the page did not say so.

## Decision

- **Another spelling counts only where nothing is spelled the same**, and only when the language, the
  number, the finish and the set agree. So no match that existed can change. The spellings are a short
  list of rules in `pricing/matching.py`, each with a real example.
- **Where every artwork has a number of its own, the number says the artwork.** That holds for
  Pokémon and not for One Piece, as for graded sales.
- **A sealed product may have its words in another order.** One that is only similar is offered to a
  person and never accepted.
- **A sale that the source no longer names is removed**, inside the span that its newest answer
  covers. Before the oldest sale of the answer, nothing is known, so nothing is removed. Sales that a
  person typed or imported are never touched.
- **Printings with sales from the full ledger are asked afresh** (migration 0035). The old sales stay
  until the answer replaces them.
- **Graded cards get a figure of their own**, the median of completed sales of their grade, only where
  nothing speaks against it. It is in no total, because the totals and their history are estimates of
  ungraded items.

## Consequences

- Asking afresh keeps at most ten sales of a grade for these printings, and more come with time.
- Cards of BGS and CGC have no value yet: no source reports their sales here.
