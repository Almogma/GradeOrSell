# Backtesting results

> Out of date. The audit found faults in this test (PM-03 to PM-11), and the rules have changed since. Read
> [the new one](v2/10_BACKTESTING_METHODOLOGY.md). This is kept as it was, with its bad and its too good results.

Made with `scripts/research/backtest.py` on 2026-12-30. Everything it printed is here, the bad results too.

## How it was done

- **Prices**: TCGCSV's archive of TCGplayer, one day a week, 151 weeks from 2024-02-13 to 2026-12-29, 9.4 million
  lines. The files are not in this repository. `scripts/research/download.py` fetches them slowly.
- **Survivors**: the archive holds every product of its day. Only 0.12% of the price lines belong to a card that is
  missing in today's lists, so cards that vanished hardly matter.
- **No look ahead**: on each day only prices up to that day are used. Release dates, names and rarities come from
  today's list.
- **What a buyer pays**: a week after the signal, the market price or the cheapest offer, whichever is higher. A card
  whose cheapest offer is more than 10% above the market price is not bought.
- **Costs**: $5 shipping to buy, 13.25% and $0.40 to sell. Import tax of 18% on orders above $75 where it says so.
- **Two halves** split at 2025-07-01. A result counts when it holds in both.
- **Ten cards** each day: the highest, one of a character and at most three of a set.
- **Compared with** cards of the same day, market and fifth of prices (`more`), random cards, the change of 4 and 13
  weeks, a character's breadth alone (popularity), comparables alone, and all cards (`all`). Buying nothing is 0.
- Results are cut at −100% and +300%, so that one card cannot make an average.

`net` is what is won after costs as a part of what was paid. `winners` is the part of cards that made a profit. The 90%
interval is made from blocks of neighbouring days; “too few” means that the weeks overlap too much for one.

## What it says

1. The score beats similar cards in 17 of 18 cases, by 3 to 31 points. The exception is Japanese Pokémon after 52
   weeks in the second half.
2. **After costs, 13 weeks lost money** in 5 of 6 cases and the sixth won 1%. The page then says to keep the money.
3. 26 weeks made money in three of six cases, 52 weeks in all six. The whole market did much of that: all cards
   together won 9% to 52% in 52 weeks in the English markets.
4. Momentum was worse than random in most cases.
5. Assumptions matter more than the choice of cards. Paying the median offer takes nearly all of the gain in English
   Pokémon, and selling at the lowest offer turns it into a loss.

## What it does not say

- 26 and 52 weeks overlap. There are about four and two periods that do not, too few to speak of significance.
- The parts of the score were chosen with both halves in sight. The records of each month, kept from now on, are
  the first real test.
- A market price is no sale, and nobody checked that ten copies were really for sale in near mint.

## Printed results

Markets are 3 (English Pokémon), 68 (English One Piece) and 85 (Japanese Pokémon). Halves are 1 and 2.

```text
151 weeks, 85514 printings, 0.12% of the price lines have no card in today's lists
276378 signals of 11856 printings
offered near the market price a week later: 93%

Rank correlation with the change of price
 weeks          13                                  26                                  52
market         3           68          85          3           68          85          3           68          85
half            1     2     1     2     1     2     1     2     1     2     1     2     1     2     1     2     1     2
offers       0.10  0.07  0.37  0.28  0.16  0.06  0.12  0.08  0.30  0.17  0.23  0.13  0.07  0.04  0.17  0.20  0.14 -0.00
breadth      0.08  0.12  0.08  0.13  0.11  0.06  0.11  0.16  0.18  0.32  0.13  0.09  0.16  0.18  0.37  0.39  0.18  0.16
character    0.08  0.06  0.03  0.03  0.02  0.02  0.08  0.06  0.00  0.12  0.06  0.03  0.08  0.09  0.08  0.11  0.01  0.05
comparables  0.09  0.09  0.11  0.10  0.01  0.02  0.09  0.11  0.13  0.15 -0.00  0.01  0.10  0.10  0.17  0.14 -0.04 -0.04
momentum_4   0.18  0.17  0.03 -0.02  0.24  0.26  0.08  0.06 -0.06 -0.05  0.12  0.18  0.04  0.08 -0.03  0.02  0.15  0.14
momentum_13  0.08  0.08 -0.10 -0.18  0.24  0.20 -0.02 -0.01 -0.21 -0.04  0.17  0.09 -0.06 -0.01 -0.10  0.02  0.17  0.08
asked_for    0.21  0.15  0.16  0.12  0.06  0.17  0.20  0.11  0.12  0.14  0.09  0.20  0.14  0.10  0.15  0.19  0.04  0.12
score        0.17  0.18  0.28  0.25  0.16  0.07  0.21  0.21  0.30  0.36  0.20  0.13  0.21  0.21  0.39  0.38  0.16  0.08
```

