# 03. Grading economics audit

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.
> Supervisor: GE-03 was lowered from P1 to P2. The rule is wrong, but none of its 11 wrong texts belongs to a card that the page shows today, see [13](13_CRITICAL_FINDINGS.md).

## Verdict

The arithmetic is right: an independent implementation agrees with production on 9,477 judged cases. The conclusions
are not robust. With real facts and raw prices of 2026-12-29 the page advises six cards. Their average expected profit
is $8.25 on $162.64 paid, and all six vanish if a copy gets 52% instead of 60% of PSA's rate of tens. Nobody measured
that 60%. Costs that are left out (postage to the buyer, posting fewer than 20 cards, import VAT) are each about as
large as the whole profit. Two decisions also use the wrong comparison: "Keep it raw or grade it?" counts the
purchase price, and `/worth-grading` uses PSA's population as the chance of a grade.

## Test matrix

| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| GE-01 | P(10) on the page | Survives a plausible range | 6 cards at 60%, 0 at 52% | Fail | P1 | Yes |
| GE-02 | Selling and postage costs | As specified, for a real batch | $0.40, and 20 cards assumed | Fail | P1 | Yes |
| GE-03 | "Keep it raw or grade it?" | Future money only | Purchase price is counted | Fail | P1 | Yes |
| GE-04 | `/worth-grading` chance | Not PSA's raw share | 100% of PSA's share decides | Fail | P1 | Yes |
| GE-05 | Import VAT on return | Counted, or named on the page | Neither on this page | Fail | P2 | Yes (size: range) |
| GE-06 | Raw price used for grading | A price one can pay | `amount`, offers and sales ignored | Fail | P2 | Yes |
| GE-07 | One average | Chance of loss visible | Not shown; it is 53 to 84% | Fail | P2 | Yes |
| GE-08 | `/worth-buying` and price alerts | No advice from the gap alone | 118 of 126 lose on average | Fail | P2 | Yes |
| GE-09 | Tax limit | $75 of goods without postage | Goods plus $5 | Fail | P3 | Yes |
| GE-10 | No-grade returns | An outcome of its own | Missing | Fail | P3 | Yes |
| GE-11 | Unknown growth of tens | Said | Passes as no caution | Fail | P3 | Yes |
| GE-12 | Expected net profit | Equals the specification | Largest difference 0 in floats | Pass | - | Yes |
| GE-13 | Break-even P(10) | Equals the specification | Equal, except where P(10) = 1 | Pass | - | Yes |
| GE-14 | PSA level limits | 500 stays, 500.01 moves up | As expected, all levels | Pass | - | Yes |
| GE-15 | PSA fees and days | As PSA today | Bulk to Premier agree | Pass | - | Secondary source |
| GE-16 | PSA Premium levels, growth above $350,000 | As PSA today | $999 and $9,999 seen only | Unverified | - | - |
| GE-17 | eBay fee | 13.25% and $0.40 | Agrees with secondary sources | Pass | - | Secondary source |
| GE-18 | VAT 18%, limit $75 | True in December 2026 | True | Pass | - | Yes |
| GE-19 | Page's grading list needs a positive average | Yes | Yes | Pass | - | Yes |
| GE-20 | Price fall while grading | Measured | No history of PSA 10 prices | Unverified | - | - |
| GE-21 | Counterfeit or altered copies | Measured | No data; not modelled | Unverified | - | - |

## Method

- Scripts: `evidence/grading/`. `oracle.py` was written from the two documents and imports nothing of the
  app. `compare.py` compares it with `judge`. `build.py`, `real.py`, `gates.py` and `econ.py` use real data.
- Real data: 555 joined printings with graded facts, 507 with enough grades and a price of a 10, 301 of them without a
  caution. Raw prices are TCGplayer's of 2026-12-29. Production's own `_pick`, `judge` and `_grading` ran on them.
- Costs are the app's starting costs: Value level, $8.20 postage, 13.25% and $0.40, budget $500. A user who changed the
  costs sees other cards. With Bulk switched on there are 9 cards instead of 6.
