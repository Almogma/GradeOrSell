# 0061: An alert when a card falls to its price

Status: accepted, 2026-12-30. Extends [0019](0019-alerts.md) and [0057](0057-the-gain-of-a-ten.md)

## Context

"What to buy" shows which raw cards bring a chosen gain with a PSA 10. Nobody looks at it every day,
and a good price can be gone by then.

## Decision

- **A new kind of alert, `buy`**, goes the way of the others: the list in the application, push,
  Telegram and email. It is on from the start.
- **It is about a fall.** The card brings the gain at the price of today, and a week ago it cost more
  than the most to pay. The search adds hundreds of cards in its first weeks that have been cheap
  all along, and none of them is news.
- **Only what is sure.** The price of the 10 rests on at least five sales in 90 days that are not far
  apart, the set is not new and the tens do not flood in. An estimate of the source is never told.
- **The gain is the user's**, from 50% to 500%, as on the scale of the page. It is a setting of its
  own: the scale is moved to look around, and that should not change what a phone is told.
- **The average over all grades stands beside the gain of a 10.** It is often a loss, and a message that
  only names the 10 would promise too much.
- **Once in 30 days for each printing**, because many prices swing around the limit. Who asks for a
  higher gain is told again when a card reaches that one.
- **It says what kind of price it is.** The raw price is TCGplayer's market price, once a day, and no
  offer. The alert opens the card on the page, where eBay can be asked for offers.
- **The alert keeps the name of the card**, because it may be in no collection.

## Alternatives

- **Watching eBay's offers.** What the user really wants to know. But
  [0030](0030-look-up-one-card-at-a-time.md) asks eBay only when a person does, and stores nothing.
  Comparing offers with those of an hour ago needs both.
- **Remembering for each card whether it was within its price.** A table with a row for each card and
  user, to learn what the past prices already say.

## Consequences

- An alert can be a day behind the market, and there may be no copy for sale at that price.
- A card that has been within its price for longer than a week and falls further is not told.
