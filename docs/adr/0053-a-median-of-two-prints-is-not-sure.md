# 0053: A median of two prints is not sure

Status: accepted, 2026-12-29. Adds to [ADR 0039](0039-graded-prices-that-appear-by-themselves.md)
and [ADR 0040](0040-which-cards-are-worth-sending.md).

## Context

Some English One Piece cards, most of them in Romance Dawn, were printed again with a corrected
text. The number stayed the same. PSA labels the later print "Errata", and TCGplayer has one product for both. OnePrice knows
a card by that product, so its median holds both prints without saying so.

They are not worth the same. Medians of the ten newest PSA 10 sales at Assetra, on 2026-12-29:

| Card | First print | Corrected print |
|---|---|---|
| Monkey.D.Luffy OP01-003, alternate art | $4,481 | $1,100 |
| Nami OP01-016, alternate art | $1,005 | $405 |
| Trafalgar Law OP01-002, alternate art | $852 | $498 |
| Sanji OP01-013, alternate art | $303 | $147 |

## Decision

- A median of a source gets the doubt `two_prints` when PSA's list of the set has a first and a
  corrected print of the same artwork, and both were sold. It is still shown, and it no longer
  counts as a reason to grade.
- The collecting of graded sales sets the mark each time it reads its lists, which costs no request.
- Which print a copy is, only its owner can see. Choosing it among the graded sales brings
  the sales of that print, and these are sure.

## Alternatives

- **Always the cheaper print.** It is careful, but it is a guess about the copy at hand.
- **Hiding the median.** It is still a hint of the size.

## Consequences

- The ungraded price has the same weakness, because TCGplayer does not separate the prints. Nothing we have
  says by how much, so it is not marked.
