# 10. The backtest

Everything it printed is in [evidence/backtest.txt](evidence/backtest.txt), the bad results too. It replaces
[the first one](../BACKTESTING_RESULTS.md), in which the audit found seven faults.

## What it says
1. **After costs nothing made money for periods that can be tested.** Ten cards chosen by the score lost 38 to 42% in 4 weeks and
   27 to 38% in 13 weeks. A copy bought and sold at the same price already loses 27 to 52%, the cheap
   ones most.
2. **The score orders cards better than chance in English.** Above cards of the same day, market and price: +6 points for Pokémon
   (90%: +2 to +9) and +10 for One Piece (+1 to +19) in 13 weeks. Corrected for 42 looks at the data, only the 4 weeks hold.
3. **A year made money, and that proves nothing.** +38% and +34%, from two periods that do not overlap. In one of them the English
   One Piece market rose and the score won 65%, in the other it fell and the score lost 38%.
4. **Japanese Pokémon has no result.** Only 49 weeks have enough cards with a sound price.
5. Version 2 does not earn clearly more than version 1. It is less often wrong about what can be bought, see below.

So no list of the application may rest on the score, and none does. It stays a **relationship**, state experimental.

## How it is done
- **Data**: TCGCSV's archive of TCGplayer, one day a week, 151 weeks from 2024-02-13 to 2026-12-29. Three markets, never put
  together: English Pokémon, English One Piece, Japanese Pokémon. 1,344, 1,064 and 733 printings were ever ranked, 3,141 of the
  85,514 in the archive.
- **Code**: the application's own `rank`, with its faults and reasons to leave a card out. Every week from the first with enough
  history, also the bad first ones.
- **Choose first, look later**: ten cards, one of a character, three of a set. All ways to choose take from the same cards. Equal
  cards come in random order.
- **Buy a week later**, at the market price or the cheapest offer, whichever is higher. A card without an offer, or more than 5%
  dearer than on the day, is not bought: 12% of all, and a fifth to a third of the best ten.
- **Costs**: $5 shipping, 18% tax on orders above $75, 5% less than the market price after haggling, 13.25% and $0.40 to the
  market, $5 postage. The same as in the shadow portfolios. Checked against the application's own functions on 500 invented
  purchases: no difference.
- **More** is what a card brought above the mean of its tenth of prices, on the same day in the same market.
- **90%** and **p** use only every h-th week, so that no two holding times overlap, and take the middle of all starting weeks.
  With three periods or fewer there is no interval but "too few". Weeks of the same months are one observation of the economy,
  not many, and thousands of cards in them are not thousands.
- **p, corrected** is Holm's correction for the 42 cells of this table that have a p. The first research tried more, so it is
  still kind.

## Each fault of the first backtest
| Finding | Was | Now |
| --- | --- | --- |
| PM-06 | “Breadth alone” took the best scored card among equals | Random order. Breadth is then worth +1 to +7 points in English up to 13 weeks, the score +2 to +10 |
| PM-07 | Only the score left out cards that jumped | The same cards for all. The change of 4 weeks is then not worse than chance up to 13 weeks |
| PM-08 | Two halves that shared most of their weeks | None. Nothing is judged by outcomes that were not known on that day, see walk-forward |
| PM-09 | Cards without a later price were never chosen | Chosen, and worth nothing when nobody knows a price |
| PM-10 | Ranges for Japanese Pokémon without an edge | No ranges, and the table says too few |
| PM-11 | “Tested on 85,514 cards” | The number of ranked printings is printed by market |
| AI-15 | Breadth earned more in 10 of 18 cases | In 4 of 12. The score is better, and not by much |

## What each assumption is worth
The score's ten cards, net after costs:

| Assumption | Pokémon en 13w | One Piece en 13w | Pokémon en 52w | One Piece en 52w |
| --- | ---: | ---: | ---: | ---: |
| As above | -29% | -27% | +38% | +34% |
| Without a price: sold at the last known one | -29% | -27% | +41% | +38% |
| Without a price: left out | -29% | -27% | +41% | +35% |
| Gains cut at 300% | -29% | -27% | +38% | +27% |
| Bought on the day itself | -29% | -27% | +39% | +35% |
| Bought at the median offer | -42% | -37% | +16% | +19% |
| Sold at the lowest offer | -34% | -29% | +30% | +29% |
| Without import tax | -25% | -23% | +43% | +41% |
| All as in version 1 | -10% | -8% | +66% | +51% |

