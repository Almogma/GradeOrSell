# 0076: A price that cannot be relied on counts nowhere

Status: accepted, 2026-12-31, for version 2 of the market intelligence.

## Context

The ranking learned to leave out prices that are old, frozen, contradicted or in a wrong currency. "What to buy", the alerts,
the watchlist and "Worth grading" knew nothing of it and went on with the same prices (LF-02, LF-09, GE-06). They also trusted
PSA 10 prices of a source that has hardly any cheap sale (LF-01), and gave the same card two chances of a 10 on two pages (GE-04).

## Decision

- **The ranking writes its fault beside the price** (`price_products.fault`), and every other part reads it there.
- **A PSA 10 price is not sure under $75, and not when it is 25% above the three months before.**
- **A watch keeps to one kind of price.** A raw card goes by the market price and never changes over to the sales. For a PSA 10,
  seven of ten sales have to be at the price that is waited for.
- **One share of PSA's rate for all pages**: the user's own, or 60%.
- **The usual sale includes $5 of postage** to the buyer.

## Alternatives

- A correction factor for cheap PSA 10 prices: the 24% are an average, and wrong for the single card.
- Two looks in a row before a watch goes off: the ten sales hardly change from one day to the next, so it would wait and not check.
- To pause these lists until version 2: the owner decided against it.

## Consequences

- The lists get shorter, and a watch goes off later: a true fall of 25% is found within a month in 86 of 100 cases.
- The fault is as old as the last ranking, which runs after each round of prices.
- Costs that a user saved without postage stay without it.
