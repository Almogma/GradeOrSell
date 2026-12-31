# 01. Audit remediation tracker

Every finding of the [independent audit](../../audits/tcg-market-intelligence-brain/13_CRITICAL_FINDINGS.md) of commit `8dd7d15`,
and where its repair stands on the branch `feature/tcg-intelligence-brain-v2`. The findings themselves are never changed.

- **open**: nothing done yet. **mended**: repaired on this branch, with a test that fails without the repair.
  **partly**: some of it, and "Evidence" says what is missing. **time**: only new prices or the owner's data can settle it.
- **Validated** is written by the independent reviewer only, never by whoever made the repair. "no" is the start.
- `apps/api/tests/test_audit_tracker.py` fails when a mended finding names no test, or one that does not exist.

| Id | Severity | Finding | Status | Tests | Evidence | Validated |
| --- | --- | --- | --- | --- | --- | --- |
| TC-01 | P0 | Gold DON!! cards of all characters count as one character | mended | `test_golden_dataset.py`, `test_card_identity.py::test_a_card_is_what_a_person_says_it_is` | [02](02_CANONICAL_CARD_IDENTITY.md): a DON!! card belongs to whom its brackets name, else to nobody | yes, [retest 1](reviews/phase-1.md) |
| TC-02 | P0 | Promos of 2026 pass as four years old | mended | `test_golden_dataset.py`, `test_card_identity.py::test_a_card_is_as_old_as_its_first_price` | [02](02_CANONICAL_CARD_IDENTITY.md): the later of the list's date and the first price | no: R1-01, [retest 1](reviews/phase-1.md) |
| MD-01 | P0 | The price of older Pokémon cards is often not what copies sell for | open | | | no |
| AR-01 | P1 | Prices 30 days old are ranked under today's date and fill a basket; nothing on the page says so | open | | | no |
| MD-02 | P1 | Assetra has listed hardly any eBay sale under $50 since May 2026, so cheap PSA 9 and 10 look dearer. Drampa would leave the list | open | | | no |
| GE-01 | P1 | The six cards on the grading list rest on an assumed 60% of PSA's rate; at 52% none is left | open | | | no |
| GE-02 | P1 | No postage to the buyer, and 20 cards assumed in each parcel. $5 postage turns the mean of the six to -$5 | open | | | no |
| GE-04 | P1 | `/worth-grading` takes PSA's population as the chance of a grade: 84 cards recommended against 17 | open | | | no |
| PM-03 | P1 | Nearly all advice to buy comes from the one-year period, which holds 2 to 2.6 separate periods. At 13 weeks the top ten lost 11 to 28% | open | | | no |
| PM-04 | P1 | "Lost money: 4%" becomes 31 to 44% with the first weeks, postage and a sale under the market | open | | | no |
| PM-05 | P1 | One Piece cards from 80 lost a median of 47% from June to December 2026. The page showed about even, and -40% as the worst tenth | open | | | no |
| MM-06 | P1 | One cheap copy bought and one odd sale of another card put 3 of 3 cards into the default basket, without a warning | open | | | no |
| PO-01 | P1 | Daring for 6 months buys up to $1,740 of cards for a usual gain of $43, which $5 postage turns into -$82 | open | | | no |
| AI-02 | P2 | `against_falling`: Contradicted in 2 of 3 markets | open | | | no |
| AI-04 | P2 | `for_comparables`: A model; 75% have no other such card | open | | | no |
| AI-05 | P2 | `for_offers`: One offer; 10% or more below market for 44% | open | | | no |
| AI-06 | P2 | `graded_unknown`, `graded_unsure`: Wrong for thin grades and for a flood of tens | open | | | no |
| AR-02 | P2 | `jumped` guard in an outage: 26 flags became 0; 7 such cards became pickable | open | | | no |
| AR-03 | P2 | One market stale: 960 products 10 days old, 0 alerts | open | | | no |
| AR-04 | P2 | Truncated answer of a part: 24 of 960 products, job "succeeded" | open | | | no |
| AR-05 | P2 | Order of jobs at a worker start: Ranking first, slot used up for up to 6 h | open | | | no |
| AR-06 | P2 | Record of the month: Kept from 30-day-old prices, for ever | open | | | no |
| AR-07 | P2 | One damaged archive: All older days blocked, for ever for a 1st | open | | | no |
| AR-08 | P2 | Source of prices switched off: Old ranking and basket still shown | open | | | no |
| AR-09 | P2 | Product gone from the source: 91 gone cards ranked at their last price | open | | | no |
| AR-10 | P2 | History missing: Basket of 12; only a caution per card | open | | | no |
| AR-11 | P2 | Ranking fails again and again: On the System page only, no alert | open | | | no |
| GE-03 | P2 | "Keep it raw or grade it?": Purchase price is counted | open | | | no |
| GE-05 | P2 | Import VAT on return: Neither on this page | open | | | no |
| GE-06 | P2 | Raw price used for grading: `amount`, offers and sales ignored | open | | | no |
| GE-07 | P2 | One average: Not shown; it is 53 to 84% | open | | | no |
| GE-08 | P2 | `/worth-buying` and price alerts: 118 of 126 lose on average | open | | | no |
| MD-03 | P2 | `is_above_sales`: 0 of 7,649; Pokémon impossible | open | | | no |
| MD-04 | P2 | Age of the market price: 24.5% unchanged 4 weeks; age is ignored | open | | | no |
| MD-05 | P2 | Condition of the two prices: Near mint price against any-condition offer | open | | | no |
| MF-04 | P2 | Reason "Character rising": 84 of 133 buyable OP cards: it fell | open | | | no |
| MF-05 | P2 | Stability of top 10 and basket: 59% of the basket changes in a week | open | | | no |
| MF-06 | P2 | Extreme changes of other cards: 273 suspect prices move 214 cards over 80 | open | | | no |
| MF-07 | P2 | Usual gain by band: EN, 90+, $50-70: 58%, shown 72% | open | | | no |
| MF-08 | P2 | Market crash: Same percentages after -50%; basket still full | open | | | no |
| MF-10 | P2 | Cards that do not trade: 155 of 950 buyable EN stood still | open | | | no |
| MM-01 | P2 | Buy out the cheapest offers: 33% of EN cards below 80 pass 80 | open | | | no |
| MM-02 | P2 | One high sale of another of the character: 73 to 88 for a $5 fee | open | | | no |
| MM-03 | P2 | All others of the character rise 24%: 55 to 92; the others jumped, still count | open | | | no |
| MM-04 | P2 | Own jump older than 30 days: No flag, no caution, even after a threefold rise | open | | | no |
| MM-07 | P2 | Fake scarcity: offer at 1.09 times: "Few cheap copies are left" | open | | | no |
| MM-09 | P2 | Wrong identity, $0.25 card at $150: Withheld; its sibling goes 73 to 94.5 | open | | | no |
| MM-11 | P2 | Reprint or correction, -40%: Score 97.2 to 99.7, enters the list | open | | | no |
| PM-06 | P2 | Breadth "alone": Ties are broken by the score | open | | | no |
| PM-07 | P2 | Jump filter: Only for the score | open | | | no |
| PM-08 | P2 | "First half held x% of the second": 35 / 62 / 100% of outcomes in half 2 | open | | | no |
| PM-09 | P2 | Missing exit prices: Dropped: 15% of PKM ja; document names 0.12% | open | | | no |
| PM-10 | P2 | Japanese Pokémon: Not shown; score below breadth at a year | open | | | no |
| PO-02 | P2 | Tax for one parcel: Up to $212 over; not disclosed | open | | | no |
| PO-03 | P2 | `CONSIDERED = 150`: Up to 30% below it | open | | | no |
| PO-04 | P2 | "Kept: nothing more meets the limits": 24 cards still fit at $1,000; cap of 25 not told | open | | | no |
| PO-05 | P2 | Large budgets: Second $2,500 earned 7%, hard costs: a loss | open | | | no |
| PO-06 | P2 | Price to pay: Median offer is 17-51% dearer; $500 becomes $656-916 | open | | | no |
| PO-07 | P2 | Basket range "in 8 of 10": Practically never below low; middle too low | open | | | no |
| SA-01 | P2 | Tests of the rules: 43 of 66 mutants survive | open | | | no |
| SA-03 | P2 | Tax warning, `reasons.ts:31`: 10 of 13 cards wrongly warned in ILS and JPY | open | | | no |
| SA-05 | P2 | `_records`: 96,408 rows for each call after a year | open | | | no |
| TC-03 | P2 | `character_of`, owners, tag teams, forms: 17% EN, 19% OP, 27% JA wrong or no character | mended | `test_card_identity.py::test_a_card_is_what_a_person_says_it_is` | [02](02_CANONICAL_CARD_IDENTITY.md): 219 of 220 judged names | partly: R1-03, [retest 1](reviews/phase-1.md) |
| TC-04 | P2 | Basket limit per character: Six under six names pass; none in 45 real baskets | mended | `test_card_identity.py::test_a_pair_belongs_to_both`, `test_market_signals.py::test_a_character_and_a_set_are_limited` | [02](02_CANONICAL_CARD_IDENTITY.md): the limit counts everybody a card shows, by one name each | no: R1-02, [retest 1](reviews/phase-1.md) |
| TC-05 | P2 | Comparables with no peer: Card compared with itself; 28% of OP top tenth has < 4 peers | open | | | no |
| TC-06 | P2 | "Cheap" by the character's premium: 25% EN, 14% OP, 35% JA of top tenth is not | open | | | no |
| TC-07 | P2 | Non-standard products: World Championship and jumbo cards ranked as normal | mended | `test_golden_dataset.py`, `test_card_identity.py::test_young_promos_and_odd_products_are_no_cards_to_rank_or_compare_with` | [02](02_CANONICAL_CARD_IDENTITY.md): deck copies, jumbo cards, code cards, misprints | yes, [retest 1](reviews/phase-1.md) |
| TC-08 | P2 | Reprints and print waves: Not seen; one general sentence on the page | open | | | no |
| TC-09 | P2 | Bans and rotation: Not seen and not disclosed | open | | | no |
| UX-02 | P2 | Cautions of a falling card: A card that fell by half in a year has none | open | | | no |
| UX-03 | P2 | Default period: 1 year is chosen, the 3 month losses are not stated | open | | | no |
| UX-04 | P2 | Empty basket: "A larger budget changes that" where none does | open | | | no |
| UX-05 | P2 | "in 8 of 10": Held 64 to 79%; for a basket it is no such range | open | | | no |
| UX-06 | P2 | "One card or several?": Always the 1 year table, also at 6 months | open | | | no |
| UX-07 | P2 | Buy raw, send to PSA: Green gains, "40% chance of a 10", no word on testing | open | | | no |
| UX-08 | P2 | "cards meet the limits": 9 of 18 break the limit for one card | open | | | no |
| AI-09 | P3 | "Buying what rose... worse than random": Not for Japanese Pokémon (3 of 6 cases) | open | | | no |
| AI-10 | P3 | "that was the larger part of the gain": In 3 of 6 cases at a year | open | | | no |
| AI-11 | P3 | `invalid_*`: The same four for all; one has already happened | open | | | no |
| AI-12 | P3 | `against_narrow`: 43% of these English Pokémon have 5 or more others | open | | | no |
| AI-15 | P3 | Score against breadth alone: Breadth alone earned more in 10 of 18 cases | open | | | no |
| AR-12 | P3 | "91 days ago", new installation: 119 days on 2026-12-30; 91 to 121 in 2026 | open | | | no |
| AR-13 | P3 | METHOD changed in a month: Not mixed in a month, but listed without a label | open | | | no |
| AR-14 | P3 | Heartbeat while sources are slow: Reported missing although two processes work | open | | | no |
| AR-15 | P3 | Child killed while ranking: Old ranking stays whole; skipped until next slot | open | | | no |
| AR-16 | P3 | All prices times 4, or a quarter: Accepted; the limit is 5 times | open | | | no |
| GE-09 | P3 | Tax limit: Goods plus $5 | open | | | no |
| GE-10 | P3 | No-grade returns: Missing | open | | | no |
| GE-11 | P3 | Unknown growth of tens: Passes as no caution | open | | | no |
| MD-06 | P3 | OnePrice raw medians: 7 of 11 gross differences are OnePrice's error | open | | | no |
| MD-07 | P3 | Past prices in another currency: Today's rate for the whole year | open | | | no |
| MD-08 | P3 | Buyer's premium in graded sales: ALT includes 20%; not normalised | open | | | no |
| MF-02 | P3 | Formula document: Seven rules are only in the code | open | | | no |
| MF-09 | P3 | Own price falls: Score rises in all of 40 cases at -10% and -20% | open | | | no |
| MM-08 | P3 | Bury a card with one offer at $0.01: 90 to 94% of the buyable cards fall out | open | | | no |
| MM-10 | P3 | Other currency or scale in one set: Accepted below 5 times, or with a new label | open | | | no |
| PM-11 | P3 | "Tested on 85,514 cards": 11,856 printings were ranked | open | | | no |
| PM-12 | P3 | Implied forecast (band's middle): PKM en yes, OP en and PKM ja no | open | | | no |
| PM-21 | P3 | `download.py` as documented: `import httpx`, project has httpx2 (known) | open | | | no |
| PO-08 | P3 | Card and market limits as promised: One card 100% at $50, 55% at $100 | open | | | no |
| PO-09 | P3 | Careful is safer than daring: Not per dollar spent up to $1,000 | open | | | no |
| PO-10 | P3 | Basket and grading list: Both use all of it: $489 + $976 at $500 | open | | | no |
| PO-11 | P3 | Empty basket at $20: Reason true, advice "or more risk" false | open | | | no |
| PO-12 | P3 | Small budgets, stability: Under $300, $1 more changes most cards in 24-34% of steps | open | | | no |
| PO-13 | P3 | Real spread: 27 of 31 baskets hold one market | open | | | no |
| SA-08 | P3 | `market_records`, "never changed": It can: 60 rows updated | open | | | no |
| SA-09 | P3 | `test_architecture.py`: Misses 3 of 7 planted violations | open | | | no |
| SA-10 | P3 | Constants and evidence table: Copies in the web app and the backtest | open | | | no |
| TC-11 | P3 | Fallback to the whole market: Mixes 1999 to 2023; 4.5% EN, 11.7% JA of ranked | open | | | no |
| TC-12 | P3 | Lowest offer in any condition: Pushes vintage down, modern up | open | | | no |
| TC-13 | P3 | `Lv.X` in English names: Regex knows only `LV.X`; 19 ranked cards | mended | `test_card_identity.py::test_names_are_read` | [02](02_CANONICAL_CARD_IDENTITY.md): any spelling of LV.X | yes, [retest 1](reviews/phase-1.md) |
| UX-10 | P3 | Slider by keyboard: Stuck at $1,000 and at other amounts | open | | | no |
| UX-11 | P3 | Meaning of the score: "Score 98" and a bar; the meaning is behind a button | open | | | no |
| UX-12 | P3 | Cautions without opening: Only a count, such as "2 cautions" | open | | | no |
| UX-13 | P3 | "What can go wrong": "One in ten did worse than +7%" | open | | | no |
| UX-14 | P3 | "Rose this month": "Stay away" above cards that rose 11 to 12% | open | | | no |
| UX-15 | P3 | Top list against basket: Headings differ, but nothing links the two | open | | | no |
| AI-13 | P4 | `for_score`: "above 100% of the ranked cards" for the first | open | | | no |
| AI-14 | P4 | Docstring of `comparable` in `api.py`: Says "rarity and age"; age is not used | open | | | no |
| AR-17 | P4 | Clock was ahead, then corrected: No round until the wrong time is reached | open | | | no |
| AR-27 | P4 | Dead letter queue: Does not exist | open | | | no |
| MF-03 | P4 | Equal values share a place: Rounding splits ties; row order moves OP by up to 1.67 | open | | | no |
| PO-14 | P4 | Largest budget: It is in the user's currency: about $5,900 in yen | open | | | no |
| UX-16 | P4 | Precision: "+$113.50", "-$122.00 to $835.50" | open | | | no |
| SA-12 | private | Not named here: Reported privately to the owner | open | | | no |
| SA-13 | private | Not named here: Reported privately to the owner | open | | | no |
