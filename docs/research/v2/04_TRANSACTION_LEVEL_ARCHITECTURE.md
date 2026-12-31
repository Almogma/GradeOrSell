# 04. Data integrity and single sales

## The integrity layer
`intelligence/integrity.py` decides whether a price says anything about today. The first reason counts, and what cannot be
answered is a fault. On the prices of 2026-12-29, between $20 and $2,000:

| Check | Limit | English Pokémon | One Piece | Japanese Pokémon | Finding |
| --- | --- | ---: | ---: | ---: | --- |
| No normal card: deck copies, jumbo | [02](02_CANONICAL_CARD_IDENTITY.md) | 150 | 1 | 7 | TC-07 |
| Too young | 365 days since the first price | 476 | 282 | 736 | TC-02 |
| Stale | Not seen for more than 3 days | 0 | 0 | 0 | AR-01, AR-09 |
| Another currency | Not in dollars | 0 | 0 | 0 | MM-10 |
| Standing | The same price for 8 weeks | 732 | 15 | 326 | MD-04, MF-10 |
| No history | No price of a month ago | 32 | 7 | 100 | AR-02, AR-10 |
| Contradicted | A second source is more than 25% away | not run | not run | not run | MD-03 |
| Not confirmed | A set before 2017 without a second source | 4,532 | 0 | 783 | MD-01 |
| No offer | None up to 1.1 times the price | 63 | 52 | 64 | |
| **Ranked** | | **1,035** | **614** | **490** | |

“Not run”: the copy of the market used by the author holds no second source.

Why these limits:
- **3 days.** The source publishes daily, and two missed days are no reason to stop.
- **8 weeks.** The audit's proposal. A quarter of the English prices stood still for four weeks, which is ordinary.
- **2017.** The audit compared 41 cards of sets up to 2016 with a second source, and 3 agreed within 25%. Newer cards
  agreed in the middle. It is a line drawn by a sample, not a law.
- **25%.** The auditor's own measure of agreement.

**Why threefold.** The limit was twofold for a day, and the independent retest found that it refuses ordinary releases: before a set is out its
prices are guesses of few sellers, and on the day itself most cards of 3 of 10 releases of 2026 fell by half. At three times none
of them is refused. A source that gives euros or pounds as dollars is not seen by this check. No limit could tell that from a market.

**With a second source** for One Piece, the retest found that 435 of 614 ranked cards have one, and that 84 of them are left out, all because
the price is above the sales.

For the first three weeks after an update no card has weekly offers, so its score rests on three parts and names the fourth as unknown.

A price that is stale, stands or has another currency does not speak for other cards either. An unconfirmed old card
does: its level is in doubt, its change is not.

## The way of a price
| Step | Guard | Finding |
| --- | --- | --- |
| Fetch | About one set at a time: prices that mostly moved threefold, lost their value or changed their currency are held back, and the rest is saved | AR-16, MM-10, R2-01 |
| | When this is most of the answer, all of it is refused, until a person trusts it | AR-16 |
| | Once the source has said the same for three days since it was first held back, and the rest goes on, a set is taken as it is. Its cards jumped or fell, so no list shows them for a month | R2-01, R2-06 |
| | An answer that breaks off is kept, its job fails and it is asked for again | AR-04 |
| Past days | One damaged file no longer stops the days before it. It is given up after five times | AR-07 |
| Rank | Starts when prices came, not beside them. A killed run is made up for within the hour | AR-05, AR-15 |
| | A source that is switched off takes its ranking along | AR-08 |
| Record | The first ranking of a month from fresh prices, for each market. The database refuses to change it | AR-06, SA-08 |
| Watch | An alert when one market stops, and when the ranking fails for a day | AR-03, AR-11 |
| | The heartbeat comes from the worker itself, not from its queue | AR-14 |

## Single sales
`market_sales` holds one row for each completed sale, and the application never writes one that no source reported.

| Asked for in the brief | Column | When the source does not say it |
| --- | --- | --- |
| Canonical card | `product_id`: a printing with its set, number, language and finish ([02](02_CANONICAL_CARD_IDENTITY.md)) | The sale is held back as `unclear` |
| Marketplace, listing, address | `marketplace`, `listing_id`, `url` | Empty |
| Day of the sale | `sold_on`. The sources give no time of day | Refused |
| Price, original price, accepted offer | `price`, `list_price`, `is_accepted_offer` | Null |
| Currency, shipping, buyer's premium | `currency`, `shipping`, `buyer_premium` | Null. Never estimated here |
| Condition, company, grade | `condition` only as the marketplace states it, `grading_company`, `grade` | Null, and not “near mint” |
| Kind of sale | `sale_format` | `unknown` |
| State | `held_back`: null when it counts, else the reason | |
| Retrieved, original record | `retrieved_at`, `record` | |

The five kinds of number have tables of their own, so none can pass for another:

| Kind | Where |
| --- | --- |
| Completed sales | `market_sales`, and what users recorded themselves in `sales` |
| Asking prices | `price_offers`, `market_offers`, the column `low` |
| Aggregates | `price_products.amount`, `graded_medians` |
| A provider's own value | `market_cards.ten_estimate`. It only decides what to ask about first |
| Unverified observations | `market_sales` with a reason in `held_back` |

A sale is held back when it has no price, lies in the future, has another currency, is of a graded copy, is marked by its
source as odd, is of another card or lot, leaves its printing open, is of a worn copy, or is the same listing on the same
day for the same amount. It stays in the table, and is judged again whenever its source reports it again.

Nobody reads these titles before their price counts, so more is held back than for offers (R3-02):
- A first edition or a card without a shadow is another card, unless the printing says so. A printing that has editions needs its own
  in the title.
- Signed, altered, stamped and misprinted copies, and reprints such as Celebrations.
- Every word for a played copy, also “EX condition”, “excellent” and PL.
- A condition that a marketplace states in words that are not in the list. It is not the same as none.

A card whose answer cannot be read waits for a day, and the others get their turn. After three in a row the run fails, so that
the alert about failed work can see it (R3-01).

**A few sales against a price.** Five are needed for a value. Three or four that lie over a quarter away from the market price are
no value, and still keep the card out of the ranking as `contradicted` (R3-05). Three or four that agree confirm nothing.

| Source | What it adds | State |
| --- | --- | --- |
| Assetra | Each PSA 9 and 10 sale that is read for cards to buy, with its place and address | On, wherever graded sales are on |
| PokeInvest | Raw sales of English Pokémon cards, 9 cards a day without a key and 16 with a free one | Built, off until the owner says yes |
| OnePrice | No single sales, but medians with their number. Now also for One Piece cards that nobody owns | On, wherever graded sales are on |

Not proven: with the invented answers of the tests everything arrives. The real interface was read by hand on
two cards, and has not run for a day.
