# Grading economics

The specification for the Phase 4 calculation engine. All amounts are decimals in
one currency; conversion happens before these formulas and records the rate used.

## Two separate questions

**Should I grade this card now?** Compare future money only. What you paid is
already spent whichever way you choose, so it does not appear.

**Did I make money on this card?** Compare proceeds with everything spent,
including the purchase.

The interface always shows these separately. Mixing them is the most common way
grading calculators mislead.

## Inputs

| Symbol | Meaning |
| --- | --- |
| `R` | Raw market value |
| `V_i` | Market value at outcome `i` (PSA 10, 9, 8, ... or not graded) |
| `p_i` | Probability of outcome `i`; all must sum to exactly 1 |
| `f`, `k` | Selling fee as a rate, and fixed cost per sale, including shipping to the buyer |
| `G` | Costs of grading paid whatever the outcome: fee, both shipments, insurance, import |
| `u_i` | Upcharge triggered by outcome `i` |
| `A` | Acquisition cost: purchase price plus acquisition expenses |

Batch costs such as shipping are allocated across the cards in the submission
once, by declared value or equally, and the allocated total must equal the bill.

## Starting costs

What counts until a user fills in something else. Read on 2026-12-29.

| Cost | Start | Source |
| --- | --- | --- |
| Fee and `u_i` | PSA's level for the value | PSA's own page ([ADR 0038](adr/0038-the-price-list-of-the-grading-company.md)) |
| Return shipping | $5.70 | Estimate: PSA's [postage table](https://www.psacard.com/submissions/postage) outside the US and Canada, about $114 for 20 cards |
| Selling | 13.25% and $5.40 | Estimate: eBay in the US, trading cards, from a secondary source of 2026-10-06, and $5 of postage to the buyer, which is a judgement |
| Sending to PSA | $2.50 | Estimate: Israel Post's price list of 2026-08-01, up to 148.50 shekels for an air parcel of 1 kg, divided by 20 cards |
| Import tax, insurance to PSA | Not included | No reliable number found |

The postage is for 20 cards in one parcel. With five, each card costs about $13 more. Costs that a user saved
before 2026-12-31 stay as they are, also when they have no postage to the buyer.

## Results

```
Net raw proceeds         N_raw = R(1 - f) - k
Net graded proceeds      N_i   = V_i(1 - f) - k - G - u_i
Expected graded          E     = sum of p_i * N_i
Incremental value        D     = E - N_raw
Return on grading spend  D / (G + sum of p_i * u_i)
Total profit, raw        N_raw - A
Total profit, outcome i  N_i - A
Worst and best case      min and max of N_i over outcomes with p_i > 0
```

For a card returned ungraded, `V_i` is the raw value, unless the reason for the
rejection (altered, counterfeit) lowers it.

**Break-even grading cost.** The largest `G` at which grading still matches
selling raw: `G + D`.

**Break-even PSA 10 probability.** Hold the relative odds of the other outcomes
fixed, and let `L` be the expected net proceeds given that the card does not get a 10:

```
p10* = (N_raw - L) / (N_10 - L)
```

If `N_10 <= N_raw` and `L <= N_raw`, grading cannot break even. If `L >= N_raw`
and `N_10 >= N_raw`, it breaks even without a 10. These are reported in words, not
as a probability outside 0 to 1.

**Risk-adjusted value.** `E` minus `λ` times the expected shortfall below selling
raw: `E - λ * sum of p_i * max(0, N_raw - N_i)`. `λ` defaults to 1 and is a user
preference. Only losses are penalized; a surprising upside is not a risk.

## Worked example

Illustrative numbers, not market data. `R` = 100, `V_10` = 300, `V_9` = 110, `V_8` = 80,
`f` = 13%, `k` = 5, `G` = 40, no upcharges, odds 40/45/15.

- `N_raw` = 82.00
- `N_10` = 216.00, `N_9` = 50.70, `N_8` = 24.60
- `E` = 86.40 + 22.815 + 3.69 = 112.905, so `D` = 30.905
- `L` = (0.45 × 50.70 + 0.15 × 24.60) / 0.60 = 44.175
- `p10*` = (82 - 44.175) / (216 - 44.175) = 22.0%
- Expected shortfall = 0.45 × 31.30 + 0.15 × 57.40 = 22.695, so risk-adjusted `E` = 90.21

A 60% chance of losing money sits behind a positive expected value. The interface
must show both.

## Missing data

- If any outcome with `p_i > 0` has no supported value, `E` is not calculated.
  The result is `INSUFFICIENT_DATA` and names the missing grade.
- Probabilities start as the user's own assumption and are labelled so. They are
  replaced by personal submission history only when the sample is large enough,
  with the sample size shown.

## Scores

Four dimensions are stored and shown separately, each 0 to 100: market
attractiveness, grading profitability, condition confidence and data quality.
The opportunity score combines the first three and is **capped** by data quality,
so a spectacular profit built on two old sales cannot rank first. Weights are
versioned configuration, and every recommendation stores its inputs and version
so it can be reproduced later.
