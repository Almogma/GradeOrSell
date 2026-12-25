# 0014: Estimated prices, matched to the exact printing

Status: accepted, 2026-12-25

## Decision

- **The first source is TCGCSV**, a daily copy of TCGplayer's market prices. It is free
  and covers One Piece, Pokémon (English and Japanese), Dragon Ball and Lorcana. It is
  **off by default**. TCGCSV itself lets anyone use its files, but the prices are
  TCGplayer's and nobody has given us a right to republish them, so we treat them as for
  personal use only. A deployed server where anyone can register refuses to start with it.
- **An estimate is not a sale.** TCGplayer calculates its number from sales that we
  cannot see. It is stored and shown as an estimate, with its source and date, and
  never mixes with completed sales ([ADR 0006](0006-market-observations.md)).
- **Only for raw cards and sealed products.** The price is for an ungraded Near Mint
  copy, so a graded copy gets none, and no total includes one.
- **A match needs every attribute to agree**: game, language, number, name, set, artwork,
  other details, reprint and finish. Language is a veto. Anything less goes to a person,
  with the similar products in order. A person's choice is never overwritten.
- **History has one row per change**, from the first sync. The product's own row says when
  we last saw it, so an unchanged price is not an old one.
- **Older prices come from the source's archive**, once: the first day of each month since
  March 2024 and each Sunday of the last twelve weeks. That is about 45 files of a few
  megabytes, five an hour. One person runs that site, so we do not take every day. A change
  over 180 days can therefore compare with a price that is up to a month older.
- A source can be removed with everything that came from it: `purge-prices`.

## Differences from the first design

The architecture planned a raw record store and one table of observations for all
providers. This source is a daily list of about 100,000 current prices, not a stream of
events. We keep only the changes and no raw files: the source publishes its own
archive, and its fields map one to one. Completed sales will be observations as planned.

## Alternatives

- **PriceCharting** has graded prices but costs money. The owner chose free sources first.
- **Cardmarket's daily files** name neither the set nor the artwork of a product, so exact
  matching looked impossible without a reviewed list of sets. [ADR 0022](0022-second-price-source.md)
  found a way for Japanese One Piece cards, which this source does not have.
- **Accepting the most similar product** would cover more cards. It would also price a
  standard card as its manga version.

## Consequences

- The estimate is kept in US dollars. See [ADR 0020](0020-exchange-rates.md).
- If the source changes or ends, the match and the display stay and the adapter is
  replaced.
