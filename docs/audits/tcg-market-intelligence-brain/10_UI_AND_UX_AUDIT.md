# 10. Interface and communication

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.
> Supervisor: UX-01 is the same defect as AR-01 in [08](08_AGENT_RELIABILITY_AUDIT.md) and counts as P1.

## Verdict

The page looks careful and mostly is: ranges are grey, costs are included, there is a disclaimer, and it is
accessible. But several things a buyer relies on are missing or wrong on the screen. Old prices are shown as today's
ranking, a card that halved within a year gets no caution, and the default period is the only one at which all the
backtests won, without saying so. Two texts are false in tested cases: "a larger budget or more risk changes that",
and "cards meet the limits". For a user who works in shekels, untaxed cards get an import tax warning.

## Test matrix

The real application ran on an invented market of 218 cards: three markets, a falling One Piece, taxed cards, unknown
parts, cards to grade, hostile names. Desktop 1440 px and Pixel 7, English and Hebrew, light and dark.

| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| UX-01 | Data freshness | Old prices are visible as old | Prices 45 days old: "ranked on Dec 30", 6 cards advised | Fail | P2 | Yes |
| UX-02 | Cautions of a falling card | A large fall is named | A card that fell by half in a year has none | Fail | P2 | Yes |
| UX-03 | Default period | Says that shorter periods lost | 1 year is chosen, the 3 month losses are not stated | Fail | P2 | Yes |
| UX-04 | Empty basket | The true reason | "A larger budget changes that" where none does | Fail | P2 | Yes |
| UX-05 | "in 8 of 10" | A range that held 80% | Held 64 to 79%; for a basket it is no such range | Fail | P2 | Yes |
| UX-06 | "One card or several?" | Fits the chosen period | Always the 1 year table, also at 6 months | Fail | P2 | Yes |
| UX-07 | Buy raw, send to PSA | As careful as the basket | Green gains, "40% chance of a 10", no word on testing | Fail | P2 | Yes |
| UX-08 | "cards meet the limits" | All stated limits hold | 9 of 18 break the limit for one card | Fail | P2 | Yes |
| UX-09 | Import tax caution | Only for taxed orders | In ILS, 10 of 20 cards have it, 5 are taxed | Fail | P2 | Yes |
| UX-10 | Slider by keyboard | Each key press moves it | Stuck at $1,000 and at other amounts | Fail | P3 | Yes |
| UX-11 | Meaning of the score | Explained where it stands | "Score 98" and a bar; the meaning is behind a button | Fail | P3 | Yes |
| UX-12 | Cautions without opening | The kind of danger is visible | Only a count, such as "2 cautions" | Fail | P3 | Yes |
| UX-13 | "What can go wrong" | A danger | "One in ten did worse than +7%" | Fail | P3 | Yes |
| UX-14 | "Rose this month" | The note fits the cards | "Stay away" above cards that rose 11 to 12% | Fail | P3 | Yes |
| UX-15 | Top list against basket | It is clear what to buy | Headings differ, but nothing links the two | Fail | P3 | Yes |
| UX-16 | Precision | As exact as the evidence | "+$113.50", "-$122.00 to $835.50" | Fail | P4 | Yes |
| UX-17 | Colour of past results | No promise by colour | Grey in the basket and in both card lists | Pass | | Yes |
| UX-18 | Price, offer and cost | Kept apart | RAW, "To pay" and the asking price are separate | Pass | | Yes |
| UX-19 | Liquidity | Said that it is not known | Said, but only in the opened card and at the end | Pass | | Yes |
| UX-20 | axe with target size | No violations | None in 8 runs, one card open | Pass | | Yes |
| UX-21 | Keyboard, except the slider | Order and focus | Logical order, focus ring everywhere, Enter opens | Pass | | Yes |
| UX-22 | Hebrew | Right to left, signs in place | Correct, no overflow at 412 px | Pass | | Yes |
| UX-23 | Evidence table | Same as the document | All 16 numbers are the same | Pass | | Yes |
| UX-24 | Screen reader | Heard once, by a person | Not tested with a real reader | Unverified | | |

## Findings

