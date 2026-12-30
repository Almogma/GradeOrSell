# 13. Critical findings

Three P0 and ten P1 findings are open. Any one of the P0 findings fails the audit by the owner's own rule: "A
recommendation generated from incorrect or misidentified market data must automatically fail the audit."

## P0
### TC-01 Gold DON!! cards of all characters count as one character
- **Where:** `intelligence/signals.py`, `character_of`: brackets are cut off, and the name stands in them.
- **Seen:** 76 ranked cards share the character "don!! card". They are 31 of the 72 cards in the top tenth of One
  Piece and 14 of the top 20. The page then says "103 other cards of it cost $10 or more", which is untrue. In the
  default basket of $500 one of them is recommended.
- **Why critical:** misidentified data lifts the score, and the score chooses what is recommended.
- **Repair:** read the first bracket for these names, or leave them out of both character parts.

### TC-02 Promos of 2026 pass as four years old
- **Where:** `marketplaces/tcgcsv.py`, `parse_group`: the date of the group, which is 2022-09-30 for all One Piece
  promos. `signals.py`, `OLD_ENOUGH` and `SETTLED` then never apply.
- **Seen:** 106 of 718 ranked One Piece cards had no price a year before, 101 of them in that group. 16 can be
  recommended. The default basket holds Jewelry Bonney (Heroines Battle), first priced in March 2026. Signals of
  June 2026: such young promos lost a median of 61% in 26 weeks.
- **Why critical:** the page says that younger cards are left out because they usually fell, and recommends them.
- **Repair:** take the first day with a price as the release date when the group is a collection of promos.

### MD-01 The price of older Pokémon cards is often not what copies sell for
- **Where:** `tcgcsv.py` `_quote`, used in `ranking.py` `_listing` and `service.py` `_price_to_pay`.
- **Seen:** of 41 cards up to 2016 that could be checked, 3 agreed within 25% and 30 were more than twice as dear as
  the second source. 11 were above all of their six newest US sales. Lugia EX BW83 has a score of 99.96 at $76.46;
  its newest sales were $13 to $50. Five of 20 checkable recommended cards are in doubt, one clearly wrong.
- **Limit:** the second source is mostly European, so these are differences and not proven errors for each card.
- **Repair:** no recommendation for sets up to 2016 without a second source that agrees.

**Why the supervisor raised these three from P1.** The reviewers argued that the loss for each card is tens of dollars, that
a buyer sees the real price in the shop, and that the past results hardly change without DON!! cards, promos and tournament
decks (PM-17). That is all true. But the owner defined P0 as a wrong recommendation caused by wrong data, whatever the
amount, and wrong recommendations are on the page.

## P1
| Id | Finding | Where | Repair in short |
| --- | --- | --- | --- |
| AR-01 | Prices 30 days old are ranked under today's date and fill a basket; nothing on the page says so | `ranking.py` `_products`, `_row` | Rank only prices of the last 3 days; show the day of the prices; else no basket |
| MD-02 | Assetra has listed hardly any eBay sale under $50 since May 2026, so cheap PSA 9 and 10 look dearer. Drampa would leave the list | `assetra.py` `about`, `rules.py` `careful_price` | Under $75 a median is an upper limit and never "sure" |
| GE-01 | The six cards on the grading list rest on an assumed 60% of PSA's rate; at 52% none is left | `rules.py` `SHARE_OF_RATE` | Show 40, 60 and 80%; list only what pays at a lower bound |
| GE-02 | No postage to the buyer, and 20 cards assumed in each parcel. $5 postage turns the mean of the six to -$5 | `scenario.py:121` | Batch size, PSA's postage table, a field for postage |
| GE-04 | `/worth-grading` takes PSA's population as the chance of a grade: 84 cards recommended against 17 | `worth.py` `judge` | The same share as elsewhere, or only the break-even chance |
| PM-03 | Nearly all advice to buy comes from the one-year period, which holds 2 to 2.6 separate periods. At 13 weeks the top ten lost 11 to 28% | `outlook.py`, `basket.py` `is_worth` | Print the number of periods; mark one year as not tested enough |
| PM-04 | "Lost money: 4%" becomes 31 to 44% with the first weeks, postage and a sale under the market | `market-view.tsx:26` | Remove the column |
| PM-05 | One Piece cards from 80 lost a median of 47% from June to December 2026. The page showed about even, and -40% as the worst tenth | `outlook.py`, `panel.py` `signals()` | Use all weeks; show no range while the market is outside it |
| MM-06 | One cheap copy bought and one odd sale of another card put 3 of 3 cards into the default basket, without a warning | `signals.py` `rank` | Median of past offers; limit the change of each neighbour |
| PO-01 | Daring for 6 months buys up to $1,740 of cards for a usual gain of $43, which $5 postage turns into -$82 | `basket.py` `is_worth` | A least gain, postage, a sale under the market |

