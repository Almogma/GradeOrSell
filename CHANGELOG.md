# Changelog

What a user or an administrator notices, newest first, in the form of
[Keep a Changelog](https://keepachangelog.com/). Versions are explained in
[WORKFLOW.md](docs/WORKFLOW.md#versions).

## Unreleased

### Added

- “What to buy” compares the PSA 10 price of English One Piece cards with a second source, and shows what it says. When both
  agree the price is sure, when they do not it is not, and the lower one counts. Real sales replace an estimate.
- “What to buy” has buttons for One Piece and Pokémon above the list, with the number of cards of each, and every card
  says which of them it is from.
- The server can update itself every night: `gos update nightly on 04:30 Europe/Berlin`. After each update, also one by hand, it
  checks the site, the worker and every list. If something fails, the version before runs again, and
  administrators get an alert.
- “Shadow portfolios”: every week ten strategies choose cards for nine budgets, with money that does not exist. The page shows
  what became of them after all costs, beside the whole market, chance and money that was kept. There are no numbers
  before their time has passed.

### Changed in “What to buy”

- One Piece and Pokémon cards are looked up in turn. One Piece cards no longer wait until all Pokémon cards with a higher
  estimate are done.

### Changed in notifications

- The bell, the first page and the messages to your phone count only what needs an action: your targets, your
  watchlist, cards to buy, and faults. Price moves and changed recommendations wait under “Updates”, and the daily
  summary says how many there were.

### Withdrawn

- “Market and budget” recommends no cards to buy for now. An [audit](docs/audits/tcg-market-intelligence-brain/00_EXECUTIVE_AUDIT_REPORT.md)
  found that some recommendations rested on a wrong price, character or release date. They come back
  once this is repaired and checked again. Everything else on the page stays.

### Changed in “Market and budget”

- It no longer shows what cards with the same score gained before, and no longer fills a budget by it. It answers four
  questions apart: what moves, what costs less than real sales bring, what pays to grade, and what went
  together with later prices.
- A card counts only when identity, price, freshness, confidence and risk all pass. Mostly none does, and the
  page says which check stopped how many cards.
- “Evidence” shows for each card every sale that counts and every sale that was left out, with the reason.
- “Validated” shows only what an independent reviewer has confirmed. Today that is nothing.
- Grading is shown for careful, usual and hopeful assumptions, with postage to the buyer and copies that come back without a grade.

### Fixed

- The nightly update stopped before it changed anything when the image of a running container had been cleaned up.
- Ctrl K opens the search also while the keyboard writes Hebrew.
- Moving the scale of “What to buy” seemed to change nothing, because the best cards stayed on top at every setting. Bars
  and a count now follow the finger, and the list begins with the cards next to the chosen profit. “Best on average”
  is still there as an order.
- TCGCSV took its archive of past prices down. The application no longer asks for it each week. Today's prices
  and the past that was already filled in stay; a new installation starts its history with its first prices.
- “What to buy” left out 14 promotional cards of One Piece whose sales were those of another print, such as
  Luffy P-001 of Promotion Pack 2022. Graded cards of yours that took such sales lose them too.
- Scanning a card: changing its size and back at once could leave, and save, millimetres measured for the other size.
- A graded card or a sealed product that was a gift shows a cost of 0 and its gain, not that the cost is not known.
- An amount typed with a comma for the thousands, such as 1,200, was saved as 1.2 in most forms. It is
  read as 1200 now, and 12,5 is still twelve and a half.
- When a price source sent many wrong prices, the last wrong set could be saved after all. Now none is.
- “Worth grading” counted PSA's share of 10s as the chance of your copy, though people send their best ones. It now counts with
  60% of it, or with your own results, as “What to buy” does. Fewer cards are worth sending.
- “Market and budget” reads a budget of 1,200 as 1200, as the other forms do. It was 1.20.
- One odd sale that could not be stored would have stopped the collecting of raw sales for all cards.
- The usual costs of a sale now start with $5 of postage to the buyer. Costs that you saved yourself stay.
- PSA 10 prices under $75, and those far above the months before, no longer count as sure, because the source has hardly
  any cheap sale. A RAW price that something speaks against no longer leads to advice or an alert.
- “Ready PSA 10” asks for a price that is 10% lower in itself, and that at most one in five sales reached. Titles such as
  “PSA 10 candidate” are left out.
- “Watchlist”: an alert for a PSA 10 needs seven of ten sales at your price, so chance sets it off far less often. A RAW card
  always goes by its market price. The page shows the day of the newest sale, says when a price is there already, and
  when the source does not have the card.

### Added

- “Market and budget”: what an amount of your choice can buy raw, spread over several cards, with what speaks for
  and against each one. The ranking was tested on three years of past prices, and the page keeps a record of
  how it does from now on. It forecasts no prices, and says when the money is better kept.
- “Market and budget” shows how much a card is wanted: how many graded copies of it and of its character were
  sold in three months, and which characters sell the most. The list fills over some days.
- “Data health” says how far the numbers of the market can be trusted today and which cards look odd. When a ranking turns around
  overnight, nothing is recommended from it. Administrators also see which work is late, and are alerted.
- “Market and budget” lists cards that have their PSA 10 already and cost at least 10% less than others really paid, with
  all costs, what a resale would leave and a link to the offer. Doubtful or suspiciously cheap ones are left
  out, so it is often empty. Each opportunity also says up to which price a ready PSA 10 pays, and eBay can be asked for one.
- “Watchlist”: wait for a price of any card on the market, raw or with a PSA 10, also one that you do not own. You are told
  once when it is there, by real sales or a market price that can be relied on. “Watch the price” stands beside the
  cards in “What to buy” and “Market and budget” too.
- “What to buy” takes the chance of a PSA 10 from your own recorded PSA results, once there are 20 of
  them. Until then it assumes 60% of PSA's rate as before, and says so.
- Past PSA results can be recorded from a CSV or Excel file, under “Submissions”. You see first what will
  be recorded, no certificate counts twice, the collection does not change, and a file can be taken back.
- An owned promotional card of One Piece finds its PSA sales by itself, by the occasion it was given
  out at. Most of them had to be chosen by hand.
- Prices for Japanese One Piece starter decks (1 to 4 and 9 to 28), their cards, and closed
  promotional products such as the Premium Card Collections.
- “What to buy” looks for promotional cards of One Piece too, each by the occasion it was given out
  at. One that is not surely the same card at the grading company stays out.
- Browser tests of every page, every choice above a list and every feature, on a desktop and a phone,
  and [a map](docs/TESTING.md) of what is tested and what is not.
- An alert when a raw card falls to a price that pays with a PSA 10, also for cards that you do not
  own. You choose the profit, and only prices that rest on enough sales are told.
- The logs of the API and the workers are kept in files, a new one each week, for 8 weeks. They outlive an
  update, which used to delete them. One command shows the problems among them.

### Changed

- When a source of prices is replaced, the choices you made at the old one are kept, and count again if it
  comes back. An administrator can compare a new source with today's prices before anybody sees it.
- Of a card that was printed twice, you can say which print yours is: the first or the corrected one.
  Its graded prices then come only from sales of that print, and a median of both no longer counts.
- The page of cards that wait for a choice of version begins with the dearest. Each version says only
  what tells it from the others, what the source thinks a PSA 10 of it is worth and how many were
  graded, and one press is enough. An answer can be changed on the spot. Of a card that was printed
  twice it says which print is which.

### Fixed

- An offer that a source moves to a card in another language no longer stops the search for cards to buy.
- The log of a failed background task names only the kind of the error, without the values in it.
- “Sell raw” becomes “watch the price” while the price of the top grade is not sure and close to what
  it must sell for. The reason also names a price that only one source gives.
- Pressing “Watch the price” twice at the same moment no longer ends in an error.
- A PSA 10 or PSA 9 price from $50 that only one source gives is shown as not sure, until a second one
  confirms it. It does not count in the value of graded cards before that.
- The page of a card says when its single sales have not been read yet. It said that there were no
  recent sales, while the table beside it counted them.
- When one source of prices does not answer, the others are still asked, and the page “System” shows the
  one that is silent. An answer that cannot be right, such as files without prices, no longer replaces
  good prices.
- The scanner finds nearly every card in photos that are noisy or show patterned foil, where it missed
  about one in five, and reads the printed number on more cards.
- The scanner follows the card inside a clear sleeve in more photos.
- A page whose data could not be loaded keeps its title, says so, and offers to try again. Many
  places had no way on but to reload.
- A character that cannot be stored, or a number too large, is refused as not valid. It ended in
  “something went wrong”.
- A purchase dated in the year 1, or two amounts that together are above the largest one, no longer
  stop the overview and the page of the card.
- The page of a card with sales no longer scrolls sideways on a phone in Hebrew.
- A new password chosen through the link in an email is refused when it is the own email address or name,
  as it is everywhere else. The link then still works.
- Offers of eBay on “What to buy”: anniversary prints, printed binder pages, sets of two cards and more
  words for other languages are no longer shown as the card itself.
- “On eBay now” lists only offers whose title says that they are exactly this version, and asks eBay for
  the version by its own words. Others are behind a button. New: a link to raw copies sold on eBay.
- The error log holds the kind of an error and the place in the code, and nothing else.
- Names on “What to buy” are no longer squeezed on a laptop screen with the menu open.

## 0.1.0 (2026-12-30)

### Added

- Architecture, database design, grading calculation specification, roadmap and
  decision records.
- Accounts with server-side sessions, preferences and command-line administration.
- Optional two-step sign-in with an authenticator app and recovery codes.
- Settings show where you are signed in, and can sign those devices out.
- An email when a password changes or two-step sign-in is turned off.
- Download of every record and photo in one file, and deleting an account.
- Private workspaces enforced by PostgreSQL row-level security.
- Collections: create, edit and delete.
- Trying the application in GitHub Codespaces, without a server or an installation.
- Running on one Windows or Linux computer without Docker, with a backup every day, restore
  and update.
- Moving the collection from one's own computer to a server, with its account and photos.
- Card catalog for One Piece, Pokémon, Naruto and other games, with every printing apart.
- A product picture for every card and sealed product that a price source knows, in all lists,
  on its page and in the checklists. Your own photo comes first.
- Cards as pictures, changing up to 500 cards at once, filters saved by
  name, and the dashboard for one collection, game or type.
- The System page shows storage, starts background work on request, and administrators get an
  alert when backups stop.
- A button at the top of every page that changes between light and dark.
- The collection can be filtered and sorted by the profit in percent at PSA 9 and PSA 10.
- A page “What to buy”: RAW cards of One Piece and Pokémon from the last six years, also ones you do not
  own, by the profit that a PSA 10 brings. A scale chooses how much, from 50% to 500%.
  Each has the picture of its exact version, which opens as large as the screen. Cards whose sales
  were not checked yet are there with an estimate, marked as one.
  With an eBay key, a button shows the RAW copies that eBay offers now, against the most to pay.
- A page “What to sell”: the RAW cards to think of selling, what one sale leaves after the fees, and why.
- An eBay listing for each RAW card: a title, a description and a price in dollars to copy, or the
  reason why no price is suggested.
- A page for each game with its value and how much of every set is here, and a checklist for each
  set with what is missing and what it costs to complete, as a binder of
  pictures or as a list.
- A target price for a card, with one alert when its estimate rises or falls to it.
- Filters by set, rarity, artwork and whether the price paid is known, and a card form that follows the game.
- Plans with limits and feature switches for accounts, without payments.
- Looking a card up on eBay, at PSA and at PriceCharting, each as soon as it has its key, and
  `gos connect` to set keys on a server.
- The first page says what needs attention: alerts, cards to grade, inspect or sell, late
  submissions and missing data.
- Prices to look up: the cards that grading could pay for most easily come first, one at a time,
  with a link to eBay's sold items and an answer in one tap.
- Prices, dates and notes that were filled in in an exported file are taken over when it is
  imported again. Every change is shown first and can be undone.
- A page “Purchase prices”: the items whose cost is not known, the most valuable first, to type
  prices one after another, or one total for several that were bought together. It can be undone.
- The first steps of a new account, from the first cards to the first advice.
- On a phone the filters of a list wait behind one button, and equal copies share one line.
- An estimate that stands still for 90 days is doubted, because it may have had no sales.
- Physical copies of cards and sealed products: condition or grade, cost, search,
  filters, and moving or removing many at once.
- Import from CSV and XLSX with preview, corrections, safe repeats and undo, and export
  to XLSX.
- Estimated prices for raw cards and sealed products from TCGplayer's market price, matched
  to the exact printing, with history, a review list and totals. Off by default.
- Price chart on each card since March 2024, with changes over 7 to 365 days.
- Market analysis on each card: lowest and highest prices, how much the price moves, how far
  each value can be trusted and why, a chart of the recorded sales, and a mark on sales far
  from the others.
- Values, totals and grading in the currency you choose, at the European Central Bank's daily
  rates. What you paid is converted at the rate of the day you paid it.
- Estimated prices for Japanese One Piece booster sets, from Cardmarket's price trend.
- The system page shows whether each data source works, what it last delivered, how much of
  the collection has a price, and the jobs that failed.
- Value of the whole collection over 7 to 365 days, the prices that rose and fell the most,
  and where the value is by type, game, set and rarity.
- Alerts for prices that move a lot, advice that the market changed, and a price source that
  stopped, with settings and an unread count. Each card shows how its advice changed.
- Alerts when the value at the top grade moves, or when grading is expected to bring more.
- Comparison of two to four cards side by side, and more limits for the list of advice.
- A daily summary on the phone at the hour you choose: what rose, what fell, and what is new to
  sell or to grade. Prices in doubt are kept apart.
- Alerts as notifications on a phone or computer, by Telegram and by email, and links for
  forgotten passwords. Telegram and email need an account of the administrator.
- The application can be put on the home screen of a phone.
- A scan of a card counts in its advice: a major defect asks for another look at the odds.
- Grading submissions with costs, tracking, results, a budget planner and the share of 10s.
- Advice to grade, hold or sell for each ungraded card, with reasons, and a ranked list.
- Completed sales by printing and grade, with a median from three recent sales, which the
  grading simulator uses.
- Assistant that answers questions about the collection in English and Hebrew. It reads the
  same records and calculations as the pages, cannot change anything, and marks numbers that
  are not in the records. Off until an administrator adds a key from Anthropic.
- Import of completed sales from CSV and XLSX, with a file of your own cards to fill in, a
  preview, safe repeats and undo. Asking prices are refused.
- Links from each card to what sold on eBay as PSA 10, PSA 9 and ungraded, a form that records
  several of those sales at once, and their average beside the median.
- Grading simulator for each raw card: expected gain, chance of loss, break-even points,
  best and worst case, and what changes when a number is wrong.
- Audit log, job history, health checks and a system status page, which warns when the daily
  backup is missing.
- Background worker and scheduler.
- Web application in English and Hebrew, with dark and light appearance.
- Card scanner: guided phone camera, photo quality checks, centering measurement and
  close-ups of corners and edges. Photos stay on the device until saved.
- Saved scans: photos, measurements and the owner's observations for each card, with history.
- The scanner reads the printed card number and finds the card in the collection.
- Comparison of saved scans with the official grades that cards received later.
- Docker setup for local use and a single server, with daily backups.
- Continuous integration.
- Encrypted copies of the daily backups in another place, and photos in S3-compatible storage.
- One script that installs everything on a new server, and `gos update` to update it.
- Recording that cards were sold, what they earned after fees and grading, and taking it back.
- The first page is an overview, and a card page shows what is recorded, with the form one tap
  away.
- One design for the whole application, light and dark: a sidebar in groups that folds, search
  with Ctrl K, a menu for the account, breadcrumbs, and short messages that confirm an action.
- The card page compares RAW, PSA 9 and PSA 10 in one table, gross and net, beside one decision
  with its reasons. The collection has a dense table and pictures, both with the movement of 30 days.

### Security

- References between private records include the workspace, so the database refuses to mix users.
- A test tries every route with the ids of another user.
- Signing out empties the browser's cache and stops notifications on that browser.
- Passwords that are guessed first are refused.
- Limits on files, photos, certificate checks and the contents of spreadsheets, counted by network
  for IPv6.
- The database and Redis run on a network of their own, and every container without the privileges
  it does not need.

### Fixed

- A raw card whose market price is far above what copies sold for counts by these sales, in the value of
  the collection and in the advice. Its page shows both.
- The dearest cards are now the first whose sales are checked. A price of a PSA 10 that another source
  denies, and a raw price far above what the card sold for, are marked as not sure.
- Grading opportunities, graded prices and other lists open again when the median of two sales has more
  than four decimals. One such price stopped the whole list.
- While the server restarts after an update, pages wait and ask again for about a minute instead of
  showing an error, and then say that the server is not ready.
- A PSA price that mixes the first and the corrected print of a card says so and no longer counts as
  sure.
- More cards and sealed products find their price by themselves: names and sets in another spelling,
  DON!! cards, promos and stamped cards.
- Many items without a price now have one: promos, starter decks, EX Dragon Frontiers cards and
  sealed products that the price source spells in another way.
- PSA sales that the source took back or leaves out of its own values no longer count.
- PSA sales are found for more special cards: Haki SPs, SP wanted posters and treasure rares.
- Cards are matched with prices right after an update of the app.
- The first page says that graded cards are not in the portfolio value, and what they sell for.
- Sorting by value compares euros and dollars by their value.
- The parts of the portfolio, the value over time and the largest changes add up when prices
  come in several currencies. Before, dollars were converted as if they were euros.
- Past prices are filled in from the latest day back, so "30 days ago" is never a price of
  years ago while they are still coming in.
- Files with completed sales between 1 and 10 MB were refused.
- In Hebrew, a form field turned text around that begins with a number, like "500 Years in the
  Future".
- The scanner finds cards in sleeves, beside other things and on dark or uneven surfaces, no
  longer takes the printed frame of most white-bordered cards for the edge, and reads numbers
  whose slash looks like a 7.
- Fourteen kinds of problems, such as a sale that was already recorded, were explained only as
  "something went wrong".