### Ten cards

```text
Ten cards, held 13 weeks, after all costs
                                net  more  winners   all       more, 90%  days
market       half pick
pokemon en   1    random      -0.18 -0.01     0.12 -0.16  -0.02 to +0.01    23
                  momentum_4  -0.21 -0.06     0.07 -0.16  -0.10 to -0.03    23
                  momentum_13 -0.23 -0.08     0.07 -0.16  -0.11 to -0.05    23
                  breadth     -0.05  0.11     0.27 -0.16  +0.09 to +0.13    23
                  comparables -0.18  0.01     0.11 -0.16  -0.02 to +0.04    23
                  asked_for   -0.02  0.16     0.37 -0.16  +0.09 to +0.23    23
                  score       -0.03  0.13     0.30 -0.16  +0.09 to +0.18    23
one-piece en 1    random      -0.29  0.04     0.12 -0.32  -0.00 to +0.07    23
                  momentum_4  -0.38 -0.04     0.11 -0.32  -0.09 to +0.01    23
                  momentum_13 -0.35 -0.02     0.10 -0.32  -0.04 to +0.01    23
                  breadth     -0.21  0.11     0.13 -0.32  +0.08 to +0.14    23
                  comparables -0.24  0.10     0.17 -0.32  +0.06 to +0.13    23
                  asked_for   -0.24  0.09     0.16 -0.32  +0.05 to +0.13    23
                  score       -0.21  0.12     0.16 -0.32  +0.09 to +0.16    23
pokemon ja   1    random      -0.24  0.00     0.04 -0.24         too few    14
                  momentum_4  -0.22  0.02     0.09 -0.24         too few    14
                  momentum_13 -0.20  0.04     0.11 -0.24         too few    14
                  breadth     -0.21  0.02     0.04 -0.24         too few    14
                  comparables -0.23  0.04     0.09 -0.24         too few    14
                  asked_for   -0.20  0.03     0.09 -0.24         too few    14
                  score       -0.21  0.03     0.06 -0.24         too few    14
pokemon en   2    random      -0.14 -0.00     0.16 -0.14  -0.02 to +0.01    33
                  momentum_4  -0.15 -0.03     0.16 -0.14  -0.06 to -0.00    33
                  momentum_13 -0.22 -0.08     0.11 -0.14  -0.14 to -0.02    33
                  breadth     -0.05  0.09     0.30 -0.14  +0.06 to +0.12    33
                  comparables -0.26 -0.08     0.05 -0.14  -0.09 to -0.07    33
                  asked_for   -0.15  0.02     0.21 -0.14  -0.03 to +0.08    33
                  score       -0.08  0.07     0.25 -0.14  +0.05 to +0.09    33
one-piece en 2    random      -0.14  0.01     0.25 -0.15  -0.02 to +0.03    33
                  momentum_4  -0.30 -0.14     0.19 -0.15  -0.21 to -0.08    33
                  momentum_13 -0.37 -0.21     0.13 -0.15  -0.27 to -0.14    33
                  breadth     -0.03  0.12     0.33 -0.15  +0.05 to +0.20    33
                  comparables -0.09  0.08     0.28 -0.15  +0.00 to +0.18    33
                  asked_for   -0.08  0.07     0.29 -0.15  -0.02 to +0.19    33
                  score        0.01  0.15     0.37 -0.15  +0.09 to +0.23    33
pokemon ja   2    random      -0.20  0.01     0.08 -0.21  +0.00 to +0.03    33
                  momentum_4  -0.22 -0.01     0.05 -0.21  -0.03 to +0.00    33
                  momentum_13 -0.25 -0.04     0.05 -0.21  -0.07 to -0.01    33
                  breadth     -0.19  0.04     0.10 -0.21  +0.02 to +0.06    33
                  comparables -0.29 -0.03     0.02 -0.21  -0.04 to -0.03    33
                  asked_for   -0.21  0.02     0.10 -0.21  -0.02 to +0.07    33
                  score       -0.20  0.03     0.07 -0.21  +0.01 to +0.06    33

Ten cards, held 26 weeks, after all costs
                                net  more  winners   all more, 90%  days
market       half pick
pokemon en   1    random      -0.09 -0.03     0.32 -0.05   too few    23
                  momentum_4  -0.27 -0.23     0.14 -0.05   too few    23
                  momentum_13 -0.30 -0.26     0.12 -0.05   too few    23
                  breadth      0.14  0.19     0.50 -0.05   too few    23
                  comparables -0.07  0.01     0.29 -0.05   too few    23
                  asked_for    0.19  0.25     0.60 -0.05   too few    23
                  score        0.19  0.24     0.58 -0.05   too few    23
one-piece en 1    random      -0.24  0.04     0.23 -0.29   too few    23
                  momentum_4  -0.41 -0.11     0.12 -0.29   too few    23
                  momentum_13 -0.41 -0.12     0.10 -0.29   too few    23
                  breadth     -0.07  0.22     0.30 -0.29   too few    23
                  comparables -0.13  0.16     0.29 -0.29   too few    23
                  asked_for   -0.23  0.07     0.23 -0.29   too few    23
                  score       -0.10  0.19     0.29 -0.29   too few    23
pokemon ja   1    random      -0.20  0.02     0.14 -0.21   too few    14
                  momentum_4  -0.24 -0.03     0.14 -0.21   too few    14
                  momentum_13 -0.18  0.03     0.18 -0.21   too few    14
                  breadth     -0.13  0.06     0.26 -0.21   too few    14
                  comparables -0.19  0.05     0.16 -0.21   too few    14
                  asked_for   -0.11  0.09     0.26 -0.21   too few    14
                  score       -0.13  0.08     0.21 -0.21   too few    14
pokemon en   2    random       0.01  0.01     0.41 -0.00   too few    26
                  momentum_4  -0.19 -0.19     0.24 -0.00   too few    26
                  momentum_13 -0.32 -0.32     0.12 -0.00   too few    26
                  breadth      0.14  0.15     0.54 -0.00   too few    26
                  comparables -0.17 -0.14     0.17 -0.00   too few    26
                  asked_for   -0.06 -0.03     0.39 -0.00   too few    26
                  score        0.13  0.15     0.55 -0.00   too few    26
one-piece en 2    random       0.03 -0.05     0.40  0.07   too few    26
                  momentum_4  -0.20 -0.26     0.26  0.07   too few    26
                  momentum_13 -0.19 -0.25     0.25  0.07   too few    26
                  breadth      0.21  0.14     0.50  0.07   too few    26
                  comparables  0.21  0.18     0.49  0.07   too few    26
                  asked_for    0.20  0.13     0.45  0.07   too few    26
                  score        0.25  0.17     0.54  0.07   too few    26
pokemon ja   2    random      -0.11  0.02     0.23 -0.14   too few    26
                  momentum_4  -0.25 -0.12     0.15 -0.14   too few    26
                  momentum_13 -0.30 -0.17     0.15 -0.14   too few    26
                  breadth     -0.10  0.05     0.27 -0.14   too few    26
                  comparables -0.25 -0.07     0.08 -0.14   too few    26
                  asked_for   -0.09  0.06     0.33 -0.14   too few    26
                  score       -0.11  0.05     0.24 -0.14   too few    26

Ten cards, held 52 weeks, after all costs
                                net  more  winners   all more, 90%  days
market       half pick
pokemon en   1    random       0.22 -0.04     0.57  0.26   too few    23
                  momentum_4  -0.07 -0.32     0.30  0.26   too few    23
                  momentum_13 -0.12 -0.38     0.27  0.26   too few    23
                  breadth      0.47  0.22     0.74  0.26   too few    23
                  comparables  0.05 -0.20     0.43  0.26   too few    23
                  asked_for    0.45  0.20     0.71  0.26   too few    23
                  score        0.56  0.31     0.77  0.26   too few    23
one-piece en 1    random       0.10  0.00     0.41  0.09   too few    23
                  momentum_4  -0.19 -0.26     0.26  0.09   too few    23
                  momentum_13 -0.11 -0.19     0.30  0.09   too few    23
                  breadth      0.50  0.41     0.62  0.09   too few    23
                  comparables  0.27  0.19     0.59  0.09   too few    23
                  asked_for    0.21  0.15     0.48  0.09   too few    23
                  score        0.39  0.30     0.53  0.09   too few    23
pokemon ja   1    random      -0.03  0.00     0.33 -0.02   too few    14
                  momentum_4   0.03  0.06     0.46 -0.02   too few    14
                  momentum_13  0.06  0.08     0.46 -0.02   too few    14
                  breadth      0.12  0.12     0.53 -0.02   too few    14
                  comparables -0.00  0.08     0.46 -0.02   too few    14
                  asked_for    0.09  0.09     0.56 -0.02   too few    14
                  score        0.07  0.09     0.50 -0.02   too few    14
pokemon en   2    random       0.30 -0.07     0.63  0.37   too few    13
                  momentum_4   0.02 -0.34     0.34  0.37   too few    13
                  momentum_13 -0.18 -0.54     0.20  0.37   too few    13
                  breadth      0.63  0.27     0.80  0.37   too few    13
                  comparables  0.05 -0.32     0.39  0.37   too few    13
                  asked_for    0.27 -0.10     0.60  0.37   too few    13
                  score        0.62  0.25     0.78  0.37   too few    13
one-piece en 2    random       0.40 -0.16     0.52  0.52   too few    13
                  momentum_4   0.18 -0.27     0.42  0.52   too few    13
                  momentum_13  0.25 -0.19     0.44  0.52   too few    13
                  breadth      0.81  0.25     0.78  0.52   too few    13
                  comparables  0.59  0.16     0.73  0.52   too few    13
                  asked_for    0.57  0.08     0.60  0.52   too few    13
                  score        0.76  0.23     0.76  0.52   too few    13
pokemon ja   2    random       0.13  0.02     0.52  0.12   too few    13
                  momentum_4   0.14  0.00     0.51  0.12   too few    13
                  momentum_13  0.07 -0.07     0.42  0.12   too few    13
                  breadth      0.16  0.06     0.53  0.12   too few    13
                  comparables -0.00 -0.06     0.42  0.12   too few    13
                  asked_for    0.13  0.02     0.65  0.12   too few    13
                  score        0.09 -0.01     0.54  0.12   too few    13
```

