# API

The complete reference is the committed [`openapi.json`](../apps/api/openapi.json).
While developing, browse it at `/api/docs`.

## Conventions

- Base path `/api/v1`. A breaking change gets a new version.
- JSON in and out. Times are ISO 8601 in UTC. Money is a decimal **string**
  such as `"129.90"`, next to a currency code. A JSON number is refused, because it may
  already have been rounded. `null` means unknown, which is not zero.
- Authentication is a session cookie set by `POST /auth/login`. Requests that change
  something must come from the application's own origin.
- Something in another user's workspace answers `404`, not `403`, so its existence is
  not revealed.
- Each response has an `X-Request-ID` that also appears in the server logs.

## Errors

```json
{
  "error": {
    "code": "invalid_input",
    "message": "Some values are not valid.",
    "fields": [{ "field": "password", "problem": "too_short" }],
    "context": {}
  }
}
```

`code` is stable and is what a client should test. `message` is for developers.
`context` holds values an explanation can mention, such as the name already taken.

| Status | Codes |
| --- | --- |
| 400 | `wrong_password` |
| 401 | `not_authenticated`, `invalid_credentials` |
| 403 | `forbidden`, `registration_closed`, `cross_origin` |
| 404 | `not_found` |
| 409 | `email_taken`, `collection_name_taken`, `collection_not_empty`, `certification_taken`, `card_name_conflict`, `import_finished`, `import_changed`, `not_assessable`, `too_many_photos` |
| 422 | `invalid_input`, `unknown_game`, `unreadable_file`, `file_too_large`, `unusable_photo` |
| 429 | `rate_limited`, with `Retry-After` in seconds |
| 503 | `service_unavailable` |

## Endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /auth/options` | Whether registration is open |
| `POST /auth/register`, `/auth/login`, `/auth/logout` | Sessions |
| `GET /me/two-factor` | Whether two-step sign-in is on |
| `POST /me/two-factor/setup`, `/confirm`, `/recovery-codes`, `/turn-off` | Turn it on with a first code, renew the recovery codes, turn it off |
| `GET /me/data` | Every record and photo of the account as a ZIP file |
| `POST /me/delete` | Delete the account with everything in it |
| `GET /me` | The signed-in user |
| `PATCH /me/preferences` | Change some preferences |
| `POST /me/password` | Change password and end other sessions |
| `GET /me/sessions`, `DELETE /me/sessions/{id}`, `POST /me/sessions/end-others` | Where the account is signed in, and signing out there |
| `GET, POST /collections` | List and create |
| `GET, PUT, DELETE /collections/{id}` | One collection |
| `GET /catalog/games` | Every game with its rarities in order, languages, editions, finishes and number format |
| `GET /catalog/sets?game=` | Choices for the card form |
| `GET, POST /cards` | Search, filter and sort, with how each estimate moved in 30 days; add identical copies |
| `GET, PUT /cards/{id}` | One copy |
| `GET, PUT /cards/{id}/price` | The estimate, its history and other candidates; choose the right product |
| `GET, PUT, DELETE /cards/{id}/grading` | The grading scenario of an ungraded card, with its result |
| `POST /cards/{id}/grading/preview` | Calculate a scenario without saving it |
| `POST /cards/{id}/sales/several` | Record up to 20 sales, all or none |
| `GET, POST /cards/{id}/sales`, `DELETE /cards/{id}/sales/{sale}` | Completed sales of the printing, and what they say about its value |
| `GET, PUT /cards/{id}/graded-sales` | Which entry of the source this printing is; choose the right one, or none |
| `POST /cards/{id}/graded-sales/check` | Ask the source for its sales now |
| `GET /cards/{id}/population` | PSA's count of every grade, and the counts of each day on which they were read |
| `GET, PUT, POST /price-updates` | When prices were last checked and will be again; choose the interval; check now (the last two for an administrator) |
| `GET /graded-sales` | How far collecting is, and the printings that wait for a choice |
| `GET /sales/imports/template`, `POST /sales/imports/preview` | A workbook with the owned printings to fill in; what a file with completed sales would add |
| `GET, POST /sales/imports`, `DELETE /sales/imports/{id}` | Files that were read before; record the sales of a file; take them back |
| `GET /opportunities` | Ungraded cards with advice, filtered and ranked |
| `GET /purchases/missing` | Copies whose price is not known, the most valuable first |
| `POST /purchases`, `GET /purchases`, `DELETE /purchases/{id}` | One total for several copies, divided between them, and taking it back. `POST /purchases/preview` only calculates |
| `POST /sold`, `GET /sold` | Record that copies were sold, and what the sold ones earned |
| `GET`, `DELETE /sold/{id}` | One sold copy, and taking its sale back |
| `GET /graded-prices` | Raw, PSA 9 and PSA 10 price of each ungraded printing, and whether grading pays |
| `GET /cards/{id}/worth` | The same for one raw card, whatever comes out of it |
| `GET /graded-prices/cards?ids=…` | The prices of up to 100 cards, for the tiles of the collection |
| `GET /worth-grading` | Only the printings worth sending, with the average gain and PSA's shares |
| `GET /worth-selling` | Raw cards for which something speaks for selling now, what a sale leaves, and why |
| `GET /cards/{id}/listing` | An offer of one raw card to copy into eBay: title, description, price, and what speaks against the price |
| `GET /worth-buying` | Raw cards by what a PSA 10 brings, owned or not, with the most to pay for each ([BUYING.md](BUYING.md)) |
| `GET /market-intelligence` | How the market moves, which cards passed every check and fit a budget, why the others did not, and what each calculation is worth so far ([ADR 0075](adr/0075-four-questions-behind-gates.md)) |
| `GET /market-intelligence/shadow` | What the strategies chose with money that does not exist, and what became of it after 7 to 365 days ([ADR 0077](adr/0077-proof-before-advice.md)) |
| `GET /market-intelligence/health` | How far the data of the market can be trusted, which cards look odd, and for administrators whether the work behind it is done ([ADR 0078](adr/0078-an-unusual-ranking-recommends-nothing.md)) |
| `GET /market-intelligence/cards/{id}` | Everything that the conclusions about one card rest on: checks, sales that count and that do not, days and signals |
| `GET /worth-buying/{id}/offers` | Copies of such a card at eBay now, raw or with a PSA 10 (`grade=10`), with what each title leaves open. Never kept |
| `GET /cards/{id}/advice` | The advice for one card, with its reasons |
| `GET, PUT /grading-costs` | What grading and selling usually cost |
| `GET /grading-costs/price-list` | The grading company's levels, with source and date |
| `GET, POST /submissions`, `GET, PUT, DELETE /submissions/{id}` | Grading submissions with their totals |
| `GET /submissions/{id}/candidates` | Cards to add, also within a budget |
| `POST /submissions/{id}/cards`, `DELETE /submissions/{id}/cards/{item}` | Add cards or take one out |
| `PUT /submissions/{id}/results` | Record grades, which also changes the cards |
| `GET /submissions/own-results` | How many own cards came back as a 10 |
| `GET /cards/{id}/advice/history` | How the advice for a card changed |
| `GET, POST /watchlist`, `DELETE /watchlist/{id}` | Prices that are waited for, of any card of the market, raw or with a PSA 10 |
| `GET /watchlist/cards?q=…` | Finds a card of the market, with both prices as far as they are known |
| `GET /alerts`, `GET /alerts/unread`, `POST /alerts/read` | What needs an action, and updates from the market (`group`) |
| `GET, PUT /alerts/settings` | What to alert about, and the hour of the daily summary |
| `GET /daily-summary` | The newest daily summary, as it was sent |
| `GET /messages`, `DELETE /messages/{id}`, `POST /messages/{id}/test` | Where alerts go outside the application |
| `POST /messages/browsers`, `/messages/telegram`, `/messages/email` | Add a browser, or start with Telegram or email |
| `POST /auth/password/forgot`, `/auth/password/reset` | A new password through a link by email |
| `GET /assistant`, `POST /assistant/questions` | Whether the assistant is on, and earlier conversations; ask something. The answer comes later |
| `GET, DELETE /assistant/conversations/{id}` | Questions with their answers, and which records they came from |
| `GET /admin/integrations` | State of each data source, and what has a price. Administrators only |
| `GET /checklists/sets?game=` | The sets you have cards of: how many cards each has, and how many are here |
| `GET /checklists/set?game=&language=&name=` | Every card of a set, its printings with estimates, and which are here |
| `GET, PUT, DELETE /cards/{id}/target` | The price that the ungraded copies of this printing wait for |
| `GET /cards/values?game=` | The sets, rarities and artworks among the cards of a game, for filters |
| `GET /portfolio` | Totals and their parts by type, game, set and rarity, and what is missing from them or old |
| `GET /portfolio/history?days=` | Value over 7, 30, 90 or 365 days of the items owned today |
| `GET /portfolio/movers?days=` | Items whose price rose and fell the most |
| `POST /cards/move`, `/cards/remove` | Many copies, all or none |
| `GET /cards/export` | Everything as XLSX, which can be imported again |
| `POST /cards/{id}/images/{front or back}` | Add a photo. The body is the JPEG itself, up to 8 MB |
| `GET /cards/{id}/images` | Photos of a copy |
| `GET, DELETE /card-images/{id}` | One photo. `?small=true` gives a small copy |
| `GET, POST /cards/{id}/assessments` | History of a copy; record an assessment |
| `DELETE /assessments/{id}` | Remove one |
| `GET /assessments/outcomes` | Copies graded after they were scanned, each with its last assessment |
| `GET, POST /imports` | Earlier imports; upload a CSV or XLSX file |
| `GET /imports/{id}/review`, `PUT /imports/{id}/plan` | Preview, and change how the file is read |
| `POST /imports/{id}/commit`, `/imports/{id}/undo` | Save and undo |
| `GET, DELETE /imports/{id}`, `GET /imports/{id}/rows` | Report, discard, and the original rows |
| `GET /admin/system` | System status, administrators only |

Outside the version prefix, `/api/health/live` says the process runs and
`/api/health/ready` says that its database and Redis are usable.
