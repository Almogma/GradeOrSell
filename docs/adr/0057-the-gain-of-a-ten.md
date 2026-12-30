# 0057: Raw cards by what a PSA 10 brings

Status: accepted, 2026-12-30. Replaces the ranking of [0056](0056-what-to-buy-raw.md). Its formula
stays as the average that is shown beside each card.

## Context

The list showed only cards that pay on average over all grades. With the 50% that the owner wants, it
was empty. The owner meant another number: what is won when the card gets a 10. They look for strong
cards, inspect them, and want to choose the gain themselves.

## Decision

- **The scale is the gain with a PSA 10**, from 50% to 500%, on everything that is paid.
- **The risk stays in sight.** Each card shows PSA's share of tens, what is left with a 9 and the
  average. The list starts with the best average, because the highest gains belong to cards that hardly
  ever get a 10.
- **"Pay up to" follows the scale.** It is the price at which a 10 still brings the chosen gain.
- **A price that rests on few sales is left out** until it is asked for. A new set and fast growing
  supply are marked and stay in the list.
- **One Piece and Pokémon, six years, any price.** Both are constants in `collect.py`.
- **No database of its own.** Two shared tables hold the sets and the cards, and prices are joined from
  the daily ones. A second database would need its own backup, migrations and updates, for some
  thousand rows.
- **Its own hourly run and more requests**, 75 an hour and 300 a day. Owned cards keep 75 and 200,
  which is enough to ask about each of them every week.

## Consequences

- The first pass over all sets takes about a week. Then every card is asked about weekly.
- Filling in graded prices of newly imported cards takes longer than before.