### Other assumptions

```text
The score under other assumptions, 26 weeks
bought four weeks later
                           net  more  winners   all more, 90%  days
market       half pick
pokemon en   1    score  0.18  0.21     0.56 -0.02   too few    23
one-piece en 1    score -0.05  0.16     0.33 -0.19   too few    23
pokemon ja   1    score -0.14  0.05     0.21 -0.19   too few    14
pokemon en   2    score  0.18  0.16     0.59  0.03   too few    24
one-piece en 2    score  0.18  0.06     0.52  0.11   too few    24
pokemon ja   2    score -0.07  0.05     0.29 -0.11   too few    24
bought at the median offer
                           net  more  winners   all more, 90%  days
market       half pick
pokemon en   1    score  0.01  0.13     0.40 -0.11   too few    23
one-piece en 1    score -0.23  0.13     0.21 -0.35   too few    23
pokemon ja   1    score -0.19  0.06     0.14 -0.24   too few    14
pokemon en   2    score -0.06  0.06     0.30 -0.11   too few    26
one-piece en 2    score  0.05  0.09     0.39 -0.04   too few    26
pokemon ja   2    score -0.18  0.03     0.12 -0.19   too few    26
sold at the lowest offer
                           net  more  winners   all more, 90%  days
market       half pick
pokemon en   1    score -0.10  0.17     0.31 -0.27   too few    23
one-piece en 1    score -0.16  0.19     0.24 -0.34   too few    23
pokemon ja   1    score -0.18  0.12     0.15 -0.31   too few    14
pokemon en   2    score -0.09  0.16     0.30 -0.22   too few    26
one-piece en 2    score  0.10  0.16     0.47 -0.06   too few    26
pokemon ja   2    score -0.18  0.09     0.15 -0.25   too few    26
with import tax
                           net  more  winners   all more, 90%  days
market       half pick
pokemon en   1    score  0.13  0.23     0.52 -0.09   too few    23
one-piece en 1    score -0.13  0.19     0.28 -0.32   too few    23
pokemon ja   1    score -0.15  0.09     0.21 -0.23   too few    14
pokemon en   2    score  0.08  0.14     0.52 -0.05   too few    26
one-piece en 2    score  0.19  0.17     0.52  0.02   too few    26
pokemon ja   2    score -0.11  0.06     0.23 -0.17   too few    26
```

