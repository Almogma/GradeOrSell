# 0051: Which price holds for Japanese One Piece cards

Status: accepted, 2026-12-29. Adds to [ADR 0022](0022-second-price-source.md) and
[ADR 0039](0039-graded-prices-that-appear-by-themselves.md).

## Context

Cardmarket's trend for Japanese One Piece cards was often half of what a collection app says, or
less. Nothing told which of the two is right. Many cards also had no PSA price, and nobody knew
whether they waited for their turn or whether there is nothing to find.

## What was compared, on 2026-12-29

| Cards | Compared with | Cardmarket | The collection app |
|---|---|---|---|
| 17 parallels | [OP Box Index](https://opboxindex.com): asking prices of Japanese shops, Near Mint | 0.91 | 1.73 |
| 36 parallels | PriceCharting: completed eBay sales, ungraded | 0.69 | 1.13 |

The numbers are medians of the ratios. The page of PriceCharting did not always say which column
a price belongs to, so its row is less certain.

- **Parallels: Cardmarket agrees with the shops in Japan.** Copies that sell one by one on eBay
  bring more. The app's price is on the low side for a sale there.
- **Common cards: no source is sure.** Cardmarket says cents. A single one costs two or three
  dollars on eBay, because nobody lists it for less. The value of a pile of them is nearer to
  Cardmarket.
- **Sealed boxes: Cardmarket is too low for some.** Its product is "Non-English", so it can hold
  other languages. Completed sales of the first Japanese box were about twice as high.

## Decision

- **Cardmarket stays the source for Japanese One Piece cards**, and no factor is put on it. A
  factor would be our invention, and it differs by card.
- **More labels are understood**, where the list of a set shows that nothing else can be meant:
  "Haki Special Alternate Art" is an SP, an SP that is a wanted poster is filed as the poster, a
  rarity "TR" is a treasure rare, and a label with only the begin or the end of a name counts
  from seven letters on.
- **Cards are matched with prices when the worker starts**, so an update of the app helps at once
  and not only when a source has new prices.

## Alternatives

- **PriceCharting's paid interface.** It has PSA prices for some of the Japanese cards that
  Assetra has not. Only few of them are worth more than $5, so it is not worth a subscription.
- **OP Box Index as a source.** Its licence allows it, but it covers only about ten of the dearest cards
  of a set.

## Consequences

- Most cards without a PSA price are commons that hardly anyone has graded. That is an answer and
  not a gap, and no other source would fill it.
- The corrected and the first print of a card share a number. A person still chooses there.
