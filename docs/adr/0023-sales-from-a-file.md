# 0023: Completed sales from a file

Status: accepted, 2026-12-25. Adds to [ADR 0016](0016-recorded-sales.md).

## Context

No open source has completed sales of graded cards, so users collect them. One at a time is
slow for a large collection. A file can hold anything, though: search results from a
marketplace often mix sold items with items that are still for sale.

## Decision

- **A file must have a column for the sold price, by name.** A column called only "Price" or
  "Market price" is not used, because it does not say what it is.
- **Each row says how the card was sold**: sold, auction or accepted offer. If a row does not
  say, the user must state that all rows are completed sales. A row marked as an asking
  price, a best offer or an estimate is refused even then.
- **We offer a workbook with one line for each printing that the user owns.** Its card id
  makes the match certain. The name and number must still agree with the id, which catches a
  sheet where only some columns were sorted. Without an id, a row is matched by set, number,
  name, language and artwork, and only if exactly one owned printing fits.
- **Unclear values are refused, not guessed**: dates such as 03/04/2025, and a currency that
  does not fit the sign in the price.
- **Repeats are safe.** A sale that is already recorded with the same details is not added
  again. Two equal rows in one file are two sales. A known link with other details is a
  conflict, and nothing is changed.
- **Nothing is stored before the user confirms.** The browser sends the file again to save it,
  with the number of sales it showed. If that number is no longer right, nothing is saved.
- **An import can be undone.** It removes only the sales that it added.

## Alternatives

- **Keep the uploaded rows and correct them in the browser**, like the import of a
  collection. Sales files are small and easy to correct, so this did not justify more tables.
- **Create cards that are not in the collection.** A typing mistake would create a card.

## Consequences

- Sales of cards that the user does not own cannot be imported.
- Files from marketplaces need a sold-price column with a clear name and may need more
  columns, such as the set.
