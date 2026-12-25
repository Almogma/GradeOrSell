# 0020: Reference rates of the European Central Bank

Status: accepted, 2026-12-25. Carries out [ADR 0004](0004-money-and-currency.md).

## Decision

- **Source**: the bank's daily reference rates, served by frankfurter.dev, limited to that
  one provider. It is free, has no quota, needs no account, and has the shekel and all past
  days. Every converted amount names the bank and the day of the rate.
- **Rates are stored per euro**, one row for each day and currency. Other pairs go through
  the euro. A stored rate is never changed.
- **Amounts are converted when they are shown or used**, never when they are saved.
- **Estimates and recorded sales** use today's rate. **What a card cost** uses the rate of
  the day it was bought. Without that day it is not converted.
- **A total with a part that cannot be converted is not converted at all.** The amounts are
  then listed in their own currencies.
- **Sales in the currency itself come first.** Sales in another one only stand in where
  there are not enough of them, and the two are never mixed into one median.

## Alternatives

- **The bank's own file.** The same numbers from their origin, as XML. A good replacement
  if frankfurter.dev stops: only `currencies/sync.py` changes.
- **The Bank of Israel.** Has the shekel against the main currencies, but not the others
  against each other.

## Consequences

- A price that stands still in dollars moves in shekels. Price changes and alerts are
  therefore measured in the currency of the source.
- These are reference rates. A card company or bank gives a worse one, and its fee belongs
  in the other costs of a scenario.