- I had read the production code before writing `oracle.py`, so it is independent code but not a blind one. PSA's fees in
  it were copied from `fees.py` and checked against outside sources separately.
- The test database `gos_test_grading` was dropped afterwards. `env.sh`, the migrations and `build.py` make it again.
- The join lost about 8% of the checked cards (555 of 601), so the live list can hold a few others.

## Findings

### GE-01 (P1) Every recommendation rests on an unmeasured 60%

`buying/rules.py:153` `odds_of`, with `SHARE_OF_RATE = 0.6`. The document calls it a judgement, and the page does
print the assumed chance. It does not say how little it may be wrong.

| Share of PSA's rate | Pay on average (of 301) | On the page | Average profit of today's six |
| --- | --- | --- | --- |
| 100% (PSA's share) | 32 | 10, its limit (31 qualify) | +$67.50 |
| 60% (the app) | 6 | 6 | +$8.25 |
| 55% | 3 | 3 | +$0.84 |
| 50% | 0 | 0 | -$6.57 |
| 40% | 0 | 0 | -$21.38 |
| 25% | 0 | 0 | -$43.60 |

| Card on the page | Raw | PSA 10 | PSA share | Assumed | Break-even | Average |
| --- | --- | --- | --- | --- | --- | --- |
| Gengar ex 193/162 | $49.14 | $362.50 | 39.2% | 23.5% | 20.6% | +$7.88 |
| Drampa 184/162 | $23.05 | $300 | 31.8% | 19.1% | 16.8% | +$5.02 |
| Magikarp 203/193 | $294.91 | $3,150 | 15.0% | 9.0% | 7.8% | +$25.68 |
| Maushold ex 233/182 | $21.89 | $400 | 34.8% | 20.9% | 19.6% | +$4.47 |
| Aipom 211/182 | $28.95 | $295 | 45.4% | 27.2% | 25.6% | +$3.89 |
| Gear Two OP11-080 | $155.82 | $370 | 91.4% | 54.8% | 53.4% | +$2.54 |

Break-even lies at 52 to 58% of PSA's rate for all six. The margin is 1 to 3 percentage points of P(10). They are also
the best six of 301 noisy estimates, so their true average is probably lower than the one printed (selection of the
luckiest).

The only outside hints point down, and none is a measurement of this. GemRate's count of 34 modern sports sets says that
33% of cards graded in 2026 got a 10, against 43% before. A share over all years, as used here, is then too high for
a card sent today. If Pokémon moved alike (not verified), 60% of the old rate is about 46% of it.

Remedy: show the average at 40%, 60% and 80%, and list a card only when it still pays at a lower bound such as 45%.
On today's data that gives an empty list, which is the honest answer.

### GE-02 (P1) Postage is missing on one side and assumes 20 cards on the other

`grading/scenario.py:121-122`. `docs/GRADING_ECONOMICS.md` defines `k` as "fixed cost per sale, including shipping to
the
buyer". The starting `k` is $0.40, which is only eBay's fee per order. Postage to the buyer is nowhere.

Postage to and from PSA is $2.50 and $5.70 a card because both are divided by 20. PSA's table for other countries reads
$69.99 for one item, $79.99 for 5 to 9, $89.99 for 10 to 14, then $3.99 more for each. The page shows this per-card cost
"within the budget", and $500 buys three cards of the average cost on this list, not twenty.

| Change, one at a time | Mean of the six | Still positive |
| --- | --- | --- |
| Postage to buyer $5, seller pays | -$5.00 | 3 of 6 |
| Tracked postage to buyer $15 | -$14.02 | 1 |
| 10 cards sent at a time | -$5.80 | 2 |
| 5 cards sent at a time | -$17.80 | 1 |
| 1 card sent | -$111.79 | 0 |

The parcel to PSA counted as $50 in these rows, as in the app's own source (148.50 shekels). $5 and $15 to the
buyer are my assumptions; a buyer who pays postage removes most of that row. A small letter costs less than $50.

Bulk is not the default, so the page does not show a Bulk price by itself. A member who switches it on gets $31.99 for a
single card, although PSA wants 15. The settings say so; this page does not. The $149 membership adds $7.45 a card at 20
cards a year, which is about what Bulk saves ($8).

Remedy: a batch size in the costs, postage from PSA's table by that size, and a separate field for postage to the buyer.

### GE-03 (P1) "Keep it raw or grade it?" counts money that is already spent

`features/intelligence/reasons.ts:38` `rawOrGraded` says what to do "with a copy that is bought", and uses the sign of
`average`. That number is what the grades bring minus the raw price, its postage and its import tax. The project's own
specification says that what you paid "does not appear" in this question. The right comparison is with selling raw now.

Of the 295 cards without caution whose average is negative, 11 bring more graded than sold raw, by the app's own odds
and costs. Only 17 cards in all gain from grading, so the text would be wrong for 11 of those 17.

| Card | Raw | The text says grading "loses" | Graded against sold raw |
| --- | --- | --- | --- |
| Mega Charizard X ex 125/094 | $505.18 | -$43.89 | +$120.28 |
| Team Rocket's Mewtwo ex 231/182 | $316.95 | -$54.64 | +$50.71 |
| Monkey.D.Luffy OP07-109 | $108.12 | -$1.03 | +$39.06 |
| Maushold 226/193 | $87.88 | -$14.34 | +$19.42 |

The text appears only for cards that the ranking also lists; how many of the 11 do was not checked. The caution
"Sent to PSA it loses on average" has the same fault. The difference is import tax
and postage already paid, plus the fee that a raw sale would cost.

Remedy: send a second number, `brings - grading - (raw x (1 - f) - k)`, and use it in this block.

### GE-04 (P1) `/worth-grading` uses PSA's population as the chance of a grade

`grading/worth.py:94` `judge`: `average = share10 x gain10 + share9 x gain9 - below x stake`, with PSA's shares as
they are.
The class above it says of the same numbers: "It is no chance for one copy". The result is shown as "Expected
benefit" and
decides the verdict. The page has a note that people send their best copies, so it is disclosed but not corrected.

I ran this rule on the 555 known printings, as if each were owned. At PSA's shares it recommends 84. With tens cut to
60% it recommends 17. Example: Charlotte Linlin (Manga, OP17-112) goes from +$115.57 to -$119.44.

Two things soften it: the owner can inspect the copy, and lower grades count as worth nothing. Still, the same app
gives the same card two chances of a 10 on two pages. On `/market-intelligence` and `/worth-buying` PSA's share is never
used directly, unless the user's own results or choice raise the share to 100%.

Remedy: use the same `share_of_rate` in both, or show the break-even chance instead of an "expected" amount.

### GE-05 (P2) Import VAT on the returned cards is left out, and this page does not say so

`docs/GRADING_ECONOMICS.md` lists import tax as "Not included". The page's section names no such gap.

- If customs counts only the service: 18% of fee and postage, $8.67 a card. 1 of 6 stays positive.
- If customs counts the graded value: $36.50 a card on average. None stays positive.

Which one applies is not certain. A law firm's summary of customs item 810 says that goods processed abroad and returned
pay import duty only on the value of the processing, with proof of export. I found no official statement about graded
cards. Take the first as the likely cost and the second as the risk when papers are missing.

The way back can be avoided by selling from the US, which also saves return postage. Sending a sold card from Israel
to a
US buyer now needs a customs entry: the US suspended its $800 exemption. The amount of duty was not verified.

### GE-06 (P2) The grading list can use a raw price that nobody can pay

`buying/service.py:291` `_pick` takes `product.amount`. `intelligence/service.py:203` `_price_to_pay` takes the
higher of price and
cheapest offer, and refuses cards that jumped, have no offer, or are priced above their raw sales. Both feed one page.

I changed Gengar ex in a transaction that was rolled back. Buying list: refused in all three cases. Grading list:
unchanged at +$7.88 with the cheapest offer at three times the price, with no offer at all, and with raw sales
at a third of the price.

On real data 13 of 507 cards have a cheapest offer above the price, and 4 above 1.1 times it. One is on the page:
Gear Two, price $155.82, cheapest offer $164.05. At that price +$2.54 becomes -$6.85.

A market price above real raw sales errs the other way: it overstates what is paid. That case hides cards rather than
inventing profit.

Remedy: one shared function for the price to pay.

### GE-07 (P2) One average hides that most copies lose

Monte Carlo, 200,000 draws a card, seed 7. PSA's rate is beta from the counts. The share is beta with mean 60% (sd 15
points). Grading and sale take 7 months on average, prices move with a yearly sd of 35%, and one sale differs by 10%.

