# 0042. Tiles in a gold frame

Status: accepted, 2026-12-29. Builds on [0041](0041-raw-beside-its-grades.md).
Its look was replaced by [0045](0045-one-design-system.md)

## Context

The owner asked for tiles that feel luxurious, saw four styles as pictures, and chose the first: a
card on black in a thin gold frame, lit like in a display case, with serif letters and the PSA 10
price in gold.

## Decision

- **"Worth grading" and the collection's pictures show cards this way.** Lists, forms and the card
  page keep the plain style, because a page of rows is read and not looked at.
- **One utility, `vault`, holds the style.** It is dark in both themes and gives the usual colour
  names their own values, so what stands inside needs no second set of colours.
- **Gold is only for a PSA 10 price that is sure and pays.** Any other price is cream.
- **A gain at a doubtful price is not shown**, here and on the card page: three odd sales can make
  a card of two dollars promise 15,000%. The price stays, marked as not sure. A loss is shown,
  because it does not raise hopes.
- **`GET /graded-prices/cards` answers for the cards of one page.** Copies that share a printing get
  the same prices. Graded, sealed and other people's cards are left out.
- **Every grade says how many copies PSA gave it** (POP), which comes with the sales. What is not
  known yet is a dash or says so, because it is not zero.
- **What is photographed on white, like a box, stands on a warm ground** that the white takes on.

## Consequences

- Two more font families are served from our own address. A browser loads only the alphabets that a
  page uses.
- A page of the collection has fewer and larger pictures in a row: four on a wide screen.
