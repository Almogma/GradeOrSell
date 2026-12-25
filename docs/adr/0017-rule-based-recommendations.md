# 0017: Recommendations are fixed rules, worked out on request

Status: accepted, 2026-12-25

## Decision

- **Fixed rules in one pure module**, described in [RECOMMENDATIONS.md](../RECOMMENDATIONS.md).
  The API returns reasons as codes with numbers, and the web app turns them into sentences
  in the user's language.
- **Nothing is stored.** Advice is worked out for all cards on each request, in under a
  second for 2,000 printings. It can never disagree with the prices next to it.
- **"Not enough data" is a normal answer.** There is no free source of graded prices, so it
  is the first answer for every card. The page then shows what a top grade has to sell for,
  and puts the cards first where that is the smallest step from the raw value.
- **Copies of a printing share one line** until one has a scenario of its own.
- **Usual costs** are entered once for the workspace. They replace the costs of the last
  scenario as the starting point.

## Alternatives

- **Store each recommendation** with its inputs. That is needed to say why advice changed,
  and comes with alerts in Phase 5. Until then a stored copy would have no reader.
- **Assume common odds or multiples** to fill the list. It would look useful and be made up.

## Consequences

- Past advice was not kept until [ADR 0019](0019-alerts.md).
- Sorting works out every card first. With tens of thousands of cards this needs storage.