| Card | Page prints | Mean | Loses | 5th percentile | Median | Ten copies lose |
| --- | --- | --- | --- | --- | --- | --- |
| Gengar ex | +$7.88 | +$7.56 | 76% | -$84 | -$48 | 46% |
| Drampa | +$5.02 | +$4.99 | 79% | -$68 | -$31 | 48% |
| Magikarp | +$25.68 | +$28.09 | 84% | -$313 | -$164 | 50% |
| Maushold ex | +$4.47 | +$3.35 | 79% | -$70 | -$65 | 51% |
| Aipom | +$3.89 | +$3.72 | 73% | -$71 | -$56 | 49% |
| Gear Two | +$2.54 | +$1.18 | 53% | -$171 | -$10 | 50% |

The simulated means confirm the formula. The typical copy loses, and even ten copies are a coin toss. With a share of
45% and prices drifting down 10% a year, the means are -$10 to -$42 and ten copies lose in 64 to 85% of draws.

The list shows the results of a 10 and of a lower grade, but leaves out the PSA 9 result, although a 9 is the most
likely grade for five of the six. The research document says that the page shows all of them.

The spread of prices is an assumption. For scale, raw prices above $20 had a sd of 0.385 (log) over the 20 weeks to
2026-12-29, with a median of +0.066, across 10,441 printings.

