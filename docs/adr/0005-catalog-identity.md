# 0005: Definition, variant and copy are three things

Status: accepted, 2026-12-24

## Decision

- A **definition** is a designed card within a set.
- A **variant** is one exact printing: language, rarity, edition, finish, artwork,
  promotional status. This is what has a market price.
- A **copy** is a physical card someone owns.

Every game uses the same attributes. A game only suggests values for them, and an
unusual printing goes in the free `detail` attribute.

## Why

Prices attach to exact printings, and the costliest mistake this product can make is
to price a standard card as a manga rare. Modelling the variant explicitly lets the
database enforce identity. A table per game would mean new code for every game.

## Consequences

- An owned copy always has a variant. When the catalog does not know the card, the
  workspace gets a private entry ([ADR 0009](0009-private-and-shared-catalog-entries.md)).
- Two spellings of the same detail are two variants. That is a visible nuisance, unlike
  a wrong price.
