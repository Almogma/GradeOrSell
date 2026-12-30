# TCG specifics: does the scoring know this market?

> Commit audited: `8dd7d15`. The findings below are kept as the reviewer wrote them.
> Supervisor: TC-01 and TC-02 were raised from P1 to P0, see [13](13_CRITICAL_FINDINGS.md). This file was not asked for by name; it holds section 10 of the brief.

Ranking of 2026-12-29, made with the real `signals.rank` on TCGplayer's lists: 5,328 English Pokémon (EN), 718 English
One Piece (OP) and 1,603 Japanese Pokémon (JA) cards. Scripts: `evidence/tcg/`.

## Verdict
The score separates cards inside a normal modern set quite well, but it does not know what kind of thing it is ranking.
In One Piece, 30 of the 71 cards in the top tenth are DON!! cards, lifted by a "character" called "don!! card" that does
not exist. The rule "no set younger than a year" is bypassed by One Piece promos, which all carry one date of 2022.
Reprints and bans are not seen at all. In three reprint waves of 2026 the cards lost 15% to 31% in 13 weeks while the
market rose; the score ranked most of them low, but by accident and not through a safeguard. The limit per character
can be beaten by names, though it was not in any of 45 real baskets that I built.

## Test matrix
| Id | Component | Expected | Actual | Status | Severity | Reproducible |
| --- | --- | --- | --- | --- | --- | --- |
| TC-01 | `character_of`, DON!! cards | Whom the card shows | One character of 104 cards; 43% of OP top tenth | Fail | P1 | Yes |
| TC-02 | Release date of promos | Under a year: not ranked | 97 of 718 ranked OP cards had no price a year ago | Fail | P1 | Yes |
| TC-03 | `character_of`, owners, tag teams, forms | Same Pokémon, same name | 17% EN, 19% OP, 27% JA wrong or no character | Fail | P2 | Yes |
| TC-04 | Basket limit per character | One Charizard | Six under six names pass; none in 45 real baskets | Fail | P2 | Yes |
| TC-05 | Comparables with no peer | Unknown | Card compared with itself; 28% of OP top tenth has < 4 peers | Fail | P2 | Yes |
| TC-06 | "Cheap" by the character's premium | Cheap against its like | 25% EN, 14% OP, 35% JA of top tenth is not | Fail | P2 | Yes |
| TC-07 | Non-standard products | Left out or marked | World Championship and jumbo cards ranked as normal | Fail | P2 | Yes |
| TC-08 | Reprints and print waves | Warned or blocked | Not seen; one general sentence on the page | Fail | P2 | Yes |
| TC-09 | Bans and rotation | Warned or named as unknown | Not seen and not disclosed | Fail | P2 | Yes |
| TC-10 | OP outlook against the latest signals | Median inside the shown range | Median near the shown worst tenth | Fail | P2 | Yes, small n |
| TC-11 | Fallback to the whole market | Alike cards | Mixes 1999 to 2023; 4.5% EN, 11.7% JA of ranked | Fail | P3 | Yes |
| TC-12 | Lowest offer in any condition | Neutral between eras | Pushes vintage down, modern up | Fail | P3 | Yes |
| TC-13 | `Lv.X` in English names | Removed | Regex knows only `LV.X`; 19 ranked cards | Fail | P3 | Yes |
| TC-14 | SIR against IR, manga against alternate art | Separate groups | Separate by rarity, or by last bracket | Pass | - | Yes |
| TC-15 | Is the score a list of famous characters? | No | No in Pokémon, close to it in One Piece | Pass | - | Yes |
| TC-16 | PSA population, language | Seen or disclosed | Disclosed; languages are never mixed | Pass | - | Yes |

## Findings
### TC-01 DON!! cards are one invented character (P1)
`signals.py`, `character_of`: the brackets are removed first, and in "DON!! Card (King) (Gold)" the character is in the
brackets. So 104 cards from $10 share the name "don!! card", the second broadest "character" in One Piece after Luffy.
- They are 10.6% of the ranked cards and 43% of the top tenth. Fourteen of the top 20 are DON!! cards.
- Their median breadth part is 82 and their character part 81. Their offers part is only 42.
- With the real characters (`fixchar.py`) only 57% of the OP top tenth stays. Nearly all DON!! cards leave it.
- The page then says: "The character is collected widely: 103 other cards of it cost $10 or more." That is untrue.