### One card or several

Cards with a score of 80 and more, 30 draws a day.

```text
One card or several, without import tax
                    worst tenth  middle  best tenth  chance of loss
weeks budget cards
26    100    1            -0.22    0.01        0.59            0.48
             2            -0.26   -0.03        0.41            0.55
      500    1            -0.38   -0.13        0.56            0.64
             2            -0.20    0.06        0.54            0.42
             5            -0.09    0.09        0.40            0.29
             10           -0.13    0.02        0.22            0.45
      2500   5            -0.23   -0.02        0.29            0.54
             10           -0.06    0.09        0.34            0.23
52    100    1            -0.16    0.38        1.48            0.22
             2            -0.12    0.36        1.37            0.17
      500    1            -0.41    0.01        0.91            0.49
             2            -0.11    0.31        1.02            0.19
             5             0.15    0.49        0.95            0.01
             10            0.15    0.43        0.78            0.01
      2500   5            -0.21    0.13        0.67            0.32
             10            0.10    0.37        0.76            0.04

One card or several, with import tax
                    worst tenth  middle  best tenth  chance of loss
weeks budget cards
26    100    1            -0.30   -0.04        0.50            0.55
             2            -0.26   -0.03        0.41            0.54
      500    1            -0.46   -0.20        0.46            0.69
             2            -0.32   -0.10        0.34            0.65
             5            -0.16    0.01        0.29            0.47
             10           -0.13    0.02        0.23            0.43
      2500   2            -0.33   -0.20        0.05            0.88
             5            -0.28   -0.10        0.17            0.71
             10           -0.20   -0.06        0.13            0.66
52    100    1            -0.24    0.28        1.35            0.25
             2            -0.10    0.34        1.11            0.19
      500    1            -0.46   -0.08        0.71            0.55
             2            -0.22    0.13        0.73            0.35
             5             0.07    0.40        0.84            0.04
             10            0.16    0.43        0.80            0.02
      2500   2            -0.31    0.01        0.82            0.44
             5            -0.24    0.02        0.38            0.46
             10           -0.05    0.21        0.50            0.16
```

