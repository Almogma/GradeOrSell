# 0013: Read the printed number on the device, and let the owner confirm

Status: accepted, 2026-12-25

## Decision

- The scanner identifies a card by its collector number, such as `OP05-119` or `136/189`,
  and searches the owner's collection for it. It never chooses the card: printings that
  differ in language or artwork share a number, so the owner picks one.
- Tesseract reads the number in the browser. Its files (about 7 MB) come from pinned
  packages, are served by this application, and load only when the first card is scanned.
- Tesseract is made for pages and finds nothing when artwork surrounds the print. Our own
  step first cuts out single lines of small print, and each line is read at three sizes.
- Pages may not run WebAssembly. Only the reader's own worker has that permission, through
  the headers of `/ocr`.
- `CardNumberReader` is an interface, so a vision model or a service can replace this one.

## Consequences

- No photo leaves the device for identification, and there is no cost per card.
- On generated pictures with blur, noise and artwork, 50 of 54 numbers were read. Real
  cards are not measured yet, and decorative lettering will be harder.
- A wrong reading usually finds no card. The interface says "looks like" and asks for a check.
- Games without such a number, and cards photographed upside down, need a search.