### UX-01 Prices of any age are "ranked today" (P2)
`ranking.py` `refresh` and `_products` read `PriceProduct.amount` and never `seen_at`. I set `seen_at` of all products
back 45 days and ranked again. The answer had `ranked_on` = today and six cards to buy. No field of
`MarketIntelligence` holds the age of a price. The chart (`opportunity.tsx`, `PriceLine`) even draws the last price as
a line up to today. The only hint is a sentence that is the same for every card: "The market price can be weeks old."
DEPLOYMENT_AND_OPERATIONS.md knows this ("the ranking goes on with old ones") and points to a page for administrators.
**Consequence**: when the price source stops, advice to spend money goes on and looks fresh.
**Remedy**: return the oldest and newest `seen_at`, show it beside "ranked on", and stop advising after some days.

### UX-02 A card that halved has no caution (P2)
`reasons.ts` `reasonsAgainst`: "falling" looks at one month only, at -5%. Zoro ON02-001 in the test market fell from
about $97 to $51 within a year and -3% in the last month. It has score 98, stands second in "Best opportunities" and
has **no** caution badge (`shots/falling.png`). The fall is visible only in the chart, after a click. `change.middle`
and the range are the same in a rising and in a falling market, so nothing else warns either.
**Remedy**: add 13 week and 1 year changes to the row and to the cautions, and a line on the basket when its market
falls.

### UX-03 The default is the only period that always won (P2)
`choices.ts` `usual.weeks = "52"`. After costs the score won in 1 of 6 cases at 13 weeks (by 1%), 3 of 6 at 26 weeks
and 6 of 6 at 52 (BACKTESTING_RESULTS.md). On the default page no sentence says that 3 months lost money. "How this
works" speaks only of "half a year or a year" and of beating *other cards*, which is no profit: at 26 weeks the score
beat them in all six cases and still lost money in three. One learns of it only by choosing "3 months", and is then
told "With a year it looks different". The year rests on about two periods that do not overlap; the page says
"overlap", not how few.
**Remedy**: a small table with all three periods, in money after costs, that is always visible.

### UX-04 Advice to spend more that cannot help (P2)
`market-view.tsx` `Basket`, text `keepWhy`: "No card that costs so little meets the limits. A larger budget or more
risk changes that." With Japanese Pokémon, Balanced and $10,000 the API gives `worth: 0`: no card fits at **any**
budget. The page still shows that sentence. It is wrong about the reason and suggests more money and more risk.
**Remedy**: use `worth` and `fitting`. If `worth` is 0, say that no card is good enough now.

### UX-05 "in 8 of 10" is not what it says (P2)
Three separate problems:
1. The project's own check says the ranges held 64 to 79% of later results (One Piece at 13 weeks: 64%), and
   PREDICTIVE_ANALYTICS_RESEARCH.md calls them "somewhat too narrow". The page says 8 of 10 and never mentions this.
2. The low and the high end are each the lower number of two halves (`outlook.py`), so the pair is no 80% range of any
   period. This is careful for both ends, but it is not "8 of 10".
3. For the basket, `basket.py` adds up the low ends and the high ends. The project's own table shows how wrong the
   label is: $100 cards for a year with tax, one card -24% to +135%, five cards +7% to +84%. The real range of five is
   about half as wide. So "in 8 of 10" is false for a basket, though on the careful side at the low end and too rosy
   at the high. The small text explains the adding up, but the number keeps the label. A reader will take it as a
   probability for the future.
**Remedy**: "Past results of cards like these: a tenth did worse, a tenth better", plus how often it held. For the
basket: "if all did badly" and "if all did well".

### UX-06 Evidence that does not follow the period (P2)
`evidence` in `market-view.tsx` holds only the 52 week rows. At 26 weeks the same backtest gives, for $500 with tax:
one card lost in 69% of draws, five in **47%**, ten in 43%. A user who chose 6 months still reads "4%" and "2%". It
also contradicts the basket on the same page: five cards end at +7% in the worst tenth, while the basket of six says
-$122 on $414, which is -29%. Both are explained by UX-05, but not to the reader.
**Remedy**: rows for the chosen period, or the period in large type.

