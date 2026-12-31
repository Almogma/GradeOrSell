# 11. Gates, scores and who may call something validated

## Registry
`intelligence/registry.py` lists every calculation that says something about a card.

| Calculation | Version | Kind | State |
| --- | --- | --- | --- |
| Value from sales | 2 | model | experimental |
| Market heat | 1 | observation | experimental |
| Below what sales bring | 1 | hypothesis | experimental |
| Grading | 3 | hypothesis | experimental |
| Signals of the past | METHOD in `signals.py` | relationship | experimental |

- An **observation** is what was seen. A **relationship** went together with later prices before. A **hypothesis** is only supposed.
  A **model** makes a statement that later data can prove wrong.
- A changed rule raises the version. Results carry it, and results of two versions are never put together.
- **Only the independent reviewer** changes a state to validated, in a change of its own that names its report. A test fails if any
  state is validated today.
- What was tried and failed stays in the documents.

## Gates
```
eligible = identity verified AND price verified AND data fresh AND confidence sufficient AND risk acceptable
```

| Gate | Closed when |
| --- | --- |
| Identity | A product that is no ordinary card, no card number, or a source that mixes two prints |
| Price | There is no value from real sales |
| Freshness | The price is stale, or a median was read over 7 days ago, or no sale is known |
| Confidence | The value has low confidence, or fewer than 3 sales in 90 days were counted, or nobody counted. For grading also when the price of a 10 is not sure or [not known well enough](08_GRADING_ECONOMICS_V2.md#gates) |
| Risk | A jump, a fall, sales of one or two days, a second source that contradicts, or an offer under 60% of the sales |

What is not known closes a gate. No score opens one, and a test tries it with every score at its best.

## Seven scores that are never added up
Market heat, quality of the value, how often it sells, grading, data, risk of manipulation, and past prices. Each is high,
medium, low or not known, from fixed limits. A total would need weights, and there is nothing to fit them on. How far to trust
an opportunity stands beside how large it is, and is as good as the weakest of value, data and number of sales.

## Statuses
| Status | Meaning |
| --- | --- |
| Verified | Every gate is open and the calculation is validated. Nothing has this today |
| Experimental | Every gate is open, and nobody has shown that the calculation holds |
| Insufficient data | Something is not known |
| Stale | The data is too old |
| Suspicious | The risk gate is closed |
| Rejected | Not surely this card, or two sources contradict each other |

## Two modes
**Research** shows everything with its status. **Validated** shows only verified cards, so it is empty until a reviewer has
confirmed a calculation. Each list and the explorer ask for the state of **their own** calculation: a validated grading does not vouch
for a card that is there to be sold raw ([R4-02](reviews/phase-4-engines.md)). Neither fills a list up to ten.
