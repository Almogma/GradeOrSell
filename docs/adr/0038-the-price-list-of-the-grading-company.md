# 0038. The price list of the grading company

Status: accepted, 2026-12-29. Builds on [0032](0032-look-up-graded-prices-in-order.md)

## Context

Nothing was calculated until a user filled in what grading costs. One amount was also wrong for
part of the cards: PSA has twelve levels, each up to a value, and moves a card that turns out to
be worth more to a dearer level and charges the difference.

PSA offers no interface for its prices. They are on
[one public page](https://www.psacard.com/services/tradingcardgrading), and
can change at any time.

## Decision

- **The list is a constant in `grading/fees.py`**, with the address of the page and the day on which
  a person read it. The app shows both, and warns when the list is more than half a year old.
- **The cheapest level that takes the card counts.** The raw value decides the fee. At each grade the
  difference to the level for that value is added; nothing is given back for a lower one.
- **While the value of the top grade is unknown**, the levels are tried from below, because what a
  card has to sell for depends on the fee, and the fee on what it sells for.
- **Bulk is a setting.** It needs a membership, 15 cards at a time and at most 50 a month, which
  the app cannot know. The yearly membership fee is not divided over the cards.
- **An empty fee means the price list**, and a typed one replaces it, like every other field that has a
  known value. An extra charge that a user types replaces the difference in the same way.
- **A submission keeps the fees of the day it was sent**, as amounts. A new list changes no history.
- **New accounts start with estimates** for the return shipping and for selling, named as estimates
  in the form. Their sources are in [GRADING_ECONOMICS.md](../GRADING_ECONOMICS.md#starting-costs).
  Costs that were saved before stay as they were.

## Rejected

- **Reading PSA's page from the app.** A changed page would silently change every advice.
- **A table in the database with an editor.** It would need an administrator to keep it. A new list is a
  small change that is reviewed, and a user can type an amount at any time.

## Consequences

- When PSA changes its prices, `fees.py` needs the new amounts and date.
- BGS, CGC and others have no list yet, so their fee has to be typed.
- Import tax is not included, because no reliable number was found. Sending the cards to PSA was not
  either, until [0040](0040-which-cards-are-worth-sending.md).
