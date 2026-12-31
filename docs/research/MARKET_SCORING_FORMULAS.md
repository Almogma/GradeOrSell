# Market scoring formulas

Code: `modules/intelligence/signals.py`. Tables: [the new backtest](v2/10_BACKTESTING_METHODOLOGY.md), and those of
[version 1](BACKTESTING_RESULTS.md).

## The score in use, method 2

This section alone is enough to get the same numbers. `apps/api/tests/test_formula_document.py` holds a second
calculation, written from this text and without the code, and compares both.

Everything happens **within one market**, a game in one language. All prices are in dollars, `log` is natural, and a
middle of an even count is the mean of the two in the middle, except where the lower one is named.

### Which cards count for what

| Word | Which cards |
| --- | --- |
| settled | From $5, out for at least 60 days, no [oddity](v2/02_CANONICAL_CARD_IDENTITY.md) such as a jumbo card, and a price that is at most 3 days old, in dollars, known since when, and moved within 8 weeks |
| jumped | Rose by more than 25% in 30 days, or by more than 50% in 91. A price that is not known then shows no rise |
| witness | Settled and not jumped. Only these say something about other cards |
| compared | A witness from $10 |
| ranked | Settled, $20 to $2,000, out for at least 365 days, with a known price 30 days ago. A second source agrees within 25% or, when there is none, the set is of 2017 or later. The cheapest offer is at most 1.1 times the price |

"Out" counts from the later of the set's date and the card's first price.

### Kind and character

- The **kind** of a card is its set, rarity, finish and version. The version is what the last brackets of its name say.
- The **characters** of a card are read from its name, see [02](v2/02_CANONICAL_CARD_IDENTITY.md). One card can show several. The one
  with the largest breadth counts below. The first one named wins a tie.
- The **breadth** of a character is the number of its witnesses that are worth $10 or more now and were 91 days ago. A
  price that is not known then counts as the one of today.

### The four measures of a ranked card

| Part | Measure | Not known when |
| --- | --- | --- |
| `offers` | `log(min(low, p) / p)`, where `low` is the lower middle of the cheapest offers of the last four weeks and `p` the larger of the prices today and 30 days ago | Fewer than three weeks have an offer, or `low` is below half of `p` |
| `breadth` | Breadth of the character, less one when the card itself is counted in it | It shows nobody known |
| `character` | Middle of `log(min(price, price 30 days ago) / price 91 days ago)` over the other witnesses of the character that have all three prices | Fewer than five others |
| `comparables` | `log(expected) - log(largest of the prices today, 30 and 91 days ago)` | There are no comparable cards |

**Expected price.** For any card, the middle of `log(price)` of the *other* compared cards of its kind, if there are at
least four. The premium of a compared card is its own `log(price)` less this middle. For a character it is the middle of the
premiums of its *other* cards, *n* of them, times *n / (n + 3)*, and 0 without any.
`log(expected)` is the middle of the kind plus this premium. It is a comparison and no value of the card.

### From the measures to the score

```text
place(x) = mean rank of x among the known numbers, the lowest is 1, equal ones share it  /  how many are known  x  100
part     = place of the measure among the ranked cards of the market, 50 when it is not known
score    = place of the mean of the four parts among the ranked cards
```

Numbers are rounded to 9 digits before they are put in order, so that equal ones are equal.

The weights are equal. Twenty random sets of weights also beat other cards over 26 weeks, so the weights hardly
matter for the results, and tuning them on this little history would only fit noise. They do matter for which card stands first.

**A score opens no list and no budget.** What does is in [the gates](v2/11_MODEL_GOVERNANCE.md).

A price that rose more than fourfold in a month, or fell as far, is not shown as a mover. In the real list, $0.25 became
$150 that way.

## The formula that was asked for

```text
Base  = 0.20 M + 0.15 D + 0.15 V + 0.15 G + 0.10 L + 0.10 S + 0.10 P + 0.05 R
Final = clamp(50 + Confidence x (Base - 50) - Penalty, 0, 100)
M     = 0.35 M7 + 0.30 M30 + 0.20 M90 + 0.15 M180
```

| Part | Can it be tested? |
| --- | --- |
| M momentum, V value, L liquidity, S supply, P popularity, R recovery | Yes, or by a stand-in: a price that keeps changing for liquidity, the character for popularity |
| D growth of demand | No. Sales of graded copies are counted only since 2026, so they are shown and not scored ([demand](DEMAND.md)) |
| G grading potential | No. Graded prices are kept since 2026-12-29 |

Without D and G, the other weights were divided by 0.70. The result was good in the first half and not in the second for
English Pokémon (+0.25 and −0.03 against similar cards after 26 weeks, +0.20 and −0.10 after 52). It is **not used**:

- Momentum has the largest weight, and buying what rose did worse than chance.
- One set of weights for all games is wrong. Momentum agrees with later prices in Japanese Pokémon and contradicts
  them in One Piece.
- The confidence factor pulls a card with little data to the middle, where it hides. Here such a part is said to be
  unknown, and a careful user does not see the card.

## Other candidates

| Candidate | Result |
| --- | --- |
| Change in 4 or 13 weeks | Worse than random in most cases |
| Breadth alone | About as good as the score for the first ten. Alone it is only a list of famous characters |
| Comparables alone | Helps in the middle, misleads at the end: what looks cheapest is mostly described wrongly |
| Early opportunity: the card is still flat while others of its character rise | No consistent advantage, so no early score is shown |
| Fall of more than 25% in a month | No worse than others in the two English markets, so it is a caution and not a ban |
| Volatility penalty | Part of the formula above, no own use |

## Confidence

There is no invented number for it. The page shows which parts are not known, how many sales a value rests on, and which gate
a card does not pass.
