# 02. Which card is it?

A price list names products for sale, not cards. Two of the three critical findings of the audit came from reading it as if it
named cards: all gold DON!! cards were one character ([TC-01](01_AUDIT_REMEDIATION_TRACKER.md)), and promos of 2026 were four
years old (TC-02). The rules are now in one place, `intelligence/identity.py`, and are pure functions.

## What an identity is made of
| Part | Where it comes from | Known limits |
| --- | --- | --- |
| Franchise, language | The category of the source. Markets are never mixed | |
| Set, number, rarity | The source | One group holds promos of many years |
| Finish, edition | The kind of printing at the source: normal, foil, reverse holo, first edition, unlimited. Each has its own price and its own row | |
| Artwork, promotion, event | The last brackets of the name | Free text of the source |
| Character | Rules below | |
| Release date | The later of the date of the list and the first price | A rare old card that was first priced late passes as young, and is left out |
| Odd product | Rules below | Only what the name, set or rarity says |
| Condition | The market price is for near mint. The cheapest offer is in any condition | Open: MD-05 |
| Company and grade | Only in the parts about graded cards, never mixed with raw prices | |

First and corrected prints that share one product are marked by `sold_mixes_prints`, and their sales do not count.

## Rules
**Character.** For a Pokémon, the species found inside the name, from a list of 1,024. Owner, form and kind do not matter:
"Blaine's Charizard", "Dark Charizard" and "Charizard LV.X" are Charizard. Of the 46,131 products with hit points in the price
lists of 2026-12-29, every one that is a Pokémon was recognised; what was not are fossils, energies and a few people.

A pair counts for both. For the numbers of the page, the one with more cards speaks for it. The limit of a basket counts
everybody a card shows.

For One Piece, the name itself, with other names of one person put together by hand (Zoro-Juurou, Ms. All Sunday). A DON!! card
belongs to whom its brackets name, if that is a known character, else to nobody. Things show nobody: events, items, stadiums,
energies. A card of nobody has two parts of its score marked as not known, instead of the breadth of a name that means nothing.

A trainer card of Pokémon belongs to the person it names, from a [list by hand](../../../apps/api/src/gradeorsell/modules/intelligence/trainers.py)
of 260 names: “Misty's Favor” and “Misty & Lorelei” are cards of Misty, “Boss's Orders [Giovanni]” is one of Giovanni. Roles
(“Judge”) and things (“Potion”, “Switch”) show nobody. The first retest asked for it (R1-03).

**Age.** Nothing had a price before it existed. So the first known price corrects a date that is too early. Without a price
that is at least a year old, nothing is ranked. This also stops a ranking on a server whose past prices are not filled in yet.

**Quarantine.** Not ranked, and not compared with: signed copies of tournament decks, jumbo cards, code cards, misprints, sets of
cards sold as one, and products whose rarity the source calls unconfirmed. Products without a date likewise. Products for which the source has only
the date of its last change count from that day, so they stay out for a year.

## Checked
[220 printings](evidence/identities.json) worth $20 or more, drawn by chance from groups that include every kind of mistake that
the audit named. Each was judged by hand from its name and set.

| Market | Judged | Right |
| --- | ---: | ---: |
| Pokémon, English | 69 | 69 |
| Pokémon, Japanese | 61 | 60 |
| One Piece, English | 90 | 90 |

The one mistake is "Pokemon Enterprise", a thing to which the source gives no type.

**What that does not prove.** The judge is the author of the rules, and corrected them on the same lists before. The sample checks
who is shown and what kind of product it is. It does not check the finish or that a price belongs to the printing. The
[independent retest](https://github.com/Almogma/GradeOrSell/pull/227) drew 210 others: 206 were right, and the four wrong ones were trainer cards, which are
mended since.

## What changed in the ranking of 2026-12-29
| | Before | After |
| --- | ---: | ---: |
| One Piece cards ranked | 718 | 621 |
| of the top 20 there through the false character "DON!! card" | 14 | 0 |
| ranked with their first price less than a year ago | 106 | 0 |
| copies of tournament decks and jumbo cards ranked | yes | 0 |

One DON!! card, Sugar, is still in the top 20, now by the numbers of Sugar.

## Not solved
- Cards that differ only by the text on them, such as corrected prints with one product, cannot be told apart.
- The Japanese list has many cards without a finish or rarity ("None").
- Reprints of the same picture in a later set are different products, and the application does not say that they are one picture.