### What the application would have chosen

With import tax. `others` are cards of about the same cost. **This is no proof**: the table of past results that the
application uses comes from the same weeks. It shows that the parts work together, and that two of three profiles keep the
money for 26 weeks.

```text
                            bought  cards  spent   net  others      lost  worst  days
weeks budget risk
26    100    conservative    0.00   0.00    NaN   NaN     NaN       NaN    NaN    13
             balanced        0.00   0.00    NaN   NaN     NaN       NaN    NaN    13
             aggressive      0.92   0.92   0.55  0.13   -0.04  0.416667  -0.34    13
      500    conservative    0.00   0.00    NaN   NaN     NaN       NaN    NaN    13
             balanced        0.00   0.00    NaN   NaN     NaN       NaN    NaN    13
             aggressive      1.00   6.92   1.03  0.02   -0.05  0.461538  -0.20    13
      2500   conservative    0.00   0.00    NaN   NaN     NaN       NaN    NaN    13
             balanced        0.00   0.00    NaN   NaN     NaN       NaN    NaN    13
             aggressive      1.00  23.31   0.62  0.06   -0.03  0.307692  -0.09    13
52    100    conservative    1.00   1.00   0.55  0.66    0.30  0.333333  -0.21     9
             balanced        1.00   2.00   0.96  0.93    0.29       0.0   0.04     9
             aggressive      1.00   2.00   1.00  0.82    0.30       0.0   0.05     9
      500    conservative    1.00   4.00   0.62  0.32    0.25  0.111111  -0.03     9
             balanced        1.00   7.56   1.00  0.59    0.27       0.0   0.02     9
             aggressive      1.00   7.44   1.05  0.47    0.27       0.0   0.16     9
      2500   conservative    1.00  24.11   0.61  0.47    0.29       0.0   0.12     9
             balanced        1.00  25.00   0.72  0.39    0.23       0.0   0.19     9
             aggressive      1.00  25.00   1.02  0.25    0.17       0.0   0.00     9
```

