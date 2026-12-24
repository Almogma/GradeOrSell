# 0004: Decimal money, original currency preserved

Status: accepted, 2026-12-24

## Decision

An amount is always a decimal with a currency. A transaction keeps the amount and
currency it happened in, and the exchange rate of its date. Conversions for display
are calculated, never saved over the original. The API sends amounts as strings.

## Why

Floating point cannot represent 0.10, and JavaScript numbers are floating point, so
JSON numbers would lose what the database kept. Converting on save would make it
impossible to separate "the card rose" from "the shekel fell".

## Consequences

- Cost basis uses the historical rate; current value uses today's rate. The
  difference is reported as its own currency effect.
- Rounding happens once, at display or at a real payment, to the currency's own
  number of decimals (JPY has none).
- A missing rate makes a converted total incomplete, and it is shown as such.