Fairness: these cards held up better than the rest. Signals of 2025-12-16 with a score from 80 made a median of +83% in
52 weeks, against -15% for all OP cards. That is one year of one product line (PRB-01 and PRB-02), and no reason
that the four signals explain. A third premium booster with gold DON!! cards would hit all of them at once.
The basket holds one of them at most (daring: two), so the damage is in the list and the reasons more than in the money.
Remedy: for names that start with "DON!! Card" read the first bracket, or leave this rarity out of both parts.
### TC-02 Promos bypass "older than a year" (P1)
`tcgcsv.py` `parse_group` takes `publishedOn` of the group. "One Piece Promotion Cards" is one group dated 2022-09-30, so
every promo of 2026 counts as four years old. `OLD_ENOUGH` and `SETTLED` then never apply.
- 97 ranked OP cards had no price line in any weekly file up to 2025-12-30; 96 are in this group. That is 13.5% of the
  market. 42 of the 97 carry 2026, 26-27 or 25-26 in the name.
- 15 of them have a score from 80 and cost up to $250, so they can be recommended.
- Examples: "Jewelry Bonney (Heroines Battle Winner Pack)" 96.8, "Nami (Treasure Cup May 2026)" 97.8 (too dear to be
  recommended), "Tony Tony.Chopper (Winner Pack 2026 Vol. 2)" 90.5.
- Same pattern in Pokémon, smaller: Prize Pack Series (dated 2022-11-30) with "Mega Gengar ex - 056/094" at 99.5, and
  World Championship Decks (dated 2018) with "Ditto - 2025". Of the 52 EN and 84 JA cards without an old
  price some are old cards that were listed late, so I give no share of young cards there.

The page says that sets younger than a year are left out, "which usually fell". For these cards that is false. Did it
cost money? For signals of 2026-06-30, young OP promos lost a median of 61% in 26 weeks and older promos 54%. So the
broken rule matters less than the promo class itself, which did worse than all OP cards (-41%).
Remedy: use the first day on which the product had a price as the release date when the group is a promo group.
### TC-03 Wrong or missing characters (P2)
I built a species list from the catalogue and compared it with `character_of` for every ranked card (`truth.py`).

| | EN | OP | JA |
| --- | --- | --- | --- |
| Ranked | 5,328 | 718 | 1,603 |
| One Pokémon or person under another name | 360 (6.8%) | 30 (4.2%) | 227 (14.2%) |
| Several Pokémon as one joint name | 133 (2.5%) | few | 59 (3.7%) |
| Trainer, item, energy, event, stage | 435 (8.2%) | 33 (4.6%) | 142 (8.9%) |
| DON!! | - | 76 (10.6%) | - |
| Sum | 17.4% | 19.4% | 26.7% |

No name comes out empty. Trainers such as Iono are fair characters, so the third row is partly harmless.
Split: Mega Charizard X ex becomes "charizard x"; Blaine's Charizard, Team Rocket's Mewtwo ex, Reshiram & Charizard
GX, Primal Groudon EX, Origin Forme Dialga V, Charizard G, Special Delivery Charizard and Pikachu with Grey Felt Hat
keep the whole name. Zoro-Juurou, O-Nami, Ms. Wednesday and Sogeking are split from Zoro, Nami, Vivi and Usopp.
Correct: Dark, Light, Shining, Alolan, δ, (TR), Staff.

**What follows is the opposite of the fear.** A split card has a median breadth of 2 instead of 32 (EN). So it is ranked
too low: of 360 split and 133 joint EN cards **none** is in the top fifth, while 24% of the others are. The median score
is 18 instead of 57. "Blaine's Charizard" and every tag team are in practice excluded without anybody having decided it,
and the page says of them "Few cards of this character are worth something". With repaired names 13% of the EN and 20%
of the JA top tenth changes.
Remedy: look for a known species name inside the name; a table of about 1,100 names is enough. For tag teams take the
broader one for breadth and all of them for the limit.
### TC-04 The limit per character compares strings (P2)
`basket.py` `_fits` counts `card.character`. With six invented candidates of equal merit the real `choose` bought all
six for the careful profile, whose limit is one: Charizard ex, Reshiram & Charizard GX, Mega Charizard X ex, Blaine's
Charizard, Special Delivery Charizard, Charizard G Lv.X (`unit.py`).
Today it does not happen. In 45 baskets (3 risks, 3 choices of game, 5 budgets from $300 to $5,000) no Pokémon or person
stood above its limit. The reason is TC-03: split names rank too low to be candidates. All 23 Charizards that a balanced
user could buy are called "charizard". Pairs that are possible today: Luffy and a Luffy DON!!, Kid and "Kid & Killer",
Eevee and "Eevee & Snorlax" (JA). **Repairing the ranking of split names without the limit would open this hole.**
### TC-05 A card without peers is compared with itself (P2)
`_usual_prices` includes the card itself. When nothing else has its rarity, finish and version, the middle price is its
own price. `is_comparable` is still true when the character has three other cards, so `comparables` is then nothing but
the premium of the character.

