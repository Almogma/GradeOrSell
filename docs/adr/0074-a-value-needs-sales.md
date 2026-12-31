# 0074: A value needs sales, and a sale keeps its record

Status: accepted, 2026-12-31, for version 2 of the market intelligence. The source of raw sales is off until the owner agrees.

## Context

The application had one number for a raw card, the market price of TCGplayer. For old Pokémon cards it is often double of what
copies bring (MD-01), and nothing said how many sales it rests on. Raw sales one by one were not kept at all, and of
graded ones only the day and the amount.

## Decision

- **One table for single sales**, `market_sales`, with the source's own record beside our reading of it. What a source does not
  say is null. A sale that does not count stays, with the reason.
- **A value rests on sales or does not exist.** At least five of one kind in 90 days, one of them in the last 45, and not
  further than 25% from the market price. Otherwise the answer is the reason.
- **Ranges by counting** instead of an average and its spread, because a few wild prices are normal here.
- **PokeInvest as a source of raw Pokémon sales**, behind a contract, off, with its limits kept.
- **OnePrice is asked about ranked One Piece cards too**, after those of the users.

## Alternatives

- A weighted mean of all numbers: hides that one of them is wrong, and the weights would be made up.
- The market price with a warning: the audit showed that such a warning does not stop a purchase.
- Reading eBay's pages: not allowed, and never done here.

## Consequences

- Without a source nearly all Pokémon cards have no value. They stay visible for research and cannot be validated.
- `purge-market-sales` and `purge-graded-sales` delete what a source gave.
- The evidence of a value can be shown sale by sale: [the model](../research/v2/05_MARKET_VALUATION_MODEL.md).
