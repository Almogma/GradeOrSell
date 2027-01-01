# Decisions

Why things are the way they are, one file for each decision that is costly to reverse. To add one,
take the next free number, keep to the parts of the newest file, and run
`python3 scripts/check_docs.py --write`, which writes this list. An old decision is not rewritten:
a new one says that it replaces it, and the old one links to the new.

| Number | Decision |
| --- | --- |
| [0001](0001-modular-monolith.md) | Modular monolith, one backend package |
| [0002](0002-workspace-tenancy-with-row-level-security.md) | Workspaces as tenants, enforced by row-level security |
| [0003](0003-server-side-sessions.md) | Server-side sessions in a cookie |
| [0004](0004-money-and-currency.md) | Decimal money, original currency preserved |
| [0005](0005-catalog-identity.md) | Definition, variant and copy are three things |
| [0006](0006-market-observations.md) | Market data keeps its kind and its origin |
| [0007](0007-background-jobs.md) | Celery with job history in PostgreSQL |
| [0008](0008-web-application.md) | Next.js on the same origin, with a generated API client |
| [0009](0009-private-and-shared-catalog-entries.md) | Catalog entries are shared or private |
| [0010](0010-spreadsheet-import.md) | An import only adds what is missing |
| [0011](0011-measure-card-photos-in-the-browser.md) | Measure card photos in the browser, without a model |
| [0012](0012-photo-storage.md) | Keep photos in a directory behind a storage interface |
| [0013](0013-read-card-numbers-on-the-device.md) | Read the printed number on the device, and let the owner confirm |
| [0014](0014-estimated-prices.md) | Estimated prices, matched to the exact printing |
| [0015](0015-grading-scenarios.md) | Grading scenarios start from the user's numbers |
| [0016](0016-recorded-sales.md) | Completed sales are recorded by hand first |
| [0017](0017-rule-based-recommendations.md) | Recommendations are fixed rules, worked out on request |
| [0018](0018-grading-submissions.md) | Grading submissions keep what was expected |
| [0019](0019-alerts.md) | Alerts compare with what the user was last told |
| [0020](0020-exchange-rates.md) | Reference rates of the European Central Bank |
| [0021](0021-value-over-time.md) | Value over time follows the items owned today |
| [0022](0022-second-price-source.md) | Cardmarket for Japanese One Piece cards |
| [0023](0023-sales-from-a-file.md) | Completed sales from a file |
| [0024](0024-assistant-over-real-records.md) | An assistant that reads the real records |
| [0025](0025-two-step-sign-in.md) | Two-step sign-in with an authenticator app |
| [0026](0026-own-data.md) | Taking all own data out, and deleting an account |
| [0027](0027-messages-outside-the-application.md) | Alerts leave the application by push, Telegram and email |
| [0028](0028-backups-elsewhere.md) | Copy backups away from the server with restic |
| [0029](0029-plans-and-feature-switches.md) | Plans hold the limits and the feature switches |
| [0030](0030-look-up-one-card-at-a-time.md) | Look one card up at a time where a source allows no more |
| [0031](0031-limits-between-users.md) | More than one barrier between users, and between containers |
| [0032](0032-look-up-graded-prices-in-order.md) | Look up graded prices in a useful order |
| [0033](0033-sold-copies-stay.md) | A sold copy stays, outside every list and total |
| [0034](0034-changing-cards-from-an-export.md) | An edited export changes the cards it came from |
| [0035](0035-product-pictures.md) | Product pictures stay at their source |
| [0036](0036-one-profile-per-game.md) | One profile per game |
| [0037](0037-collected-graded-sales.md) | Collect sales of graded cards |
| [0038](0038-the-price-list-of-the-grading-company.md) | The price list of the grading company |
| [0039](0039-graded-prices-that-appear-by-themselves.md) | Graded prices that appear by themselves |
| [0040](0040-which-cards-are-worth-sending.md) | Which cards are worth sending |
| [0041](0041-raw-beside-its-grades.md) | Raw beside its grades |
| [0042](0042-tiles-in-a-gold-frame.md) | Tiles in a gold frame |
| [0043](0043-rounds-of-prices.md) | Rounds of prices, and the population by day |
| [0044](0044-market-of-a-card.md) | The market of a card |
| [0045](0045-one-design-system.md) | One design system |
| [0046](0046-one-calculation-for-a-page.md) | One calculation for a page |
| [0047](0047-when-a-raw-card-is-worth-selling.md) | When a raw card is worth selling |
| [0048](0048-the-list-of-cards-above-its-parts.md) | The list of cards is a module above its parts |
| [0049](0049-other-spellings-and-sales-taken-back.md) | Other spellings of a product, sales that are taken back, and the value of graded cards |
| [0050](0050-an-offer-to-copy-into-ebay.md) | An offer to copy into eBay |
| [0051](0051-which-price-holds-for-japanese-cards.md) | Which price holds for Japanese One Piece cards |
| [0052](0052-a-number-of-its-own-forgives-a-name.md) | A number of its own forgives another spelling of the name |
| [0053](0053-a-median-of-two-prints-is-not-sure.md) | A median of two prints is not sure |
| [0054](0054-one-price-for-several-cards.md) | One price for several cards bought together |
| [0055](0055-one-summary-each-morning.md) | One summary each morning |
| [0056](0056-what-to-buy-raw.md) | What to buy raw |
| [0057](0057-the-gain-of-a-ten.md) | Raw cards by what a PSA 10 brings |
| [0058](0058-estimates-until-checked.md) | Show cards with the source's estimate until their sales are checked |
| [0059](0059-a-price-needs-a-second-source.md) | A dear price needs a second source |
| [0060](0060-raw-cards-count-by-their-sales.md) | Raw cards count by their sales when the price is far above them |
| [0061](0061-an-alert-when-a-card-falls-to-its-price.md) | An alert when a card falls to its price |
| [0062](0062-promos-by-their-occasion.md) | Tell promotional cards apart by their whole occasion |
| [0063](0063-japanese-decks-and-promos.md) | Japanese starter decks have a price, single promos do not |
| [0064](0064-own-results-for-the-chance-of-a-ten.md) | Own results for the chance of a 10 |
| [0065](0065-past-results-beside-the-collection.md) | Past results stand beside the collection |
| [0066](0066-the-print-that-its-owner-names.md) | The print of a card is the one that its owner names |
| [0067](0067-sources-that-can-be-replaced.md) | Sources that can be replaced |
| [0068](0068-a-ranking-that-was-tested.md) | A ranking that was tested, and no forecast |
| [0069](0069-demand-is-counted-sales.md) | Demand is counted sales, beside the score |
| [0070](0070-graded-copies-below-real-sales.md) | Graded copies for sale, below real sales |
| [0071](0071-prices-that-a-user-waits-for.md) | Prices that a user waits for, of any card |
| [0072](0072-advice-withdrawn-after-an-audit.md) | Buying advice is withdrawn after an audit |
| [0073](0073-prices-have-to-be-sound-first.md) | A price has to be sound before anything is concluded from it |
| [0074](0074-a-value-needs-sales.md) | A value needs sales, and a sale keeps its record |
| [0075](0075-four-questions-behind-gates.md) | Four questions behind gates, instead of one score |
| [0076](0076-one-doubt-for-every-list.md) | A price that cannot be relied on counts nowhere |
| [0077](0077-proof-before-advice.md) | Strategies prove themselves with money that does not exist |
| [0078](0078-an-unusual-ranking-recommends-nothing.md) | A ranking that changes too much recommends nothing |
| [0079](0079-updates-that-go-back.md) | The server updates itself at night, and goes back when that fails |
| [0080](0080-alerts-lead-with-what-needs-an-action.md) | Alerts lead with what needs an action |
| [0081](0081-a-second-source-in-what-to-buy.md) | One Piece prices in "What to buy" are held against a second source |
