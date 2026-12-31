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