## Changes and disagreements
| Matter | Decision of the supervisor |
| --- | --- |
| GE-03, P1 to P2 | Purchase cost is counted when keeping raw is compared with grading. 11 of 301 texts are wrong, but none of these cards is shown today |
| AI-02, P1 to P2 | "In the past that alone was no bad sign" is contradicted in two of three markets. No number or choice depends on it |
| AR-01, SA-02, UX-01, MM-18 | One defect with three severities. P1: it needs an outage, but then everything on the page is wrong |
| PM-18 (P3) and TC-02 | The same cause. 19% counts all rows of the backtest, 13.5% the cards of one day without any price line, 106 of 718 those without a price a year before |
| MF-04 and AI-03 | 84 of 133 counts cards one can buy, 231 of 246 all ranked cards with that sentence. Both are right |
| PM-06 and AI-15 | "Breadth alone earned more" is partly the score itself, which breaks its ties. It is no proof against the score |
| PM-17 against TC-01 and TC-02 | The average holds without these cards. That does not excuse a wrong single recommendation |
| MD-03, 0 of 7,649 | The lab has no raw medians of OnePrice, so the number is too hard on the live server. For Pokémon it is 0 by design |
| An early warning to the owner | The supervisor first told the owner that "keep it raw" texts on the page were wrong. The check disproved it for shown cards, and the message was corrected |

## All other failures
The severity is that after the supervisor's review. "Also" names the same defect in another report. SA-12 and SA-13
were told to the owner only, by the project's rule on security.

