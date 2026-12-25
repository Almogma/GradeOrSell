# 0015: Grading scenarios start from the user's numbers

Status: accepted, 2026-12-25

## Decision

- **The simulator comes before graded prices.** No free source has prices for graded
  cards, so the user fills in what the card sells for at each grade. The raw value comes
  from the estimate, if there is one in the same currency, and can be replaced.
- **Odds start empty** and are labelled as the user's assumption. Nothing suggests a
  typical rate, because we have no data that would support one for this card.
- **No result without its inputs.** A missing fee, raw value or grade value, or odds that
  do not add up to exactly 100%, gives an explanation and no number.
- **Only the inputs are stored**, one scenario for each physical copy. The result is always
  calculated from them, so a corrected formula corrects every result.
- **The server calculates.** The page asks for a preview shortly after each change. There
  is one implementation of the formulas, in decimals, in `grading/economics.py`.
- A new card starts with the costs of the last saved scenario, but never with its values
  or odds.

## Consequences

- Each change needs a request. The answer is a small calculation and one or two lookups.
- The chart draws a straight line between two calculated points and reads values from it
  in the browser. That is exact up to rounding, because the relation is linear.
- Fee tables of grading companies are not built in. They change, and a wrong fee would
  give a wrong answer without anyone noticing.
- When recommendations arrive, each stores the inputs it was based on.
