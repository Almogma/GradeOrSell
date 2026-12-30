# Scripts of the audit

What the reviewers ran, as they ran it: one folder for each report, and `supervisor/` for the checks of the supervisor.
They are evidence and no part of the application, so they are neither maintained nor linted.

- Paths begin with `/home/user/audit`, the folder of the audit. Replace it with your own.
- They need PostgreSQL and Redis on the same computer, with the names and passwords of the project's own CI.
- The weekly price files are not here: TCGCSV's data must not be republished. `scripts/research/download.py` gets
  them. It needs `import httpx2 as httpx` (PM-21) and is slow on purpose.
- `market_sample.csv` in the scripts is [market_sample.json](../golden/market_sample.json) here: the repository keeps no CSV files.
- Raw answers of sources, pictures, caches and everything about the two private findings were left out.
- `supervisor/golden.py` made [golden.json](../golden/golden.json); its expected values come from `grading/oracle.py`,
  which was written from the documents and imports nothing of the application.
