# 01. Audit remediation tracker

Every finding of the [independent audit](../../audits/tcg-market-intelligence-brain/13_CRITICAL_FINDINGS.md) of commit `8dd7d15`, and of the
[audit of later features](../../audits/tcg-market-intelligence-brain/17_AUDIT_OF_LATER_FEATURES.md) (LF),
and where its repair stands on the branch `feature/tcg-intelligence-brain-v2`. The findings themselves are never changed.

- **open**: nothing done yet. **mended**: repaired on this branch, with a test that fails without the repair.
  **removed**: what the finding is about is no longer in the application, and the tests show what is there instead.
  **partly**: some of it, and "Evidence" says what is missing. **time**: only new prices or the owner's data can settle it.
- **Validated** is written by the independent reviewer only, never by whoever made the repair. "no" is the start.
- `apps/api/tests/test_audit_tracker.py` fails when a mended finding names no test, or one that does not exist.

| Id | Severity | Finding | Status | Tests | Evidence | Validated |
| --- | --- | --- | --- | --- | --- | --- |
| TC-01 | P0 | Gold DON!! cards of all characters count as one character | mended | `test_golden_dataset.py`, `test_card_identity.py::test_a_card_is_what_a_person_says_it_is` | [02](02_CANONICAL_CARD_IDENTITY.md): a DON!! card belongs to whom its brackets name, else to nobody | yes, [retest 1](reviews/phase-1.md) |
| TC-02 | P0 | Promos of 2026 pass as four years old | mended | `test_golden_dataset.py`, `test_card_identity.py::test_a_card_is_as_old_as_its_first_price`, `test_market_intelligence.py::test_a_card_is_as_old_as_its_stored_prices_say` | [02](02_CANONICAL_CARD_IDENTITY.md): the later of the list's date and the first price | no: R1-01, [retest 1](reviews/phase-1.md) |
| MD-01 | P0 | The price of older Pokémon cards is often not what copies sell for | mended | `test_golden_dataset.py`, `test_price_integrity.py::test_the_reason_is_named`, `test_market_intelligence.py::test_what_was_paid_confirms_a_price_or_denies_it` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md), [05](05_MARKET_VALUATION_MODEL.md): sets before 2017 are left out unless five sales agree. The source of such sales is built and waits for the owner | no |
| AR-01 | P1 | Prices 30 days old are ranked under today's date and fill a basket; nothing on the page says so | mended | `test_market_intelligence.py::test_old_prices_are_not_ranked_under_todays_date`, `standing.test.ts`, `market.spec.ts` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md): 3 days. The page shows the day of the prices, and says when it is late | no |
| MD-02 | P1 | Assetra has listed hardly any eBay sale under $50 since May 2026, so cheap PSA 9 and 10 look dearer. Drampa would leave the list | open | | | no |
| GE-01 | P1 | The six cards on the grading list rest on an assumed 60% of PSA's rate; at 52% none is left | mended | `test_engines.py::test_it_pays_only_with_the_careful_assumptions`, `test_engines.py::test_the_cases_are_in_order_and_no_change_helps` | [08](08_GRADING_ECONOMICS_V2.md) | no |
| GE-02 | P1 | No postage to the buyer, and 20 cards assumed in each parcel. $5 postage turns the mean of the six to -$5 | partly | `test_engines.py::test_a_sale_pays_the_postage_to_the_buyer`, `test_engines.py::test_the_cases_are_in_order_and_no_change_helps` | [08](08_GRADING_ECONOMICS_V2.md): postage in every sale, and a parcel of five beside the usual average. "What to buy" follows with #234 | no |
| GE-04 | P1 | `/worth-grading` takes PSA's population as the chance of a grade: 84 cards recommended against 17 | open | | | no |
| PM-03 | P1 | Nearly all advice to buy comes from the one-year period, which holds 2 to 2.6 separate periods. At 13 weeks the top ten lost 11 to 28% | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| PM-04 | P1 | "Lost money: 4%" becomes 31 to 44% with the first weeks, postage and a sale under the market | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| PM-05 | P1 | One Piece cards from 80 lost a median of 47% from June to December 2026. The page showed about even, and -40% as the worst tenth | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| MM-06 | P1 | One cheap copy bought and one odd sale of another card put 3 of 3 cards into the default basket, without a warning | mended | `test_engines.py::test_no_score_opens_a_gate`, `test_valuation.py::test_it_abstains_and_says_why`, `test_market_signals.py::test_buying_the_cheapest_copy_changes_nothing_in_the_same_week` | [11](11_MODEL_GOVERNANCE.md): a score puts no card into a basket. That needs five sales of the card itself on several days | no |
| PO-01 | P1 | Daring for 6 months buys up to $1,740 of cards for a usual gain of $43, which $5 postage turns into -$82 | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| AI-02 | P2 | `against_falling`: Contradicted in 2 of 3 markets | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AI-04 | P2 | `for_comparables`: A model; 75% have no other such card | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AI-05 | P2 | `for_offers`: One offer; 10% or more below market for 44% | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AI-06 | P2 | `graded_unknown`, `graded_unsure`: Wrong for thin grades and for a flood of tens | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AR-02 | P2 | `jumped` guard in an outage: 26 flags became 0; 7 such cards became pickable | mended | `test_price_integrity.py::test_the_reason_is_named` | Without a price of a month ago a card is not ranked | no |
| AR-03 | P2 | One market stale: 960 products 10 days old, 0 alerts | mended | `test_notifications.py::test_one_market_that_stops_is_told_while_others_go_on` | An alert for each game and language | no |
| AR-04 | P2 | Truncated answer of a part: 24 of 960 products, job "succeeded" | mended | `test_plausible.py::test_an_answer_that_breaks_off_is_no_success` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| AR-05 | P2 | Order of jobs at a worker start: Ranking first, slot used up for up to 6 h | mended | `test_worker.py::test_the_same_prices_are_ranked_once_a_day` | The ranking follows the prices | no |
| AR-06 | P2 | Record of the month: Kept from 30-day-old prices, for ever | mended | `test_market_intelligence.py::test_old_prices_make_no_record_of_a_month` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| AR-07 | P2 | One damaged archive: All older days blocked, for ever for a 1st | mended | `test_pricing.py::test_one_damaged_file_does_not_keep_earlier_days_away` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| AR-08 | P2 | Source of prices switched off: Old ranking and basket still shown | mended | `test_market_intelligence.py::test_a_source_that_is_off_takes_its_ranking_along` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| AR-09 | P2 | Product gone from the source: 91 gone cards ranked at their last price | mended | `test_market_intelligence.py::test_old_prices_are_not_ranked_under_todays_date` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| AR-10 | P2 | History missing: Basket of 12; only a caution per card | mended | `test_price_integrity.py::test_the_reason_is_named` | Nothing is ranked without a price of a month ago, and the reason is counted | no |
| AR-11 | P2 | Ranking fails again and again: On the System page only, no alert | mended | `test_notifications.py::test_a_ranking_that_keeps_failing_is_told` | An alert to administrators after a day | no |
| GE-03 | P2 | "Keep it raw or grade it?": Purchase price is counted | removed | `market.spec.ts` | [08](08_GRADING_ECONOMICS_V2.md) | no |
| GE-05 | P2 | Import VAT on return: Neither on this page | mended | `test_engines.py::test_the_cases_are_in_order_and_no_change_helps` | [08](08_GRADING_ECONOMICS_V2.md) | no |
| GE-06 | P2 | Raw price used for grading: `amount`, offers and sales ignored | open | | | no |
| GE-07 | P2 | One average: Not shown; it is 53 to 84% | mended | `test_engines.py::test_it_pays_only_with_the_careful_assumptions`, `test_engines.py::test_the_cases_are_in_order_and_no_change_helps` | [08](08_GRADING_ECONOMICS_V2.md) | no |
| GE-08 | P2 | `/worth-buying` and price alerts: 118 of 126 lose on average | open | | | no |
| MD-03 | P2 | `is_above_sales`: 0 of 7,649; Pokémon impossible | partly | `test_price_integrity.py::test_the_reason_is_named`, `test_valuation.py::test_it_abstains_and_says_why` | A second source over 25% away leaves a card out. OnePrice is now asked for One Piece cards that nobody owns; for Pokémon the source is off | no |
| MD-04 | P2 | Age of the market price: 24.5% unchanged 4 weeks; age is ignored | mended | `test_golden_dataset.py`, `test_price_integrity.py::test_the_reason_is_named` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md): 8 weeks without a change | no |
| MD-05 | P2 | Condition of the two prices: Near mint price against any-condition offer | partly | `test_valuation.py::test_the_better_kind_of_sale_counts_alone` | [05](05_MARKET_VALUATION_MODEL.md): sales of a stated and of an unknown condition are never mixed. The offer still has no condition | no |
| MF-04 | P2 | Reason "Character rising": 84 of 133 buyable OP cards: it fell | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| MF-05 | P2 | Stability of top 10 and basket: 59% of the basket changes in a week | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| MF-06 | P2 | Extreme changes of other cards: 273 suspect prices move 214 cards over 80 | mended | `test_market_signals.py::test_one_odd_sale_of_another_card_moves_nothing` | Middles instead of means, and no card that jumped | no |
| MF-07 | P2 | Usual gain by band: EN, 90+, $50-70: 58%, shown 72% | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| MF-08 | P2 | Market crash: Same percentages after -50%; basket still full | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| MF-10 | P2 | Cards that do not trade: 155 of 950 buyable EN stood still | mended | `test_price_integrity.py::test_a_price_without_a_market_is_no_witness_either` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| MM-01 | P2 | Buy out the cheapest offers: 33% of EN cards below 80 pass 80 | mended | `test_market_signals.py::test_buying_the_cheapest_copy_changes_nothing_in_the_same_week` | [12](12_ADVERSARIAL_TEST_RESULTS.md): 3% instead of 33% of English cards | no |
| MM-02 | P2 | One high sale of another of the character: 73 to 88 for a $5 fee | mended | `test_market_signals.py::test_one_odd_sale_of_another_card_moves_nothing` | [12](12_ADVERSARIAL_TEST_RESULTS.md) | no |
| MM-03 | P2 | All others of the character rise 24%: 55 to 92; the others jumped, still count | partly | `test_market_signals.py::test_a_pump_of_all_others_is_no_trend` | [12](12_ADVERSARIAL_TEST_RESULTS.md): 17% of One Piece cards still pass, at the cost of a sale of every other card | no |
| MM-04 | P2 | Own jump older than 30 days: No flag, no caution, even after a threefold rise | mended | `test_market_signals.py::test_a_jump_and_a_fall_are_marked` | 50% in 91 days | no |
| MM-07 | P2 | Fake scarcity: offer at 1.09 times: "Few cheap copies are left" | mended | `test_market_signals.py::test_an_offer_above_the_price_is_no_sign_of_scarcity`, `market.spec.ts` | The score is mended, and the sentence is gone | no |
| MM-09 | P2 | Wrong identity, $0.25 card at $150: Withheld; its sibling goes 73 to 94.5 | mended | `test_market_signals.py::test_one_odd_sale_of_another_card_moves_nothing` | [12](12_ADVERSARIAL_TEST_RESULTS.md) | no |
| MM-11 | P2 | Reprint or correction, -40%: Score 97.2 to 99.7, enters the list | mended | `test_market_signals.py::test_a_card_is_not_cheap_because_it_fell` | [12](12_ADVERSARIAL_TEST_RESULTS.md): withheld | no |
| PM-06 | P2 | Breadth "alone": Ties are broken by the score | open | | | no |
| PM-07 | P2 | Jump filter: Only for the score | open | | | no |
| PM-08 | P2 | "First half held x% of the second": 35 / 62 / 100% of outcomes in half 2 | open | | | no |
| PM-09 | P2 | Missing exit prices: Dropped: 15% of PKM ja; document names 0.12% | open | | | no |
| PM-10 | P2 | Japanese Pokémon: Not shown; score below breadth at a year | open | | | no |
| PO-02 | P2 | Tax for one parcel: Up to $212 over; not disclosed | mended | `test_engines.py::test_a_deal_is_held_against_the_low_end_of_the_value` | [07](07_UNDERVALUED_CARD_ENGINE.md): each card is an order of its own with its own tax, and the page says so | no |
| PO-03 | P2 | `CONSIDERED = 150`: Up to 30% below it | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the basket by the score is gone. The explorer looks at every ranked card | no |
| PO-04 | P2 | "Kept: nothing more meets the limits": 24 cards still fit at $1,000; cap of 25 not told | mended | `test_engines.py::test_the_first_that_fits_is_taken_and_the_limit_is_named`, `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the page counts what stopped the others, by gate and by limit | no |
| PO-05 | P2 | Large budgets: Second $2,500 earned 7%, hard costs: a loss | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the basket by the score is gone. The explorer looks at every ranked card | no |
| PO-06 | P2 | Price to pay: Median offer is 17-51% dearer; $500 becomes $656-916 | partly | `market.spec.ts` | [07](07_UNDERVALUED_CARD_ENGINE.md): the cheapest offer is named as an asking price of unknown condition. Offers with a condition need another source | no |
| PO-07 | P2 | Basket range "in 8 of 10": Practically never below low; middle too low | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| SA-01 | P2 | Tests of the rules: 43 of 66 mutants survive | open | | | no |
| SA-03 | P2 | Tax warning, `reasons.ts:31`: 10 of 13 cards wrongly warned in ILS and JPY | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| SA-05 | P2 | `_records`: 96,408 rows for each call after a year | mended | `test_market_intelligence.py::test_the_first_ranking_of_a_month_is_kept_and_judged_later` | The database takes the middle, and at most a year is read | no |
| TC-03 | P2 | `character_of`, owners, tag teams, forms: 17% EN, 19% OP, 27% JA wrong or no character | mended | `test_card_identity.py::test_a_card_is_what_a_person_says_it_is`, `test_card_identity.py::test_a_person_has_one_name_on_all_cards` | [02](02_CANONICAL_CARD_IDENTITY.md): 219 of 220 judged names, and persons on trainer cards | partly: R1-03, [retest 1](reviews/phase-1.md) |
| TC-04 | P2 | Basket limit per character: Six under six names pass; none in 45 real baskets | mended | `test_card_identity.py::test_a_person_has_one_name_on_all_cards`, `test_engines.py::test_every_limit_holds_at_every_budget` | [02](02_CANONICAL_CARD_IDENTITY.md): the limit counts everybody a card shows, by one name each | no: R1-02, [retest 1](reviews/phase-1.md) |
| TC-05 | P2 | Comparables with no peer: Card compared with itself; 28% of OP top tenth has < 4 peers | mended | `test_market_signals.py::test_a_card_without_others_of_its_kind_has_no_comparison` | Four others, without the card itself | no |
| TC-06 | P2 | "Cheap" by the character's premium: 25% EN, 14% OP, 35% JA of top tenth is not | mended | `test_engines.py::test_no_score_opens_a_gate` | [07](07_UNDERVALUED_CARD_ENGINE.md): cheap means below real sales. The premium is calculated for research only | no |
| TC-07 | P2 | Non-standard products: World Championship and jumbo cards ranked as normal | mended | `test_golden_dataset.py`, `test_card_identity.py::test_young_promos_and_odd_products_are_no_cards_to_rank_or_compare_with` | [02](02_CANONICAL_CARD_IDENTITY.md): deck copies, jumbo cards, code cards, misprints | yes, [retest 1](reviews/phase-1.md) |
| TC-08 | P2 | Reprints and print waves: Not seen; one general sentence on the page | partly | `market.spec.ts` | Still not seen. The page now says so | no |
| TC-09 | P2 | Bans and rotation: Not seen and not disclosed | partly | `market.spec.ts` | Still not seen. The page now says so | no |
| UX-02 | P2 | Cautions of a falling card: A card that fell by half in a year has none | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| UX-03 | P2 | Default period: 1 year is chosen, the 3 month losses are not stated | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| UX-04 | P2 | Empty basket: "A larger budget changes that" where none does | mended | `test_engines.py::test_the_first_that_fits_is_taken_and_the_limit_is_named`, `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the page counts what stopped the others, by gate and by limit | no |
| UX-05 | P2 | "in 8 of 10": Held 64 to 79%; for a basket it is no such range | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| UX-06 | P2 | "One card or several?": Always the 1 year table, also at 6 months | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| UX-07 | P2 | Buy raw, send to PSA: Green gains, "40% chance of a 10", no word on testing | mended | `market.spec.ts` | [08](08_GRADING_ECONOMICS_V2.md): three cases, no green, and the state of the calculation | no |
| UX-08 | P2 | "cards meet the limits": 9 of 18 break the limit for one card | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the basket by the score is gone. The explorer looks at every ranked card | no |
| AI-09 | P3 | "Buying what rose... worse than random": Not for Japanese Pokémon (3 of 6 cases) | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AI-10 | P3 | "that was the larger part of the gain": In 3 of 6 cases at a year | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| AI-11 | P3 | `invalid_*`: The same four for all; one has already happened | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AI-12 | P3 | `against_narrow`: 43% of these English Pokémon have 5 or more others | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AI-15 | P3 | Score against breadth alone: Breadth alone earned more in 10 of 18 cases | open | | | no |
| AR-12 | P3 | "91 days ago", new installation: 119 days on 2026-12-30; 91 to 121 in 2026 | mended | `test_marketplaces.py::test_tcgcsv_takes_only_some_of_the_past` | Weekly prices for 14 weeks instead of 12 | no |
| AR-13 | P3 | METHOD changed in a month: Not mixed in a month, but listed without a label | mended | `market.spec.ts` | Each kept ranking is listed with its method | no |
| AR-14 | P3 | Heartbeat while sources are slow: Reported missing although two processes work | mended | `test_worker.py::test_a_busy_worker_is_still_alive` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| AR-15 | P3 | Child killed while ranking: Old ranking stays whole; skipped until next slot | partly | `test_worker.py::test_the_same_prices_are_ranked_once_a_day` | Looked for every hour instead of every six. A killed run still counts as running for 30 minutes, on purpose | no |
| AR-16 | P3 | All prices times 4, or a quarter: Accepted; the limit is 5 times | mended | `test_plausible.py::test_what_cannot_be_right` | Twice instead of five times | no |
| GE-09 | P3 | Tax limit: Goods plus $5 | open | | | no |
| GE-10 | P3 | No-grade returns: Missing | mended | `test_engines.py::test_the_average_counts_every_grade_and_the_rejected` | [08](08_GRADING_ECONOMICS_V2.md) | no |
| GE-11 | P3 | Unknown growth of tens: Passes as no caution | open | | | no |
| MD-06 | P3 | OnePrice raw medians: 7 of 11 gross differences are OnePrice's error | open | | | no |
| MD-07 | P3 | Past prices in another currency: Today's rate for the whole year | open | | | no |
| MD-08 | P3 | Buyer's premium in graded sales: ALT includes 20%; not normalised | open | | | no |
| MF-02 | P3 | Formula document: Seven rules are only in the code | open | | | no |
| MF-09 | P3 | Own price falls: Score rises in all of 40 cases at -10% and -20% | mended | `test_market_signals.py::test_a_card_is_not_cheap_because_it_fell` | Held against the price of a quarter ago when that is higher | no |
| MM-08 | P3 | Bury a card with one offer at $0.01: 90 to 94% of the buyable cards fall out | mended | `test_market_signals.py::test_offers_that_say_nothing_are_unknown` | [12](12_ADVERSARIAL_TEST_RESULTS.md) | no |
| MM-10 | P3 | Other currency or scale in one set: Accepted below 5 times, or with a new label | mended | `test_plausible.py::test_what_cannot_be_right`, `test_price_integrity.py::test_the_reason_is_named` | [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) | no |
| PM-11 | P3 | "Tested on 85,514 cards": 11,856 printings were ranked | open | | | no |
| PM-12 | P3 | Implied forecast (band's middle): PKM en yes, OP en and PKM ja no | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| PM-21 | P3 | `download.py` as documented: `import httpx`, project has httpx2 (known) | open | | | no |
| PO-08 | P3 | Card and market limits as promised: One card 100% at $50, 55% at $100 | mended | `test_engines.py::test_every_limit_holds_at_every_budget` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): up to $50 one card may take everything, tested at every budget | no |
| PO-09 | P3 | Careful is safer than daring: Not per dollar spent up to $1,000 | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| PO-10 | P3 | Basket and grading list: Both use all of it: $489 + $976 at $500 | mended | `test_engines.py::test_a_budget_is_never_filled_up` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): one explorer takes from both lists and spends the budget once | no |
| PO-11 | P3 | Empty basket at $20: Reason true, advice "or more risk" false | mended | `test_engines.py::test_the_first_that_fits_is_taken_and_the_limit_is_named`, `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the page counts what stopped the others, by gate and by limit | no |
| PO-12 | P3 | Small budgets, stability: Under $300, $1 more changes most cards in 24-34% of steps | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): no gains of the past, no periods, no risk levels and no basket by them | no |
| PO-13 | P3 | Real spread: 27 of 31 baskets hold one market | mended | `test_engines.py::test_every_limit_holds_at_every_budget` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): at most 70% in one market | no |
| SA-08 | P3 | `market_records`, "never changed": It can: 60 rows updated | mended | `test_market_intelligence.py::test_a_record_cannot_be_changed_by_the_application` | [ADR 0073](../../adr/0073-prices-have-to-be-sound-first.md): a trigger refuses it | no |
| SA-09 | P3 | `test_architecture.py`: Misses 3 of 7 planted violations | open | | | no |
| SA-10 | P3 | Constants and evidence table: Copies in the web app and the backtest | partly | `market.spec.ts` | The table in the web app is gone. The copies in the backtest follow with #222 | no |
| TC-11 | P3 | Fallback to the whole market: Mixes 1999 to 2023; 4.5% EN, 11.7% JA of ranked | mended | `test_market_signals.py::test_a_card_without_others_of_its_kind_has_no_comparison` | No fallback to the whole market | no |
| TC-12 | P3 | Lowest offer in any condition: Pushes vintage down, modern up | partly | `market.spec.ts` | [07](07_UNDERVALUED_CARD_ENGINE.md): the page says that the condition is unknown | no |
| TC-13 | P3 | `Lv.X` in English names: Regex knows only `LV.X`; 19 ranked cards | mended | `test_card_identity.py::test_names_are_read` | [02](02_CANONICAL_CARD_IDENTITY.md): any spelling of LV.X | yes, [retest 1](reviews/phase-1.md) |
| UX-10 | P3 | Slider by keyboard: Stuck at $1,000 and at other amounts | mended | `choices.test.ts` | Every step is another amount, and its amount leads back to it | no |
| UX-11 | P3 | Meaning of the score: "Score 98" and a bar; the meaning is behind a button | mended | `market.spec.ts` | [11](11_MODEL_GOVERNANCE.md): a word for the state and the reasons in sentences, without opening anything | no |
| UX-12 | P3 | Cautions without opening: Only a count, such as "2 cautions" | mended | `market.spec.ts` | [11](11_MODEL_GOVERNANCE.md): a word for the state and the reasons in sentences, without opening anything | no |
| UX-13 | P3 | "What can go wrong": "One in ten did worse than +7%" | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| UX-14 | P3 | "Rose this month": "Stay away" above cards that rose 11 to 12% | mended | `test_engines.py::test_a_state_is_read_off_the_changes`, `market.spec.ts` | [06](06_MARKET_HEAT_INTELLIGENCE.md) | no |
| UX-15 | P3 | Top list against basket: Headings differ, but nothing links the two | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the basket by the score is gone. The explorer looks at every ranked card | no |
| AI-13 | P4 | `for_score`: "above 100% of the ranked cards" for the first | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AI-14 | P4 | Docstring of `comparable` in `api.py`: Says "rarity and age"; age is not used | removed | `market.spec.ts` | [ADR 0075](../../adr/0075-four-questions-behind-gates.md): the sentences beside a card are gone. The evidence page shows the numbers and which gate they close | no |
| AR-17 | P4 | Clock was ahead, then corrected: No round until the wrong time is reached | mended | `test_price_updates.py::test_a_clock_that_was_ahead_stops_nothing` | A round of the future does not count | no |
| AR-27 | P4 | Dead letter queue: Does not exist | open | | | no |
| MF-03 | P4 | Equal values share a place: Rounding splits ties; row order moves OP by up to 1.67 | mended | `test_market_signals.py::test_the_order_of_the_rows_does_not_matter` | Compared by nine digits | no |
| PO-14 | P4 | Largest budget: It is in the user's currency: about $5,900 in yen | open | | | no |
| UX-16 | P4 | Precision: "+$113.50", "-$122.00 to $835.50" | open | | | no |
| LF-01 | P1 | Below $75 the usual PSA 10 price is 24% above a second source, so fair offers look cheap | open | | | no |
| LF-02 | P1 | Alerts and lists still advise to buy while the advice is paused | open | | | no |
| LF-03 | P2 | "At least 10% cheaper" is untrue around the tax limit | open | | | no |
| LF-04 | P2 | Six sales at a false price make a price sure | open | | | no |
| LF-05 | P2 | Titles that deny the grade pass as fitting | open | | | no |
| LF-06 | P2 | "Cheap" is ordinary: 20% of past sales would have been listed | open | | | no |
| LF-07 | P2 | An alert says that a raw price fell when it rose | open | | | no |
| LF-08 | P2 | A PSA 10 alert often comes without any change | open | | | no |
| LF-09 | P2 | A raw price counts as sure however old or wrong it is | open | | | no |
| LF-10 | P2 | "No copy sold in 90 days" is not known | open | | | no |
| LF-11 | P2 | Characters are ordered by which cards were looked up | mended | `test_engines.py::test_a_character_needs_enough_cards_and_one_card_does_not_lift_it` | [06](06_MARKET_HEAT_INTELLIGENCE.md): ordered by the middle change of their prices | no |
| LF-12 | P3 | The change of a character has no measure of chance | removed | `market.spec.ts` | [06](06_MARKET_HEAT_INTELLIGENCE.md): the change of graded sales is no longer shown | no |
| LF-13 | P3 | Counts of a card stand without the market | open | | | no |
| LF-14 | P3 | A price that is there already is told as "fell to" | open | | | no |
| LF-15 | P3 | "It is now" can rest on old sales | open | | | no |
| LF-16 | P3 | Cards that nobody can look up wait for ever | open | | | no |
| SA-12 | private | Not named here: Reported privately to the owner | open | | | no |
| SA-13 | private | Not named here: Reported privately to the owner | open | | | no |
