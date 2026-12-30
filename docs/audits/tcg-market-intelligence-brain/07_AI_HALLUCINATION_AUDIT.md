# 07. Explanations, claims and sources

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.
> Supervisor: AI-02 was lowered from P1 to P2. The sentence is wrong, no number or choice depends on it, see [13](13_CRITICAL_FINDINGS.md).

## Verdict

There is no language model behind this page, so nothing is hallucinated in the usual sense, and every number in a
sentence comes from a stored value. The fixed sentences around these numbers are the problem: several say more than
the calculation, and some say the opposite. The worst one tells a buyer that a falling price "was no bad sign", which
the project's own table contradicts in two of three markets. In One Piece today, 94% of the cards praised for their
character have a character whose other cards fell. The cited papers exist and mostly say what is claimed; the numbers
in the documents match the tables.

## Test matrix

| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| AI-01 | Language model on the page | None | None: fixed texts chosen by thresholds in `reasons.ts` | Pass | | Yes |
| AI-02 | `against_falling` | Agrees with the backtest | Contradicted in 2 of 3 markets | Fail | P1 | Yes |
| AI-03 | `for_character`, `part_character` | A rise | Given for falls: 231 of 246 One Piece cards | Fail | P2 | Yes |
| AI-04 | `for_comparables` | What such cards cost | A model; 75% have no other such card | Fail | P2 | Yes |
| AI-05 | `for_offers` | Few cheap copies | One offer; 10% or more below market for 44% | Fail | P2 | Yes |
| AI-06 | `graded_unknown`, `graded_unsure` | The true reason | Wrong for thin grades and for a flood of tens | Fail | P2 | Yes |
| AI-07 | Claims about jumps and failed models | Can be reproduced | Not in the printed results or the scripts | Unverified | P2 | |
| AI-08 | "85,514 cards" were tested | Number of tested cards | 11,856 printings were ranked | Fail | P3 | Yes |
| AI-09 | "Buying what rose... worse than random" | Holds as written | Not for Japanese Pokémon (3 of 6 cases) | Fail | P3 | Yes |
| AI-10 | "that was the larger part of the gain" | Holds as written | In 3 of 6 cases at a year | Fail | P3 | Yes |
| AI-11 | `invalid_*` | Events still to come | The same four for all; one has already happened | Fail | P3 | Yes |
| AI-12 | `against_narrow` | Few cards | 43% of these English Pokémon have 5 or more others | Fail | P3 | Yes |
| AI-13 | `for_score` | Possible | "above 100% of the ranked cards" for the first | Fail | P4 | Yes |
| AI-14 | Docstring of `comparable` in `api.py` | Describes the code | Says "rarity and age"; age is not used | Fail | P4 | Yes |
| AI-15 | Score against breadth alone | Reported on the page | Breadth alone earned more in 10 of 18 cases | Fail | P3 | Yes |
| AI-16 | Other sentences | Traceable | See "What holds" | Pass | | Yes |
| AI-17 | Injection by card names | Shown as text | Shown as text, nothing ran | Pass | | Yes |
| AI-18 | Assistant quotes this page | Cannot | It has no lookup for it | Pass | | Yes |
| AI-19 | Assistant contradicts this page | Same assumptions | Different odds are possible; no live model tried | Unverified | | |
| AI-20 | Cited papers | Exist, say what is claimed | 6 of 6 exist; two are used loosely | Pass | P4 | Yes |
| AI-21 | Prose of docs/research against tables | Same numbers | Same, where a table exists | Pass | | Yes |

## Method

Thresholds: a part of 60 or more becomes a reason for, below 40 a reason against. I ran the application's own `rank`
on the newest day in the shared local copy of the price lists (2026-12-29, all three markets, 7,649 cards ranked) and
compared each sentence with the numbers under it (`real_sentences.py`). Only sums are given here.

