# 01. Market data integrity audit

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.
> Supervisor: MD-01 was raised from P1 to P0, see [13](13_CRITICAL_FINDINGS.md). MD-03 found 0 checked cards partly because the lab holds no raw medians from OnePrice; for Pokémon it is 0 by design.

Prices of 2026-12-29, outside sources of 2026-12-30. Scripts and raw answers: `evidence/marketdata/`.
Sample with sources: `golden/market_sample.json`.

## Verdict
The app copies its sources correctly: identity, language and printing hold everywhere I looked. The prices themselves
are not equally good. One Piece prices agree with sales, and Pokémon prices from 2017 on are plausible. For older
Pokémon cards the market price is often a thin or old number, up to several times what raw copies sell for, and the
ranking treats it as the
price. Of 20 recommended cards that I could check, 5 (25%) have a price that real sales or its own age put in doubt.
The only safeguard against this, a comparison with raw sales, covers none of the 7,649 ranked cards in the lab and can
never cover Pokémon with the present source. For graded cards, Assetra has stopped listing nearly all eBay sales below
$50, which lifts the
prices of cheap PSA 9 and PSA 10 copies.

## Test matrix
| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| MD-01 | Raw price, Pokémon up to 2016 | Within 25% of sales | 3 of 41 agree, 30 are over 2x off | Fail | P1 | Yes |
| MD-02 | PSA prices near $50 (Assetra) | All sales | eBay sales under $50 missing since May 2026 | Fail | P1 | Yes |
| MD-03 | `is_above_sales` | Checks ranked cards | 0 of 7,649; Pokémon impossible | Fail | P2 | Yes |
| MD-04 | Age of the market price | Known, or limits the rank | 24.5% unchanged 4 weeks; age is ignored | Fail | P2 | Yes |
| MD-05 | Condition of the two prices | Like with like | Near mint price against any-condition offer | Fail | P2 | Yes |
| MD-06 | OnePrice raw medians | One printing each | 7 of 11 gross differences are OnePrice's error | Fail | P3 | Yes |
| MD-07 | Past prices in another currency | Rate of that day | Today's rate for the whole year | Fail | P3 | By reading |
| MD-08 | Buyer's premium in graded sales | One basis | ALT includes 20%; not normalised | Fail | P3 | Yes |
| MD-09 | Raw price, One Piece | Within 25% of sales | 28 of 32 agree, none over 2x | Pass | - | Yes |
| MD-10 | Raw price, Pokémon from 2017 | Within 25% | 12 of 28 agree, 4 over 2x | Unverified | - | Yes |
| MD-11 | Graded links: identity | Right card and language | 2,715 of 2,715 consistent | Pass | - | Yes |
| MD-12 | Lowest offer | Never a sale | Only an asking price everywhere | Pass | - | By reading |
| MD-13 | Duplicates of Assetra and OnePrice | Never added up | Never pooled | Pass | - | By reading |
| MD-14 | Unpaid, signed, withdrawn sales | Left out | Left out | Pass | - | Yes |
| MD-15 | Best Offer, shipping, lots, authenticity | Known | The source does not say | Unverified | - | - |
| MD-16 | Languages and finishes kept apart | Yes | Yes | Pass | - | Yes |

## Method
**Sample.** Seed 20261230, drawn before any outside price was read (`sample.py`). Twelve strata: three markets by four
price bands. In each, 13 cards by systematic sampling from a list sorted by era and rarity (156), plus 30 random cards
from the 107 that the page recommends for any budget, risk and period. In all 186 cards, 34 of them recommended.

**Rule, set beforehand.** Our price divided by the source: agreement within 25%, mismatch above, gross above 2x.
Intervals are 95% (Wilson).

**Matching.**
- Pokémon EN: only when TCGdex names the *same TCGplayer product number* and one Cardmarket product, with the same name
  there. Reverse holos use Cardmarket's own foil figures.
- Pokémon JA: set code and number at TCGdex, then the name at Cardmarket.
- First edition and unlimited were dropped, because Cardmarket mixes them.
- One Piece: OnePrice, by TCGplayer's product number.

**Source values.** Cardmarket: the middle of the 7-day and 30-day averages and the trend, at 1.0597 dollars per euro
(ECB, 2026-12-30). OnePrice: median of sold raw copies.

**A second pass changed the rules after I had seen results.** I looked at each gross mismatch by hand and read 20
PriceCharting pages whose stored copy is of 2026-11-15 or later. This proved three references wrong and they were
dropped (Dewgong H6, Mewtwo EX 163, Jozu Championship 2023). Two were replaced by PriceCharting (Kingdra H14, Venusaur
EX 141) and five unmatched cards were added. The first pass is kept in the sample: 99 verified, 58% off, 35% gross. The
second pass hardly differs: 101 verified, 57% off, 34% gross.

