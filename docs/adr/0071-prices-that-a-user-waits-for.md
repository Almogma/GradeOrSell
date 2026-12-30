# 0071: Prices that a user waits for, of any card

Status: accepted, 2026-12-30. Extends [0019](0019-alerts.md) and [0061](0061-an-alert-when-a-card-falls-to-its-price.md)

## Context

A target price existed only for a raw card that is owned. A buyer waits for the price of a card that they do not have, and
mostly for a copy with a PSA 10.

## Decision

- **A watch belongs to a printing of the market**, a grade (raw or PSA 10), a direction and an amount in the user's currency. There is
  one for each printing and grade: a new one takes the place of the last.
- **The price is one that was paid.** A PSA 10 counts by the careful price of What to buy: its completed sales. A raw copy counts by
  its market price, or by its sales where these are known to be lower. An asking price never sets off an alert.
- **Nothing is told by a price that is not sure**: thin or scattered sales, sales read more than ten days ago, or a raw price that
  the source stopped sending. The page shows such a price and says that it is not enough.
- **It is told once.** The watch then says when it was reached, and waits again when a price is set again.
- **Watched PSA 10 copies are looked up first**, and again after 20 hours, within the limits that exist. At most 100 watches
  for each user keep that possible.
- **The alert goes the way of the others**: the list, push, Telegram and email. It says that it is no offer, and by how many sales.
- **It is a module of its own**, `watchlist`, above `buying` and below `notifications`, because the market knows no users.

## Alternatives

- **Adding the grade to the target prices.** They belong to an owned card, and most watched cards are in no collection.
- **An alert for a cheap offer.** The source sees offers with delay and most are gone by then. The page lists them instead
  ([0070](0070-graded-copies-below-real-sales.md)).
- **Telling again on every new crossing.** Prices swing around a limit, and the message would lose its weight.

## Consequences

- A price can be a day old when it is told.
- A PSA 10 that hardly sells may never be told, however long it is watched. The page shows why.
