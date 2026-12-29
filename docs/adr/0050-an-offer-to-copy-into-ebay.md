# 0050: An offer to copy into eBay

Status: accepted, 2026-12-29. Builds on [0047](0047-when-a-raw-card-is-worth-selling.md)

## Context

The page "What to sell" says which raw cards to think of selling. The user then still had to write
the title and the description, and to settle on a price.

## Decision

- **Prepared for copying, not published.** `GET /cards/{id}/listing` returns a title, a description
  and a price. Nothing is sent to eBay, read from it or stored, so no licence of eBay's is touched.
- **Only recorded facts.** An unknown condition is not mentioned, and the page asks the user to look
  at the card. Flaws that the owner marked in an examination are told to the buyer. The owner's own
  notes, costs and collection never are.
- **The title fits eBay's 80 characters.** The number, the language and the artwork have room even
  beside a long name. The other parts that tell printings apart follow, then the game, the rarity, the
  set and "NM". Where the number does not name the set, as in Pokémon, the set goes before the rarity.
- **The price is the estimate itself, in US dollars.** We know of no measured margin to add. It comes
  from the application's own value, never from offers or sales read at eBay.
- **No price when anything speaks against it**: the doubts of ADR 0047, a copy recorded as worn, a
  major defect, or an estimate under one dollar, because hardly anyone lists a single card for cents.
  The estimate is still shown, with the reason and a link to eBay's sold items.
- **A source says itself whether it runs low for eBay** (`is_low_for_ebay`). Cardmarket does: in a
  comparison of 36 Japanese parallels it was at 0.69 of completed eBay sales in the middle. The page
  says so beside the price and points to recent sales. No factor is added, because the sample is small.

## Consequences

- The text is English, whatever the language of the page, because it is for buyers on ebay.com.
- The offer is for one copy. Copies of the same printing can differ in condition, so each has its own.
- Shipping, returns and photos are left to the user.
