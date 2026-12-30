# What to buy raw and have graded

`GET /worth-buying` answers one question for every printing it knows, whether or not it is in a
collection: **what is the most to pay for a raw copy?** The rules are `modules/buying/rules.py`,
the reasons are in [ADR 0056](adr/0056-what-to-buy-raw.md).

## The formula

```
pay up to  =  E / (1 + r)  -  G  -  shipping  -  tax
E          =  p10 x left(PSA 10)  +  p9 x left(PSA 9)  +  p<9 x left(half the raw price)
left(V)    =  V - selling fees - what PSA adds for a value of V
p10        =  PSA's share of tens for this printing  x  60%
```

| Symbol | Meaning | Start |
| --- | --- | --- |
| `r` | The return that is wanted on everything that is paid | 25% |
| `G` | Grading: fee, both ways and other costs | The user's usual costs |
| 60% | How much of PSA's rate a copy bought unseen is given | An assumption, see below |
| shipping | From the seller, per card | $5, an estimate |
| tax | On orders above a limit | 18% above $75 |

The tens that are taken away become nines and lower grades in the proportion in which PSA gives
these. Beside the highest price the list shows what is left with a 10 and with a 9, the chance of a
10 from which it pays, and how the odds compare with it.

**Prices are careful.** A grade is worth the median of its sales in 90 days, or that of the newest
five when it is lower. Months pass until a card is sold, so a falling price counts as it is now, and a
rising one does not count yet. A 9 with fewer than three known sales counts like a lower grade.
One with fewer than three in the 90 days, with prices far apart, or dearer than a 10 counts as the
raw price at most: what is known of it is often from the first weeks of the set.

## When a card is held back

It would pay, and one of these speaks against relying on it. The first that fits is named.

| State | When |
| --- | --- |
| Price not sure | Fewer than five PSA 10 sales in 90 days, or prices far apart |
| New set | Released less than 90 days ago |
| Supply is growing fast | The number of tens grew by more than 15% in 30 days |

*Buy* pays at the market price. *Only at a lower price* pays from 80% of it on.

## What is assumed

- **60% of PSA's rate.** People send their best copies, and a copy for sale was often passed over.
  Nobody publishes how much that costs, so the number is a judgement and can be changed on the page.
  A user's own results should replace it.
- **Half the raw price below a 9**, 90 days for a new set and 15% growth are judgements as well.
- **Tax is Israel's**, because sending is estimated from there too: 18% VAT above $75 for an order.
  The limit was read on 2026-12-29 at
  [a tax adviser's page](https://cpa-dray.com/en/blog/vat-on-parcels-israel/); the rate is not on it.
- The raw price is TCGplayer's market price for a near mint copy. It is an estimate.

It is an average over many copies. Single cards lose money, and nothing here predicts a price.

## Where the cards come from

The background work reads PSA's list of a whole set at Assetra, about 60 printings a request, with
an estimate of a PSA 10 for each. Only printings that would pay with a certain 10 are then asked
about one by one, the most promising first. Sets come one of each game in turn, the newest first,
once they are out for 60 days. A set is read again after 14 days, a card after 7. It uses at most 45
requests an hour and 180 a day; the rest is kept for the cards that users own.
Raw copies between $3 and $1,000 count.
