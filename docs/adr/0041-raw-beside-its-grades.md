# 0041. Raw beside its grades

Status: accepted, 2026-12-29. Builds on [0040](0040-which-cards-are-worth-sending.md).
Its look was replaced by [0045](0045-one-design-system.md)

## Context

The card page was a narrow column of text, and whether grading pays stood far below. The owner asked
for a page that is understood at a glance: the price raw, as a PSA 9 and as a PSA 10, and the profit
or loss of each in percent.

## Decision

- **The card page opens with three tiles: raw, 9 and 10.** Each grade has its price, and below it
  the percentage and the amount. One component draws them, also in the two lists.
- **The percentage is of what is given up for grading**: what selling raw would leave after the
  selling fees, and what grading costs. The profit is after selling fees too. The page shows this
  sum. It is the same measure as the return in "Worth grading", from the same function.
- **`GET /cards/{id}/worth` runs the same code as the list**, so the two cannot disagree.
- **Green is only for a gain at a price that is sure.** A doubtful one has a dashed border, no
  colour, and says why. Arrows and signs say the same without colours.
- **The price chart is green or red by its period**, like the percentages that choose the period.
- **One class, `panel`, draws every box**, and `game` colours what belongs to a game.

## Consequences

- A card with costs of its own can differ from another copy of the same printing in the list.
- The page has two columns from 1280 pixels, and one below that.
