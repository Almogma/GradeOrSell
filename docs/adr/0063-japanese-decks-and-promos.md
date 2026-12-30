# 0063: Japanese starter decks have a price, single promos do not

Status: accepted, 2026-12-30. Extends [0022](0022-second-price-source.md).

## Context

Cardmarket's files name a product and its expansion, and nothing else. Booster packs named the
Japanese expansions so far, so starter decks and promotional cards had no price.

## Decision

- **A closed deck names its expansion**, like a booster pack: "Starter Deck: Uta (Japanese)".
  Expansions marked "Asia Region Legal" stay out, because they mix English and Japanese cards.
- **The code of a deck is its ST code**, not the most common one. In a deck such as Red Shanks two
  cards of three are reprints of OP09, and they are plain cards there.
- **A second version is the parallel only in a deck where most cards have one.** In the others it is
  "Version 2", which matches nothing until a person chooses.
- **The number of a deck is its code when cards are matched**: "Starter Deck 1: Straw Hat Crew" is
  ST01, whatever the source calls the deck. A card of another set in a deck counts as the reprint,
  whether or not the collection says so.
- **Closed promotional products get a price by their name.** It says what they are, as for boxes.
- **Single promotional cards get none.** They are in expansions without a name, with up to several
  versions of a number in several languages. One can cost a hundred times another, and nothing in the
  files says which is which.

## Consequences

- 24 decks were found on 2026-12-30: ST01 to ST04 and ST09 to ST28. For the others the files have no
  Japanese deck. A later one comes by itself when its name follows the same form.
- "Non-English" products can also be in Korean or Chinese, as for the booster sets.
- The value of a Japanese promo has to come from its sales: entered by hand, or for a graded card the
  sales of its grade.
