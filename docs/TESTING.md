# What is tested, and what is not

The aim is that every feature is tried the way a person uses it, on a desktop and on a phone, and
that whatever a test cannot show is written down here instead of assumed.

A pull request runs only the tests that belong to it. Everything runs when the owner asks:
[what is tested, and when](WORKFLOW.md#what-is-tested-and-when).

## The parts

| Part | Tests | What it shows |
| --- | --- | --- |
| API | `apps/api/tests` | The rules, the numbers, who may see what, and what each outside source answers. Every operation is called with success at least once |
| Logic of the interface | `apps/web/src/**/*.test.ts` | Filters, forms, reading answers, measuring photos |
| Browser | `apps/web/e2e` | The whole application, in Chromium on a desktop and as a Pixel 7 |

Some browser tests are about everything at once, and are the reason that a fault in a page nobody
thought of is found:

- `pages.spec.ts` opens **every page** with a collection that is not tidy: several currencies, prices
  with many decimals, long and Hebrew names, sealed products and cards of which nothing is known. In
  English and light, and in Hebrew and dark. No page may show an error, `NaN`, scroll sideways or break an
  accessibility rule. Then the server refuses every request: each page has to say so, and has to
  recover with "Try again".
- `lists.spec.ts` makes **every choice above every list**, searches for odd texts, and turns the pages.
- `test_every_list.py` does the same with the API: every filter and order that the documentation of the
  API names, every page of a list, and every part of every kind of card.

The other browser tests follow one task each. Where an answer needs a key, an outside source or days of
waiting, the browser gets a made-up one in the shape of the API; the API tests do the same with the
answers of the source.

## Feature by feature

The browser tests are in `apps/web/e2e`, the others in `apps/api/tests`. All pages are in `pages.spec.ts` too.

| Feature | In a browser | In the API | Not shown by any test |
| --- | --- | --- | --- |
| Register, sign in and out, password, other devices | `app`, `features` | `test_identity` | |
| Two-step sign-in and recovery codes | `app` | `test_two_factor` | |
| Overview, value over time, first steps | `app`, `lists` | `test_portfolio` | |
| Collection: search, filters, order, saved filters, pictures, many at once | `app`, `lists` | `test_cards`, `test_card_list`, `test_saved_filters`, `test_every_list` | |
| Page of a card: add, change, move, remove | `app`, `features`, `details` | `test_cards` | |
| Pictures of products | `app` | `test_pricing` | That the picture server answers |
| Import of a collection, changes from a file, undo | `app`, `features`, `details` | `test_imports`, `test_import_changes` | |
| Purchase prices, several bought together | `app`, `details` | `test_purchases` | |
| Prices of RAW cards and which product fits | `app` | `test_pricing`, `test_matching`, `test_cardmarket`, `test_price_updates`, `test_plausible`, `test_changing_sources` | That today's files of the sources still have the shape of the examples, and that a price is right |
| Sales, from a file and by hand | `app`, `features` | `test_sales`, `test_sale_imports` | |
| PSA 9 and PSA 10 sales, population, choosing the entry | `app`, `features`, `details` | `test_graded_sales`, `test_graded_prices`, `test_graded_registry` | The live source, as for prices |
| Market of a card, charts | `app`, `details` | `test_analysis` | |
| Recommendations, their history, comparing | `app`, `lists`, `features`, `details` | `test_recommendations`, `test_economics` | Whether a recommendation turns out well |
| Grading calculator and fees | `app`, `details` | `test_grading`, `test_fees` | A change of PSA's price list |
| What to grade, what to sell, what to buy | `app`, `lists` | `test_worth_grading`, `test_worth_selling`, `test_worth_buying`, `test_promos`, `test_offers` | Offers from eBay itself, and whether two sources share a mistake |
| Market intelligence and what a budget buys | `market`, `pages` | `test_market_signals`, `test_market_intelligence`, `test_engines`, `test_valuation` | Whether it holds from now on: the page itself keeps that record |
| The same against real cards of one day, calculated independently | - | `test_golden_dataset` | Defects of [the audit](audits/tcg-market-intelligence-brain/00_EXECUTIVE_AUDIT_REPORT.md) that are still open: they are marked in the test |
| Offer to copy into eBay | `app`, `details` | `test_listing` | That eBay's form takes it |
| Submissions and their results | `app`, `features` | `test_submissions` | |
| Past PSA results from a file | `app`, `pages` | `test_result_imports` | Whether PSA's own report has columns that are understood |
| The chance of a PSA 10 by own results | `app` | `test_own_share` | Whether own results predict cards bought by photo |
| Sold cards and profit | `app` | `test_selling` | |
| Games, sets and checklists | `app`, `details` | `test_games`, `test_checklists` | |
| Scan: centering, corners, saving, results | `scan`, `features` | `test_inspection` | A real camera, its light and focus, and real cards |
| Search from anywhere | `features` | `test_card_list` | |
| Notifications and price targets | `app`, `features`, `lists` | `test_notifications` | |
| Alert when a card falls to its price to buy | `features` | `test_buy_alerts` | That somebody sells it at the market price |
| What needs an action, apart from updates | `features` | `test_notifications`, `test_daily_summary` | How many there are in a real collection |
| Daily summary | `features` | `test_daily_summary` | |
| Messages by push, Telegram and email | `features` | `test_messaging` | That a message arrives on a real phone |
| Assistant | `features` | `test_assistant` | The answers of the real model |
| Look-ups at eBay, PSA and PriceCharting | `features` | `test_lookups`, `test_marketplaces` | The real services, which need keys |
| Language, light and dark, phone | `app`, `pages` | | Safari on an iPhone; the installed app on a real Android phone |
| Download of all data, deleting the account | `app` | `test_own_data` | |
| System page, plans | `admin` | `test_platform`, `test_integrations`, `test_plans` | |
| Nobody sees the data of another | | `test_tenant_isolation`, `test_other_peoples_ids` | |
| Log files of each week, problems among them | | `test_log_files`; that they outlive a container, on CI | A disk that is really full |
| Backups and restoring them | | `scripts/test-backup.sh`, on CI | The storage elsewhere that the owner chooses |
| Updating with a full database | | `upgrade.py`, on CI for a new migration | |
| Pages while the server restarts | `src/lib/api/error.test.ts` | | A restart in the middle of a click |

A real collection is never in a test, because this repository is public.

## When something is added

- **A page:** add it to `apps/web/e2e/pages.ts`. A test fails until it is there.
- **A list:** add its page to `apps/web/e2e/lists.spec.ts`. A new choice above it is found by itself, and so is a
  new filter of the API.
- **Data that a page loads:** show a failure with `LoadError`, below the title of the page.
- **A feature:** add its line above, also with what no test can show.
- **A fault:** first a test that fails because of it.