- **The last known price does flatter**, by 0 to 4 points here. It was up to 28 in the audit's test of Japanese cards. The
  difference is small now because a card without a fresh price is no longer ranked: about 5% or fewer have no price at the sale.
- **Cutting gains did not flatter.** It took 7 points from One Piece at a year. That is one or two cards which multiplied.
- **Costs decide.** The kind assumptions of version 1 add 17 to 28 points, more than any way to choose cards.

## Rising and falling markets
At 13 weeks the score in One Piece lost 7% while the market rose and 44% while it fell. English Pokémon fell in 11 of 124 weeks,
which is one period. Nobody has seen what the score does there when the market falls for longer.

## Walk-forward: naming the best way before, not after
Each week takes the way to choose that was best by sales that were over by then. At 13 weeks it brought +6 points in Pokémon and
+10 in One Piece, where the score alone had +8 and +10 in the same weeks. The score was chosen in 79% and 100% of them. At 4 weeks it was the last month's change in Pokémon.

## Version 1 and version 2
The same weeks, costs and sales. `more` is measured against everything that was offered near its price.

| Weeks | Market | Net 1 | Net 2 | More 1 | More 2 | Could be bought 1 | Could be bought 2 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 13 | Pokémon en | -28% | -29% | +10 | +8 | 66% | 78% |
| 13 | One Piece en | -32% | -27% | +14 | +14 | 75% | 81% |
| 13 | Pokémon ja | -51% | -38% | +1 | +10 | 51% | 65% |
| 26 | Pokémon en | -9% | -12% | +19 | +15 | 66% | 78% |
| 26 | One Piece en | -18% | -8% | +22 | +25 | 74% | 81% |
| 26 | Pokémon ja | -45% | -27% | +4 | +14 | 51% | 64% |

In English Pokémon version 2 did slightly worse. It leaves out the cards of up to 2016, whose prices nobody could confirm, so
part of what version 1 “earned” there may never have been for sale at that price. This is no reason to go back: an unconfirmed gain is not
a gain. All intervals of both versions overlap.

## The parts of the score
Rank correlation with the change in 26 weeks: breadth 0.23 to 0.32, offers 0.09 to 0.25, comparables 0.01 to 0.10, **character
0.03 to 0.06**. The change of a character's other cards is worth next to nothing. It stays in for now: to drop it because of this
table would be choosing by the same weeks again. The shadow portfolios can compare a version without it on weeks nobody has seen.

## The shadow portfolios on past weeks
`shadow_past.py` runs the strategies that need nothing but prices, with the very code that runs every week, 32 rounds four weeks
apart. Net after costs of the whole budget:

| Weeks | Periods | Long term $500 | Heat $500 | Random $500 | The whole market |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 13 | 8 | -24% | -18% | -34% | -40% |
| 26 | 4 | -8% | -16% | -26% | -30% |
| 52 | 2 | +43% | -1% | -8% | -8% |

It found **a fault in the laboratory** before any real round was made. The distance to the market was taken from the whole
budget, so a portfolio that spent a fifth of its money seemed 32 points better than the market whenever cards lost, and random cards
did too. Now it is compared with as much money in every card and the same rest kept.

## What it cannot say
- Whether a copy was in near mint, and whether it really sold at the market price. There is no sale in this data.
- Anything about the value from sales, undervalued cards and grading. Nobody kept past sales, so only new weeks can test them.
- Whether the score works on new weeks. Its parts were chosen in 2026 with all of these weeks in sight, so there is no part of
  the data left that is untouched. The kept monthly rankings and the shadow portfolios are the first real test, from
  February 2027 on.
- Names, rarities and set dates are today's. A card is as old as its first price or its set, whichever is later. 0.12% of the price
  lines have no card in today's lists.
- Prices are dollars at the source. Nothing was converted.

## To repeat it
```
cd apps/api
uv run --with pandas,pyarrow python ../../scripts/research/download.py <directory> 2026-12-29
uv run --with pandas,pyarrow python ../../scripts/research/backtest.py <directory> [<signals of version 1>]
uv run --with pandas,pyarrow python ../../scripts/research/shadow_past.py <directory>
```
The signals of version 1 come from `v1_signals.py`, run in a copy of the audited commit. The prices are not in the repository and
must not be passed on.
