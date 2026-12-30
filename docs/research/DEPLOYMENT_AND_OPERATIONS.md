# Deployment and operations

It runs inside the existing application: no new service, account, key or cost. General operation is in
[DEPLOYMENT.md](../DEPLOYMENT.md).

**These documents do not claim that it is running.** After an update of the server, the page shows the date of the last
ranking, and the page “System” shows each run of `intelligence.rank`.

| Work | When (UTC) | Asks outside |
| --- | --- | --- |
| Raw prices | In rounds chosen in the application | TCGCSV once a day for each part |
| Graded sales for What to buy | Every hour, within its limits | Assetra |
| Ranking | 0:47, 6:47, 12:47, 18:47, and at the start | Nothing |
| Record of the month | With the first ranking of a month | Nothing |

- **Load**: 7,649 cards were ranked in 2.6 seconds with 160 MB of memory, from 83,306 products and 2.1 million past prices. The page
  took 0.6 to 1.2 seconds. Measured on a developer machine; a small server is slower.
- **Storage**: two shared tables without private data. `market_signals` is replaced each time. `market_records` grows by about
  8,000 rows a month.
- **Failure**: a run that fails leaves the ranking before it, and the next one tries again. When prices stop, the
  ranking goes on with old ones; the page “System” shows the source that failed.
- **Without 91 days of past prices** the part “character” is unknown and counts as the middle. The application fetches past prices by
  itself.
- **Switching off**: without a source of near mint prices the page says so.

## Refreshing the evidence

Once a year, on a computer with 4 GB of memory:

```sh
cd apps/api
uv run --with pandas,pyarrow python ../../scripts/research/download.py <directory> <last day>
uv run --with pandas,pyarrow python ../../scripts/research/backtest.py <directory>
```

The download waits 8 seconds between files. Four at once were refused by the site. Copy the last tables into `outlook.py`, the lower
number of both halves, and the output into [BACKTESTING_RESULTS.md](BACKTESTING_RESULTS.md).
