# 0035. Product pictures stay at their source

Status: accepted, 2026-12-29

## Context

The owner expects a picture beside every card and box, as in other collection applications,
without photographing each one. Our price source TCGCSV names a picture for nearly every
product that it lists. The pictures belong to the publishers and to TCGplayer.

## Decision

- **We keep only the address.** The browser loads the picture from TCGplayer's own picture
  server. We store no copy and pass none on. The content security policy allows that one
  place, and `picture_address` drops every other address that a source sends.
- **The product that gives the price gives the picture.** Without such a match, or where its
  source has no pictures, `find_picture` looks through all sources that are on:
  the same printing first, then the same one in another language, then another version of the
  same number. Sealed products and cards without a number need the same name and version.
- **It says when a picture is not exact.** Another version carries a "≈" in every list and a
  sentence on the card's page, another language a sentence. A picture never decides a price.
- **A missing picture is replaced by a similar one.** The source also names pictures that it does
  not have, such as those of most Japanese Master Ball cards. Only the browser finds out, so the
  API sends a similar picture along, and the browser shows it with the "≈".
- **The owner's own photo comes first**, because it shows the copy itself.
- **A person who says "none of these" about the products gets no picture of them.**

## Alternatives

- **Copies on our server.** Works when the source is down, but it stores and serves other
  people's pictures, and needs space and a way to purge them.
- **One picture source for each game.** More to maintain. TCGCSV covers all games we price.

## Consequences

- TCGplayer sees the address of the browser and which pictures it loads. It does not learn
  the page, the account or the quantity.
- Turning the source off removes its pictures at once, like its prices.
- On a real collection of 2,468 items 97% have a picture: 75% exact, 19% in another language
  (Japanese One Piece cards, which only have pictures in English) and 3% another version.
  Most of the others are special DON!! cards and gift boxes.