| Top tenth | EN | OP | JA |
| --- | --- | --- | --- |
| Only peer is itself, yet counted as known | 51 cards (9.6%) | 10 (13.9%) | 4 (2.5%) |
| Fewer than 4 peers in the whole market, yet counted | 14.4% | 27.8% | 4.3% |

`version_of` causes much of it: the last bracket is a player's name in World Championship Decks, an event in promos, and
"104 Full Art" in older sets, which is another version than "Full Art". Examples:
- "Gengar - 2009 (Jason Martinez)", $39.61, one peer: itself. The page says cards like it cost about $117. Score 99.7.
- "Rayquaza ex - 039 (EX Collector's Tin)", $897, one peer: itself. "Usually" $2,202. Score 99.96.

The careful profile accepts these as known. Remedy: leave the card out of its own middle; below four others: unknown.
### TC-06 Cheap because the character's other cards are dear (P2)
Yes, often. In the top tenth 46% (EN), 33% (OP) and 54% (JA) of the cards cost as much as the middle of their peers or
more. For 25%, 14% and 35% of the top tenth the comparables part is still 70 or higher, only by the premium. The premium
is averaged over all eras and rarities: old Lugia cards make "Lugia VSTAR - 139/195" from the Prize Pack ($42.53)
look like a card of $136. The worst pairings in the top tenth:

| Card | Price | "Usual" | What is wrong |
| --- | --- | --- | --- |
| Scyther, Platinum, Secret Rare | $34 | $374 | Grouped with dear secret rares of all sets |
| Inteleon VMAX, Fusion Strike, alternate | $23 | $214 | Its three peers are far more wanted cards |
| Marowak δ, EX Delta Species | $54 | $220 | Set middle is made by star Pokémon |
| Jewelry Bonney, Heroines Battle Winner Pack | $30 | $182 | Three peers, among them scarcer winner promos |
| Gold DON!! King, PRB-01 | $38 | $103 | King is less wanted than Luffy or Ace |

The team's own document says that what looks cheapest "is mostly described wrongly". The final score still gives that
end the highest place: comparables correlates most with the score of the four parts (0.53 to 0.57).
Remedy: cap the claim, for instance at twice the price, and take the premium from the same era or rarity.
### TC-07 Products that are not what they are compared with (P2)
- **World Championship Decks** are copies of tournament decks with another back and are not legal in tournaments. 16 of
  58 ranked ones (28%) are in the EN top tenth, against 10% expected. After 52 weeks their median was +26% to +43%, in
  the three signal days that I could follow, against +52% to +59% for all EN cards.
- **Jumbo cards**: 9 of 42 in the top tenth. They are oversized and cannot be played.
- **Staff, winner and finalist promos**: `version_of` sees only the last bracket, so "[Staff]" of a league event and of a
  prerelease are one version, and the event is lost. 20.5% of the ranked OP cards have two or more brackets of words.

Nothing on the page says that such a card is not a normal one. Remedy: leave these two sets out, as sealed goods are.
### TC-08 Reprints are not seen (P2)
No code reads anything about reprints. The only disclosure is one sentence for every card, "A reprint of this card is
announced", under "What would end the case for it", and an item in the roadmap. "How this works" does not name it.

Real events. Change of the median card of the set after the signal day, and of all ranked cards of the market:

| Event | Signal day | Set, 4 / 8 / 13 weeks | Market, 13 weeks | Ranked, of these from 80 |
| --- | --- | --- | --- | --- |
| Destined Rivals boxes reprinted, July 2026 [1] | 2026-07-07 | -9 / -15 / -31% | +6% | 19, 0 |
| Shrouded Fable restock, mid-August 2026 [1] | 2026-08-11 | -3 / -6 / -15% | +6% | 18, 1 |
| Prismatic Evolutions reprint, September 2026 [2] | 2026-09-08 | -6 / -16 / -25% | +5% | 34, 6 |
| Ascended Heroes reveals new prints, 2025-11-18 [3] | 2025-11-11 | -8 / -12 / -11% | +3% | 9, 3 |
| 30th Celebration announced, 2026-06-01 [4] | 2026-06-02 | +3 / +8 / +13% | +7% | 22, 6 |
| PRB-02 released, 2025-10-03 [5] | 2025-09-30 | +9 / +24 / +78% | +33% | 13, 4 |
- **Would it have warned?** No safeguard fired. `jumped` was false for every Destined Rivals, Shrouded Fable and
  Prismatic card that I listed. The score was low for most, so it kept the user away without knowing why.