**101 of 186 verified.** The other 85: no safe match at TCGdex or Cardmarket for the rest of Pokémon, mostly old
Japanese sets; for One Piece no raw median, two finishes under one number, or not listed (gold DON!! cards); and the
three dropped ones.

## Results of the raw sample
| Stratum | Verified | Agree | Mismatch | Gross | Off by over 25% | Gross | Median ratio |
| --- | --- | --- | --- | --- | --- | --- | --- |
| All | 101 | 43 | 24 | 34 | 57% (48-67%) | 34% (25-43%) | 1.32 |
| Without the 30 extra recommended | 84 | 38 | 20 | 26 | 55% (44-65%) | 31% (22-41%) | 1.26 |
| Recommended | 20 | 6 | 6 | 8 | 70% (48-85%) | 40% (22-61%) | 1.70 |
| Pokémon EN | 35 | 3 | 8 | 24 | 91% (78-97%) | 69% (52-81%) | 3.21 |
| - $20-50 | 9 | 1 | 2 | 6 | 89% (56-98%) | 67% (35-88%) | 2.26 |
| - $50-100 | 10 | 1 | 2 | 7 | 90% (60-98%) | 70% (40-89%) | 3.27 |
| - $100-250 | 9 | 0 | 1 | 8 | 100% (70-100%) | 89% (56-98%) | 4.53 |
| - $250-2000 | 7 | 1 | 3 | 3 | 86% (49-97%) | 43% (16-75%) | 1.98 |
| One Piece EN | 32 | 28 | 4 | 0 | 12% (5-28%) | 0% (0-11%) | 1.04 |
| - $20-50 / $50-100 | 10 / 8 | 10 / 7 | 0 / 1 | 0 / 0 | 0% / 12% | 0% / 0% | 1.01 / 1.07 |
| - $100-250 / $250-2000 | 7 / 7 | 5 / 6 | 2 / 1 | 0 / 0 | 29% / 14% | 0% / 0% | 1.19 / 1.12 |
| Pokémon JA | 17 | 7 | 8 | 2 | 59% (36-78%) | 12% (3-34%) | 1.25 |
| - $20-50 / $50-100 | 5 / 3 | 1 / 3 | 3 / 0 | 1 / 0 | 80% / 0% | 20% / 0% | 1.46 / 0.98 |
| - $100-250 / $250-2000 | 4 / 5 | 1 / 2 | 2 / 3 | 1 / 0 | 75% / 60% | 25% / 0% | 1.22 / 1.25 |
| Pokémon up to 2016 | 41 | 3 | 8 | 30 | 93% (81-97%) | 73% (58-84%) | 3.06 |
| Pokémon from 2017 | 28 | 12 | 12 | 4 | 57% (39-73%) | 14% (6-31%) | 1.24 |

**These are discrepancy rates, not error rates.** Cardmarket averages every condition and language, while TCGplayer's
price is for a near mint English copy. For old cards this alone can explain a factor of two or three.
The One Piece rate is flattering for another reason: OnePrice uses sales from TCGplayer as well as from eBay.

## Findings

### MD-01 (P1) The market price of older Pokémon cards is often not what raw copies sell for
`tcgcsv.py` `_quote` takes `marketPrice` as it is. `ranking.py` `_listing` and `intelligence/service.py`
`_price_to_pay` use it as the price to rank and to pay.

I looked at all 34 gross mismatches. "US sales" are the six newest raw sales on PriceCharting, mostly from eBay.

| Cause | Cards | Which |
| --- | --- | --- |
| Our price is above all six US sales | 11 | Ho-Oh HGSS01, Crobat 6 reverse, Articuno, Palkia G, Togepi reverse, Venusaur EX 141, Hypno, Ash-Greninja XY133, **Raichu 15/123**, **Blaziken 5/108**, **Lugia EX BW83** |
| Stale, 16 and 23 weeks without change | 2 | **Squirtle 96/127 reverse**, **Slugma 77/109 reverse** |
| Sudden step in a thin market, offers far lower | 2 | Totodile 5/12 ($3 to $145 in five months, offer $38), Lucario 14/95 reverse ($37 to $100 in five weeks, offer $28) |
| Supported by US sales; Europe or condition | 6 | **Deoxys 2/106**, **Blaziken 1/106 reverse**, **Slowking 14/115 reverse**, Weedle, Tatsugiri staff, Mega Feraligatr JA |
| Not decided, no current third source | 13 | Kingdra Prime, Shelgon, Gyarados G, Gorebyss and nine others |

