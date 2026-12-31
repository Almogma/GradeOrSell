# 07. Cards below what a sale brings

`intelligence/undervalued.py` answers one question: does the cheapest offer, with everything that buying costs, lie below what a
careful sale of the card leaves?

```
gap    = net resale at the low end of the value - total cost of buying
margin = gap / total cost of buying
```

It says nothing about later prices. It is a **hypothesis** in the [registry](11_MODEL_GOVERNANCE.md): that such a gap can be
earned has not been shown by one purchase, real or simulated.

## What goes in
| Part | From |
| --- | --- |
| Offer | The lowest price at TCGplayer. An asking price in a condition that nobody states, and the page says so |
| Cost of buying | Shipping, handling and import tax of the user, each card as an order of its own |
| Value | [Real sales](05_MARKET_VALUATION_MODEL.md) only, at the low end of their range. No value, no result |
| Cost of selling | Fees, payment, and $5 postage to the buyer unless the user entered more |

## How much a round trip costs
With the usual costs and 18% import tax above $75, bought and sold at one and the same price:

| Price | To pay | A sale leaves | Lost |
| --- | --- | --- | --- |
| $20 | $25.00 | $11.95 | 52% |
| $50 | $55.00 | $37.98 | 31% |
| $75 | $94.40 | $59.66 | 37% |
| $100 | $123.90 | $81.35 | 34% |
| $250 | $300.90 | $211.48 | 30% |
| $1,000 | $1,185.90 | $862.10 | 27% |

So a card has to be a third below its sales before anything is left. Offers below 60% of the sales are treated as another card,
a damaged one or a fake, and are never called a deal. Between the two limits lies little: under about $39 of value no offer
can pass both. An empty list is the usual and right answer.

**With a median as its value no offer can pass at all** ([R4-07](reviews/phase-4-engines.md)). Its low end lies 25% below, the costs take the
rest, and what is left lies under the 60%. OnePrice's medians are the only raw sales that are on, so the list is empty by
construction and not by chance. The page says that nothing can appear until single raw sales are collected. `test_a_median_alone_never_passes`
tries every offer from 1 to 99% of the value, for values of $30 to $2,000.

## What this removes
Version 1 called a card cheap by its price against "comparable" cards and by its character's premium (TC-06, AI-04). That was a model
of prices and no evidence of a sale. The part is still calculated for research, and opens nothing.

## Not solved
- The condition of the cheapest offer is unknown (TC-12). A near mint offer usually costs more than the lowest one (PO-06), so
  the gap is the best case for the buyer. Only an offer read one by one, with its condition, can end this.
- Reprints, bans and rotation are not seen by anything here (TC-08, TC-09). The page says so.
