# 0067: Sources that can be replaced

Status: accepted, 2026-12-30. Adds to [ADR 0014](0014-estimated-prices.md) and [ADR 0037](0037-collected-graded-sales.md).

## Context

All prices come from free sources without a contract. Any of them can change, block us or stop. Prices of raw
cards had a contract and a registry. The two sources of graded sales were named in a dozen files, one source
that did not answer kept the others from being asked, and a source that answered with broken files would
have replaced good prices.

## Decision

- **A contract and a registry for each kind of source.** `SalesSource` and `MedianSource` join
  `PriceProvider`. A source is named in its own file and in its registry, and a test keeps that.
- **What others need to know of a source is a property of it**, such as its limits, or that it numbers its
  products as TCGplayer does. Nobody asks which source it is.
- **One source of each graded kind at a time**, the first in the setting. Two sources report the same
  sales with different links, and they would count twice.
- **A link belongs to the source that it was made with.** After a change every card is looked up again.
  Sales of the old source stay for the time before those of the new one.
- **A person's choice is kept for each source** (`price_choices`, `sale_choices`). It counts again when that
  source is used again, so trying another one costs nobody their work.
- **An answer is compared with what it replaces**, from 20 prices on. It is refused when most prices are gone or
  most moved five times or more. A person can accept it by a command.

## Alternatives

- **A second source that steps in by itself.** No second free source has the same cards today, and prices of
  two markets differ. A silent change would look like a change of the market.
- **A framework for plug-ins.** Sources are added by whoever changes the code, a few times in its life.

## Consequences

- A change in the shape of a source still needs somebody to correct its file. Until then prices are old,
  and the application says so.
- A source that rightly changes most prices five times or more waits for a person.

[SOURCES.md](../SOURCES.md) says how to replace one.