Bold: recommended. Weedle and Tatsugiri are supported only by TCGplayer's own sales. Gorebyss had sales of $10 to $41
in an older copy of the page.

Clear cases:

| Card | Our price | US raw price | Newest US sales |
| --- | --- | --- | --- |
| Ho-Oh HGSS01 | $199.99, was $46 in October | $38 | $25 to $75 |
| Ash-Greninja EX XY133 | $91.28 | $30 | $7 to $39 |
| Lugia EX BW83, recommended | $76.46 | $28 | $13 to $50 |
| Articuno 1/100, Majestic Dawn | $80.36 | $30 | $20 to $45 |

**Recommended cards.** Of the 20 verified, 5 are contradicted: Lugia EX BW83, Raichu 15/123, Blaziken 5/108,
Squirtle 96/127 and Slugma 77/109. That is 25% (11-47%). Carried over to all 107 it would be roughly 12 to 50 cards,
but this is an extrapolation from a small sample that leaves out what could not be matched.

Only the Lugia is a clear case. The dearest US sales of Raichu ($29) and Blaziken ($39) are close to our $34 and $42, so
condition may explain these two. Squirtle and Slugma are cases of age, with a European price of a quarter to 40% of
ours.

**What it costs.** The app tells the user to pay the market price or more. A buyer of the Lugia at $76 pays about $26
more than the dearest of the last six sales. The past results are measured with the same price, so a gain on paper may
not be reachable in a sale. I did not measure how much of the tested advantage depends on this.

Remedy: for sets up to 2016 ask for a second source before recommending, for example the Cardmarket files that
`marketplaces/cardmarket.py` already reads. Without one, mark the card as unconfirmed and leave it out of the basket.

### MD-02 (P1) Assetra has hardly any sales under $50, so cheap grades look dearer
`assetra.py` `about` stores what the source lists, and `rules.py` `careful_price` takes the median.

- Stored PSA 10 sales: 23 from $45 to $50, but 368 from $50 to $55. PSA 9: 8 against 336.
- Sales under $50 by month: 1,036 in April 2026, 3 in May, 1 in June, at most 39 a month since. In the 40 cards that I
  read again, all 8 December sales under $50 are from ALT and none is from eBay. My conclusion is that the source
  stopped
  taking cheap eBay sales at the end of April. It does not say so anywhere that I found.
- Against OnePrice, for One Piece PSA 10: cards that we price under $75 are a median of 24% too high, and 30 of 61 are
  over 25% too high. From $75 to $150 none of 25 is. That pattern is what a cut at $50 produces.
- PriceCharting: Mega Lucario ex 160/132 PSA 9 $22, ours $44. Mega Latias ex 163/132 PSA 10 $49, ours $61.
- 73 of the 301 cards without a caution have a PSA 10 price of $50 to $75, and 84 a PSA 9 price in that range.

**Recommended for grading.** The page shows six cards. For Drampa 184/162 we use $54 for a PSA 9, and PriceCharting has
$45 with six of eight sales below $50. With $45 its average falls from +$5.02 to -$0.05, so it leaves the list. Aipom
211/182 rests on four PSA 9 sales, $19.99 to $165, two of them from the time before the cut; at $20 its average of $3.89
becomes -$0.78. The $20 is my assumption from its two cheap sales. So one of six is wrong and one is doubtful.
The number of sales in 90 days is cut as well, which marks some cheap cards "unsure" for no good reason.

Remedy: treat a median under about $75 from this source as an upper limit, not as a price, and never as "sure". Add a
watch that compares the share of sales just below and just above a round number. Ask Assetra.

### MD-03 (P2) The check against raw sales reaches almost no ranked card
`docs/research/MARKET_SCORING_FORMULAS.md` lists "Market price far above what raw copies sold for" as a reason to leave
a
card out. `PriceProduct.sold` is filled only by `medians.count_sales`, from OnePrice, and `collect_medians._due` asks
only for **owned** cards. OnePrice has only English One Piece.

| Market | Ranked | With a raw sales check in the lab | At most, if every ranked card were asked |
| --- | --- | --- | --- |
| Pokémon EN | 5,328 | 0 | 0 |
| Pokémon JA | 1,603 | 0 | 0 |
| One Piece EN | 718 | 0 | 516 (72%) |

On a live server it is the number of owned One Piece cards that are ranked. Asking for all 718 takes 15 requests of the
45 a day. It would then flag 158 of 516, but only 7 of the 94 with a score from 80, and neither of the two recommended
ones that have a median. The sentence in the documents says "when both are known"; the page does not say how rare
that is. Remedy: ask for all ranked One Piece cards, and say on the page that Pokémon has no such check.