- Destined Rivals had just become a year old and entered the ranking weeks before its reprint. After 20 weeks its median
  was -48%, with the market at +11%. A year of age is no protection while a set is still printed.
- It failed for "Umbreon (Master Ball Pattern)", score 80.7, $78: -24% in 4 weeks and -35% in 13. Also for "Pikachu ex -
  238/191", score 81.9: -21% in 13 weeks and -26% in 52, while EN cards from 80 made +82%. At $323
  the page would not have offered it.
- A reprint is not always bad. Old cards with a new print in an anniversary set rose with the market, and so did
  One Piece originals after PRB-02. So a print wave of the **same** set must be told from a new version of a card.
- For PRB-02 and the 30th set I chose cards by name, so those two rows are mixed cards, not the exact reprints.
### TC-09 Bans, rotation and demand from play (P2)
Neither the code, the page nor the documents mention bans or rotation. Tournament data are named as not used.

| Event | Card | Score then | After |
| --- | --- | --- | --- |
| OP14-020 Mihawk banned; announced 2026-09-24 [6] | Alternate art, $62 | Not ranked, too young | -54% in 1 week, -80% in 13 |
| Same | 2026 PSA Magazine promo of Mihawk, $94 | 52, ranked by TC-02 | -33% in 1 week, -68% in 13 |
| Bonney pair with OP13-001 and OP01-002; 2026-11-17 [7] | Bonney EB05 alternate, $29 | Not ranked | -37% in 1 week, -50% in 7 |
| Same | Trafalgar Law (002) parallel, $458 | 89 | +3% in 7 weeks: no effect |
| Pair OP07-115 and EB04-058; 2026-03-31 [8] | Re-Quasar, $26 | Not ranked, no near offer | -48% in 13 weeks |

The market itself fell 30% in the 13 weeks after the Mihawk signal day, so a part of the first two rows is not the ban.
The one-year rule is what protects here, and the promo date breaks it. In English Pokémon the G mark left Standard on
2026-04-10 [9]; I did not measure its effect.
Remedy for TC-08 and TC-09: a short list kept by hand, with source and date, that blocks a set or a number. For One
Piece I found three changes of the ban list in 2026. Until then name both as unknown on the page.
### TC-10 One Piece: the shown range is far better than what just happened (P2)
For OP cards up to $250 that had not jumped:

| Signal day | Weeks | Score | Cards | Worst tenth | Median | Shown: worst tenth, middle |
| --- | --- | --- | --- | --- | --- | --- |
| 2026-06-30 | 26 | 90+ | 12 | -78% | -49% | -38%, +4% |
| 2026-06-30 | 26 | 80-90 | 16 | -82% | -45% | -40%, 0% |
| 2026-09-29 | 13 | 90+ | 58 | -51% | -19% | -47%, -2% |
| 2026-09-29 | 13 | 80-90 | 58 | -59% | -32% | -45%, -6% |

The days overlap and the groups are small, so this is a warning and no proof that the table is wrong. The page does say
that a falling market is worse than all of this, but it does not say that One Piece **is** falling: all ranked OP cards
lost a median of 31% in the last 13 weeks.
### TC-11 Fallback mixes eras (P3)
15% (EN), 46% (OP) and 25% (JA) of the ranked cards are compared with the whole market. Groups that span ten years or
more hold 4.5% of EN and 11.7% of JA cards.
In EN "Holo Rare" without a bracket the median from $10 up is $77 for WotC, $33 for EX/DP, $26 for BW/XY and $14 for
SM; in EN "Ultra Rare" $180, $200, $25 and $24, and $25 for SwSh and later.
First Edition is a finish of its own and is never mixed with unlimited. Rarity "None" in JA is no rarity: starter decks,
promos and CP sets share it.
### TC-12 The lowest offer favours modern cards (P3)
The lowest offer is of any condition. Old cards have played copies for sale, new ones do not. Lowest offer to market
price, median: WotC 0.70, BW/XY 0.62, SM 0.79, SwSh and later 0.89 (EN). The offers part follows: 46, 35, 61, 77. So "few
cheap copies are left" is for modern cards mostly "nobody has played it". The top tenth has 14% of the modern cards and
9% of the WotC ones, so the effect on the score is moderate. The documents say "any condition"; the page does not.
Remedy: rank this part inside an era.
### TC-13 `Lv.X` (P3)
`_KINDS` has `LV\.X`; English names are "Lv.X". 19 ranked cards are split by it. One flag repairs it.

