# 03. Data providers

Read on 2026-12-31 from the pages of the providers, and tested where a public answer was available. Nothing was bought
and no account was made. An earlier table with more detail on access is in
[DATA_SOURCES_AND_RELIABILITY.md](../DATA_SOURCES_AND_RELIABILITY.md).

## What is missing
| Need | Today | Gap |
| --- | --- | --- |
| Price of a raw card | TCGplayer's market price by TCGCSV | One number for near mint copies, without its sales |
| Second source, One Piece in English | OnePrice's medians of ungraded sales | Asked for owned cards only until V2 |
| Second source, Pokémon | None | 5,315 of 7,454 priced cards of the ranking's range are left out as not confirmed |
| Single raw sales with condition | None | Nobody can say what a played copy brings |
| PSA 9 and 10, One Piece and Pokémon | Assetra's single sales, OnePrice's medians | Hardly any eBay sale under $50 since May 2026 (MD-02) |
| Japanese Pokémon and One Piece, raw | TCGplayer for Pokémon, Cardmarket | No second source of sales |

## Compared
“Kind” uses the five kinds that this application never mixes: sales, asking prices, aggregates, a provider's own value,
unverified. “Depends on” matters most: two sites that read the same sales are one source.

| Provider | Kind | Games, languages | Grades, condition | History | Access and cost | Terms | Depends on |
| --- | --- | --- | --- | --- | --- | --- | --- |
| TCGCSV (in use) | Aggregate | Pokémon en, ja; One Piece en | Near mint | Daily files from 2024-02-08 | Free files | One person's service, not affiliated with TCGplayer. Not shown to others by us | TCGplayer |
| OnePrice (in use) | Aggregate of sales, with count and days | One Piece en | Raw without condition, PSA | Current window | Free, 50 calls of 50 cards a day | Wants “Prices by OnePrice” with a link | eBay |
| Assetra (in use) | Single sales | Both games | PSA by grade | Since about June 2026 in full | Free, 600 calls a day | Public pages and API | Auction houses, eBay in part |
| **PokeInvest** | **Single sales** with day, price, place, and on TCGplayer's the condition | Pokémon | Raw, PSA and others | 3 to 10 years by plan | 10 calls a day without a key, 500 a month with a free key, $29 a month for 10,000 | Wants “Prices by PokeInvest” with a link; no redistribution | eBay and TCGplayer. It does not say how it gets eBay's |
| Cardmarket's file | Aggregate and asking prices | Pokémon, One Piece; all languages in one | All conditions together | One day | Free file | Prices of a market in Europe | Own market |
| TCGdex | Catalog with Cardmarket's and TCGplayer's numbers | Pokémon, many languages | - | None | Free, open licence for the catalog | Asks for caching | Cardmarket, TCGplayer |
| eBay, sold items | Single sales | All | In the title | 90 days | Closed to new applicants | Contract | Own market |
| eBay Product Research | Single sales, by hand in a browser | All | In the title | 3 years | With a seller account, no API | Not to be read by programs | Own market |
| PSA, auction prices | Single sales | All | PSA only | Many years | Web page only; its API answers certificates | Not to be read by programs | Auction houses, eBay |
| PriceCharting | A provider's value | All | Raw, several grades | Shown, not in the API | Paid | Internal use, deleted after the end | eBay |
| Card Ladder | Single sales and own values | All | Graded, some raw | Many years | $20 a month, no API | Forbids collecting | eBay, auction houses |
| CompsAPI | Single sales | Pokémon | In the title | Not stated | 100 a month free, $9 a month | Read before use | eBay |
| JustTCG | Asking prices and aggregates by condition | Both games | Raw by condition | Up to a year | 1,000 a month free for private use, $19 | Private use in the free plan | TCGplayer |
| PokeTrace, Pokemon Price Tracker, HobbyCardIndex | Aggregates; single sales in dear plans ($99 and more) | Mostly Pokémon | Both | By plan | See left | No redistribution | eBay, TCGplayer |
| TCGCSV competitors named “The Card API”, “tcgapi” | Aggregate | Differs | Differs | Differs | Differs | A product with exactly the name in the brief was not found | TCGplayer |

## Tested
| Test | Result |
| --- | --- |
| PokeInvest, Lugia EX BW83, 50 newest raw sales | 36 on eBay with a middle of $31.79. 9 on TCGplayer: near mint $75 and $136, played $20 to $45. The market price of that day was $76.46 |
| PokeInvest, Lucario 14/95 reverse holo | eBay $19.49, TCGplayer $20.54, near mint $60 and $100. The market price was $100 |
| Cardmarket through TCGdex, 60 old ranked cards | 40 found by the same TCGplayer number, 18 without a number there, 2 without the card |
| Cardmarket against TCGplayer, 41 old cards (by the auditor) | 3 within 25% |

The first two explain MD-01: the market price is that of near mint copies, of which hardly any are sold. Both numbers
are right, and a buyer who pays the first one for an ordinary copy still loses more than half.

## Recommendation
| Use | Source | Cost | State |
| --- | --- | --- | --- |
| Daily price of both games | TCGCSV | $0 | In use |
| Raw One Piece, second source | OnePrice, now also for ranked cards that nobody owns | $0 | In use on this branch |
| Raw Pokémon, single sales with condition | PokeInvest | $0 with a free key (about 16 cards a day); $29 a month for all ranked cards each week | **Built and off.** Needs the owner's yes and a key that only the owner can ask for |
| PSA 9 and 10 | Assetra, with OnePrice as the second source | $0 | In use |
| Japanese cards | None is good enough | - | Left out of validated lists |

- PokeInvest is the only one that gives single sales with a condition at a price of nothing. Its weak side: it does
  not say how it gets eBay's sales, so it counts as one source and not as proof by eBay.
- Not recommended: PriceCharting (the owner said no, and it keeps no history), Card Ladder (no API), Cardmarket's file as
  a second source (conditions and languages are mixed).
- A paid plan is not worth it before the free one has shown for a month that its sales agree with others.

## Rules for every new provider
1. One file behind the contract, a line in the registry, off by default, and the owner's yes ([SOURCES](../../SOURCES.md)).
2. Its limits are kept by a budget in Redis, below what it allows.
3. What it says is stored with its kind, the day it was read and the original record.
4. Two providers that depend on the same market count as one when they confirm each other.