### MD-04 (P2) Old market prices are ranked like fresh ones
Share of ranked cards whose market price is identical in every weekly file (`stale.py`):

| | 4 weeks | and the lowest offer moved | 8 weeks | and moved | 13 weeks | and moved |
| --- | --- | --- | --- | --- | --- | --- |
| All 7,649 | 24.5% | 17.1% | 10.6% | 9.0% | 3.6% | 3.2% |
| Pokémon EN | 23.3% | 18.1% | 9.6% | 8.7% | 2.5% | 2.5% |
| Pokémon JA | 37.1% | 19.9% | 18.5% | 13.8% | 8.6% | 7.0% |
| One Piece EN | 4.9% | 3.3% | 1.0% | 0.7% | 0.6% | 0.6% |
| Released 2004 to 2010 | 42.1% | 31.1% | 19.4% | - | 5.8% | 5.4% |
| The 107 recommended | 19.6% (21) | 15 cards | 7.5% (8) | 7 cards | 1.9% (2) | 2 cards |

The eight at 8 weeks or more: Latias δ reverse, Golduck δ reverse, Houndoom (Neo Discovery, 1st edition), Jirachi 2005
(Gonzalez), Kingdra (Team Rocket Returns), Deoxys 2/106, Squirtle 96/127 and Slugma 77/109. All eight are in a basket.

How it enters:
- **Pay** is the market price or the cheapest offer, if higher. A market price that is too low is thereby repaired, one
  that is too high is not.
- **Score**: `offers` is the cheapest offer over the market price. When offers rise and the price stands still, the card
  rises in the ranking. Of the stale cards in the top fifth, 39% have an offer at or above the price, against 21% of
  the others.
- **Change in 30 days** is 0, so `jumped` cannot fire until the first new sale.

Overall it is no systematic boost: 18% of the stale and 21% of the other cards score 80 or more.
The page says for every card that the price "can be weeks old", but not for which one. The snapshots already hold the
day of the last change. Remedy: show it, and do not recommend above 8 weeks.

### MD-05 (P2) A near mint price is compared with an offer in any condition
TCGplayer's market price is for near mint copies, `low` is the cheapest copy in any condition. The code comment says so,
the page does not. For 16% of ranked cards the offer is at half the price
or less, and for 7% it is above it. Among the recommended, it is above the price for 36 of 107.
Consequence: "few cheap copies are left" partly measures whether anybody sells played copies. For a buyer the
opposite error matters more: the cheapest offer shown next to the price may be a damaged card. Remedy: say
"any condition" beside the offer.

### MD-06 (P3) OnePrice's raw median can be of another version
All 516 One Piece cards with a raw median: median ratio 1.06, 99 off by over 25%, 11 gross. I read the single
sales of these 11:
- OnePrice is wrong in 7. Examples: Nami OP01-016 parallel, median $97 while the cheapest offer is $342 and eBay sold
  one
  at $461; Bonney OP08-105, sales near $25 mixed with one at $165; Jozu, median $47 while its three newest near mint or
  lightly played sales are $175 to $200.
- TCGplayer is wrong in 4: Kung Fu Jugon ($30.16, sold at $8), Gum-Gum Jet Pistol ($21.27, sold at $9), Luffy OP07-091
  ($152, sold at $70) and Luffy Red Bull ($357, sold at $111). None scores above 46, because `offers` pushes them down.

`TOO_FAR` rightly keeps such a median from replacing a price. `_price_to_pay` uses `is_above_sales` without that limit,
so it would drop the 7 correct cards too. That errs on the careful side.

### MD-07 (P3) Past prices use today's exchange rate
`intelligence/api.py:205` takes one rate from `currencies.latest`, and line 327 multiplies a year of history with it. In
shekels or euros the line shows the dollar path in another unit, not what the card cost then. `currencies.on_days`
exists
and is used for purchases. Ranking and advice are in dollars throughout and not affected. Remedy: use it, or say so.

### MD-08 (P3) Graded sales are on different bases
42 of 43 ALT sales are a whole dollar amount plus exactly 20%, so they include the buyer's premium. For eBay there is
none. ALT, Fanatics and Goldin make up 13% of the sales of the 40 cards. 124 of 7,500 stored sales have fractions of a
cent, so the source converted them from another currency; the rate and its day are unknown. The effect on a median of
five to ten sales is small.

## Graded sample
**Identity.** 40 cards were read again at Assetra: the six recommended and 34 systematic ones by market and price. All
40
are the right card, set, number and language. All 2,715 links agree in number and language, none is used twice. Four
names share no word, and all four are only spelled differently.

