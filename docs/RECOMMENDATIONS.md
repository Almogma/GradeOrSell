# Recommendations

How GradeOrSell decides between grading, holding and selling an ungraded card. The code is
`modules/recommendations/rules.py`. The formulas for gains and risk are in
[GRADING_ECONOMICS.md](GRADING_ECONOMICS.md).

These are fixed rules, not a prediction. The odds are the user's own. Every answer carries
the version of the method, and this page describes version **8**.

## Inputs

- Raw value: the user's own, else the estimate, else the median of recorded sales. An estimate more
  than 15% above what raw copies sold for lately gives way to these sales
  ([ADR 0060](adr/0060-raw-cards-count-by-their-sales.md)).
- Costs: of the card's own scenario, else the usual costs.
- Values by grade: the user's own, else the median of recorded sales of the last 90 days, else a
  source's median, else that of recorded sales of the last year
  ([ADR 0039](adr/0039-graded-prices-that-appear-by-themselves.md)).
- Odds: only from the card's own scenario.
- The change of the estimate over 30 and 90 days.
- The last scan of this copy: what was checked, and whether its owner marked a major defect.

Nothing else is used, and a missing input is never replaced by a guess.

## What the top grade must sell for

`V* = R + (G + u) / (1 - f)`, where `R` is the raw value, `G` the grading costs, `u` the
extra charge at the top grade and `f` the selling fees. Above `V*` a top grade brings more
than selling raw. It needs no odds and no graded prices, so it is there for every card with
a raw value.

## Rules, in this order

| Situation | Advice |
| --- | --- |
| No raw value, costs or value at the top grade | Not enough data |
| The value at the top grade is not above `V*` | Do not grade (see below) |
| A lower grade has a chance and no value | Not enough data |
| The top grade pays off, and there are no complete odds | Inspect the card |
| The expected gain is zero or less | Do not grade |
| The expected shortfall is at least the expected gain | Grade only if it looks perfect |
| The price of the top grade is not sure: few, old or widely spread sales, or from $50 only one source | Grade only if it looks perfect |
| Return on grading ≥ 50%, chance of loss ≤ 25%, data quality ≥ 70 | Strong candidate |
| Otherwise | Worth grading |

**Do not grade** becomes *hold* when selling raw costs more than it brings, or when the
estimate rose at least 10% in 90 days. Otherwise it becomes *sell raw*.

**Inspect the card** replaces any advice to grade when the owner marked a major defect on it.
The rules do not say what the defect does to the grade. They ask for another look at the
odds.

**Watch the price** replaces any advice to grade or sell when the estimate moved at least
25% in 30 days, or was not confirmed by its source for more than 14 days. It also replaces the
advice to sell raw when the estimate is far above the sales and these cannot count: they may be of
another print, or are less than half of it. The same holds while the price of the top grade is not
sure and within 15% of `V*`: a sale cannot be taken back.

## Scores

Each is from 0 to 100, and "not known" when nothing supports it.

- **Profit from grading**: 50 is break-even after risk. Each unit of risk-adjusted gain
  per unit of grading cost adds 50.
- **Market trend**: 50 is a steady price. A change of 50% in 90 days moves it to 0 or 100. Not
  known when the estimate stood still, within 0.5% over 30 and 90 days, because then there may
  have been no market at all.
- **Condition checked**: how much of the card its owner examined: corners, edges, surface and
  the centering of each side, 20 each. It says how sure one can be, not how good the card is.
- **Data quality**: up to 30 for the raw value (15 if typed in, old or standing still), up to 50 for the
  values of the grades (full for sales, half for typed in or not sure), 20 for a price
  history of 90 days.

The opportunity score is 70% profit and 30% market, and never higher than the data
quality. The condition is shown beside it and not mixed in. The score exists only when
there is an expected result. Equal scores are ordered by profit.

## Prices by grade

The page "Graded prices" shows each raw card with its PSA 9 and PSA 10 price and what grading
leaves after costs, compared with selling it raw. A card without a price for the top grade has no
advice yet, and shows `V*`. A price that is not sure comes after the sure ones and says why. Prices are collected in the order of `V*` divided by the raw value,
lowest first.

## Worth sending

The page "Worth grading" shows only cards that pay after all costs, with fewer
tens than PSA gives. The rules are in `modules/grading/worth.py`, and the reasons in
[ADR 0040](adr/0040-which-cards-are-worth-sending.md).

    p10     = share10 * share_of_rate
    average = p10 * D10 + p9 * D9 - p_lower * (N_raw + G)

`share_of_rate` is 60%, or what the user's own results say, as in [BUYING.md](BUYING.md#own-results).
The tens that are taken away become nines and lower grades as often as PSA gives these.

`D` is the gain of a grade over selling raw. A 9 without a price counts like a lower grade. The
average has to be at least 10% of `N_raw + G`.

## Worth selling

`GET /worth-selling` looks at the other side: which raw cards to consider selling, and what one
sale leaves after the fees. The rules are in `modules/selling/worth.py`, and the reasons in
[ADR 0047](adr/0047-when-a-raw-card-is-worth-selling.md). The first that fits counts:

| Situation | State |
| --- | --- |
| No raw value or no costs | Unknown |
| On the list of cards worth sending | Grade |
| The sale leaves nothing, or less than the user asked for | Too little |
| The estimate is old, moved 25% in 30 days, fell by half in 90, or stood still for 90 | Check the price |
| It rose at least 10% in 90 days | Keep |
| Grading does not pay, or pays at a 10 that is too rare | Sell |
| Whether grading pays is open, and something speaks for selling | Consider |
| Nothing speaks for either | Open |

What can speak for selling: grading does not pay; the estimate fell at least 10% in 90 days; it is
within 5% of the highest of the year, in a year that moved by at least 20%; there is more than one
copy. These are facts about the past. A price near its high can rise further.

A fall by half or more in 90 days is no reason to sell. Mostly the price before it was that of a card
just released, or of a single offer, so the card is among those to check.

## Finding and comparing

The list can be limited by expected gain, return on grading, worst loss, grading cost and raw
value, and ordered by any of them. A card whose number is not known fits no limit. Two to four
cards can be compared side by side. The best number of a row is marked only when at least two
of them are known and different.

## Limits

- The limits above are judgement, not fitted to results. Submission results can test them
  later.
- A trend says what happened, not what comes next.
- Liquidity is not scored: only sales that the user recorded are known, and their number
  says little about the market.
