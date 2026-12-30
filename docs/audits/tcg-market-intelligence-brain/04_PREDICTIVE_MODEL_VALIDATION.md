# Predictive model validation

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.

Commit 8dd7d15. Tables and how to repeat them: `11_BACKTESTING_RESULTS.md`. Scripts:
`evidence/predictive/`. PKM = Pokémon, OP = One Piece. "More" is the result above cards of the same day,
market and price class.

## Verdict

The score orders cards better than chance in the two English markets, and that survives a fair redo. It does not show
that a buyer makes money. At every horizon with enough independent periods (up to 13 weeks) the ten best cards lost
11% to 28% after Israeli costs. The page recommends almost only the one-year horizon, and there the data hold two to
three periods that do not overlap; English Pokémon rose in all of them. The page's "5 cards lost money in 4% of cases"
becomes 31% to 44% with the skipped first weeks, $5 postage and a sale below the market price. For Japanese Pokémon
the ten best cards show no proven advantage at any horizon.

### By horizon and market

"Order" asks if the score picks better than cards of the same price; "profit" if ten cards made money after costs.
Periods are holding times that fit into the span without overlap.

| Horizon | Market | Periods | Order | Profit | Published range |
| --- | --- | --- | --- | --- | --- |
| 1 week | PKM en, OP en | 136 | PKM not validated, OP validated (+1.5 points) | Not validated: -27% | Does not exist |
| 1 week | PKM ja | 102 | Not validated: worse than others | Not validated: -28% | Does not exist |
| 4 weeks | PKM en, OP en | 34 | Validated: +2.7 and +5.3 points | Not validated: -23%, -24% | Does not exist |
| 4 weeks | PKM ja | 25 | Not validated | Not validated: -27% | Does not exist |
| 13 weeks | PKM en | 10 | Likely (+9; p 0.004, corrected 0.09) | Not validated: -11% | 79% inside, in sample |
| 13 weeks | OP en | 10 | Weak (+12; p 0.02, corrected 0.45) | Not validated: -15% | Not validated: 71% inside |
| 13 weeks | PKM ja | 8 | Not validated (+2.5) | Not validated: -23% | Not validated: 73% inside |
| 26 weeks | all three | 5, 5, 4 | Insufficient data | Insufficient data | Insufficient data |
| 52 weeks | all three | 2.6, 2.6, 2.0 | Insufficient data | Insufficient data | Insufficient data |

"Corrected" is Bonferroni over the 24 cells (8 strategies, 3 markets) of my own test. The team looked at more.

## Test matrix

| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| PM-01 | `backtest.py` output | Same as the document | Every line of results is identical | Pass | - | Yes |
| PM-02 | `outlook.py` table | Lower number of both halves | True for all 108 cells | Pass | - | Yes |
| PM-03 | One-year results | Enough periods for the claim | 2.0 to 2.6; page gives no count | Fail | P1 | Yes |
| PM-04 | "One card or several" | Loss rate a buyer can expect | 4% shown, 31-44% with real sales | Fail | P1 | Yes |
| PM-05 | One Piece ranges | Hold for new signals | 26% below the "worst tenth"; bad start left out | Fail | P1 | Yes |
| PM-06 | Breadth "alone" | Does not use the score | Ties are broken by the score | Fail | P2 | Yes |
| PM-07 | Jump filter | Same for all strategies | Only for the score | Fail | P2 | Yes |
| PM-08 | "First half held x% of the second" | Halves are separate | 35 / 62 / 100% of outcomes in half 2 | Fail | P2 | Yes |
| PM-09 | Missing exit prices | Counted | Dropped: 15% of PKM ja; document names 0.12% | Fail | P2 | Yes |
| PM-10 | Japanese Pokémon | Top picks have an edge | Not shown; score below breadth at a year | Fail | P2 | Yes |
| PM-11 | "Tested on 85,514 cards" | Cards that were tested | 11,856 printings were ranked | Fail | P3 | Yes |
| PM-12 | Implied forecast (band's middle) | Beats "no change" | PKM en yes, OP en and PKM ja no | Fail | P3 | Yes |
| PM-13 | Score against breadth and price | Adds something | Yes in both English markets | Pass | - | Yes |
| PM-14 | Score against beta | More than a rising market | Alpha positive; beta 1.2 to 1.3 | Pass | - | Yes |
| PM-15 | Gains cut at +300% | Does not flatter | Uncut results are equal or higher | Pass | - | Yes |
| PM-16 | Entry a week later, offer rule | No look ahead | Buying at once: 1 point at most | Pass | - | Yes |
| PM-17 | Without DON!!, promos, decks | Result holds | Same within 4 points | Pass | - | Yes |
| PM-18 | Release dates of promo groups | True age | 19% of OP rows priced for under a year | Fail | P3 | Yes |
| PM-19 | PKM en in a falling market | Tested | The index fell in 1 of 107 weeks | Unverified | P2 | - |
| PM-20 | Market price = sale price | Shown | No data on single sales | Unverified | P2 | - |
| PM-21 | `download.py` as documented | Runs | `import httpx`, project has httpx2 (known) | Fail | P3 | Told |

## Findings

### PM-03 The page recommends where the evidence is thinnest (P1)
`outlook.py` `_PAST`, `appraisal.py` `appraise`, `basket.py` `is_worth`. With the published middles a card of 80 and
more is worth buying to the application in this share of cases:

| Weeks | PKM en | OP en | PKM ja | Periods |
| --- | --- | --- | --- | --- |
| 13 | 0% | 0% | 0% | 8 to 10 |
| 26 | 7% | 0% | 0% | 4 to 5 |
| 52 | 100% | 95% | 28% | 2 to 2.6 |

So the horizon that can be tested says "keep the money", and nearly all advice to buy comes from the one that cannot.
My one-year net for ten cards is +48% in PKM en, but all eligible cards made +21%, and no interval can be given. The
document says "about four and two periods". The page says that weeks overlap and that the market rose, not how few
periods there are. The 7% at 26 weeks were shown $0.90 of profit and had a median of -$0.40.
Remedy: print the number of periods beside each range; mark one year "not tested enough"; do not let a basket rest on
it without that mark.

### PM-04 "Lost money: 4%" for five cards is far too low (P1)
`apps/web/src/features/intelligence/market-view.tsx:26` (fixed numbers), from `backtest.py` `baskets()`. $500, a year,
80+:

| Five cards | Worst tenth | Middle | Lost money |
| --- | --- | --- | --- |
| Shown on the page | +7% | +40% | 4% |
| My draws, same weeks and costs | +5% | +37% | 6% |
| With the 13 earlier signal weeks | -2% | +33% | 12% |
| And sold 10% under the market, $5 postage | -18% | +13% | 31% |
| And sold at the lowest offer, $5 postage | -27% | +4% | 44% |

For ten Japanese cards the loss rate is 42% with the page's own costs. The draws are thousands, the periods two to
three, so 4% is no probability. The advice to spread the money holds: five cards lost less often than one in every
variant.
Remedy: remove the loss column or show it by market and with a sale below the market price, and say "in two periods".

### PM-05 One Piece ranges are outside the newest market and miss the worst weeks (P1)
`outlook.py`, ("one-piece", "en"); `panel.py` `signals()`: `range(26, ...)`.
- The backtest starts at week 26, but `rank` needs only 13 weeks. The 13 skipped weeks (from 2024-05-14) were the
  worst. With them the "lower half" for 90+ falls from +4% to -5% (26 weeks, low end -38% to -49%) and from +59% to
  +27% (52).
- Signals of 80+ on 2026-06-30, bought that day: median **-47%** after 26 weeks (28 cards), shown 0% to +4%, with -40%
  as the worst tenth. The other reviewer's -45% to -49% is confirmed. A week earlier it was -43% (38 cards).
- It is no accident of DON!! cards: without them and promos the median is -43% (only 7 cards), and all ranked cards
  lost 35%. The market fell 24% in the 13 weeks to 2026-12-29.
- Signals of the third quarter of 2026, 13 weeks: 26% ended below the "worst tenth", median -27% against -6% shown.
- It is not far outside history: May and June 2024 had medians of -35% to -45%, and 58% of those 80+ cards ended below
  the "worst tenth". These weeks were left out.
Consequence: a typical $100 One Piece card bought on 2026-06-30, shown as about even, is worth $53.
Remedy: use every week that can be ranked, take the worst quarter and not the lower of two halves for the low end, and
show no One Piece range while the last known quarter lies outside it.

### PM-06 "Breadth alone" is not breadth alone (P2)
`backtest.py` `ten_of()` uses a stable sort, and the rows arrive in the order of the score (`rank` returns the best
first). All cards of a character have the same breadth, so its best-scored card is taken. With equal values in random
order, in the team's own code (`team_fair.py`), "more" of breadth at 26 weeks changes like this:

| | PKM en 1 | PKM en 2 | OP en 1 | OP en 2 | PKM ja 1 | PKM ja 2 |
| --- | --- | --- | --- | --- | --- | --- |
| Breadth, as published | +0.19 | +0.15 | +0.22 | +0.14 | +0.06 | +0.05 |
| Breadth, ties mixed | +0.09 | +0.06 | +0.08 | +0.06 | +0.05 | +0.05 |
| Score | +0.24 | +0.15 | +0.19 | +0.17 | +0.08 | +0.05 |

`MARKET_SCORING_FORMULAS.md` says breadth alone is "about as good as the score for the first ten". That is wrong for
the English markets, and here the mistake hides a strength. But picking the famous character first and then its best
card is as good as the score (0 to 2 points at 13 and 26 weeks, all intervals include 0).
Remedy: random ties; correct the sentence.

### PM-07 The unequal jump filter made momentum look worse than chance (P2)
`backtest.py` `top_ten()`: `able if pick == "score" else cards`. Of the ten cards with the strongest 4-week change,
91% had jumped by more than 25%. With one filter for all, 4-week momentum goes from -0.06/-0.03 (PKM en), -0.04/-0.14
(OP en) and +0.02/-0.01 (PKM ja) to +0.03/+0.03, +0.04/-0.01 and +0.06/+0.06 at 13 weeks. "Momentum was worse than
random in most cases" is true for cards that jumped, not for momentum. In PKM ja it beats the score (+4.8 against +2.5
points). 13-week momentum stays bad. The score's own lead over random, breadth and the asked-for formula hardly
changes.
Remedy: one pool for all picks.

