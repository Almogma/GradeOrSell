# Words

What the application, the code and the documents mean by these words.

## Cards

| Word | Meaning | In the code |
| --- | --- | --- |
| Franchise, game | One Piece, Pokémon, Naruto and so on. The interface says franchise, the code game | `Game` |
| Set | A release of a game | `CardSet` |
| Card | A design with its number in a set, whatever it was printed on | `CardDefinition` |
| Printing, variant | One version of a card: language, artwork, edition, finish. Prices belong to a printing, and two printings are never mixed ([ADR 0005](adr/0005-catalog-identity.md)) | `CardVariant` |
| Copy | One physical card or sealed product that somebody owns | `OwnedCard` |
| Sealed | A product that was not opened, such as a booster box | |
| Workspace | Everything private of one account. No query crosses it ([ADR 0002](adr/0002-workspace-tenancy-with-row-level-security.md)) | `workspace_id` |

## Grading

| Word | Meaning |
| --- | --- |
| RAW | Not graded |
| Graded | Judged by a company such as PSA, BGS or CGC, with a grade, in a sealed case |
| PSA 10, PSA 9 | The highest grade of PSA, and the one below |
| Population | How many copies of a printing PSA gave each grade |
| Share of tens | The part of the graded copies that got a PSA 10. It says nothing about a certain copy |
| Submission | Cards that are sent to a grading company together |
| Scan | Photos and measurements of a copy. Never a grade, and never a prediction of one |

## Prices

| Word | Meaning |
| --- | --- |
| Completed sale | Somebody paid this price. The only thing that is called a sale |
| Asking price, offer | What a seller wants. Never part of a value |
| Estimate | What a price source says a printing is worth. Always shown with its source |
| Value | What a copy counts for in totals: the estimate, or the sales when it is far above them ([ADR 0060](adr/0060-raw-cards-count-by-their-sales.md)) |
| Median | The middle one of several sales, so that one odd sale does not move it |
| Not sure, in doubt | There is a reason not to trust a price, and it is shown. It never leads a list or an advice by itself |
| Match | The link between a printing and the product of a price source. What does not surely fit waits for a person |
| Advice | Grade, hold, sell or inspect, by fixed rules ([RECOMMENDATIONS.md](RECOMMENDATIONS.md)) |