Remedy: print the chance of loss and the result of a 9 beside the average.

### GE-08 (P2) `/worth-buying` and alerts select by the PSA 10 gap alone

On `/market-intelligence`: no. `_grading` needs a positive average, no caution and enough grades (GE-19).
On `/worth-buying`: yes, by design. The default asks only for 50% profit with a 10. Of 126 checked cards it lists by
default,
118 lose on average. Maushold 226/193 shows +617% with a 10, at an assumed 7% chance, and averages -$14.34.

The average is printed and sorts the list, so an attentive reader sees it. `dropped` (`buying/service.py:160`) also
sends
alerts by the gain of a 10 only. The alert calls it "your price to buy", with the average in the same text.

Remedy: make "Also pays on average" the default, and require it for alerts.

### GE-09 (P3) The import tax limit counts postage, the law does not

`Terms.landed` (`rules.py:69`) taxes when price plus $5 exceeds $75. The Knesset's research centre says that shipping
and
insurance do not count toward the limit, and do count in the taxed amount. A $70.01 card is charged $88.51 instead of
$75.01. This touches 9 of 1,281 printings and errs on the safe side. It needs postage to be billed separately.

### GE-10 (P3) Copies that come back without a grade are missing

Population counts hold graded copies only: 137 "Auth" in 2,564,442, so rejected ones are invisible. PSA keeps
the fee for altered or counterfeit cards and need not refund others. Each 1% of such returns costs $0.88 a card if the
card keeps its raw value, 5% costs $4.42. A counterfeit loses the raw price as well. The real rate is unknown.

### GE-11 (P3) Unknown growth of tens passes as "nothing against it"

`_caution` (`rules.py:237`) skips the flood check when growth is unknown. That holds for 30 of the 301 cards, one of
them
on the page (Maushold ex 233/182).

### Other omissions, priced

| Change | Mean of the six | Still positive |
| --- | --- | --- |
| eBay's fee on a buyer's sales tax of 8% | -$2.15 | 5 of 6 |
| eBay's 1.65% for sales abroad | -$3.35 | 5 |
| Price of a 10 falls 10% | -$11.46 | 3 |
| Price of a 10 falls 20% | -$22.92 | 0 |
| All graded prices fall 20% | -$32.42 | 0 |
| Sold 5% below the median | -$8.10 | 5 |
| Capital at 8% a year for 7 months | -$7.59 | 5 |