**Price.** 171 PSA prices of our rule against a second source, all in the CSV:

| | Verified | Agree | Mismatch | Gross |
| --- | --- | --- | --- | --- |
| One Piece PSA 10, OnePrice | 120 | 84 | 28 | 8 |
| One Piece PSA 9, OnePrice | 39 | 24 | 12 | 3 |
| Pokémon EN PSA 10, PriceCharting | 6 | 5 | 1 | 0 |
| Pokémon EN PSA 9, PriceCharting | 5 | 4 | 1 | 0 |

Off by over 25%: 53 of 171, 31% (25-38%). The median ratio is 1.02 for a 10 and 1.05 for a 9 in One Piece. Seven of the
eight gross PSA 10 differences are cards at $24 to $33 that we price at $51 to $69 (MD-02). The eighth is Newgate
OP16-003, $182.50 from three sales against $61 from five.
These sources all draw on eBay, so agreement shows correct handling, not an independent market.
Only 11 Pokémon prices were current; other stored pages were up to 18 months old. No Japanese graded price was verified.

**What the source says about a sale, and what the code can see**

| Question | Source | Code |
| --- | --- | --- |
| Auction or fixed price | Yes, with number of bids | Not kept |
| Best Offer accepted, and at what price | No, only "Fixed price" | Cannot know |
| Unpaid, signed, error | A remark in `copy` | Left out by `_counts` |
| Cancelled later | The sale disappears | Card facts are replaced as a whole; `withdraw_collected` for owned cards |
| Relisted, sold again | Two records, two eBay numbers | Counts twice; 102 of 7,500 share card, grade, day and price |
| Lots | Kept apart by the source | Not checked. PriceCharting has one lot in a single card's list |
| Shipping | Not stated | Not named. A raw purchase does add $5 |
| Authenticity | Slab and grade only | Nothing checks the certificate |

## What holds
- **Offers are never sales.** `low` is used for `offers`, the 10% rule and the price to pay, never as proof of value.
- **No double counting.** `registry.sales_source` allows one source of single sales. `graded_values.choose` picks ours
  or the source's median and never pools them. The buying path uses Assetra alone. In 376 records no eBay item appeared
  twice.
- **Separation.** One product number and finish is one price. Languages are separate markets, and
  `of_ungraded` leaves out products with two finishes.
- **A missing rate is never taken as 1** (`Rates.convert`).
- **Dearer PSA 10 prices.** For the four Pokémon cards above $75 with a current page, ours was within 21%.
- 8 sales that were stored a day earlier were no longer shown for the 40 cards. A new reading replaces them.

## Limitations
- Cardmarket has no condition or language in its averages. It can show that a price is doubtful, not that it is wrong.
  My conclusions on single cards rest on PriceCharting, whose raw sales also mix conditions.
- PriceCharting was read through a fetch tool that returns stored copies. I used only those of 2026-11-15 or later, and
  mostly for cards that had already failed, so the 20 pages are no random sample.
- Pokémon JA rests on 17 cards, none before 2017. **Old Japanese cards are unverified.** Gold DON!! cards, which make
  up much of the One Piece top, are unverified as well: OnePrice does not list them.
- One Piece has no fully independent source. OP Box Index gives Japanese asking prices for raw cards and few PSA 10
  prices, and was not used. A Cardmarket product cannot be told apart by version there.
- The lab holds no owned cards. How many ranked cards a live server checks against sales is unknown.
- Requests: Assetra 43, OnePrice 40, TCGdex about 300, Cardmarket 4 files.

## Sources
- [Cardmarket price guide](https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_6.json) and
  [product list](https://downloads.s3.cardmarket.com/productCatalog/productList/products_singles_6.json)
- [TCGdex](https://api.tcgdex.net/v2/en/cards/swsh7-215), [Frankfurter](https://api.frankfurter.dev/v1/latest)
- Prices by [OnePrice](https://oneprice.io), [its interface](https://oneprice.io/api)
- [Assetra](https://assetra.co/search.md), [OP Box Index data](https://opboxindex.com/free-data.html) (CC BY 4.0)
- PriceCharting: [Ho-Oh](https://www.pricecharting.com/game/pokemon-promo/ho-oh-hgss01),
  [Lugia EX](https://www.pricecharting.com/game/pokemon-promo/lugia-ex-bw83),
  [Ash-Greninja](https://www.pricecharting.com/game/pokemon-promo/ash-greninja-ex-xy133),
  [Drampa](https://www.pricecharting.com/game/pokemon-temporal-forces/drampa-184). The others are in the CSV.
