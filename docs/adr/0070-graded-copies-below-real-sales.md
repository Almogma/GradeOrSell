# 0070: Graded copies for sale, below real sales

Status: accepted, 2026-12-30.

## Context

The owner wants to be told which cards to buy that have their PSA 10 already. Two things are missing for a
ranking like that of raw cards: past prices of graded copies for more than half a year, and any proof that a
signal works for them ([BUYING_GRADED.md](../research/BUYING_GRADED.md)).

## Decision

- **No score and no forecast.** The page says one thing that can be checked: this copy costs at least 10% less than others really
  paid for the same printing and grade, after shipping and import tax.
- **An asking price is compared only with completed sales**, with the careful price of What to buy, from five
  sales on and only when it is sure.
- **What looks too good is left out**: below 60% of the sales, or below a raw copy. So is every offer whose title leaves
  the version or the set open.
- **The offers come from the source of graded sales**, by its documented interface, four times a day. Only the newest
  round is kept, as a link and a price.
- **What a resale would leave stands beside each one.** It is mostly a loss, and the page says so, and that prices of a 10 have
  been falling.

## Alternatives

- **Trusting the discount that the source prints.** It compares with an average of its own, which can mix versions.
- **Asking eBay for every card.** Its answers may not be kept, so there could be no list. One card can be asked about by a
  button.
- **Ranking a PSA 10 by the score of its raw card.** Nothing shows that both move together.

## Consequences

- The list is often empty. That is a correct answer.
- An offer can be sold already: it is at most three days since the source saw it.
- A source of graded sales may offer `tens_for_sale`. One that has no offers gives none, and the list stays empty.
