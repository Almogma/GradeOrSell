# Portfolio optimisation audit

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.

Scripts and raw results: `evidence/portfolio/`. Dollars unless said otherwise. "App costs" are the app's
defaults: $5 shipping in, 18% tax above $75, 13.25% + $0.40 fee, sale at the market price. "Hard costs" add $5 postage
to the buyer for each card and a sale 10% below the market price.

## Verdict
The budget arithmetic is right: 306 answers in four currencies, none over budget by a cent, if every card is its own
order. The recommendations are weaker than the arithmetic. Daring for 6 months spends up to $1,740 for a "usual" gain
of $43, and $5 postage per sale alone turns that into a loss. Only 150 cards are ever considered, so from $5,000 the
basket reaches as little as 70% of the best possible value by the app's own measure, and the page then says "nothing
more meets the limits", which is untrue in one tested case and hides the cap of 25 cards in others. The one-year
baskets did make money in history, but on weeks that also made the table, with about one independent year of entries.

## Test matrix
| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| PO-01 | Daring, 6 months | Buys only what is expected to pay | Usual gain 2.5%; negative with $5 postage | Fail | P1 | Yes |
| PO-02 | Tax for one parcel | In budget, or disclosed | Up to $212 over; not disclosed | Fail | P2 | Yes |
| PO-03 | `CONSIDERED = 150` | Near the optimum | Up to 30% below it | Fail | P2 | Yes |
| PO-04 | "Kept: nothing more meets the limits" | True | 24 cards still fit at $1,000; cap of 25 not told | Fail | P2 | Yes |
| PO-05 | Large budgets | More money, no worse a use | Second $2,500 earned 7%, hard costs: a loss | Fail | P2 | Yes |
| PO-06 | Price to pay | One can buy at it | Median offer is 17-51% dearer; $500 becomes $656-916 | Fail | P2 | Yes |
| PO-07 | Basket range "in 8 of 10" | 80% range | Practically never below low; middle too low | Fail | P2 | Yes |
| PO-08 | Card and market limits as promised | 15/25/50%, 60/70% | One card 100% at $50, 55% at $100 | Fail | P3 | Yes |
| PO-09 | Careful is safer than daring | Fewer or smaller losses | Not per dollar spent up to $1,000 | Fail | P3 | Yes, small n |
| PO-10 | Basket and grading list | One budget, or said | Both use all of it: $489 + $976 at $500 | Fail | P3 | Yes |
| PO-11 | Empty basket at $20 | True reason | Reason true, advice "or more risk" false | Fail | P3 | Yes |
| PO-12 | Small budgets, stability | Small change, small effect | Under $300, $1 more changes most cards in 24-34% of steps | Fail | P3 | Yes |
| PO-13 | Real spread | Several products, markets | 27 of 31 baskets hold one market | Fail | P3 | Yes |
| PO-14 | Largest budget | $1,000,000 is no real limit | It is in the user's currency: about $5,900 in yen | Fail | P4 | Yes |
| PO-15 | Total cost within the budget | To the cent | 306 of 306, also as rounded on the page | Pass | - | Yes |
| PO-16 | Shipping and tax of each card | $5; 18% above $75 | Recomputed, all equal | Pass | - | Yes |
| PO-17 | Whole cards, one copy, score, known parts, jumps | As promised | No violation | Pass | - | Yes |
| PO-18 | Limits by character and set | 1/1/2 and 2/3/4 | No violation by the app's names | Pass | - | Yes |
| PO-19 | Greedy and swap against the exact optimum | Small gap | 0 to 2.8% on the same 150 cards | Pass | - | Yes |
| PO-20 | Empty basket for 3 months | Right to keep the money | Yes: held 13 weeks, 54-96% of baskets lost | Pass | - | Yes |
| PO-21 | Better than random cards of equal cost | Better | Yes, 63-91% of random baskets beaten | Pass | - | In sample |
| PO-22 | Bigger budget, never a lower value | Monotone | 5 falls in 4,029 steps, largest 7.6 | Pass | - | Yes |
| PO-23 | Listed cards and grading rows within budget | Each alone | No row above the budget | Pass | - | Yes |
| PO-24 | One real copy, near mint, at `pay` | Shown to exist | The data has no condition and no count | Unverified | - | - |
| PO-25 | Results on unseen weeks | Tested | No such weeks exist yet | Unverified | - | - |

