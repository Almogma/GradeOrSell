# Market manipulation testing

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.

Real market of 2026-12-29. "Pure" = my separate implementation of the score over all cards. "End to end" = rows
changed in a copy of the database, `ranking.refresh`, then `GET /market-intelligence` ($500, balanced, one year unless
noted), then restored. Scripts: `evidence/quant/` (`c1_pure.py`, `c2_e2e.py`, `c3_e2e.py`,
`c5_basket_card.py`, `b2_outcome.py`). Run `a1_independent.py` and `b0_panel.py` first.

## Verdict
The score can be bought. One cheap offer less lifts a third of the English cards below 80 into the recommended group.
With one more sale of a $10 card to oneself, three of three cards that I tried entered the default basket and the list
of 20, for a fee of under $5 plus the purchase of the cheap copies. No warning appeared. The rule against jumps looks
only at the card itself and only at 30 days, so it stops neither. The system never lowers its confidence; it either
withholds a card or shows it as if nothing happened. It does withhold a card that jumped itself, has no near offer, or
is priced above known raw sales. I found no sign that anyone does this today; faulty source prices have the same
effect without intent.

## Test matrix
| Id | Attack | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| MM-01 | Buy out the cheapest offers | Damped or flagged | 33% of EN cards below 80 pass 80 | Fail | P2 | Yes |
| MM-02 | One high sale of another of the character | Bounded | 73 to 88 for a $5 fee | Fail | P2 | Yes |
| MM-03 | All others of the character rise 24% | Flagged | 55 to 92; the others jumped, still count | Fail | P2 | Yes |
| MM-04 | Own jump older than 30 days | Warned | No flag, no caution, even after a threefold rise | Fail | P2 | Yes |
| MM-05 | Lift cards over $10 for breadth | Small | 2 to 3% of cards pass 80 | Pass | - | Yes |
| MM-06 | MM-01 and MM-02 together | Not in the basket | In the list and the basket, 3 of 3 | Fail | P1 | Yes |
| MM-07 | Fake scarcity: offer at 1.09 times | Not called scarce | "Few cheap copies are left" | Fail | P2 | Yes |
| MM-08 | Bury a card with one offer at $0.01 | Damped | 90 to 94% of the buyable cards fall out | Fail | P3 | Yes |
| MM-09 | Wrong identity, $0.25 card at $150 | Contained | Withheld; its sibling goes 73 to 94.5 | Fail | P2 | Yes |
| MM-10 | Other currency or scale in one set | Refused | Accepted below 5 times, or with a new label | Fail | P3 | Yes |
| MM-11 | Reprint or correction, -40% | Warned, not better | Score 97.2 to 99.7, enters the list | Fail | P2 | Yes |
| MM-12 | Sudden PSA population | Caution on grading | Leaves the grading list at once | Pass | - | Yes |
| MM-13 | Price above raw sales | Withheld | Withheld, but known only for owned cards | Fail | P3 | Partly |
| MM-14 | Own jump within 30 days | Withheld | Withheld | Pass | - | Yes |
| MM-15 | No offer, or offer over 1.1 times | Not ranked | Not ranked | Pass | - | Yes |
| MM-16 | High popularity, poor economics | Not chosen | Others must average 49 for a score of 80 | Pass | - | Yes |
| MM-17 | Card that never trades | Below traded ones | Ranked alike, MF-10 | Fail | P2 | Yes |
| MM-18 | Stale prices | Withheld | Unseen for 90 days: still in the basket | Fail | see AR-01 | Yes |

## What an attack costs and does, over all cards (pure)
Cards that could be bought and stand below 80: EN 3,509, OP 427, JA 1,099. Each row changes one card's surroundings
only.

| Attack | EN to 80+ / 90+ | OP | JA | Median cost of a success, EN |
| --- | --- | --- | --- | --- |
| Lowest offer to 0.90 of the price | 24 / 10% | 15 / 5% | 9 / 1% | $28 for each copy bought |
| Lowest offer to 0.99 | 33 / 18% | 32 / 19% | 21 / 7% | $30 for each copy |
| Lowest offer to 1.099 | 41 / 24% | 43 / 27% | 41 / 18% | $31 for each copy |
| One sale moves the cheapest other card x2 | 9 / 1% | 6 / 1% | 10 / 2% | $4 fee |
| The same, x5 | 20 / 5% | 13 / 3% | 20 / 6% | $8 fee |
| All others of the character +24% | 41 / 22% | 38 / 22% | 31 / 14% | $341 (cheapest tenth $42) |
| All others x2 | 61 / 44% | 64 / 50% | 47 / 31% | $402 (cheapest tenth $54) |
| Others at $7-10 lifted to $10.01 | 2 / 0% | 3 / 0% | 3 / 0% | $7 fee |

