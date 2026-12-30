# 0030: Look one card up at a time where a source allows no more

Status: accepted, 2026-12-25, changed 2026-12-28 and 2026-12-30

## Decision

- **eBay, PSA and PriceCharting** are asked about one card, when a user presses a button. What
  they answer is shown, and never written to the database or used in a calculation. The user
  records a sale that fits by hand.
- **PSA's and PriceCharting's answers are kept for an hour in Redis. eBay's are not kept at all.**
  Redis writes to disk, and eBay lets a key work without account deletion notices only when its
  data is not stored.
- **Also for a card on “What to buy”**, which need not be in the collection. There a title is compared
  with the printing more closely, and what it leaves open is shown: see [BUYING.md](../BUYING.md).
- Each works as soon as its key is set. Without a key it is not shown. PriceCharting is not
  offered where anyone can register, because its licence is for internal use.
- Asking prices, running auctions, sales and estimates have different names everywhere.
- Our own check of each title keeps other card numbers and other grades out. It rather shows too
  little than a wrong card.
- Requests are counted for each day. At the limit of a source we stop asking, and the System page
  shows the count.

## Alternatives

- **Use them as price sources for the whole collection.** PSA allows 100 requests a day, eBay's
  licence does not allow building prices from its data, and PriceCharting's data must be deleted
  when a subscription ends.
- **Read the public web pages.** Not allowed by their terms.

## Consequences

- Sold items from eBay need eBay's approval of the Marketplace Insights API, which few get. It is
  a switch of its own.
- The answers were built from the published documentation and tested with invented ones. None has
  been tried with a real key yet.
