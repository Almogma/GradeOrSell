# Mathematical formula audit

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.

Ranking of 2026-12-30 on TCGplayer prices of 2026-12-29: 7,649 cards (5,328 English Pokémon EN, 718 English One Piece
OP, 1,603 Japanese Pokémon JA). Past results: 151 weekly files. Scripts: `evidence/quant/` (`run.sh
<script>`).

## Verdict
The arithmetic is right. A separate implementation gives the same 7,649 scores, and the table of past results
reproduces. The order inside the good group is mostly noise, though: noise in the lowest offers alone changes half of
the basket, and one week changes 59% of it. The app shows a score with two decimals and says nothing of this. Two
shown statements are wrong or too good: in One Piece the reason "Character rising" stands on 84 of 133 buyable cards
whose character fell, and the usual gain of a card is taken from all prices although the basket prefers a price class
that did worse. After a crash of 50% the page promises the same percentages. Most of the measures named by the owner
do not exist.

## What was asked for, and what exists
| Asked for | In the code | What the user lacks |
| --- | --- | --- |
| TCG Opportunity Score | Yes, `signals.rank`: a rank inside one market | No absolute size; nothing between markets |
| Early Opportunity | Does not exist, tested and rejected in the documents | No early warning |
| Momentum | Not in the score; lists of risen and fallen cards | - (it did worse than chance in most tests) |
| Popularity | Only as `breadth`: cards of the character from $10 | No searches, sales or play |
| Liquidity | Does not exist; one general sentence on the page | How long a sale takes; see MF-10 |
| Scarcity | Does not exist; the lowest offer stands in for it | Number of offers, population |
| Market Confidence | Does not exist; unknown parts are named | How sure the score is, MF-05 |
| Risk | No risk of a card; the worst tenth of its band | A volatile and a quiet card look the same |
| Relative Valuation | Yes, `comparables` | Range of the comparison (TC-05, TC-06) |
| Grading Profitability | Yes, `buying/rules.py`; see report 03 | - |
| Expected ROI | No expectation; median of the band after costs | A mean, or a chance of loss |
| Price Forecasting | Does not exist, on purpose and disclosed | - |
| Portfolio Optimisation | Yes, `basket.choose`, a heuristic with limits | No covariance; disclosed |

## Test matrix
| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| MF-01 | All scores, separate implementation | Equal | Same cards; largest difference 0.70 | Pass | - | Yes |
| MF-02 | Formula document | Enough to rebuild the score | Seven rules are only in the code | Fail | P3 | Yes |
| MF-03 | Equal values share a place | Yes | Rounding splits ties; row order moves OP by up to 1.67 | Fail | P4 | Yes |
| MF-04 | Reason "Character rising" | Character rose | 84 of 133 buyable OP cards: it fell | Fail | P2 | Yes |
| MF-05 | Stability of top 10 and basket | Shown or damped | 59% of the basket changes in a week | Fail | P2 | Yes |
| MF-06 | Extreme changes of other cards | Bounded | 273 suspect prices move 214 cards over 80 | Fail | P2 | Yes |
| MF-07 | Usual gain by band | Fits the cards that are bought | EN, 90+, $50-70: 58%, shown 72% | Fail | P2 | Yes |
| MF-08 | Market crash | Page reacts | Same percentages after -50%; basket still full | Fail | P2 | Yes |
| MF-09 | Own price falls | No better score | Score rises in all of 40 cases at -10% and -20% | Fail | P3 | Yes |
| MF-10 | Cards that do not trade | Lower, or marked | 155 of 950 buyable EN stood still | Fail | P2 | Yes |
| MF-11 | Neutral 50 rewards missing data | No | No: 2% of band 80+ has an unknown part | Pass | - | Yes |
| MF-12 | Equal weights | Defensible | Tuned weights did not hold; the list depends on them | Pass | - | Yes |
| MF-13 | Double counting | Little | Correlations between -0.21 and +0.13 | Pass | - | Yes |
| MF-14 | Zeros, equal, unknown, extremes | No crash, sane | Holds; a lone card scores 100 | Pass | P4 note | Yes |
| MF-15 | `appraise`, basket sums | By hand | Equal to the cent | Pass | - | Yes |
| MF-16 | Table in `outlook.py` | Reproduces | 52 weeks: within 0.06 with my own scores | Pass | - | Yes |
| MF-17 | Missing past prices | Degrades | Rank correlation 0.96 with 30% missing | Pass | - | Yes |
| MF-18 | `jumped` without a month price | Unknown | Counts as "did not jump" | Fail | see AR-02 | Yes |