### PM-08 The out-of-sample claim of the ranges leaks (P2)
`backtest.py` `outlook()`. Of the outcomes of "first half" signals, 35% (13 weeks), 62% (26) and 100% (52) lie after
2025-07-01, so they share weeks with the second half. "The first half's range held 77%" at a year is no test on new
data. With only outcomes known on the day of the signal, coverage is 71% to 76% for 13 to 52 weeks in PKM and in OP
73%, 74% and **42%** (19 weeks of signals). The published table gets 71% to 83% on the same rows because it has seen
them. Taking the lower number for the top end too makes the range too narrow above: 18% of OP cards ended above it at
26 weeks.
Remedy: leave a gap of one horizon between the halves; state coverage from known outcomes only.

### PM-09 Missing exits are dropped, and Japanese cards miss often (P2)
`backtest.py` `top_ten()`, `net.notna()` before the picks: a card without a later price is never picked, which also
uses the future. After the team's own two-week fill, 11%, 15% and 15% of offered Japanese rows have no price at 13, 26
and 52 weeks (18% of 90+ at a year), against 1% to 5% in English. "Cards that vanished hardly matter" rests on 0.12%,
which counts cards missing in today's lists and not missing prices. The size of the harm is not known: with the last
known price the results move by 1 point; if such cards could not be sold at all, PKM ja at a year goes from 0% to
-28%.
Remedy: pick first, then value; report the share without a price.