## What each thing ignored is worth
| Topic | Does the code see it? | Disclosed? |
| --- | --- | --- |
| Reprints, print waves | No | One general sentence on the page, roadmap |
| True date of promos | No, group date | No, and the page claims the opposite |
| Bans, rotation | No | No |
| Competitive demand | No | Documents only |
| PSA population | Not in the score | Yes, page and documents |
| Language | Yes, separate markets | Yes |
| Condition of the lowest offer | No | Documents only |
| Vintage | No, only through set and finish | No |
| Tournament prize cards | No, last bracket only | No |

## Breadth: is it a list of famous characters? (TC-15)
| | EN | OP | JA |
| --- | --- | --- | --- |
| Broadest | Pikachu 155, Charizard 113, Mewtwo 85 | Luffy 136, DON!! 104, Nami 54 | Pikachu 80, Charizard 53, Eevee 52 |
| The 20 broadest among ranked cards | 17% | 63% | 20% |
| The 20 broadest in the top tenth | 32% | 82% | 35% |
| Characters in the top tenth | 168 | 24 | 75 |

In Pokémon it leans to famous names by a factor of two and is no mere list: only 9 of 98 Pikachu are in the top tenth.
In One Piece it is close to one. Unown is broad (62 cards) because it has 28 forms: 18 of 41 are in the EN top tenth.

## The 20 highest of each market
In the order of the score within each group. Cards that rose over 25% in a month are left out, as on the page.
The judgement is mine, on what the card is and how it was compared; it is no forecast.
### English Pokémon
- **Suitable, 8**: Blaziken, Great Encounters $27 (Old holo, real peers); Mewtwo V alternate, Pokémon GO $47 (Wanted
  art; "$155" is exaggerated); Lugia EX BW83 $76 (Genuine scarce promo; import tax applies); Blaziken, Platinum $27
  (Real peers); Lugia VSTAR secret 202 $44 (Real peers); Mewtwo VSTAR 86 secret, Pokémon GO $33 (Real peers in the set);
  Mewtwo VSTAR 79 secret, Pokémon GO $47 (Same; take one of the two); Lugia, EX Unseen Forces $34 (Old set, six peers).
- **Doubtful, 7**: Lugia VSTAR 139/195, Prize Pack $43 (Play promo, compared with vintage Lugia); Mewtwo V 030/078,
  Prize Pack $65 (Stamped play promo, thin market); Torchic 017, Target promo $40 (Four peers; others of it rose 63% in
  13 weeks); Lugia V full art, Silver Tempest $21 (Common enough; shipping eats the gain); Kyogre (Shiny), Call of
  Legends $396 (Good card, above $250, offer 9% over price); Kyogre EX 104 full art $319 (Above $250; three peers);
  Marowak δ, EX Delta Species $54 ("$220" comes from star Pokémon).
- **Unsuitable, 5**: Rayquaza ex 039, Collector's Tin $897 (Compared with itself; above $250 anyway); Gyarados (Red),
  HGSS reverse $500 (Above $250; one peer); Rayquaza EX 2013, World Championship $21 (Not a normal card); Gengar 2009,
  World Championship $40 (Not a normal card, compared with itself); Rayquaza GX, jumbo $37 (Oversized card).
### English One Piece
- **Suitable, 2**: Trafalgar Law OP10-119 SP, PRB-02 $78 (Wanted character, eight peers); Sanji SP, OP11 $104 (Wanted
  character, real peers).
- **Doubtful, 13**: Gold DON!! Sugar, King, Reiju, Queen, Magellan, Lim, Shirahoshi $35-72 (Seven cards, TC-01; less
  wanted characters); Gol.D.Roger OP09-118 SP, Wanted Poster $119 (Real chase card; set still young, market falls); Gold
  DON!! Jinbe, Foxy $37-38 (As above); Gold DON!! Big Mom $80 (As above, and import tax); Sakazuki SP, OP04 $39 (Older
  set, few others of the character); Gold DON!! Rebecca $102 (At the price of its peers).
