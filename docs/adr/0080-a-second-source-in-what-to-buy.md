# 0080: One Piece prices in "What to buy" are held against a second source

Status: accepted, 2027-01-01

## Context

Of 75 English One Piece cards that seemed to bring 50% or more, one had a sure price. 56 were estimates that waited behind
Pokémon cards with a higher one, and 18 were not sure, mostly because Assetra knew too few of their sales or none of the months before.

OnePrice was connected already for the cards that users own. It files completed sales of English One Piece cards by
TCGplayer's product, so nothing is matched by name. It was asked about the same 75 cards:

| | PSA 10 with five sales in 90 days | within 25% of ours | ours too high |
| --- | --- | --- | --- |
| 18 not sure | 9 | 8 | 1, $182 against $61 |
| 56 estimates | 11 | 8 | 3 |

## Decision

- Cards that could be worth buying are asked about at OnePrice too, before the others that nobody owns.
- Two medians within 25% make a price sure, two that are further apart make it not sure, and the lower one counts.
  25% is the limit that already holds a price against the months before it.
- Real sales replace an estimate.
- Nothing that speaks against a price is undone by a second source.
- The games take turns when single cards are looked up.

## Alternatives

- Only OnePrice for One Piece: it has no numbers of graded copies for many promotional cards, and then one source again.
- 15%, as for the prices of owned cards: the windows differ, 30 days there and up to 90 here, and the lower one counts anyway.
- A new source: none was found that is free, allowed and knows Japanese printings by version. PriceCharting was declined by the owner.

## Consequences

- About half of these cards still have too few sales of a PSA 10 anywhere. They stay not sure, which is right.
- Both sources see eBay's sales, so a price that somebody made up there can mislead both.
- "Market and budget", its list of ready PSA 10 and the watchlist do not use the comparison. Their rules were audited as they are.