### Past results by band of the score

Change of price before costs: the worst tenth, the middle and the best tenth. `modules/intelligence/outlook.py` holds the
lower number of both halves.

```text
pokemon en, 13 weeks; the first half's 80% range held 76% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.13 -0.13  0.02  0.04  0.26  0.32
50   -0.08 -0.09  0.05  0.08  0.36  0.43
80   -0.06 -0.07  0.08  0.10  0.44  0.50
90   -0.06 -0.07  0.10  0.12  0.54  0.57

pokemon en, 26 weeks; the first half's 80% range held 78% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.16 -0.14  0.10  0.14  0.60  0.71
50   -0.08 -0.07  0.17  0.24  0.76  0.91
80   -0.05 -0.03  0.23  0.29  0.94  1.03
90   -0.05 -0.03  0.28  0.34  1.04  1.10

pokemon en, 52 weeks; the first half's 80% range held 77% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.10 -0.08  0.36  0.44  1.42  1.75
50   -0.02  0.03  0.53  0.65  1.67  2.04
80    0.04  0.10  0.65  0.79  1.97  2.30
90    0.07  0.14  0.72  0.85  2.06  2.33

one-piece en, 13 weeks; the first half's 80% range held 64% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.51 -0.49 -0.20 -0.11  0.15  0.50
50   -0.38 -0.44 -0.11 -0.03  0.27  0.98
80   -0.33 -0.45 -0.06  0.01  0.28  1.16
90   -0.30 -0.47 -0.02  0.05  0.47  1.49

one-piece en, 26 weeks; the first half's 80% range held 71% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.65 -0.46 -0.27 -0.04  0.45  0.94
50   -0.50 -0.30 -0.11  0.27  0.71  1.71
80   -0.40 -0.22  0.00  0.37  0.83  2.01
90   -0.38 -0.16  0.04  0.46  1.11  2.39

one-piece en, 52 weeks; the first half's 80% range held 79% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.71 -0.55 -0.19  0.21  1.34  2.27
50   -0.54 -0.18  0.16  0.95  3.34  4.06
80   -0.46 -0.21  0.45  1.25  3.63  6.15
90   -0.37  0.14  0.59  2.29  4.84  8.82

pokemon ja, 13 weeks; the first half's 80% range held 70% of the second
       0.1        0.5        0.9
half     1     2    1    2     1     2
band
0    -0.14 -0.17 -0.0  0.0  0.11  0.22
50   -0.10 -0.12  0.0  0.0  0.16  0.25
80   -0.07 -0.13  0.0  0.0  0.14  0.25
90   -0.09 -0.10  0.0  0.0  0.21  0.27

pokemon ja, 26 weeks; the first half's 80% range held 72% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.25 -0.26 -0.02  0.04  0.35  0.57
50   -0.21 -0.18  0.01  0.06  0.44  0.60
80   -0.18 -0.17  0.05  0.11  0.45  0.71
90   -0.17 -0.14  0.04  0.11  0.53  0.72

pokemon ja, 52 weeks; the first half's 80% range held 78% of the second
       0.1         0.5         0.9
half     1     2     1     2     1     2
band
0    -0.31 -0.25  0.07  0.30  1.08  1.29
50   -0.23 -0.16  0.17  0.32  1.05  1.25
80   -0.14 -0.12  0.32  0.39  1.06  1.45
90   -0.06 -0.00  0.31  0.40  1.14  1.22
```