## Findings

### PO-01 Daring for 6 months recommends a trade that loses (P1)
`basket.py` `is_worth` asks only for a value above zero, and with aversion 0 that is a usual gain of one cent.
`appraisal.py` sells at the full market price, and the default costs have no postage to the buyer.

| Budget | Cards | Spent | Printed usual gain | The same with $5 postage per sale |
| --- | --- | --- | --- | --- |
| $500 | 6 | $446 | +$14 | -$16 |
| $1,000 | 14 | $1,000 | +$27 | -$43 |
| $2,500 to $10,000 | 25 | $1,740 | +$43 | -$82 |

In history (49 start weeks, the app's own code, `history.py`), $1,000 for 26 weeks:

| Costs | Mean result | Baskets that lost |
| --- | --- | --- |
| App costs | +10% | 27% |
| + $5 postage | +3% | 51% |
| + $15 postage | -11% | 78% |
| Sale 10% below market | -1% | 51% |
| Hard costs | -8% (-$77) | 76% |

So cash wins here as soon as the sale is realistic. The project's own backtest says the same ("sold at the lowest
offer": the score lost in five of six cases). A user can enter postage under "Usual costs", whose hint is "Such as
shipping to the buyer", but the default is $0.40 and this page does not say that postage is missing.
**Remedy**: put postage into the default, sell at a discount, and require a least gain (for example 10% of the cost).

### PO-02 One parcel breaks the budget (P2)
`rules.py` `Terms.landed` is applied to each card. The optimiser likes this: 1 of the 25 cards of $2,500 Balanced and
none of the 16 of $1,000 Daring is taxed. If the cards arrive together, the whole parcel is above $75.

| Budget, profile (1 year) | Shown | One parcel, one $5 postage | One parcel, $5 for each card |
| --- | --- | --- | --- |
| $100 Balanced and Daring | $100 | $112 (+12 over) | $118 (+18) |
| $250 Balanced / Daring | $234 / 250 | $259 / 277 (+9 / +27) | $276 / 295 (+26 / +45) |
| $500 Balanced / Daring | $489 / 492 | $535 / 545 (+35 / +45) | $577 / 581 (+77 / +81) |
| $1,000 Daring | $1,000 | $1,091 (+91) | $1,180 (+180) |
| $2,500 Daring | $2,499 | $2,571 (+71) | $2,712 (+212) |

$20 buys nothing and $50 one card, so no excess. From $5,000, and for every careful basket, the kept money covers it.
Eight different cards rarely come from one seller, so the realistic case is a parcel forwarder that puts orders
together. The page says "Everything counts: the card, shipping, and import tax where it is due". Hints exist ("Orders
up to $75 also avoid import tax", "Two cheaper cards in two orders"), but no sentence says that the total assumes one
separate parcel for each card.
**Remedy**: one sentence at "Spent": "Each card in its own parcel. Together in one: $X", with X calculated.

### PO-03 Only the 150 highest scores are considered (P2)
`basket.py` `choose`, `able[:CONSIDERED]`. For Balanced, 987 cards are worth buying and the 150th has a score of 97.0,
so the promised "top fifth of each market" is really the top 3%. The exact optimum is by integer programme
(`optimum.py`, HiGHS) with the app's own objective and limits.

| Budget, 1 year | Careful | Balanced | Daring |
| --- | --- | --- | --- |
| $50, $100 | 0% | 0% | 0-0.4% |
| $250 | 2.8% | 0% | 1.1% |
| $500 | 0.8% | 6.6% | 1.8% |
| $1,000 | 2.4% | 11.4% | 2.1% |
| $2,500 | 4.3% | 10.7% | 5.9% |
| $5,000 | 11.8% | 14.9% | 22.3% |
| $10,000 | 11.8% | 29.6% | 29.2% |

Against the best of the same 150 cards the gap is at most 2.8%, so the search is good and the cut is the fault. The
document gives "exact only about numbers that are not" as the reason against an exact solution; that is fair for 1%,
not for 30%. But the missed cards are often dearer, and PO-05 shows that dear cards did worse than the table says. So
this is a failure against the stated goal, and I do not claim that the missed basket would earn more.
**Remedy**: first correct the outlook for dear cards, then drop the cut or choose the 150 by value for each dollar.

### PO-04 The reason for the kept money is wrong (P2)
Text `leftNote`: "nothing more meets the limits".
- $1,000 Balanced, 1 year: 13 cards, $176 kept. My test over all worthy cards finds **24** that could be added within
  every limit. The best has a usual gain of $21. PO-03 is the cause.
- From $2,500 most one-year baskets stop at 25 cards. `MOST_CARDS` is not mentioned on the page. Careful at $10,000
  keeps **$8,403 of $10,000**, Balanced $6,360, Daring $6,092. The user cannot know that a number of cards stopped it.
- Careful stays below 60% of the budget at $500 to $2,500 because all its cards are English Pokémon. The limit is
  named in the profile text, but not as the reason.
**Remedy**: return the reason (`cards`, `market`, `nothing worth it`) and show it.

### PO-05 Large budgets are filled with worse cards (P2)
`outlook.py` gives one percentage for all prices up to $250. With a fixed number of cards, the value then grows with
the price. In history, English Pokémon with a score from 80, one year, app costs (`last.py`), first / second half:

| Price paid | Median result on the cost | Lost money |
| --- | --- | --- |
| $40-70 | +26% / +44% | 28% / 19% |
| $70-100 | +14% / +23% | 33% / 31% |
| $100-150 | +11% / +20% | 42% / 31% |
| $150-260 | -3% / +17% | 52% / 39% |

Balanced, one year, 36 start weeks: $2,500 won $694 on average, $5,000 won $785. The extra $1,350 spent earned $91, or
7%. With hard costs $5,000 won **less** ($290 against $341), and did so in 58% of the weeks. For Daring the extra
money still paid: $1,049 against $811, hard $477 against $378.
**Remedy**: an outlook by price band ($20-70, $70-150, $150-250), or DEAREST near $150.

### PO-06 `pay` is a price at which often nobody sells a good copy (P2)
`service.py` `_price_to_pay` takes the market price, or the lowest offer when that is higher. The lowest offer is in
any condition. The source gives neither the condition nor the number of offers, so that one near mint copy is on offer
at `pay` cannot be shown. What can be shown is the median offer of the same day:

| Basket, 1 year | Shown | At the median offer | Median offer / `pay`, middle card |
| --- | --- | --- | --- |
| $100 Balanced | $100 | $119 | 1.20 |
| $500 Balanced | $489 | $656 | 1.17 |
| $500 Daring | $492 | $916 | 1.27 |
| $1,000 Daring | $1,000 | $1,720 | 1.23 |

The median offer includes dreamers' prices, so it is an upper bound and not the likely cost. In 13 of the 25 cards at
$2,500 the lowest offer **is** the market price. In history 7.7% of the chosen cards were no longer offered near the
price a week later. The page says "An asking price, in any condition" only through the caution on single cards.
**Remedy**: a range "to pay", and "check that a near mint copy costs this" beside the basket total.

### PO-07 The range of a basket is not "8 of 10" (P2)
`basket.py` adds the 10% ends, the middles and the 90% ends. A sum of medians is no median of a sum: gains are skewed,
so the true middle is higher. I drew each card's gain from past cards of its market and band (`rest.py`), all from the
same week so that they move together:

| Basket, 1 year | Printed low / middle / high | Drawn 10% / 50% / 90% |
| --- | --- | --- |
| $100 Balanced (2 cards) | -33 / 29 / 238 | -12 / 57 / 256 |
| $500 Balanced (8) | -123 / 164 / 998 | 89 / 339 / 858 |
| $500 Careful (4) | -41 / 115 / 436 | 44 / 157 / 333 |
| $2,500 Daring (25) | -492 / 734 / 3,261 | 651 / 1,182 / 1,935 |

In the real history of one-year baskets from $250 none ended below the printed low. The low is careful, which is the
safe side, and part of the gap in the middle is the deliberate use of the weaker half. The high is far too rosy for
many cards: $2,500 Daring never reached it in 36 weeks. Cards of the same week gave nearly the same range as
independent ones, so the document's reason for adding ("near the truth, because cards of one game move together") does
not hold within this history. A crash is not in the data, and there it could.
**Remedy**: show the drawn range, or label it "if all did badly / all did well" without "in 8 of 10" (also UX-05).

### PO-08 One card may exceed the promised share (P3)
`SMALL = 55` in `_fits`. The page says "At most 15%" and "25%" with no exception; only the document names it. Real
shares: $50 one card 100% in all profiles; $100 Careful 55%, Balanced 53%; $250 Careful 22%. The market limit is
lifted with it (`max(one, ...)`): 100% at $50. In euro and shekel the same for budgets of the same worth. The
exception is sensible; the text is false. The list "Best opportunities" ignores the share too (UX-08).
**Remedy**: "or one card up to $55" in the three texts.

### PO-09 "Careful" was not safer for each dollar (P3)
One year, app costs, baskets that lost and the worst one:

| Budget | Careful | Balanced | Daring |
| --- | --- | --- | --- |
| $100 | 14%, -35% | 11%, -29% | 22%, -29% |
| $500 | 3%, -6% | 6%, -11% | 0%, +10% |
| $1,000 | 0%, +7% | 3%, -4% | 0%, +9% |
| $2,500 | 0%, +6% | 0%, +13% | 0%, +4% |

Sold after 26 weeks instead, the $500 careful basket lost in 33% of weeks (worst -27%), the daring one in 22% (-19%).
Careful risks fewer dollars since it keeps about 40% of the budget. That is its real protection. 36 overlapping weeks
are little more than one independent period, so this is "no evidence that it is safer", not proof of the opposite.
**Remedy**: say that Careful is safer mainly because it spends less.

### PO-10 Two lists, one budget (P3)
`service.py` `_grading` compares each row with the whole budget, after the basket has spent it. At $500: basket $489,
six grading rows $976, together $1,464. At $100: $100 and $233. The cheapest grading row alone takes $500 to $564. The
"Best opportunities" list costs $940 at every budget from $100. Each row is correct alone, and the outputs are
separate panels, but "within the budget" stands on both and nothing says "instead of the basket".
**Remedy**: "Each of these uses the same budget again; choose one."

### PO-11 to PO-14 Smaller ones
- **PO-11 (P3)** $20 can never buy: the cheapest ranked card is $20 and arrives for $25. The page says "No card that
  costs so little meets the limits", which is true, and then "A larger budget or more risk changes that". More risk
  does not, at any setting. First budgets that buy something, one year: $25 Balanced and Daring, $31 Careful; Daring 6
  months $54. The button for $20 should say "needs $25". For 3 months no budget buys, and that text is right.
- **PO-12 (P3)** Between $30 and $300, one dollar more left less than half of the same cards in 64 of 269 steps
  (Careful), 91 (Balanced) and 92 (Daring). Above $300 this is rare (20 of 2,397). A synthetic day (a third of prices
  moved by about 2%, new ranking) kept 62-100% of a $500 basket and 84-96% of a $2,500 one, but at $100 Daring none of
  the two cards in four of five trials. Near ties are normal here; the page should not look as if this one card were
  the answer.
- **PO-13 (P3)** 27 of 31 non-empty baskets hold a single market, English Pokémon, though the panel says "spread over
  characters, sets and markets". "Jirachi - 2005", a World Championship deck card, is in 22 of 31; these cards are not
  legal for play and are compared with normal ones (TC-07). At most one DON!! card per basket. Promo sets are 5-25% of
  the money. Two cards of one Pokémon appear only under Daring, which allows it.
- **PO-14 (P4)** `le=1_000_000` is in the user's currency. In yen that is about $5,900, so a $10,000 budget is
  refused.

## Is spending the budget right? History in short
Means of 36 start weeks for one year and 49 for 26 weeks. Random means cards of about the same cost, 100 baskets a
week.

| $500 | App costs | Lost | Hard costs | Lost | Hard, $15 postage | Random, app costs |
| --- | --- | --- | --- | --- | --- | --- |
| Careful, 1 year | +65% | 3% | +42% | 14% | +28% | +28% |
| Balanced, 1 year | +76% | 6% | +51% | 17% | +36% | +29% |
| Daring, 1 year | +66% | 0% | +42% | 8% | +28% | +30% |
| Daring, 6 months | +13% | 29% | -5% | 67% | -19% | -4% |
| Balanced, sold after 3 months | -7% | 77% | -24% | 93% | -39% | -15% |

- **Against cash**: a year won, six months hardly, three months lost. The one-year choice is only right if one really
  can wait a year; needing the money after three months lost in 77% of the weeks.
- **Against half the money**: at $500 and $1,000 the whole budget won about twice as much as half of it. From $5,000
  it hardly won more (PO-05).
- **Market or skill**: random cards also won 28-30%, so roughly half of the gain was the rising market.
- **Work**: $2,500 Careful means about 22 purchases, checks, listings and parcels for $417 with hard costs, $19 a
  card. If each card takes half an hour in all (my assumption), that is 11 hours. The page never mentions the work.

## What holds
- The checker (`check.py`) uses nothing of the app. It read 81 dollar answers, and 225 in shekel (two rates), euro and
  yen at awkward rates, with random budgets such as 546.14. Cost, tax, sums, "spent + kept = budget" and rounding: no
  error.
- No basket contains a jumped card, a card without an offer near its price, or one below the promised score.
- `choose` took at most 0.32 seconds.
- Keeping all the money is a real answer and was the right one for three months.
- A larger budget did not lower the app's own value beyond noise.
- The low end of the range was not too rosy for one-year baskets from $250 in any start week.

## Limitations
- The table of past results, the score and my history use the same weeks. Prices rose in most. My +42% to +76% are no
  expectation. With 36 overlapping one-year results there is about one independent year of entries.
- 2.7% of the chosen cards had no fresh price at the sale; I used the last known one. A card that nobody trades looks
  better this way.
- History has no "sold below the market price" filter, since past sales are not stored; today's app has it.
- The sale 10% below market and the postage of $5 and $15 are assumptions given for this audit, not measurements.
- Weekly prices only, so the one-day test is synthetic.
- The rule for several parcels of one buyer on one day was not checked at the customs authority. A practitioner's page
  says that postage billed apart does not count for the $75, so the app may tax cards of $70 to $75 without need. It
  confirms that the limit is for each shipment. See report 03.

## Sources
- [TCGplayer, International Shipping Overview](https://help.tcgplayer.com/hc/en-us/articles/23372526321047-International-Shipping-Overview):
one flat postage for each cart, taxes are the buyer's.
- [TCGplayer, International Package Forwarding](https://help.tcgplayer.com/hc/en-us/articles/26894168749591-Freight-Forwarding-Hub):
forwarding exists as a way to buy (title seen in a search, page not read).
- [VAT on parcels in Israel, December 2026](https://cpa-dray.com/en/blog/vat-on-parcels-israel/): $75 for each shipment.