### UX-07 The least tested list looks the surest (P2)
`Grading` in `market-view.tsx` calls `Delta` without `isUnsure`, so "Average +$242.14" and "PSA 10 +$724.20" are
green. Elsewhere the same component is grey for past results. The note reads "40% chance of a 10". In the opened card
it is "an assumed chance"; here the word is gone. GRADING_INTELLIGENCE_MODEL.md says that PSA's rate is "no chance for
a copy that is bought unseen", that 60% of it is a judgement, and that the list is "not backtested, and said so". This
panel does not say so. The result of a PSA 9 is missing, although the document says that all results are shown.
**Remedy**: grey, "assumed 40%", the 9, and "never tested on past prices" in the note.

### UX-08 Cards that break the limits "meet the limits" (P2)
The text `about_balanced` promises "At most 25% of the budget on one card". `service.py` `look` counts as fitting
whatever costs no more than the budget. At $100, the limit for one card is $55 (`SMALL`); 9 of the 18 listed cards
cost more. The page says "18 cards meet the limits". Such a card may take the whole budget.
**Remedy**: apply the share for one card, or write "score high enough and cost less than your budget".

### UX-09 False import tax warning in other currencies (P2)
`reasons.ts` line with `Number(cost) > 75`: `cost` is in the user's currency, the limit is in dollars. With 1 USD =
3.70 ILS the caution appears on 10 of 20 cards; 5 are taxed. Charizard ex PO01-000 costs $39 plus $5 shipping, no tax,
and says "Import tax takes a large part. Two cheaper cards in two orders avoid it." The amounts themselves are right.
Hebrew users with shekels are the likely ones to see it. The unit test only uses dollars.
**Remedy**: let the API say whether an order is taxed.

### UX-10 The slider gets stuck for keyboards (P3)
`amountAt` rounds, and `stepOf` turns the rounded amount back into the step it came from. In the browser, five presses
of ArrowLeft at $1,000 left it at $1,000. By calculation also at $60, 90, 700, 6,000, 7,000 and 8,000 to the left, and
at eleven amounts to the right, among them $100, $500 and $5,000. The number field and the buttons still work.
**Remedy**: keep the step in state.

### UX-11 to UX-16 Smaller ones
- **UX-11 (P3)** Nothing beside "Score" says that 98 is a place among the cards of one market. The method text lists
  the four parts, not the scale. With a full bar beside a gain it can be read as 98% certain. Write "higher than 98%
  of its market".
- **UX-12 (P3)** "2 cautions" hides whether it is a fall or an unknown part. Name the first one in the badge.
- **UX-13 (P3)** For English Pokémon, "One in ten cards like it did worse than +7% in 1 year, before costs" stands
  under dangers. After costs the same card shows -$26.84. Use the amount after costs.
- **UX-14 (P3)** `jumpedNote` ("Stay away for now: after a rise of more than 25%...") stands above every list of
  risers. In the test all five rose 11 to 12%, and one was also among the recommended cards: the page advises for and
  against it.
- **UX-15 (P3)** Three of the six basket cards are again in the ten highest. The 20 listed cost $1,292 together at a
  budget of $1,000. Mark "in the basket" and say that the list is not a second shopping list.
- **UX-16 (P4)** The shares behind the amounts have two decimals and come from two years. Round to whole dollars.

## What holds

- No green for past results in the basket or in the card lists; the arrow and the sign say the same as the colour.
- "No forecast" stands in the first sentence, and the text under the basket says that a falling market is worse.
- Costs, shipping and tax are in "To pay". An empty basket is allowed and shown first.
- axe found nothing in 8 combinations, contrast and target size included. No sideways scrolling, no script errors.
- Hebrew: minus and currency signs stay with their number, the bars fill from the right, names are kept apart.
- An unknown part is drawn as "?", and is named in the cautions.
- 86 API tests and 8 web tests of these modules pass on my own database.

## Limitations

- The market is invented, so how often each case appears in reality is not shown here. Report 07 has counts on real
  prices.
- Printings had no pictures. No real screen reader, no Safari or Firefox, no test with people.
- The API was started without a worker; refreshing was done by calling the same function.

Scripts: `evidence/ux/` (`seed.py`, `scen.py`, `scen2.sh`, `web/look.mjs`, `web/keys.mjs`,
`web/slide.mjs`); pictures in `shots/`.