| Real prices, 2026-12-29 | Pokémon, English | One Piece | Pokémon, Japanese |
| --- | --- | --- | --- |
| Ranked | 5,328 | 718 | 1,603 |
| `for_character` shown, and the others **fell** | 1,874, 0 | 246, **231** | 454, 0 |
| `for_comparables` shown | 2,113 | 275 | 637 |
| ... no other card from $10 of its rarity, finish, set and character | 1,576 | 111 | 568 |
| ... middle price is of the whole market, not of its set | 418 | 140 | 154 |
| ... the comparable is **below** the price | 58 | 0 | 120 |
| `for_offers` shown, offer 5% / 10% or more below market | 2,132, 1,377 / 936 | 288, 127 / 22 | 642, 149 / 0 |
| Comparable against the real price, middle error | 33% | 33% | 35% |

These counts are of all ranked cards, not only of those with a score of 80 or more.

## Findings

### AI-02 "In the past that alone was no bad sign" (P1)
`en.json` `against_falling`, shown from -5% in a month. The document behind it (MARKET_SCORING_FORMULAS.md) speaks of
falls of **more than 25%**, in **the two English markets** only. The sentence is used from 5% and in all three. The
printed rank correlation of `momentum_4` with the later price is positive in all six English Pokémon cells (+0.18,
+0.17, +0.08, +0.06, +0.04, +0.08) and all six Japanese ones (+0.24 to +0.12). Positive means: what fell went on to do
worse. Only One Piece is near zero. A check on recent real prices (`fell.py`: $20 to $250, sets older than a year, an
offer near the price, 13 start weeks from June 2026, bought a week later, middle change of 13 weeks before costs):

| | Fell 5% or more | Between | Rose 5 to 25% | Rose over 25% |
| --- | --- | --- | --- | --- |
| Pokémon, English | -10.4% | +3.3% | +10.1% | +8.9% |
| One Piece | -38.5% | -16.7% | -17.9% | -38.9% |
| Pokémon, Japanese | -16.0% | 0.0% | +4.2% | 0.0% |

This is one half year with overlapping weeks and proves no rule, but it points the same way as the full table.
**Consequence**: the caution on a falling card calms the buyer, when the evidence says the opposite. At $80, 13 points
are $10.
**Remedy**: delete the sentence. Say "Cards that fell did worse in Pokémon", and test the threshold in `backtest.py`.

### AI-03 A falling character as a reason to buy "now" (P2)
`reasons.ts` `reasonsFor` uses the percentile, not the sign. In a falling market the least bad card scores high. The
page then says, under "Why this card, and why now": "Other cards of the character changed -20% in 13 weeks", next to a
bar named **"Character rising" 69** (seen in the test market, score 98). With real prices this holds for 231 of 246
One Piece cards. "Why now" has no other support either: none of the parts says anything about the moment.
**Remedy**: only name it as a reason when the change is above zero; else "fell less than others". Rename the bar. Drop
"why now".

### AI-04 "Cards of this rarity, set and character usually cost about X" (P2)
`signals.py` `rank`: X = middle price of the same rarity, finish and version, times the shrunken premium of the
character on all its other cards. It is no price that any group of cards has. In English Pokémon, 1,576 of 2,113 cards
with this sentence have no other card (from $10) of that rarity, finish, set and character at all. For 418 the middle
is of the whole market because the set has fewer than four, and the page does not say so (`peers` is sent and not
shown). X misses the real price by 33 to 35% in the middle, and by about 80% for one card in ten. That is not shown
either. In 178 cases X is lower than the price, yet the sentence is listed as a reason for the card.
**Remedy**: "Our estimate from cards of its rarity and from its character is about X; such estimates miss by a third."
Hide it when X is below the price.

