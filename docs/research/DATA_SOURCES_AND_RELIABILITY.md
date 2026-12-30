# Data sources and reliability

Looked up in December 2026. [SOURCES.md](../SOURCES.md) says how the sources in use are watched
and replaced.

## Used for the ranking

| Source | Gives | Trust | Limits |
| --- | --- | --- | --- |
| [TCGCSV](https://tcgcsv.com/faq), a daily copy of TCGplayer's lists | Market price, lowest offer, release, rarity, archive since 2024-02-08 | Good for the level, slow for changes | No number of sales, no conditions. Run by one person: ask slowly, no more than one file at a time |
| Assetra and OnePrice, for graded copies | Recent PSA sales, population | Checked against each other | Few requests a day. Sales are counted fully since June 2026 ([demand](DEMAND.md)). Assetra also lists copies for sale: asking prices, compared with sales and never counted as one |
| The user's own sales and grades | What really happened to them | Best | Few |

TCGplayer's [market price](https://help.tcgplayer.com/hc/en-us/articles/222376867) comes from recent sales there. The
lowest offer is an **asking price in any condition** and is only used as that.

## Looked at and not used

| Source | Why not |
| --- | --- |
| eBay sold items | The interface for sales is closed to new users, and its licence bars price models. Its pages are never read. The application only links to the search |
| Cardmarket | Daily prices are used for the collection. No archive to test a ranking |
| [PriceCharting](https://www.pricecharting.com/price-guide) | Paid, no past prices by its interface, all data must be deleted at the end. The owner decided against it |
| [Card Ladder](https://www.cardladder.com/terms) | Terms forbid collecting its data |
| 130point | Blocks automatic reading |
| Collectr | No public interface was found |
| [PSA](https://www.psacard.com/publicapi/documentation) | Only looks up single certificates, 100 a day. No population or auction list |
| Auction houses | No common interface; few of the sales are raw cards of $20 to $250 |
| [Google Trends](https://developers.google.com/search/apis/trends) | Interface in alpha, by application |
| Page views of Wikipedia | Refuses addresses that many share, and few characters have an article |
| [Limitless](https://docs.limitlesstcg.com/developer) tournaments | Keys are for public projects. Played cards are mostly not collected ones |
| Reddit | New requests for access ended in October 2026 |
| Publishers' news | No interface. A release calendar would have to be kept by hand |

## How a wrong number is caught

| Danger | What happens |
| --- | --- |
| An answer with most prices gone or changed fivefold | Refused as a whole ([ADR 0067](../adr/0067-sources-that-can-be-replaced.md)) |
| A single absurd price | Not shown as a mover when it changed more than fourfold in a month |
| Sudden rise, perhaps bought up | Never recommended above 25% in 30 days |
| Price without copies for sale | Never recommended when the cheapest offer is over 10% higher |
| Market price above real sales | Never recommended when both are known |
| Thin sales of a 10 | Marked unsure, and not part of the grading list |
| Two printings mixed up | A product number of the source is one printing and finish. Languages are never mixed |
| Something not known | Named as unknown and counted as the middle. Nothing is filled in |

Nobody can tell a manipulated price from a real one with these data alone. The rules only keep away from both.

## What is missing

In order of worth: single raw sales with date and condition, their number per week, past prices of graded copies for
more than half a year, population by month. Each would need a paid source or a contract, which is the owner's decision.