### PM-10 No proven edge of the picks for Japanese Pokémon (P2)
Ten best cards, more than same price: -0.4, +0.6, +2.5, +4.3, +1.4 points for 1 to 52 weeks; no interval above one
week excludes 0. Net is negative or zero at all horizons. At a year breadth alone made +13%, the score 0%. Weekly rank
correlation at 26 weeks is +0.14 but +0.11 [-0.02, +0.23] once breadth and price are held, and all 80+ cards together
did better than the rest before costs, so there is a weak order. 37% of the prices did not move in four weeks, which
the page says only in general. The page admits a "small" difference and still offers ranges of +31% to +32% for a
year.
Remedy: no recommendations in this market until it has its own evidence.

### PM-12 The implied forecast (P3)
The middle of the band against "no change", mean error of the log price: PKM en 0.93, 0.82, 0.65 of it (13, 26, 52
weeks); OP en 0.97, 1.06, 0.96; PKM ja 1.00, 1.00, not testable. That flatters the band, because the table saw these
weeks. Built from known outcomes only: PKM en 0.94, 0.85, 0.70; OP en 0.99, 1.13, 1.46; PKM ja 1.00, 1.00. In PKM en
the market trend alone gets 1.02, 0.89, 0.67, so much of the gain is that trend. The application says that it
forecasts nothing.

### PM-11, PM-18, PM-21 Smaller ones (P3)
- `en.json` "howTested": 85,514 is every printing in the archive; 11,856 were ever ranked.
- `panel.py` `_cards()` takes `publishedOn` of the group. In OP 19% of ranked rows had their first price less than a
  year before, 471 of them cards of "One Piece Promotion Cards" (dated 2022). At 80+ and 26 weeks they made +11%
  against +15% for the others, so the results hardly change; the promise "sets younger than a year are left out" is
  broken. In PKM ja 40% had a late first price, which mostly means that the archive starts late.
- `download.py` was not run by me; the fault was given as known.

## What holds

- The team's results can be reproduced to the last digit, and the table in the code is what the document says.
- The score beats same-price cards in both English markets with my own panel, costs and portfolio, in both halves,
  with and without promos, below $250 and without tax, and also when bought at once or sold at the lowest offer.
- It adds to breadth and price: rank correlation at 13 weeks with both held +0.13 [+0.11, +0.15] (PKM en) and +0.28
  [+0.20, +0.35] (OP en); in weekly regressions its slope stays when breadth, price and momentum are in.
- It is not only beta. A portfolio of 80+ held 26 weeks has a beta of 1.2 to 1.3 and an alpha of 8% a year in PKM en
  (t 2.3), 48% in OP en (t 5.5) and 9% in PKM ja (t 6.0) before all costs. Market prices lag, which flatters these t
  values.
- The high beta cuts both ways, but in the 70 weeks in which OP fell, the 80+ cards fell a little less than the index.
- In PKM en the published ranges held 79% to 80% at all horizons, and no quarter fell below 72%.
- The page is right not to give 7- and 30-day results, to keep the money for 13 weeks, and not to use the asked-for
  formula.

## Limitations

- **How many strategies were tried is not known.** The document names 7 picks, 3 horizons, 3 markets and 2 halves (126
  cells), 20 sets of weights, four machine-learning methods at up to three horizons, early opportunity, falls and a
  volatility penalty; those scripts are not kept. The parts were chosen with all weeks in sight, so my tests are not
  out of sample for the score. Only signals from 2027 on are.
- 26 and 52 weeks: the t intervals rest on 3 to 4 values. They show how little is known and prove nothing.
- Prices are weekly market prices. No single sale, no stock, no condition: `low` is the cheapest copy in any
  condition. Paying the median offer removes the advantage at 13 weeks in PKM en (0 points) and halves it in OP en.
- Names, rarities and dates are today's. I could not check whether they changed after a signal.
- $5 and $15 postage, 10% under the market and the 18% tax are assumptions given to me, not measured. A user can enter
  postage as "cost per sale"; the default of $0.40 holds none.
