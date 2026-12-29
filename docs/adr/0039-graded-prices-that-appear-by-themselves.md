# 0039. Graded prices that appear by themselves

Status: accepted, 2026-12-29. Replaces the page of [0032](0032-look-up-graded-prices-in-order.md)
and extends [0037](0037-collected-graded-sales.md)

## Context

A page listed which graded prices to look up, and the user answered card by card. For a real
collection that is hundreds of errands, and the owner does not want to do any of them.
Collecting helped too slowly: a search and a request per grade for each of 2,100 printings took
ten days, and more than half of the cards waited for a choice between entries.

## Decision

- **One list instead of errands.** `/graded-prices` shows every raw card with its raw, PSA 9 and
  PSA 10 price, how many sales each rests on, and what grading leaves after costs. A card
  without a price says why. Nothing on the page has to be answered. Choosing between entries and
  recording a sale remain possible for a single card.
- **Whole sets are matched at once.** Assetra shows what PSA has registered for a set, with the
  number of graded copies. Such a list settles all printings of a set in a few requests. It also
  shows whether a second version exists, which a search result does not. So fewer cards need a
  choice, and a known pair of twins is never guessed. A list is kept for 30 days. A set of which
  fewer than five printings are owned is still searched card by card.
- **One request for both grades.** The page of a card has the ten newest sales of each grade.
- **OnePrice is a second source, for English One Piece.** Its card id is TCGplayer's product id,
  which the price estimate already has, so nothing is matched by name. It gives a median with
  the number of sales, not the sales. The medians are in a table of their own and never enter
  the sales ledger. "Prices by OnePrice" is shown with a link, as they ask.
- **The newest sales count.** The value of a grade is the median of our sales of the last 90
  days when there are at least three, then the median of OnePrice, then our sales of the last
  year. Before, a year was always taken together, and prices move faster than that.
- **What cannot be right is left out.** The medians of a card are not used when PSA 9 is above
  PSA 10, or when PSA 10 is below 60% of the raw estimate.
- **A price that is not sure neither leads nor counts.** Fewer than five sales, prices far apart
  or a long period are the doubts of [MARKET_ANALYSIS.md](../MARKET_ANALYSIS.md). Such a price is
  shown with its doubt. The card is under "may pay", after all cards that pay at a sure price, and
  the advice is conditional at most. The first real list was led by a card at $30,000 whose
  three sales were $10,000, $30,000 and $49,100.
- **Cards that already have a PSA 10 price from either source are asked about last.**

## Rejected

- **Filling a missing PSA 9 from PSA 10** with a usual ratio. It would look like a market price.
- **An average of both sources.** They partly count the same sales.
- **Keeping "it sells for less" as an answer.** Nobody has to answer now. The table stays, so
  that no recorded answer is deleted by an update.

## Consequences

- With the real collection, 490 of 2,083 raw cards had a price after the first run of OnePrice.
  The rest takes three to four days instead of ten.
- For 200 cards with a sale in both sources, OnePrice's median and Assetra's last PSA 10 sale
  were within a factor of two for 184. A single sale differs from a median, so this shows that
  both mean the same card, not how exact either is.
- Links that were made automatically are decided again from the lists. What a person chose stays.
- Cards that nobody sold graded stay without a price, and say so.

## Added on 2026-12-29

- **An entry that is on the list of its set stays when nothing on the list fits our words.** The two
  only name the version differently ("Secret" for "Secret Rare"), and dropping it lost good sales.
- **Printings without an entry are decided again on every run**, without a request, so that better
  rules reach them at once.
- **When several entries fit, the sales still go.** They may be of the other version, whose price can
  be very different. The source gives them again for the entry that a person chooses.
- **A first verdict on a card is no alert.** It only says that a price has arrived.
