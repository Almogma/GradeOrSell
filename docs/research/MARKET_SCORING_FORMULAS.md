# Market scoring formulas

Code: `modules/intelligence/signals.py`. Tables: [BACKTESTING_RESULTS.md](BACKTESTING_RESULTS.md).

## The score in use

Every card is ranked **within its market**, a game in one language, because signals differ between markets.

| Part | Measure | Why it can say something |
| --- | --- | --- |
| `offers` | log(lowest offer / market price) | When no cheap copy is left, the market price is behind the offers |
| `breadth` | Cards of the character from $10 | A character that is collected widely has buyers |
| `character` | Average log change of its other cards in 91 days | What the others did reaches this card later. Its own change is left out |
| `comparables` | log(expected price / price) | Price against cards of the same set, rarity and character |

```text
part  = percentile of the measure among the ranked cards of the market   (0 to 100; 50 when not known)
score = percentile of the mean of the four parts                         (0 to 100)
```

The weights are equal. Twenty random sets of weights also beat other cards over 26 weeks, so the weights hardly
matter, and tuning them on this little history would only fit noise.

**Expected price.** The middle log price of cards with the same rarity, finish and version in its set, or in the whole
market when the set has fewer than 4 of them, plus the premium of the character on other cards. A premium from *n* cards is shrunk by *n / (n + 3)*.
It is a comparison and no value of the card.

**Who is ranked.** Single cards from $20 to $2,000, whose set is at least a year old.

**Who is ranked and never recommended.**

| Card | Reason |
| --- | --- |
| Rose more than 25% in 30 days | Did worse than others in every market |
| Cheapest offer more than 10% above the market price, or none | Nobody can buy at that price |
| Market price far above what raw copies sold for | The price is wrong, see [ADR 0060](../adr/0060-raw-cards-count-by-their-sales.md) |
| Above $250 | Half the results, from few cards |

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

There is no invented number for it. The page shows which parts are not known, how many past cards stand behind a range
by its width, and what speaks against the card.
