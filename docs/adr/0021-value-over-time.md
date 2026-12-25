# 0021: Value over time follows the items owned today

Status: accepted, 2026-12-25.

## Decision

- **The line shows the items owned today**, at the prices of each day. It does not show
  what the collection was worth then, because purchases without a date are common and
  would show up as gains.
- **Only items with a price on the first day and now are counted.** The page says how many
  that is. Otherwise an item that gets its first price would look like a rise.
- **One exchange rate, the latest, converts the whole line**, so it shows the market of the
  cards and not of the currency.
- **Largest moves are measured in money for one copy**, not in percent, because a card that
  went from one cent to three says little.
- **The gain counts only items with both a cost and an estimate.** It is an estimate that
  has not been sold, and the page says so.
- **Small sets and rarities are added together** after the eight largest.

## Alternatives

- **Save the total once a day.** Shows the real past, but starts empty and mixes purchases
  with prices. It can be added later without changing this.
- **Percent for the largest moves.** Fills the list with cards worth a few cents.

## Consequences

- An item sold yesterday is not in the line at all.
- A longer period can count fewer items than a shorter one.
