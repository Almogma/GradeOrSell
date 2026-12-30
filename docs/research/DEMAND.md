# Demand and popularity

Researched in December 2026. The question was how much a card or a character is wanted, from a source that may be used, and
whether it helps to choose what to buy.

## What was looked at

| Source | What it says | Decision |
| --- | --- | --- |
| Counted sales of graded copies, by [Assetra](https://assetra.co) | Sales of each printing in 7, 30, 90 and 365 days by grade, and of a PSA 10 by month. The application asks for this answer already | **Used.** It is what people paid for, not what they looked at |
| [Google Trends](https://developers.google.com/search/apis/trends) | Searches | Interface in alpha, by application. Its page is not read by a program |
| Page views of Wikipedia | Readers of a character's article | Open, but it refuses addresses that many share, and most characters have no article of their own |
| [Limitless](https://docs.limitlesstcg.com/developer) tournaments | Cards that are played | Keys are for public projects, and played cards are mostly not collected ones |
| Reddit | Posts | New requests for access ended |
| Resellers of eBay's sold items | Raw sales | No right to pass them on was found. Not used |
| Number of offers at a shop | Supply | An offer is no sale |

So demand here means **completed sales of copies with a PSA 9 or 10**. Nobody counts the sales of raw copies.

## What is shown

| Number | How |
| --- | --- |
| Pace of a card | 13 or more sales in 90 days: often. 3 or more: steady. 1 or 2: seldom. None: a caution, "a buyer may be hard to find" |
| PSA 10 now and before | Three whole months against the three before. The running month is left out |
| A character | All its cards whose sales are known, from three cards on |
| Change of a character | Its change **against all known cards of the game**, from 10 earlier sales on |

The change is compared with the game because the whole market moves. Sales of One Piece fell from the summer to the
autumn of 2026. Without the comparison every character of it would look as if it lost its followers.

DON!! cards and energies are no character. A character with many cards sells more for that alone, and the page says so.

## Limits

- **The source began to count ordinary cards in spring 2026.** In a random sample of 77 printings most had their first counted
  sale from February to May. Before June 2026 a low number means that nobody counted. So nothing compares with a year ago, and a
  comparison by month only uses months from June 2026 on (`complete_since` of the source).
- Few sales are ordinary: in the same sample about a quarter had none of a PSA 10 in the last three months.
- Sales at shops and between people are not in it.
- Graded sales stand in for raw ones. A cheap card that nobody grades can sell every day raw.
- The list grows over days: the highest 400 cards of the ranking are asked about in turn, within the limits of the source.

## Why it is not in the score

[A signal enters the score](IMPLEMENTATION_ROADMAP.md#how-a-change-is-validated) when it helped in both halves of the past, after
costs. Half a year of counts cannot show that. It is information beside the score, and it can be tested from the summer of
2027 on, when there is a year of whole months.
