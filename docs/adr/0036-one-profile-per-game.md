# 0036. One profile per game

Status: accepted, 2026-12-28. Extends [0005](0005-catalog-identity.md)

## Context

Collectors think in the terms of their game: Pokémon has stages and first editions, One Piece has
leaders and colours, Naruto Kayou has its own ladder of rarities. The application treated all of
them alike. Its few differences were suggestions in a database column, aliases in the import and
conditions in the web application.

## Decision

- One application. What differs is data: a `GameProfile` in `catalog/games.py` holds the rarities
  from common to rare, languages, editions, finishes, artworks, what a card has besides (colour,
  type, stage, family, era), how a number looks and whether it names the set, and the colour of
  the game's pages. The import, forms, filters and pages read it.
- The profile is code, not a table. It changes together with the code that reads it, it is
  reviewed and tested, and an account can never change it.
- **The list of a set comes from the price source.** Its products already name every printing.
  Printings of one card share a key made of number and name, so a card in three printings counts
  once.
- **No list means no total.** For Naruto Kayou and other games without a source, the page counts
  the different cards that are here and says so. A total is never guessed.
- The cost to complete a set adds the cheapest printing of each missing card. Cards without an
  estimate are counted apart, not taken as free.
- Each game has a colour and two letters. We do not use logos, which are trademarks.

## Rejected

- **An application per game.** Collections are mixed, and every improvement would be made ten
  times.
- **A table or a module per game.** The same reason as in 0005: new code for every game.
- **Set lists from another free source.** It would need matching to the prices, and that is where
  mistakes are made. The two can be combined later behind the same key.

## Consequences

- Set lists appear after the first synchronization of prices, and only where a source is on.
- A set of the user that no source lists is still shown, without a total.
- Starter and trainer kits that use a number twice are told apart by the name.
