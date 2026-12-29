# 0052: One summary each morning

Status: accepted, 2026-12-30. Extends [0019](0019-alerts.md) and [0027](0027-messages-outside-the-application.md)

## Context

Alerts say when one card moved a lot. Nobody was told how the whole collection did, or which cards
joined the lists of what to sell and what to grade, without opening the application.

## Decision

- **One message a day**, at an hour that the user chooses, by the clock of their time zone. It is
  on from the start, at 8:00, for every device that already gets alerts.
- **Prices are compared with the summary before it**, not with midnight. So no move is told twice
  or missed when a day was skipped. The first one compares with a day ago.
- **A price in doubt never leads.** The rules of [0047](0047-when-a-raw-card-is-worth-selling.md)
  decide, and a jump of 25% since the last summary is in doubt as well. Such moves are not part of
  the total. The message says how many there were, and the page shows them apart.
- **Moves are ranked in money**, of one copy. Below 2%, or below the smallest value that the user
  wants alerts for, they count in the total and are not named.
- **Only what is new on a list is named.** Most of a list stays the same for weeks. New is what was
  on no summary of the last seven days, so a card at a limit is not announced every other day.
- **To sell** are the cards with the state "sell", not those to consider. **To grade** are those that
  pay at a price that is sure, without a major defect and without a doubt about the raw price.
- **It is stored as it was sent**, for 30 days, and the page that it opens shows that and nothing
  calculated later.
- **It says when the sources are silent.** "No price changes" would be wrong when nothing arrived.
- **Four hours to send it.** A server or a push service that was off in the morning catches up. After
  that the day is left out.

## Alternatives

- **One more kind of alert.** Alerts are about one card or one source, are marked as read, and wait
  in a list. A summary is none of that.
- **Calculating on the page.** The numbers would differ from those in the message by noon.

## Consequences

- A big real rise can be in doubt for a while. It is shown there, and the alert about that card still
  comes.
- The summary belongs to a workspace, and its hour is by the time zone of its owner.
