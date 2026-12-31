# Replacing a source of prices

The application lives on free sources that can change, start to cost money or stop. This page says what
notices that, and what to do. Whether a source may be used at all is decided before: see
[ARCHITECTURE.md](ARCHITECTURE.md#marketplace-provider-interface). A new one needs the owner's yes.

| What it gives | Contract | Built | Registry | Setting |
| --- | --- | --- | --- | --- |
| Prices of raw cards and sealed products, set lists, pictures | `PriceProvider` in `marketplaces/provider.py` | `tcgcsv`, `cardmarket` | `marketplaces/registry.py` | `GOS_PRICE_PROVIDERS` |
| Completed sales of graded cards, how many were graded | `SalesSource` in `graded_sales/source.py` | `assetra` | `SALES` in `graded_sales/registry.py` | `GOS_GRADED_SALES` |
| Medians of graded and raw sales, by product | `MedianSource` in `graded_sales/source.py` | `oneprice` | `MEDIANS` in `graded_sales/registry.py` | `GOS_GRADED_SALES` |
| Single sales of raw cards | `TransactionSource` in `market_sales/source.py` | `pokeinvest` | `TRANSACTIONS` in `market_sales/registry.py` | `GOS_MARKET_SALES`, off |
| Exchange rates | None: one file, `currencies/sync.py` | The European Central Bank's | | `GOS_EXCHANGE_RATES` |

## When a source fails

- Each source is asked on its own, so the others go on.
- An answer that cannot be right is refused: see `marketplaces/plausible.py`. The last good prices stay.
- The page “System” shows the source as failing at once, and as late after some days. Users get an alert when
  prices of raw cards are three days old.
- Nothing is deleted. Only the commands `purge-prices`, `purge-graded-sales` and
  `purge-market-sales` do that.

First look at what the source says now. If only its format changed, correct its file and the examples in
its test. The rest of this page is for a source that is gone.

## A new source

1. Write a file for it beside the others that keeps to the contract. It does nothing but ask and translate,
   through `PoliteClient`. Its terms and limits stand there too.
2. Add its line in the registry. Outside of these two places no code names a source, which
   `tests/test_architecture.py` checks.
   A source of graded sales also says since when its counts are complete (`complete_since`): nothing
   compares with a month before that. One that lists what is for sale gives it by `tens_for_sale`;
   the others give nothing.
3. Test it with an invented answer in the shape that the real one has.
4. Add it to `scripts/connect.sh`, `scripts/install-server.sh`, `scripts/local/place.py`,
   [DEPLOYMENT.md](DEPLOYMENT.md#prices) and, if it asks for a link, `apps/web/src/lib/price-sources.ts`.
5. Compare a source of raw prices before it is used:
   `gos exec api python -m gradeorsell.cli compare-prices <key>`. It fetches the prices without showing them
   to anybody, and says how many of the owned cards would gain or lose a price and how far both are apart.
   Many prices that are more than two times apart mean that cards are matched wrongly.
6. Put its key first in the setting. The first source that covers a card gives its price, and the first of
   each kind of graded source is the one that is asked.

## What to know about each kind

**Prices of raw cards.** Cards are matched to the new source by themselves, by set, number, name and
artwork. What a person chose is kept for each source and counts again when that source is back. While the old source
stays on behind the new one, cards that a person matched there stay there. The history of a price belongs to the old source, so the new one starts its own.

- `catalog = "tcgplayer"` says that the external ids are TCGplayer's product number, a colon and the finish.
  Medians need that, because they are asked for by this number. Without such a source they stop.
- `is_near_mint = True` is needed for “What to buy”.
- Browsers load pictures only from the places in `marketplaces/pictures.py` and `apps/web/src/proxy.ts`.
- The alert for cards to buy names TCGplayer in its text: `messaging/texts.py`, and `worthThePrice` in the web
  application's messages.

**Completed sales.** What the old source called a card does not help the new one, so every card is looked up
again, within its limits: with 2,000 cards that can take days. Until then the sales that are here count.
For the days that both report, the old source's sales give way, so that none counts twice.
“What to buy” is read again set by set too. The line under PSA's counts names the source: `popSource` in
the messages.

**Single raw sales.** They are kept with the source's own record, and those that are not surely one ordinary copy are held
back with a reason: see [the architecture](research/v2/04_TRANSACTION_LEVEL_ARCHITECTURE.md). Two sources that report the
same marketplace would count its sales twice, so only one can be on.