How the costs are counted: a copy costs its lowest offer and $5 shipping, and the attacker keeps it. A sale to oneself
costs 13.25% and $0.40. How many copies are cheap is not known, so the first rows are the price of **one** copy and a
lower bound. Selling that copy at the market price pays for itself in 60% of the EN cases (40% OP, 39% JA), because
the lowest offer is far below the price. So this attack can earn money before anyone buys on the recommendation. No
single attack brings more than 5% of these cards into the top 10 of a market, except doubling all others in OP (12%).

## Findings
### MM-06 Two cheap steps put a card into the default basket (P1)
Targets: EN cards of $60 to $70 below 80 with a cheap sibling. Both steps: lowest offer to 1.05 times the price, and
the cheapest sibling three times dearer. Of 216 such cards 116 reach 80, 75 reach 90 and 8 reach 99 (pure). The first
three end to end:

| Card | Price, lowest offer | Score | List of 20 | Basket | Sibling and fee | First copy |
| --- | --- | --- | --- | --- | --- | --- |
| Gyarados 19/100, Deck Exclusives | $61.41, $28.00 | 78.6 to 99.8 | 12th | Yes | $10.58, $4.61 | $33 |
| Dialga (Full Art Promo), XY Promos | $66.08, $30.00 | 74.3 to 99.8 | 13th | Yes | $10.23, $4.47 | $35 |
| Crobat (Delta Species), EX Delta Species | $64.80, $39.15 | 79.0 to 99.6 | 19th | Yes | $10.61, $4.62 | $44 |

What the reader sees for Gyarados: "Few cheap copies are left: the cheapest offer is $64.48, against a market price of
$61.41", the character +20%, usual result +72% in a year. By the rules of `reasons.ts` none of the card's own cautions
applies. Nothing hints that a copy cost $28 the day before. Every user of the app with the same settings gets the same
card. Why P1 and not P0: the attacker must know the app, the data is not corrupt by itself, and one user is a small
target. The realistic cause is an accident: the one cheap copy is sold and an odd sale of a sibling comes in. The
result is the same. Remedy: (1) take the median of the last four weekly offers, which a purchase cannot change in a
day; (2) limits of MF-06; (3) a caution when the lowest offer rose by more than 25% in a month. The app stores no past
offers today, so it must start to keep them.

### MM-01 and MM-07 One lowest offer is a quarter of the score (P2)
`signals.rank`, part `offers`; `en.json` `for_offers`. End to end, "Lanturn (Prime)", $58.86, lowest offer $28.00:

| Lowest offer | Part | Score |
| --- | --- | --- |
| $28.00 (today) | 16 | 62.7 |
| 0.90 of the price | 78 | 93.7 |
| 0.99 | 91 | 96.3 |
| 1.09 | 100 | 97.8 |

An offer **above** the market price gets the best part. The text "Few cheap copies are left" is a claim about a
quantity. The source gives no quantity: one offer of any condition is all that is known. The sentence can be true or
invented and the app cannot tell. Remedy: say "The cheapest offer is X" and drop the count; cap the part at an offer
equal to the price.

### MM-02 and MM-03 The limit of 25% does not guard the others (P2)
`_Others` takes the changes of all cards of the character, also of those that are marked as jumped. End to end:

| Target | Change | Fee | Score |
| --- | --- | --- | --- |
| Tentacool, Aquapolis, $65 (5 others) | Tentacool (Alpha), $16.99, x1.5 | $3.78 | 73.2 to 84.2 |
| | x2 | $4.90 | 87.9 |
| | x5 | $11.66 | 91.4 |
| Celebi & Venusaur GX, $69 (3 others) | 3 others +24% | $55 | 54.8 to 92.1 |

In the last row the app itself marked all three others as `jumped` afterwards. They still lifted the target: its
character part is 92, which the page words as "Character rising". A rise of the others is the very pattern of a
pump. How far one sale moves TCGplayer's market price is not public, so the factors are assumptions; an outlier may be
damped. Remedy: median instead of mean, no jumped cards in it, and `unknown` below five others.

### MM-04 A jump is forgotten after 30 days (P2)
`jumped` compares with one price 30 days ago. End to end on "Ampharos GX", $63.72, a card of the default basket
(`c5_basket_card.py`): after a rise of 1.6 times 20 days ago it is marked and leaves the basket. After the same rise
32 days ago, and after a threefold rise 32 days ago, it is not marked, scores 99.5 and stays in the basket, with "0%
in a month". No caution is shown; only the small chart of the year tells it. Today 87 of 1,408 buyable cards from 80
(6%) had risen more than 50% between 13 and 4 weeks ago, 27 of them more than doubled. What such cards did in the
past, all with a score from 80:

| | EN, half 1 / 2 | OP | JA, half 2 |
| --- | --- | --- | --- |
| Median, 13 weeks: old jump | 0 / +4% | -12 / -14% | 0% |
| Median, 13 weeks: others | +6 / +11% | -5 / +6% | +1% |
| Worst tenth, 26 weeks: old jump | -23 / -18% | -49 / -20% | -36% |
| Worst tenth, 26 weeks: others | -7 / -3% | -42 / -21% | -13% |

