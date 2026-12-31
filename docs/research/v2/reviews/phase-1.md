# Retest of phase 1: which card is it?

Retest of [02](../02_CANONICAL_CARD_IDENTITY.md) at commit `69f440f`, on 2026-12-31, by the auditor who found the defects. The
author of the repair took no part. It is no external validation: both are models of the same family.

**Verdict: not passed yet.** The ranking itself is right now, and both critical findings are gone from it. Three things are
missing, and all are small: two tests and the persons on Pokémon's trainer cards.

| Finding | Verdict | Why |
| --- | --- | --- |
| TC-01 | validated | No DON!! card counts for "DON!! card". Of the top 20 in One Piece one is left, Sugar, by the cards of Sugar |
| TC-02 | not yet | Right on the real market, but nothing guards it: R1-01 |
| TC-03 | partly | Pokémon and One Piece characters are right. Persons on trainer cards are not: R1-03 |
| TC-04 | not yet | The limit works for a pair, but no test holds it (R1-02), and R1-03 passes it |
| TC-07 | validated | No deck copy and no jumbo card is ranked. Both golden cards are left out |
| TC-13 | validated | `Lv.X` in both spellings gives the species |

## What was done
**The real market again.** The lists of 2026-12-29, once through `rank` with inputs read separately, and once through
`ranking.py` with its own queries. Both gave the same number of cards.

| Market | Ranked | First price under a year ago | Deck copies, jumbo |
| --- | ---: | ---: | ---: |
| One Piece, English | 617 | 0 (before: 106) | 0 |
| Pokémon, English | 5,137 | 0 | 0 |
| Pokémon, Japanese | 1,191 | 0 | 0 |

[02](../02_CANONICAL_CARD_IDENTITY.md) says 621 for One Piece. The four cards of difference were not looked into.

**New names.** 210 printings from $20, drawn with another seed (904417) and none of them among the author's 220. Judged by the
auditor, who saw the answer of the rules beside each name, so this is weaker than a blind check.

| Market | Judged | Right | Wrong |
| --- | ---: | ---: | --- |
| One Piece, English | 70 | 70 | |
| Pokémon, English | 70 | 70 | |
| Pokémon, Japanese | 70 | 66 | Crasher Wake's Fervor, Giovanni's Charisma, Erika's Invitation, Fossil Excavation |

Then every name that the rules give to a card from $10 was read once: about 210 in One Piece, and all of Pokémon that are
no species.

**Planted faults.** Ten changes that undo a part of the repair, each against the tests of identity, golden cards, signals and
the page. Six were noticed. Of the four others, one changes nothing (`Lv.X`: the list of species finds the name anyway), and
three are R1-01 and R1-02.

## Findings
### R1-01 The repair of a critical finding can be lost without a test noticing (P1)
- **Where:** `intelligence/ranking.py`, `_listing` and `refresh`.
- **Seen:** without the line `first_priced_on=first`, and also with `first.get(product.id)` for `first.get(product.id, now.date())`,
  all 338 tests pass. The first brings TC-02 back as it was. The tests give `rank` the date themselves, so they check
  the rule, and not that the application follows it.
- **Repair:** a test through `refresh` with stored prices: a promo listed in 2022 with its first price this year, and a card without
  any past price. Neither may get a row.

### R1-02 No test holds the limit for a pair (P2)
- **Where:** `basket.py`, `_fits`.
- **Seen:** when only the first character of a card counts, all tests pass. The code itself is right: of Eevee & Snorlax, Snorlax and
  Eevee, a balanced basket takes one.
- **Repair:** that example as a test. The one named in the tracker, `test_a_pair_belongs_to_both`, is about the ranking.

### R1-03 One person has many names on trainer cards (P2)
- **Where:** `identity.py`, `shown_on`.
- **Seen:** "Misty", "Misty's Determination", "Misty's Favor", "Misty's Tears", "Misty's Wrath" and others are each a character
  of their own. So are those of Cynthia, Giovanni, Erika, Lillie, Professor Elm and more. A basket can hold them all. Things of
  type "Trainer" are characters too: "Computer Search", "Energy Removal", "Potion", "Switch".
- **Weight:** small today. 258 English and 97 Japanese ranked cards show no species, and none is in the top tenth.
- **Repair:** the owner before "'s" as the character, where the owner is known as a person; a thing of the old type "Trainer" as
  nobody. If this is left for later, the tracker should say "partly" for TC-03.

### R1-04 Smaller points (P3)
- "Mr. 1" and "Mr.1" are two characters of One Piece. So are "Buckin" and "Miss Buckingham Stussy".
- The source writes "Exeggcutor" and "Drowsee". Both miss their species.
- "Mewtwo V-UNION [Set of 4]" and others like it are four cards sold as one, with a score of 98.
- 20 cards of nobody are in the top tenth of Pokémon, such as "Energy Search" with a score of 97, by two of four parts. The basket
  asks for three known parts and leaves them out. The list of opportunities should ask for the same.
- The rules changed and `METHOD` is still 1. The roadmap asks to raise it, or records of two methods get mixed.
- The findings LF-01 to LF-16 of the [second audit](https://github.com/Almogma/GradeOrSell/blob/main/docs/audits/tcg-market-intelligence-brain/17_AUDIT_OF_LATER_FEATURES.md) are not in the tracker yet.

## What was not checked
- That a price belongs to the printing (MD-01), and anything of the later phases.
- The effect on past results: the backtest was not run again.
- The page in a browser. The advice on it stays paused, and this retest does not end that.

The scripts are in [evidence/phase-1-retest](../evidence/phase-1-retest), as they were run. They need the lab of the audit.
