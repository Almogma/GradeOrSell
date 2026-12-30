# 15. Final verdict

**Not ready for production. Rejected.** The application may be used to look up prices and costs. Its choice of cards to buy,
its one-year results and its grading list are not reliable enough to spend money on. Whether the ranking earns money has not
been established.

## The twelve questions
1. **Can the current market prices be trusted?** Only in part. One Piece: 28 of 32 agreed with sales within 25%.
   Pokémon from 2017: 12 of 28 agreed, not established. Pokémon up to 2016: no, 3 of 41 agreed. PSA prices under
   about $75: no, the source leaves cheap sales out. A quarter of all ranked prices had not moved for four weeks.
2. **Can the Top 10 be trusted?** No. In One Piece 14 of the top 20 are there through a character that does not
   exist. Ordinary noise changes half of the basket, and one week 59% of it. Of the top 20, our card specialist
   judged 8, 2 and 9 as suitable in English Pokémon, One Piece and Japanese Pokémon.
3. **Are the formulas mathematically justified?** The score is, as an order within a market: simple, reproducible, no
   double counting, better than chance in both English markets. As a promise of profit it is not. Its inputs have no limits,
   and equal weights are a defensible choice and no finding. Early opportunity, liquidity, scarcity, market
   confidence, risk of a card and price forecast do not exist, which the page mostly says.
4. **Does the grading engine estimate profit accurately?** The formula does. The result does not, because the chance of a
   10 is assumed, postage to the buyer is missing, and cheap PSA prices are too high. All six listed cards depend on it.
5. **Do the forecasts beat simple baselines?** There is no forecast. The middle of past results, read as one, beat "no
   change" for English Pokémon only. Against random cards the score picked better in the English markets. After costs
   it lost money up to 13 weeks, and longer periods are too few to tell.
6. **Can the recommendations be manipulated?** Yes. Two cheap steps put three of three cards into the default basket
   without a warning. No sign was found that anybody does this.
7. **Does continuous monitoring function?** In the lab it survives crashes and outages, but does not notice that
   prices are old. On the real server: not verified, so this audit does not call it operational.
8. **The biggest risks to users?** Buying at a price above real sales; trusting one good year; promos and One Piece
   cards that fell by half; paying PSA for a profit that a small error removes; old prices that look new; and
   not selling at the market price, which costs more than all fees together.
9. **What must be redesigned?** The identity of a card and its release date, the check of prices before ranking, the
   table of past results, the chance of a 10, and the safeguards against single odd prices. The basket, the layers
   and the access control can stay.
10. **What should be disabled immediately?** "What the budget buys" and "Best opportunities"; Daring for 6 months; the
    "Lost money" column; the ranges for One Piece. The grading lists should be marked as an experiment.
11. **What evidence is missing?** Single raw sales with condition, a measured chance of a 10, history of PSA 10
    prices, prices outside of a rising market, unseen weeks, the state of the real server, and a review by a person
    who does not belong to this project.
12. **Is it ready for production?** No.

## Acceptance gates
| Gate | State | Evidence |
| --- | --- | --- |
| All P0 resolved | **Not met** | TC-01, TC-02, MD-01 |
| All P1 that affect reliability resolved | **Not met** | Ten open |
| Critical calculations match independent results | Met | MF-01, MF-15, GE-12, GE-13, golden dataset |
| Budget holds in every test | Met, with a limit | 306 of 306. One parcel for all cards can cost up to $212 more tax (PO-02) |
| Recommendations trace back to trustworthy evidence | **Not met** | MD-01, MD-02, AI-07 |
| Forecasts validated or clearly disabled | **Not met** | Said to be none, but a one-year range decides what is bought (PM-03) |
| Confidence and uncertainty shown correctly | **Not met** | PM-04, PM-05, UX-05, MF-05 |
| Old or thin data triggers safeguards | **Not met** | AR-01, MD-04 |
| Required regression tests pass | **Not met** | They pass, but 43 of 66 planted faults pass too, and 8 known defects are marked |
| Critical security findings resolved | Met for what was tested | No critical one was found; two lesser ones are open and private |
| Operation proven by the deployment | **Not met** | AR-30, no access |

Three of eleven gates are met. All eleven are needed.

## What would change this verdict
Steps 0 to 2 of the [roadmap](14_REMEDIATION_ROADMAP.md), retested by others. That could lead to "conditionally
approved": a list of plausible cards with honest costs. Approval as advice that earns money needs evidence that does
not exist yet and that only time can bring.