So the app's own reason for the 30-day rule also holds for 90 days. Remedy: also mark a rise of more than 50% in 91
days. The price is loaded already (`quarter_ago`).

### MM-09 A wrong price hurts the neighbours, not the card (P2)
A $0.25 "Tentacool" was set to $150 with an offer of $140. The card itself is marked as jumped and scores 46.
Tentacool of Aquapolis goes from 73.2 to 94.5, because the mean change of its others explodes. After 35 days the wrong
card is no longer marked, though its score stays low (dear against its like), and the sibling still has 94.5. That
lasts up to 91 days. This is no theory: 273 followed cards carry such changes today and 214 cards stand on the wrong
side of 80 because of them, if all are mistakes (MF-06).

### MM-10 Currency and scale (P3)
`plausible.Comparison` refuses an answer when most prices moved five times or more. It leaves out prices whose
currency label changed, so a change of the label switches the test off, at any size: 150 times with "JPY" was
accepted. With the label unchanged 3.7 times is accepted and 150 or 100 times is refused. `ranking._products` never
reads `currency`: Ampharos GX with its price labelled JPY stays in the basket, in dollars. End to end with the 97
cards of one promo set at 3.7 times and the label ILS: all 90 ranked ones are jumped and withheld, which is good. But
117 other cards cross 80, by up to 59 points. After 32 days 30 cards of the set are buyable from 80 at the wrong
price. Today's only near mint source always writes USD, so this needs a new source or a fault at the source. Remedy:
rank only rows in USD, and refuse an answer whose currency changed.

### MM-11 Reprint or correction (P2)
"Kyogre - 117", price and offers -40%: the score rises from 97.2 to 99.7 and the card enters the list of 20 at place
15. Seen at once, the caution "Its price changed -32% in a month" is there, and says that this alone was no bad sign.
After 40 days there is no caution at all: the change in a month is 0. The comparison ($44.81) and the character (+35%)
speak for it. In the three reprint waves of TC-08 cards lost 15 to 31% in 13 weeks. Remedy: show the change of 91 days
as well, and do not let `comparables` rise by a fall of the last 13 weeks.

### MM-08 Sabotage (P3)
One offer at $0.01, which costs nothing, drops the median buyable card by 39 points (EN) and removes 93% (EN), 90%
(OP) and 94% (JA) from the group. Kyogre: 97.2 to 49.8. It hides a good card and recommends no bad one. "In any
condition" makes the same happen by accident with one damaged copy. Remedy: treat an offer below half of the price as
unknown, not as zero.

### MM-13 The check against raw sales covers owned cards only (P3)
`service._price_to_pay` withholds a card whose price is over 1.15 times its raw sales. End to end it works: with sales
at 0.6 of the price Ampharos GX leaves the basket. But `collect_medians._due` asks only for cards that somebody owns.
For a card to buy, `sold` is normally empty and the check silent. The page does not say so. Remedy: ask for the chosen
and listed cards too, or name it as unknown.

## Does the system lower its confidence?
| Situation | Withholds | Warns | Lowers a confidence |
| --- | --- | --- | --- |
| Own jump up to 30 days | Yes | In the list of risen cards | No |
| Own jump older | No | No | No |
| Others jumped, or one is absurd | No | No, a reason for the card | No |
| Offers bought out | No | No, a reason for the card | No |
| Own fall | No | Yes, up to 30 days | No |
| Unknown part | Careful always, others from two | Yes | Drawn to 50 |
| Price above raw sales | Yes, if sales are known | No | No |
| Price stands still for months | No | General sentence only | No |

There is no number for confidence, and the documents say so. The range shown is that of the band and never widens for
a card.

## What holds
- A card that rose over 25% itself within 30 days is withheld: Ampharos GX left the basket at once.
- Pumping the own price is no attack: it lowers `comparables` and `offers`. At +24% the score falls by 7 points if
  offers follow and by 20 if they do not.
- No offer, or one above 1.1 times the price, removes the card from the ranking and the basket.
- Breadth is slow and dear to move: one more card gives 2 to 5 points of the part in EN. In JA the first ones give 6
  to 13. End to end, 23 Unown lifted from $7-10 to $10.01 ($40 in fees) moved another Unown from 67.6 to 81.5, but
  mostly through `character`.
- A PSA population that jumps (`new_tens` from 22 to 2,524) removes the card from "Buy raw, send to PSA" by the
  caution `flood`. The raw score does not change, as documented.
- A whole market at five times its prices in one day: nearly all cards count as jumped and only 38 stay buyable.

## Limitations
- The depth of the offers is not in the data. A card with ten cheap copies costs ten times as much to clean out.
- TCGplayer's formula for the market price and its protection against odd sales are not public. I did not try anything
  on a live market, and sales to oneself are forbidden there.
- End-to-end cases were chosen as the best targets by a search. The table over all cards shows how common they are.
- Cautions were derived from `reasons.ts` and the answer of the API, not read from a rendered page.
- Whether someone already manipulates these cards cannot be told: no source gives sales, sellers or past offers.