| Id | What | Seen | Severity | Report |
| --- | --- | --- | --- | --- |
| AI-02 | `against_falling` | Contradicted in 2 of 3 markets | P2 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-04 | `for_comparables` | A model; 75% have no other such card | P2 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-05 | `for_offers` | One offer; 10% or more below market for 44% | P2 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-06 | `graded_unknown`, `graded_unsure` | Wrong for thin grades and for a flood of tens | P2 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AR-02 | `jumped` guard in an outage | 26 flags became 0; 7 such cards became pickable | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) (also MF-18) |
| AR-03 | One market stale | 960 products 10 days old, 0 alerts | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-04 | Truncated answer of a part | 24 of 960 products, job "succeeded" | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-05 | Order of jobs at a worker start | Ranking first, slot used up for up to 6 h | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) (also SA-06) |
| AR-06 | Record of the month | Kept from 30-day-old prices, for ever | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) (also SA-07) |
| AR-07 | One damaged archive | All older days blocked, for ever for a 1st | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-08 | Source of prices switched off | Old ranking and basket still shown | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) (also SA-04) |
| AR-09 | Product gone from the source | 91 gone cards ranked at their last price | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-10 | History missing | Basket of 12; only a caution per card | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-11 | Ranking fails again and again | On the System page only, no alert | P2 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| GE-03 | "Keep it raw or grade it?" | Purchase price is counted | P2 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| GE-05 | Import VAT on return | Neither on this page | P2 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| GE-06 | Raw price used for grading | `amount`, offers and sales ignored | P2 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| GE-07 | One average | Not shown; it is 53 to 84% | P2 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| GE-08 | `/worth-buying` and price alerts | 118 of 126 lose on average | P2 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| MD-03 | `is_above_sales` | 0 of 7,649; Pokémon impossible | P2 | [01](01_MARKET_DATA_INTEGRITY_AUDIT.md) (also MM-13) |
| MD-04 | Age of the market price | 24.5% unchanged 4 weeks; age is ignored | P2 | [01](01_MARKET_DATA_INTEGRITY_AUDIT.md) |
| MD-05 | Condition of the two prices | Near mint price against any-condition offer | P2 | [01](01_MARKET_DATA_INTEGRITY_AUDIT.md) |
| MF-04 | Reason "Character rising" | 84 of 133 buyable OP cards: it fell | P2 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) (also AI-03) |
| MF-05 | Stability of top 10 and basket | 59% of the basket changes in a week | P2 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) |
| MF-06 | Extreme changes of other cards | 273 suspect prices move 214 cards over 80 | P2 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) |
| MF-07 | Usual gain by band | EN, 90+, $50-70: 58%, shown 72% | P2 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) |
| MF-08 | Market crash | Same percentages after -50%; basket still full | P2 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) |
| MF-10 | Cards that do not trade | 155 of 950 buyable EN stood still | P2 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) (also MM-17) |
| MM-01 | Buy out the cheapest offers | 33% of EN cards below 80 pass 80 | P2 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| MM-02 | One high sale of another of the character | 73 to 88 for a $5 fee | P2 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| MM-03 | All others of the character rise 24% | 55 to 92; the others jumped, still count | P2 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| MM-04 | Own jump older than 30 days | No flag, no caution, even after a threefold rise | P2 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| MM-07 | Fake scarcity: offer at 1.09 times | "Few cheap copies are left" | P2 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| MM-09 | Wrong identity, $0.25 card at $150 | Withheld; its sibling goes 73 to 94.5 | P2 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| MM-11 | Reprint or correction, -40% | Score 97.2 to 99.7, enters the list | P2 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| PM-06 | Breadth "alone" | Ties are broken by the score | P2 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) |
| PM-07 | Jump filter | Only for the score | P2 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) |
| PM-08 | "First half held x% of the second" | 35 / 62 / 100% of outcomes in half 2 | P2 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) |
| PM-09 | Missing exit prices | Dropped: 15% of PKM ja; document names 0.12% | P2 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) |
| PM-10 | Japanese Pokémon | Not shown; score below breadth at a year | P2 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) |
| PO-02 | Tax for one parcel | Up to $212 over; not disclosed | P2 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-03 | `CONSIDERED = 150` | Up to 30% below it | P2 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-04 | "Kept: nothing more meets the limits" | 24 cards still fit at $1,000; cap of 25 not told | P2 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-05 | Large budgets | Second $2,500 earned 7%, hard costs: a loss | P2 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-06 | Price to pay | Median offer is 17-51% dearer; $500 becomes $656-916 | P2 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-07 | Basket range "in 8 of 10" | Practically never below low; middle too low | P2 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| SA-01 | Tests of the rules | 43 of 66 mutants survive | P2 | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |
| SA-03 | Tax warning, `reasons.ts:31` | 10 of 13 cards wrongly warned in ILS and JPY | P2 | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) (also UX-09) |
| SA-05 | `_records` | 96,408 rows for each call after a year | P2 | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |
| TC-03 | `character_of`, owners, tag teams, forms | 17% EN, 19% OP, 27% JA wrong or no character | P2 | [16](16_TCG_SPECIFICS.md) |
| TC-04 | Basket limit per character | Six under six names pass; none in 45 real baskets | P2 | [16](16_TCG_SPECIFICS.md) |
| TC-05 | Comparables with no peer | Card compared with itself; 28% of OP top tenth has < 4 peers | P2 | [16](16_TCG_SPECIFICS.md) |
| TC-06 | "Cheap" by the character's premium | 25% EN, 14% OP, 35% JA of top tenth is not | P2 | [16](16_TCG_SPECIFICS.md) |
| TC-07 | Non-standard products | World Championship and jumbo cards ranked as normal | P2 | [16](16_TCG_SPECIFICS.md) |
| TC-08 | Reprints and print waves | Not seen; one general sentence on the page | P2 | [16](16_TCG_SPECIFICS.md) |
| TC-09 | Bans and rotation | Not seen and not disclosed | P2 | [16](16_TCG_SPECIFICS.md) |
| UX-02 | Cautions of a falling card | A card that fell by half in a year has none | P2 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-03 | Default period | 1 year is chosen, the 3 month losses are not stated | P2 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-04 | Empty basket | "A larger budget changes that" where none does | P2 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-05 | "in 8 of 10" | Held 64 to 79%; for a basket it is no such range | P2 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-06 | "One card or several?" | Always the 1 year table, also at 6 months | P2 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-07 | Buy raw, send to PSA | Green gains, "40% chance of a 10", no word on testing | P2 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-08 | "cards meet the limits" | 9 of 18 break the limit for one card | P2 | [10](10_UI_AND_UX_AUDIT.md) |
| AI-09 | "Buying what rose... worse than random" | Not for Japanese Pokémon (3 of 6 cases) | P3 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-10 | "that was the larger part of the gain" | In 3 of 6 cases at a year | P3 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-11 | `invalid_*` | The same four for all; one has already happened | P3 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-12 | `against_narrow` | 43% of these English Pokémon have 5 or more others | P3 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-15 | Score against breadth alone | Breadth alone earned more in 10 of 18 cases | P3 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AR-12 | "91 days ago", new installation | 119 days on 2026-12-30; 91 to 121 in 2026 | P3 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-13 | METHOD changed in a month | Not mixed in a month, but listed without a label | P3 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-14 | Heartbeat while sources are slow | Reported missing although two processes work | P3 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-15 | Child killed while ranking | Old ranking stays whole; skipped until next slot | P3 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-16 | All prices times 4, or a quarter | Accepted; the limit is 5 times | P3 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| GE-09 | Tax limit | Goods plus $5 | P3 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| GE-10 | No-grade returns | Missing | P3 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| GE-11 | Unknown growth of tens | Passes as no caution | P3 | [03](03_GRADING_ECONOMICS_AUDIT.md) |
| MD-06 | OnePrice raw medians | 7 of 11 gross differences are OnePrice's error | P3 | [01](01_MARKET_DATA_INTEGRITY_AUDIT.md) |
| MD-07 | Past prices in another currency | Today's rate for the whole year | P3 | [01](01_MARKET_DATA_INTEGRITY_AUDIT.md) |
| MD-08 | Buyer's premium in graded sales | ALT includes 20%; not normalised | P3 | [01](01_MARKET_DATA_INTEGRITY_AUDIT.md) |
| MF-02 | Formula document | Seven rules are only in the code | P3 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) |
| MF-09 | Own price falls | Score rises in all of 40 cases at -10% and -20% | P3 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) |
| MM-08 | Bury a card with one offer at $0.01 | 90 to 94% of the buyable cards fall out | P3 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| MM-10 | Other currency or scale in one set | Accepted below 5 times, or with a new label | P3 | [06](06_MARKET_MANIPULATION_TESTING.md) |
| PM-11 | "Tested on 85,514 cards" | 11,856 printings were ranked | P3 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) (also AI-08) |
| PM-12 | Implied forecast (band's middle) | PKM en yes, OP en and PKM ja no | P3 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) |
| PM-21 | `download.py` as documented | `import httpx`, project has httpx2 (known) | P3 | [04](04_PREDICTIVE_MODEL_VALIDATION.md) |
| PO-08 | Card and market limits as promised | One card 100% at $50, 55% at $100 | P3 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-09 | Careful is safer than daring | Not per dollar spent up to $1,000 | P3 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-10 | Basket and grading list | Both use all of it: $489 + $976 at $500 | P3 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-11 | Empty basket at $20 | Reason true, advice "or more risk" false | P3 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-12 | Small budgets, stability | Under $300, $1 more changes most cards in 24-34% of steps | P3 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| PO-13 | Real spread | 27 of 31 baskets hold one market | P3 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| SA-08 | `market_records`, "never changed" | It can: 60 rows updated | P3 | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |
| SA-09 | `test_architecture.py` | Misses 3 of 7 planted violations | P3 | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |
| SA-10 | Constants and evidence table | Copies in the web app and the backtest | P3 | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |
| TC-11 | Fallback to the whole market | Mixes 1999 to 2023; 4.5% EN, 11.7% JA of ranked | P3 | [16](16_TCG_SPECIFICS.md) |
| TC-12 | Lowest offer in any condition | Pushes vintage down, modern up | P3 | [16](16_TCG_SPECIFICS.md) |
| TC-13 | `Lv.X` in English names | Regex knows only `LV.X`; 19 ranked cards | P3 | [16](16_TCG_SPECIFICS.md) |
| UX-10 | Slider by keyboard | Stuck at $1,000 and at other amounts | P3 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-11 | Meaning of the score | "Score 98" and a bar; the meaning is behind a button | P3 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-12 | Cautions without opening | Only a count, such as "2 cautions" | P3 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-13 | "What can go wrong" | "One in ten did worse than +7%" | P3 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-14 | "Rose this month" | "Stay away" above cards that rose 11 to 12% | P3 | [10](10_UI_AND_UX_AUDIT.md) |
| UX-15 | Top list against basket | Headings differ, but nothing links the two | P3 | [10](10_UI_AND_UX_AUDIT.md) |
| AI-13 | `for_score` | "above 100% of the ranked cards" for the first | P4 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AI-14 | Docstring of `comparable` in `api.py` | Says "rarity and age"; age is not used | P4 | [07](07_AI_HALLUCINATION_AUDIT.md) |
| AR-17 | Clock was ahead, then corrected | No round until the wrong time is reached | P4 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| AR-27 | Dead letter queue | Does not exist | P4 | [08](08_AGENT_RELIABILITY_AUDIT.md) |
| MF-03 | Equal values share a place | Rounding splits ties; row order moves OP by up to 1.67 | P4 | [02](02_MATHEMATICAL_FORMULA_AUDIT.md) |
| PO-14 | Largest budget | It is in the user's currency: about $5,900 in yen | P4 | [05](05_PORTFOLIO_OPTIMIZATION_AUDIT.md) |
| UX-16 | Precision | "+$113.50", "-$122.00 to $835.50" | P4 | [10](10_UI_AND_UX_AUDIT.md) |
| SA-12 | Not named here | Reported privately to the owner | private | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |
| SA-13 | Not named here | Reported privately to the owner | private | [09](09_ARCHITECTURE_AND_SECURITY_AUDIT.md) |