## The ten questions, for each formula
| Question | offers | breadth | character | comparables |
| --- | --- | --- | --- | --- |
| Justified? | Plausible | Plausible | Weak | Plausible |
| Inputs meaningful? | One asking price, any condition | Name string, TC-03 | Mean of a few cards | TC-05 |
| Rank correlation, 26 weeks, EN by half | 0.13, 0.08 | 0.11, 0.15 | 0.07, 0.06 | 0.10, 0.10 |
| The same, OP | 0.28, 0.14 | 0.16, 0.33 | 0.02, 0.12 | 0.12, 0.15 |
| The same, JA | 0.21, 0.11 | 0.11, 0.09 | near 0, 0.03 | 0.00, 0.01 |
| Effective weight EN / OP / JA | 25 / 29 / 29% | 25 / 19 / 24% | 22 / 22 / 17% | 29 / 30 / 30% |
| Extremes | Bounded as a percentile | Bounded | Other cards unbounded, MF-06 | Others unbounded |
| Unknown | Card is not ranked | Never unknown | 50; EN 12, OP 15, JA 28% | 50; 1 to 5% |
| Mean change in a week, EN | 7.8 points | 0.5 | 5.5 | 2.1 |
| Can be manipulated? | One buyer, MM-01 | Slowly, MM-05 | One sale, MM-02 | A little |

- **Mean and second percentile.** The four parts are nearly independent, so their mean stays near 50. A mean of 62 is
  already a score of 80, and 67 is 90. One point of the mean is two points of the score there. So 90 does not mean
  "good in all four", and noise in a part is doubled. The page does say that the score is a place in the market.
- **Normalisation.** The place depends on who else is ranked. With 30% of the cards missing at random the rank
  correlation is 0.94 and 85% of the 80+ band stays. This is acceptable.
- **Bias.** The correlation of score and price is -0.10 (EN), -0.13 (OP), -0.32 (JA): 31% of the cheapest fifth and 6%
  of the dearest fifth of JA stand above 80. In EN 45% of the cards of 2020-22 are above 80, against 16 to 19% of all
  other eras.
- **Validity outside the data.** Two overlapping years, mostly rising. Prices above $250 are excluded, and rightly so.
- **Outlook** is a lookup by market, band and time, one number for all prices (MF-07) and all states of the market
  (MF-08).
- **Basket.** `score / 100` lies between 0.8 and 1, so among cards from 80 the price decides: usual result in dollars
  grows with price until import tax starts at $75 with shipping. Cards of $50 to $70 are 13% of the choice and 6 of 8
  in the basket.

## Findings
### MF-04 A falling character is shown as "Character rising" (P2)
`reasons.ts`, `reasonsFor`: the reason appears when the part is 60 or more. The part is a place inside the market. In
One Piece the middle change of "the others" is -31% in 13 weeks, and -23% is enough for a part of 60. So 84 of the 133
buyable OP cards from 80 with a known part carry the reason while the character lost value, down to -46%. EN and JA:
none. The default basket of today ($500, balanced, one year) holds two of them:

| Card | Score | Character part | Character, 13 weeks | Own price, 30 days | Usual, one year |
| --- | --- | --- | --- | --- | --- |
| Sakazuki (SP), OP04, $39 | 97.5 | 91 | -10.9% | -37.5% | +59% |
| DON!! Card, PRB01, $54 | 99.4 | 80 | -15.6% | -1.1% | +59% |

The sentence beside it does show the negative number. But under "What would end the case" the page says "The other
cards of the character begin to fall": that has already happened. Remedy: show the reason only when the change is
above zero, and call it "fell less than others" otherwise. Withhold or warn when the shown end of the case is already
true.

### MF-05 Top 10 and basket are mostly noise, and nobody is told (P2)
Method: weekly scores of the last 26 weeks. Then today's market again, with noise in the lowest offers only. I
estimated its size from how much weekly changes of offer/price take back in the next week: 12% (EN), 7% (OP), 10%
(JA).

| Share that stays | EN | OP | JA |
| --- | --- | --- | --- |
| Top 10 after 1 / 4 / 13 weeks | 49 / 28 / 4% | 62 / 31 / 7% | 45 / 16 / 1% |
| Band 90+ after 1 / 4 / 13 weeks | 69 / 48 / 30% | 71 / 48 / 17% | 72 / 48 / 28% |
| Band 80+ after 1 / 4 / 13 weeks | 76 / 57 / 41% | 75 / 54 / 27% | 76 / 53 / 37% |
| Top 10 under noise alone | 59% | 76% | 49% |
| Band 80+ under noise alone | 83% | 85% | 78% |

