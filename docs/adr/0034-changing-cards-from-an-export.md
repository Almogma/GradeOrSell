# 0034. An edited export changes the cards it came from

Status: accepted, 2026-12-28. Extends [0010](0010-spreadsheet-import.md)

## Context

Profit needs to know what a card cost, and most files with collections do not say. Typing a
thousand prices is work for a spreadsheet program. The export opens in one, but importing it
again only counted copies, so the prices that were filled in were ignored without a word.

## Decision

- The export has a last column, **Copy id**. A row with the id of a copy in this workspace is
  about that copy. Any other id means nothing, and the row is counted as before.
- The row may change the price, the expenses, their currency, the purchase date, the seller, the
  condition and the notes. The card, its grade and its collection are changed in the application,
  where their consequences are visible.
- By default a file **only fills in what is unknown**. Replacing a known value is a choice for the
  whole file, and the review shows each old value next to the new one.
- **An empty cell never clears a value.** A column can be empty for many reasons.
- A row that no longer describes the card of its copy changes nothing and is counted. Sorting
  only some of the columns would otherwise put a thousand prices beside the wrong cards.
- An amount never changes its currency by accident. A row that names another currency must give
  every amount again, and a row without a currency keeps the one that is there.
- Saving sends back a fingerprint of the changes that were shown. If one would be different by
  then, nothing is saved.
- The row of the import keeps the values before and after. Undoing returns each value, unless
  someone changed it since.

## Rejected

- **Matching other files by card.** Five equal copies with five prices have no order, so a guess
  would give a copy the price of another.
- **Refusing values that changed here after the export.** People save the same file and import it
  several times, and each import changes the copies. The old value on the screen says enough.

## Consequences

- A line that is copied within the file is a new copy: the first one takes the id.
- Sold copies are left alone.
- Updating 2,460 copies takes about two seconds within the request.