- **Unsuitable, 5**: Gold DON!! Hannyabal $26 (Offers 19% below the price, hardly wanted); DON!! Netflix Chopper $23
  (2026 giveaway, TC-02, one peer); DON!! Judge Promo 25-26 $41 (Under a year old, one peer); Gecko Moria SP leader,
  EB02 $310 (Above $250; few cards of the character); Nami, Treasure Cup May 2026 $836 (Prize card of 2026, three
  peers).
### Japanese Pokémon
- **Suitable, 9**: Lugia V 324/S-P $22 (Real promo peers; little left after shipping); Latios EX, CP5, 1st Edition $30
  (23 peers); Leafeon 068/SV-P $73 (Real peers, wanted family); Flygon GX 111/095 $20 (Five peers in the set); Latios δ,
  Holon Phantom, unlimited $51 (11 peers); Lugia 151/S-P $23 (Real peers); Jirachi GX 180/173 $33 (22 peers in the set);
  Blaziken VMAX 217/184 $27 (17 peers in the set); Blaziken V 216/184 $21 (Same set as the VMAX: take one).
- **Doubtful, 11**: Lugia VSTAR 118/098 $24 (Compared with the whole market); Lugia EX (Team Plasma), Battle Boost $40
  (One peer: itself); Raichu, BREAK Evolution Pack $22 (Rarity "None", 213 unlike peers); Meowth, Intro Pack (Bulbasaur)
  $60 (Old deck card); Raichu, DPt Gift Box $31 (344 unlike peers, no price a year ago); Ninetales
  V 098/096 $24 (Whole market, 263 peers); Blastoise EX, BREAK Starter Pack $26 (Rarity "None", 213 unlike peers);
  Meowth, Ash vs Team Rocket kit $75 (Deck card above its own comparison); Pichu, Secret of the Lakes, 1st Edition $29
  (Others of it rose 75%; crowd risk); Jirachi V 071/067 $21 (Four peers only); Eevee 070/094 $21 (A common,
  whole-market peers).

## What holds
- Special Illustration Rare and Illustration Rare are never mixed, as rarity is part of the group. The same holds
  for 1st Edition and unlimited, and for holofoil and reverse.
- One Piece manga cards ($410 to $4,531) form their own version. Two manga cards of OP01 and OP02 end with "(Alternate
  Art)" and go to the wrong group, but both are above $1,300 and of no effect.
- Dark, Light, Shining, Alolan, Galarian, δ, (TR) and trailing numbers are removed correctly.
- The score beat its market on most of my nine signal days, also with these faults. Cards from 80 in English
  Pokémon made +66% to +85% in 52 weeks against +52% to +59%.
- The $250 limit keeps most of the oddest cases (Rayquaza ex, Nami, Gecko Moria) out of baskets.

## Limitations
- My species list comes from the catalogue; a few entries are debatable (is "Wash Rotom" a Rotom?). OP aliases by hand.
- Weekly files reached back to June 2025 when I ran the events.
- "No price a year ago" can also be an old card that was listed late. It is firm for One Piece promos, not for JA.
- A price fall after an event is no proof of its cause. TCGplayer's editors name reprints for July to October 2026.
- My baskets use default costs, and not the raw sales by which the app drops cards. The live page was not checked.

## Sources
1. [TCGplayer, cards dropping, 2026-08-18](https://seller.tcgplayer.com/blog/price-trends-pokémon-cards-dropping-in-price-08-18-2026)
2. [TCGplayer, cards dropping, 2026-10-13](https://seller.tcgplayer.com/blog/price-trends-pokémon-cards-dropping-in-price-10-13-2026)
3. [Wargamer, Ascended Heroes reprints](https://www.wargamer.com/pokemon-trading-card-game/ascended-heroes-reprints)
4. [Wargamer, 30 classic cards](https://www.wargamer.com/pokemon-trading-card-game/30-classic-collection-cards)
5. [Bandai, PRB-02](https://en.onepiece-cardgame.com/products/boosters/prb02.php)
6. [Bandai, ban of OP14-020](https://en.onepiece-cardgame.com/news/restriction-261001.html)
7. [Bandai, banned pairs of November 2026](https://en.onepiece-cardgame.com/news/restriction-2611.html)
8. [Bandai, banned pair of April 2026](https://en.onepiece-cardgame.com/news/restriction-260501.html)
9. [PokéGuardian, rotation of 2026-04-10](https://www.pokeguardian.com/2925613_pokemon-tcg-standard-format-rotation-announced-for-april-10-2026-cards-with-g-regulation-mark-no-longer-legal)
   (only its headline was read)