Basket ($500, balanced): 41% of the cards stay after one week, 16% after four, 4% after 13. With 9% noise in offers
alone 48% stay. So noise explains 60 to 90% of the weekly change of the top 10. In past results the band matters and
the place inside it matters little: top 10 against the rest of 80+, median after 26 weeks: EN +38 and +37% against +21
and +30%, OP -2 and +48% against -8 and +41%, JA +4 and +8% against +4 and +9% (first and second half). What it costs:
a user who looks again next week sees another basket and may trade, at about $5 and 13% each time. Remedy: show whole
numbers or bands, mean the offers part over 4 weeks, prefer the cards of the last basket when they still qualify, and
say how many other cards are as good (987 fitted this basket).

### MF-06 One absurd price of another card moves the score (P2)
`signals.rank`, `_Others`: the mean change and the mean premium of the other cards have no limit. The page hides
changes above fourfold in a month as mistakes (`BELIEVED`), but the ranking uses them. Today 273 followed cards cost
four times or a quarter of 13 weeks ago, 47 of them ten times or more: "Stunky - 102/130" $0.18 to $37.55, "Judge -
167/182" $0.15 to $22.37. 2,330 ranked cards share a character with one of them. Without these changes 214 cards cross
the line of 80, in one or the other direction, and one score moves by 55.6. Some of the 273 may be real. Fairness:
cutting changes at 50% did not improve past results (rank correlation 0.205 against 0.201 in EN, 0.311 against 0.315
in OP). So it is a matter of robustness and of attack (MM-02), and costs nothing. Remedy: use the median of the
others, or cut each change at 50%, and leave out cards that are marked as jumped.

### MF-07 The usual gain ignores the price class (P2)
`outlook.past_range` has one range for $20 to $250. I built the table again by price class (weaker half, 52 weeks,
median):

| Band | Shown | $20-30 | $30-50 | $50-70 | $70-120 | $120-250 |
| --- | --- | --- | --- | --- | --- | --- |
| EN 90+ | +72% | +85% | +76% | +58% | +70% | +39% |
| EN 80-90 | +65% | +76% | +63% | +61% | +63% | +52% |
| OP 90+ | +59% | +54% | +136% | -7% | +53% | +49% |

The basket favours exactly $50 to $70. For a $65 card 14 points are $8 of a usual profit of $27 after costs. Groups of
OP are small. Remedy: a table by price class, at least below and above $50, or a deduction for dearer cards.

### MF-08 Nothing reacts to a crash (P2)
End to end on a copy of the database, prices and offers halved, history unchanged:

| | Ranked | Basket | Usual result | Of its cost | Worst tenth |
| --- | --- | --- | --- | --- | --- |
| Today | 7,649 | 8 cards, $489 | +$164 | +33% | -$123 |
| All cards -50% | 4,486 | 7 cards, $477 | +$166 | +35% | -$114 |
| Only One Piece -50% | 7,391 | 7 cards, two of them OP | +$166 | +35% | -$114 |

Scores keep their order (rank correlation 0.93), since they are places. The page does show the market's -50% in its
overview and the caution "falling" on each card. The promise beside it stays the same. It is disclosed that a falling
market is worse. Real case: OP fell 9.5% in the last month at the middle, and two of today's eight cards fell 38% and
48% in 30 days, both with "usual +59%" (see TC-10). Remedy: when the middle of a market fell more than 10% in a month,
show only the lower band or no result for it, and take no new card from it into the careful and balanced baskets.

### MF-09 A card gets a better score because it falls (P3)
Price and offer of 40 EN cards were changed together: at -10% the score rises by 3 points (median), at -20% by 6, at
-40% by 11 (15% then fall below $20 and leave the ranking). The reason is `comparables`: price against its like. No
rule looks at a fall; only the caution "falling" from -5%. Past results do not show clear harm: cards from 80 that
fell over 25% in a month made +37% and +42% in 26 weeks (EN, n = 223), against +21% and +30%. Their worst tenth after
13 weeks was lower: -12% and -23% against -8% and -9%. So this is a risk of corrected prices and reprints (MM-11), not
a proven loss.

### MF-10 Cards whose price stands still are ranked like traded ones (P2)
Proxy for no trade: share of the last 26 weeks in which the market price did not change at all.