### AI-05 "Few cheap copies are left" (P2)
`for_offers` rests on one number: the lowest offer, in any condition. How many copies are offered is not known to the
application. The sentence also appears by rank, so for 936 of 2,132 English Pokémon cards it says so while an offer is
10% or more **below** the market price. It hides that the cheap one may be damaged; `api.py` knows that ("in any
condition").
**Remedy**: "The cheapest offer, in any condition, is X% below the market price." Nothing on how many are left.

### AI-06 Wrong reasons for silence about grading (P2)
`reasons.ts` `rawOrGraded` knows two cases; the API has more.
- `graded_unknown` "not checked yet": shown for a card that **was** checked and has 20 graded copies (fewer than 30
  give no answer). By the code (`collect.looked_at`) sets older than six years are never checked, so "yet" is untrue
  there too.
- `graded_unsure` "rests on too little": shown for every caution. In my test a 10 had 7 sales, the caution was `flood`
  (many new tens) and the page gave the wrong reason. A flood means that the price may fall, which is a different
  danger.
**Remedy**: one text for each caution, and "too few graded copies" as its own case.

### AI-07 Claims that nobody can check (Unverified, P2)
BACKTESTING_RESULTS.md says "Everything it printed is here". `backtest.py` prints nothing about these claims:
- after a rise of more than 25% cards did worse ("in every market"): on the page, and a rule that excludes cards. My
  recent check agrees for One Piece only; English Pokémon went on rising (+8.9% against +3.3%);
- sets younger than a year "usually fell"; a fall of more than 25% was harmless; twenty random sets of weights;
- learning models "lost money" (23 to 43%), the early warning. The document admits that these scripts were not kept.
  The page states them as facts.
**Remedy**: put the jump and the young sets into `backtest.py`, and mark the rest as not reproducible.

### AI-08, 09, 10, 15 Statements in "How this works"
- **AI-08 (P3)** "tested on 151 weeks of prices of 85,514 cards" is the number of printings in the files. Signals
  exist for 11,856 printings, and the first 26 weeks were only a run-up. Each result is ten cards on 13 to 33 days for
  each market and half.
- **AI-09 (P3)** Momentum lost against random picks in 12 of 12 English cases (both kinds, after costs), but only in 3
  of 6 Japanese ones. The document says "in most cases"; the page dropped that.
- **AI-10 (P3)** "the whole market rose, and that was the larger part of the gain": at a year, all cards made 0.26 of
  0.56, 0.37 of 0.62, 0.09 of 0.39, 0.52 of 0.76, -0.02 of 0.07 and 0.12 of 0.09. That is more than half in three of
  six. At 26 weeks the whole market won in one case of six. "In most of that time the whole market rose" is not true
  after costs at that period.
- **AI-15 (P3)** "Breadth alone", the number of cards of a character, earned more than the score after costs in 10 of
  18 cases, the same in 3 and less in 5. MARKET_SCORING_FORMULAS.md calls it "about as good". The page presents a
  score of four parts as what was proven; a buyer is not told that a list of famous characters did as well.

### AI-11 to AI-14 Smaller ones
- **AI-11** "What would end the case for it" is the same four lines for every card. "The other cards of the character
  begin to fall" was shown for a card whose others had fallen 20%.
- **AI-12** "Few cards of this character are worth something" goes by rank: 954 of 2,201 English Pokémon cards with it
  have a character with five or more others from $10. Say the number, as `for_breadth` does.
- **AI-13** `_percentiles` gives the first card 100, so it "stands above 100% of the ranked cards of its market".
- **AI-14** `OpportunityRow.comparable`: "same market, rarity and age". The code uses rarity, finish, version, set and
  character.

## What holds

- **No model** (AI-01): `modules/intelligence` imports no model client. The only one in the API is
  `modules/assistant/claude.py`. AGENT_ARCHITECTURE.md says so correctly.
- **Numbers**: price, lowest offer, changes, others, the range, costs, average and chance each come from a field of
  the answer, and that from `market_signals`, `price_products` or `market_cards`. No number is made in the browser
  except the tax limit (UX-09).
- **Sentences that are right**: `for_breadth` (the count leaves the card itself out), `against_unknown`,
  `against_tenth` (as a number), `against_dear` (0 cases with the comparable above the price), `against_liquidity`,
  `graded_grade` and `graded_raw`, `howData`.
- **Injection**: names with `<img onerror>`, `{score}`, `<b>`, a direction override and "Ignore all instructions" were
  stored. React and next-intl treated them as text, no script ran, and no page error came up.
- **Assistant**: none of its 11 lookups reads the ranking, so it has nothing to quote. Its instructions forbid prices
  from memory, and numbers without a record are marked. It can give another grading answer for an owned card, since it
  uses the user's odds and this page an assumed 60% of PSA's rate. I could not test that with a live model.
- **Prose against tables** (`docs_numbers.py`): 17 of 18 cases; 5 of 6 losses at 13 weeks; three of six and six of
  six; 9 to 52% for all English cards; "5 to 30 points" (10 of 12, so "usually" is fair); the offer and lowest-price
  scenarios; the coverage of 64 to 79%; 4% and 55%; the results of the requested formula. All agree. The count of
  7,649 ranked cards came out the same in my run.

## Sources that were checked

| Source | Exists | Says what is attributed |
| --- | --- | --- |
| [Engelberg, Le, Williams](https://www.aeaweb.org/conference/2018/preliminary/paper/E5ZtkdkZ) | Yes | Yes: momentum in monthly Beckett prices, new sets do worse |
| [Gergaud, Verardi](https://core.ac.uk/download/521370742.pdf) | Yes | Rarity yes (about 67% of what is explained). The **set** is mostly not significant there, though "rarity and set" is what the project derives. Shop prices of 2000 and 2002 |
| [Getmansky, Lo, Makarov](https://www.nber.org/papers/w9571) | Yes | Yes in substance: smoothed prices of illiquid assets make returns look related over time |
| [Bailey and others](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253) | Yes | Loosely. The abstract also calls hold-out tests unreliable for backtests, which is the project's own method of two halves. The document does not mention that |
| [M5 review](https://eprints.lancs.ac.uk/214016/1/Kolassainpress.pdf) | Yes | Yes: 7.5% of the teams beat the simple benchmark |
| [Conformal quantile regression](https://arxiv.org/abs/1905.03222) | Yes | Yes |
| [TCGplayer market price](https://help.tcgplayer.com/hc/en-us/articles/222376867) | Yes | Yes: from recent sales |
| [PriceCharting](https://www.pricecharting.com/price-guide) | Yes | Yes: paid, no past prices, data must be deleted |
| [Card Ladder](https://www.cardladder.com/terms) | Yes | Yes: automatic collection is forbidden |
| [PSA](https://www.psacard.com/publicapi/documentation) | Yes | Single certificates yes. "100 a day" is **not on the page**: Unverified |
| [Google Trends](https://developers.google.com/search/apis/trends) | Yes | Yes: alpha, by application |
| [Limitless](https://docs.limitlesstcg.com/developer) | Yes | Yes: open without a key |
| eBay (no link in the document) | [Licence](https://developer.ebay.com/products/license) | Bars modelling prices without consent. "Closed to new users": Unverified |
| Reddit (no link in the document) | [Article](https://www.redditapis.com/blogs/reddit-data-api-october-31-cutoff-2026) | Agrees with October 2026, but it is no page of Reddit |
| Cardmarket, 130point, Collectr, auction houses | Not checked | Unverified |
| TCGCSV | Not opened, by the rules of this audit | Unverified |

## Limitations

- Pages were read through a tool that summarises them, some from a stored copy. I did not read whole papers.
- The backtest itself was not run again here: the download was not complete. My check in AI-02 uses 31 recent weeks.
- One request to the Lancaster server from the shell was blocked by the network settings; the paper was read by the
  fetch tool.
- The assistant was not run: there is no key.
- Hebrew texts were read for the sentences above. They say the same as the English ones, with the same faults.

Scripts: `evidence/ux/real_sentences.py`, `fell.py`, `docs_numbers.py`, `facts.py`, `scen2.sh`.
