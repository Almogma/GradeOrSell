# 0005: Definition, variant and copy are three things

Status: accepted, 2026-12-24

## Decision

- A **definition** is a designed card within a set.
- A **variant** is one exact printing: language, rarity, edition, finish, artwork,
  promotional status. This is what has a market price.
- A **copy** is a physical card someone owns.

Attributes that differ between games are validated JSON described by the game.

## Why

Prices attach to exact printings, and the costliest mistake this product can make is
to price a standard card as a manga rare. Modelling the variant explicitly lets the
database enforce identity. A table per game would mean new code for every game.

## Consequences

- An owned copy may exist without a variant until it is matched, and is excluded
  from valuation until then.
- JSON attributes are less strictly typed than columns, so the canonical key and
  its tests carry more weight.
