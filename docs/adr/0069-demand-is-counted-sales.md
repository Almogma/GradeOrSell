# 0069: Demand is counted sales, beside the score

Status: accepted, 2026-12-30.

## Context

The market page could not say whether anybody wants a card. The owner asked for demand and popularity. Searches, page views
and tournaments were looked at ([DEMAND.md](../research/DEMAND.md)): closed, refused, or about other cards.

## Decision

- **Demand is the number of completed sales of graded copies**, which the source of graded sales already gives for each
  printing. No new source, and no more requests a day than before.
- **It is shown and does not change the score.** The counts are too young to be tested.
- **A source says since when it counts fully** (`complete_since`), and nothing compares with an earlier month.
- **A character is compared with its whole game**, so that a busy month does not look like a new favourite.
- The highest cards of the ranking take turns with those of What to buy when sales are looked up.

## Alternatives

- **A popularity score of several weak signs.** It would look exact, and nobody could check it.
- **Waiting for Google Trends.** Searches are no sales, and access is not certain.

## Consequences

- Cards that are not looked up yet say so. After a new start it takes days until the list is full.
- Another source of graded sales has to know since when its counts are complete.