| Of the buyable cards from 80 | EN | OP | JA |
| --- | --- | --- | --- |
| All | 950 | 134 | 324 |
| Stood still in 80% of weeks or more | 155 (16%) | 2 | 133 (41%) |
| In half of the weeks or more | 479 (50%) | 8 | 203 (63%) |
| Past median, 26 weeks: still / traded weekly | +17% / +26% | too few | +1% / +26% |

The correlation of score and standing still is only -0.05 in EN. The page has one general sentence on liquidity, the
same for every card, though the app holds the history to compute this. These cards are also harder to sell at the
market price, which the table assumes. Remedy: show the weeks without change, and leave out cards above 80%.

### MF-02 The document does not define the score (P3)
To get equal numbers I had to read the code for: which cards count for the character (from $5, 60 days after release),
at least three others for `character`, "three others or four peers" for `comparables`, the tie rule, the offer limit
of 1.1, the reading of the name, and that `breadth` counts the card itself. The document says "the middle log price of
cards", but not that the card is in its own middle (TC-05).

### MF-03 Ties are split by rounding (P4)
`_percentiles` compares floats with `==`. Equal differences of logarithms differ in the last digit. In OP 107 cards
have an exact tie in `comparables`; the part moves by up to 1.8 and the score by 0.70. `_products` has no `ORDER BY`:
the same cards in another order change an OP score by up to 1.67. In 10 orders no card crossed 80 or 90. Also, "St.
Ethanbaron V. Nusjuro" loses its V as if it were a Pokémon V. Remedy: round to 10 digits before the ranking, and use
`fsum`.

## Ranking: weights and parts
| Part of production's list that stays | EN | OP | JA |
| --- | --- | --- | --- |
| 1,000 random weightings: top 10 / top decile | 36 / 55% | 40 / 56% | 39 / 61% |
| Weightings near equal (25 +- 7% each) | 75 / 81% | 84 / 82% | 84 / 85% |
| Without offers | 30 / 53% | 50 / 52% | 20 / 62% |
| Without breadth | 30 / 61% | 10 / 59% | 30 / 65% |
| Without character | 0 / 61% | 40 / 54% | 20 / 64% |
| Without comparables | 30 / 52% | 20 / 52% | 50 / 56% |

"The weights hardly matter" is true for past results and false for the list that a user sees. Evidence for equal
weights: of 300 random weightings 1% and 7% beat them in EN, 25% and 26% in OP, 30% and 26% in JA (rank correlation,
26 weeks, both halves). The best weights of the first half gave in the second: EN 0.193 (equal 0.201), OP 0.298
(0.347), JA 0.140 (0.115). Equal weights are the right choice on this evidence.

## What holds
- **Scores (MF-01).** Same cards, peers, unknown parts and jumps. 316 of 7,649 scores differ by more than the
  rounding, at most by 0.70 (OP), 0.25 (EN), 0.13 (JA). All of it is MF-03: I rounded before ranking and production
  does not. No card crosses 80, one crosses 90.
- **Missing parts (MF-11).** Cards with an unknown `character` have a median score of 22 (EN), against 55. They are
  few because their character is small. Averaging only the known parts gave the same past results (0.202 against
  0.201). Such cards did worse later in all six halves, so the low place is right.
- **Popularity does not buy a place.** With `breadth` at 100 the other three still need 49 on average for a score of
  80. No buyable card from 80 has `breadth` over 90 and an average of the others below 50.
- **Boundaries.** Empty market, one card, all equal (each 62.5), nothing known, offer of zero (not ranked), $20 and
  $2,000 (in), $2,000.01 (out), offer at 1.1 times (in) and a cent above (out), +25.00% (no jump) and a cent above
  (jump): all as documented.
- **Missing data.** Without any 13-week price the order still correlates 0.87; `character` is then named as unknown.
- **Costs.** Basket of today by hand: prices to pay $448.57 + 8 x $5 = $488.57; usual $163.55 against $163.54 shown.
- **Outlook.** With my own scores the 52-week numbers (weaker half) are equal within 0.03, one of OP within 0.06.

## Limitations
- `character_of` was checked against the code's own rules; whether these are right is TC-03.
- The size of noise in offers is an estimate from weekly files. Market prices are smoothed, so their own error is not
  visible.
- A price that stands still is a proxy: TCGplayer's rule for the market price is not published in detail.
- Past results overlap and the parts were chosen on these weeks. No significance is claimed. I used every second or
  fourth week.
- The lab has no raw sales, so cards that the live app drops for them are still in my numbers.
