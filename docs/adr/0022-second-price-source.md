# 0022: Cardmarket for Japanese One Piece cards

Status: accepted, 2026-12-25. Adds to [ADR 0014](0014-estimated-prices.md).

## Context

TCGCSV has no Japanese One Piece cards. Cardmarket publishes its catalog and its price
trend as three daily files that need no account. They name the card and its number, but
neither the set nor the artwork.

## Decision

- **The names of booster packs name the sets.** Cardmarket has
  [separate expansions for Japanese cards](https://news.cardmarket.com/en/OnePiece/japanese-cards-and-expansions-on-cardmarket),
  and "Romance Dawn Booster (Non-English)" carries the id of its expansion. No list of ours
  is needed, and new sets come by themselves.
- **The plain version of a card is the cheapest one, if the next costs at least twice as
  much.** Checked on 333 English cards of 13 sets where TCGplayer names the versions and
  the special one costs at least three times the plain one: the cheapest was the plain one
  each time. The order in the files is not reliable: it was wrong for 37 of them.
- **With exactly two versions, the other is a "Special Version"**, which matches whatever
  artwork a collector calls it: alternate art, parallel or wanted poster. A box topper or a
  stamp is not an artwork and does not match.
- **Everything else gets a "Version 2"**, which matches nothing until a person chooses.
- **Each printing has one source**: the first that covers its game and language. The
  database allows one match for each printing, so nothing can count twice.
- **Treated as for personal use only**, like TCGCSV, because no licence comes with the files.

## Alternatives

- **An average of several sources.** The sources have different markets, currencies and
  conditions, and no card has two of them today.
- **Our own list of expansions.** Would need work for every new set.

## Consequences

- The trend mixes conditions as far as we know, so the page does not call it a Near Mint
  price.
- Non-English expansions may also hold Korean or Chinese copies. The files do not say.
- There is no archive, so price history starts with the first sync.
- When a source is turned off and another takes over a card, a person's choice in the old
  source is replaced.
- Promos and DON!! cards have no price yet. Starter decks: see
  [ADR 0063](0063-japanese-decks-and-promos.md).