Postage $5 to the buyer, the sales tax effect, VAT on the service, capital and 1% no-grades together leave all six at
-$12 to -$26 with 20 cards posted, and at -$34 to -$48 with five.

- Growth of tens: known for five of the six, at 0 to 3% in 30 days. Its effect on price could not be measured.
- Unsold cards: the six had 6 to 171 sales of a 10 in 90 days. Maushold ex (6) and Aipom (9) may take weeks to sell.
- Insurance: PSA pays at most the insured value of the level, $500 for Value. No price for the way there was found.

## What holds

- **Formula (GE-12).** 20,000 inputs, 9,477 judged and 10,523 correctly refused by both. They cover no tens, all tens,
  no nines, too few grades, no price, a 9 above a 10, a 10 below what is paid, 1,030 orders at exactly $75 and 2,404
  prices at a level limit. Profit, paid, rate, odds, gain and the result of each grade agree.
- **Break-even (GE-13).** Found by bisection and compared: equal within 1e-7. The 344 differences all have P(10) = 1,
  where
  no other grade exists and the number has no meaning. It needs a share of 100% and a card with only tens.
- **PSA's extra charge.** Magikarp at $3,150 is charged the $349 level. PSA's terms allow such adjustments.
- **The price of a 9** never exceeds the raw price when it is unsure or above a 10.
- **Highest price to pay** always brought at least the wanted gain, in 4,618 cases.
- **Labels.** The assumed chance, "one copy can still lose" and the number of sales are on the page.

## Limitations

- P(10) for a copy bought unseen could not be measured. That is the main open question, and no source has it.
- eBay's pages were not read, as the brief demands. Its fees come from secondary sources.
- PSA's price page gave no table to my reader. The levels are from an article that read it on 2026-12-10. A stored copy
  of PSA's own update page still shows the days of October.
- The postage table was read through a summary; how the $3.99 step starts is not clear.
- Two ends of the Monte Carlo are assumptions: the spread of the share and of prices.
- The page itself was not opened. Its texts and code were read. The list was rebuilt with production functions.
- Raw sales (`sold`) are not in the data, so GE-06 shows that case by a changed value only.

## Sources

- PSA: [levels as of 2026-12-10](https://www.rotowire.com/article/psa-grading-cost-150804),
  [Bulk in December](https://cardgrade.io/blog/psa-bulk-grading-returns-december-2026),
  [update page](https://www.psacard.com/info/submission-updates), [terms](https://psacard.com/termsandconditions),
  [postage](https://www.psacard.com/submissions/postage)
- eBay fee: [calculator, checked May 2026](https://tcgdropradar.com/tools/ebay-fee-calculator/),
  [2025 rates](https://www.valueaddedresource.net/ebay-trading-card-final-value-fee-promo/)
- Limit of $75: $150 cancelled in February 2026 ([Kan](https://www.kan.org.il/content/kan-news/politic/1002738/)), $130
  cancelled on 2026-06-01 ([Ynet](https://www.ynetnews.com/business/article/b1excwnxmg)), still $75 on 2026-12-21
  ([tax adviser](https://cpa-dray.com/en/blog/vat-on-parcels-israel/))
- Postage and the limit, 18%:
  [Knesset research centre, 2025-12-28](https://fs.knesset.gov.il/25/Committees/25_cs_mmm_11334773.pdf);
  18% in December 2026: [Trading Economics](https://tradingeconomics.com/israel/sales-tax-rate)
- Goods processed abroad: [Herzog](https://herzoglaw.co.il/en/news-and-insights/new-directive-regarding-returned-exports/)
- US exemption suspended:
  [Federal Register 2026-12670](https://www.federalregister.gov/documents/2026/06/24/2026-12670/indefinite-suspension-of-the-de-minimis-exemption-for-merchandise-arriving-through-all-modes-other)
- Fewer tens in 2026: [Sports Illustrated on GemRate](https://www.si.com/collectibles/psa-9s-aren-t-dying-psa-10s-are-getting-rarer)
