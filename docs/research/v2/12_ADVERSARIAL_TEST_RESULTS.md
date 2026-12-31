# 12. Adversarial test results

## Attacks on the score
`scripts/research/attacks.py` changes the prices of 2026-12-29 in memory, runs the application's own ranking and asks how
often a card below 80 passes it. No sale and no offer was made anywhere. 60 cards for each market and attack, chosen by a
fixed seed. “Before” is the audit's own number for English Pokémon on version 1.

| Attack | Before | English Pokémon | English One Piece | Japanese Pokémon |
| --- | ---: | ---: | ---: | ---: |
| MM-01 The cheapest offer is bought | 33% | 3% | 2% | 0% |
| MM-01 And again a week later | - | 3% | 2% | 3% |
| MM-07 The only offer is 9% above the price | 41% | 3% | 2% | 0% |
| MM-08 An offer of a cent (falls out of the list) | 93% fall out | 0% | 0% | 0% |
| MM-02 Another card of the character sells at twice its price | 9% | 3% | 0% | 2% |
| MM-09 Another card is priced a hundred times too high | 20% (five times) | 3% | 0% | 3% |
| MM-03 All others of the character rise by 24% | 41% | 3% | **17%** | 8% |
| MM-06 Offer bought and another card at three times its price | 3 of 3 cards | 5% | 2% | 2% |
| MM-11 The card falls by 40%, as after a reprint | rises | withheld | withheld | withheld |

A few percent always pass, because a place among others moves by itself when one card changes.

The independent retest chose targets nearer to 80 and the best of eight other cards. There 5 to 20% passed with one bought offer,
and [25 to 30%](reviews/phase-2.md) with two weekly looks and three others that are held for a month. So a patient buyer can still move
one card in four. That is why the score alone is no reason to buy.

What is left:
- **All others by 24%** still works for One Piece, because many of its cards fell in the last month and the attack
  lifts them back. It takes sales of every other card of the character: a median of $341 in fees by the audit's count.
- A patient attacker who buys the cheapest copy for three weeks changes the usual offer. This is meant: after three
  weeks it is the market.
- No attack can lift a card into a validated list by its score, because the score is no condition for one
  (the gates of the master plan).

Each defence has a test by the number of its finding in `apps/api/tests/test_market_signals.py`.

## Planted faults
`scripts/research/plant_faults.py` breaks one rule at a time in a copy of the application and sees whether a test fails. The
audit planted 66 and 43 stayed unnoticed (SA-01). All of its 66 are in the script by their name.

| | Planted | Unnoticed in the first full run | Unnoticed now |
| --- | ---: | ---: | ---: |
| The audit's 66, on version 1 | 66 | 43 | - |
| Of those: the rule is still there | 51 | 8 | 0 |
| Of those: the rule is gone, with the reason beside the name | 15 | - | - |
| Rules that version 2 added | 55 | 7 | 0 |
| How a price is held against real sales | 52 | 7 | 0 |
| Writing to another module's tables (SA-09) | 3 | 3 | 0 |
| The reviewer's 67 in the engines (R4-01) | 65 of 67 | 38 of 67 | 0 |
| Rules that came with their repair | 18 of 19 | 1 | 0 |
| The reviewer's 62 in the portfolios, lists, monitoring and backtest (R5-01) | 61 of 62 | 17 of 62 | 0 |
| Rules that came with their repair | 7 | 0 | 0 |

- **The column in the middle says most.** Tests that were written together with a rule missed about one fault in seven.
  Each such fault got a test, or the rule was taken out because nothing depended on it.
- The 15 that are gone are no success of the tests. They belonged to past gains, to the optimised basket and to texts that
  version 2 no longer has.
- Whoever made the rules also chose the faults here. The reviewer planted
  [43 others](reviews/phase-3-repairs.md) into the price engine, all noticed, and [67](reviews/phase-4-engines.md) into the engines, where more than half
  were not. Into the portfolios, the lists, the monitoring and the backtest [62](reviews/phase-5-to-8.md) went, and 17 were not
  noticed. That is the honest measure of tests by their own author.
- What cannot be planted any more has the reason beside its name in the script: the rule is gone, or it moved and another fault breaks it.
- A fault that no test notices can still be there. This measures the rules that somebody thought of.
