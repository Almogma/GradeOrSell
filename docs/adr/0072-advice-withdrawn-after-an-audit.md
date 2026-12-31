# 0072: Buying advice is withdrawn after an audit

Status: accepted, 2026-12-31. Limits [0068](0068-a-ranking-that-was-tested.md).

## Context

An independent [audit](../audits/tcg-market-intelligence-brain/00_EXECUTIVE_AUDIT_REPORT.md) rejected the recommendations of
“Market and budget”: some rest on prices that copies do not sell for (MD-01), on a character that does not exist
(TC-01) or on a wrong release date (TC-02).

## Decision

The owner chose to take them off the page until these findings are repaired.

- **The server chooses nothing** while `IS_PAUSED` in `intelligence/service.py` is true, and says so in `is_paused`. A
  page of an older version then shows no card either.
- The basket, the opportunities, the choice of risk and period, and the table “One card or several?” go. Movers,
  demand, PSA 10 copies for sale, cards to grade and the monthly record stay.
- The ranking goes on every six hours, because its monthly record is the only untouched test.
- It is a constant and no setting: going back needs a change that somebody reviews, not a line on a server.

## Consequences

- The tests of the choice switch the pause off, so the code cannot decay meanwhile.
- The pause ends in the change that brings a new check of the three findings.
