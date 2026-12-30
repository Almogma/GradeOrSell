# TCG market intelligence

What the application can honestly say about which cards to buy, how that was found out, and what it cannot
say. Written 2026-12-30, before the code was. The decision is [ADR 0068](../adr/0068-a-ranking-that-was-tested.md).

| Document | Question |
| --- | --- |
| [Market scoring formulas](MARKET_SCORING_FORMULAS.md) | How a card is ranked, and which formulas were dropped |
| [Backtesting results](BACKTESTING_RESULTS.md) | Would it have helped? Every table, also the bad ones |
| [Predictive analytics](PREDICTIVE_ANALYTICS_RESEARCH.md) | Why no price is forecast |
| [Grading intelligence](GRADING_INTELLIGENCE_MODEL.md) | What a graded copy brings, and what is not known |
| [Portfolio optimisation](PORTFOLIO_OPTIMIZATION.md) | How a budget is divided |
| [Data sources and reliability](DATA_SOURCES_AND_RELIABILITY.md) | What may be used, and what each source is worth |
| [Demand and popularity](DEMAND.md) | How much a card is wanted, and from which source |
| [Buying a ready PSA 10](BUYING_GRADED.md) | What can be said about copies that are graded already |
| [Agent architecture](AGENT_ARCHITECTURE.md) | Who does the work, and why no language model decides |
| [Implementation roadmap](IMPLEMENTATION_ROADMAP.md) | What is built, what waits, and for what |
| [Deployment and operations](DEPLOYMENT_AND_OPERATIONS.md) | How it runs, costs and is watched |

## In short

1. **A ranking helps, a forecast does not.** Four signals that can be explained place a card among the others
   of its market. In both halves of three years, the ten highest cards did better than others of the same
   price, in half a year and in a year. Only Japanese Pokémon in the later half was no better over a year.
2. **The usual ideas failed.** Buying what rose lately did worse than buying at random. The weights in the
   original request helped in one half and not in the other. Learning models looked excellent and lost money at
   prices that a buyer can pay.
3. **Costs decide.** Shipping, 18% VAT on an order above $75 and 13.25% selling fees take a fifth to a third
   of a card. Over three months nearly nothing pays. Over a year it did, in years when most prices rose.
4. **Several cards beat one.** For $500 kept for a year, five cards of about $100 lost money in 4% of the draws and
   a single one in 55%.
5. **What cannot be tested is not in the score**: how often cards sell, how many are graded, and past prices of
   graded copies. No permitted source has their history.

## Architecture

```mermaid
flowchart LR
  P[Price sources] --> H[(Prices and past prices)]
  H -->|every 6 hours| R[ranking.py: one pass over each market]
  R --> S[(market_signals)]
  R -->|first of each month| M[(market_records)]
  S --> L[service.py: costs, basket, movers]
  G[(market_cards: graded sales)] --> L
  L --> A[GET /market-intelligence] --> W[Page: Market and budget]
  M --> L
```

It is one module, `intelligence`, in the existing application. Rules are pure functions
(`signals.py`, `outlook.py`, `appraisal.py`, `basket.py`). The backtest runs these very functions, so what was tested
is what is shown.

## Models

| Question | Answer in the application | State |
| --- | --- | --- |
| Which cards stand out? | Score 0 to 100 inside a market | In use |
| What may come of it? | Range of past results of cards that stood as high | In use, no forecast |
| What to buy with this money? | Whole cards within limits, or keep the money | In use |
| Is grading worth it? | The rules of [What to buy](../BUYING.md) | In use, not backtested |
| Is a ready PSA 10 cheap? | Offers against completed sales ([graded copies](BUYING_GRADED.md)) | In use, no score |
| Does anybody want it? | Counted sales of graded copies, by card and character ([demand](DEMAND.md)) | In use, not in the score |
| What will the price be? | Nothing | Tested and refused |
| Will it rise before others notice? | Nothing | Tested and refused |
| Does it hold from now on? | The first ranking of each month against later prices | Collecting |

## Limitations

- Prices are TCGplayer's market price and lowest offer, and no single sales. A market price can be weeks old.
- The period (February 2024 to December 2026) was mostly one of rising prices. It has falls of about 20% a quarter
  in One Piece, and no long fall of the whole market.
- It holds only four half years and two full years that do not overlap. No interval can be given for them.
- The four signals were chosen after both halves had been seen, so the second half is no untouched test. The
  records that start now are.
- Only near mint raw cards in English Pokémon, English One Piece and Japanese Pokémon, from $20 to $250. Japanese
  One Piece and Naruto have no past prices that can be tested.
- What was bought is assumed to sell at the market price. At the lowest offer, English Pokémon lost about 10% in
  half a year, though less than others.

## Alternatives that were considered

A weighted sum by judgement, gradient boosting, momentum, mean-variance optimisation, a group of language-model
agents, and a paid data source. Each document says why it was not taken.

## What others found

| Source | Finding | Here |
| --- | --- | --- |
| [Engelberg, Le and Williams, baseball cards](https://www.aeaweb.org/conference/2018/preliminary/paper/E5ZtkdkZ) | Momentum in monthly guide prices; new sets do worse | New sets confirmed. Momentum exists in the list price and not in what a buyer earns |
| [Gergaud and Verardi, Pokémon](https://core.ac.uk/download/521370742.pdf) | Rarity explains most of a price | Rarity and set are the base of the comparables |
| [Getmansky, Lo and Makarov](https://www.nber.org/papers/w9571) | Stale prices look like returns that can be foreseen | The reason why learning models fooled us |
| [Bailey and others, backtest overfitting](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2326253) | Many trials always find a winner | Equal weights, no tuning, and failures are listed |
| [M5 competition, a review](https://eprints.lancs.ac.uk/214016) | Few methods beat simple smoothing | “No change” is the forecast to beat |

Only parts of some were open to us: where a paper could not be read in full, its summary was used.
