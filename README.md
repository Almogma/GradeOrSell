# GradeOrSell

[![CI](https://github.com/Almogma/GradeOrSell/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/Almogma/GradeOrSell/actions/workflows/ci.yml)

**Grade Smarter. Sell Better. Know Your Collection.**

GradeOrSell helps collectors of trading cards decide whether to grade, hold or sell each card. It
compares what a card brings RAW, as a PSA 9 and as a PSA 10, after all costs, and says how sure each number is.
It runs on your own computer or server, in English and Hebrew, on a phone and on a desktop.

## What it does

- **Collection:** cards and sealed products of One Piece, Pokémon, Naruto and other games. Import from
  Excel or CSV with a preview and undo, checklists for each set, purchase prices and sold cards.
- **Prices:** estimates for RAW cards and sealed products, completed PSA 9 and PSA 10 sales, history
  and exchange rates. Asking prices never count as sales, and a doubtful price says why.
- **Decisions:** which cards to grade, which to sell and which RAW cards to buy, with the reasons, the
  grading fees and the risk. Fixed rules, no predictions.
- **Selling and grading:** a text to copy into eBay, and submissions with expected and actual results.
- **Scanner:** the phone's camera reads a card's number and measures its centering. It gives no grade.
- **Alerts:** price targets, large moves and a summary each morning, on the phone.

Price sources are off until you [turn them on](docs/DEPLOYMENT.md#prices), because their terms allow personal use only.

What comes next is in the [issues](https://github.com/Almogma/GradeOrSell/issues?q=is%3Aissue+is%3Aopen+label%3Afeature),
and what changed in the [changelog](CHANGELOG.md).

## Run it

You need Docker.

```sh
git clone https://github.com/Almogma/GradeOrSell.git
cd GradeOrSell
docker compose up --build
```

Open <http://localhost:8080> and create the first account. It becomes the
administrator, and registration then closes.

`docker compose down` stops it and keeps your data. Adding `--volumes` deletes the data.

| Instead | See |
| --- | --- |
| On a Windows or Linux computer without Docker | [Local installation](docs/LOCAL.md) |
| On a server of your own, with backups | [Deployment](docs/DEPLOYMENT.md#one-server) |
| In the browser, without installing anything | [GitHub Codespaces](docs/DEPLOYMENT.md#try-it-without-a-server) |

## How it is built

An API and background workers in Python (FastAPI, SQLAlchemy, Celery), a web application in
TypeScript (Next.js, React), PostgreSQL and Redis.

```
apps/api         API, workers, migrations and their tests
apps/web         Web application and browser tests
infrastructure   Docker files for a computer and for a server
scripts          Installation, backup and the local version
docs             Everything below
```

To change it, start with [CONTRIBUTING.md](CONTRIBUTING.md). Coding agents start with
[AGENTS.md](AGENTS.md).

## Documentation

| Document | Contents |
| --- | --- |
| **Use and run** | |
| [Local installation](docs/LOCAL.md) | One computer without Docker, with daily backups |
| [Deployment](docs/DEPLOYMENT.md) | Server setup, updates, backup, rollback |
| [Security](SECURITY.md) | Protections, known gaps, reporting |
| **How numbers are made** | |
| [Glossary](docs/GLOSSARY.md) | What the words mean |
| [Recommendations](docs/RECOMMENDATIONS.md) | The rules behind grade, hold or sell |
| [Grading economics](docs/GRADING_ECONOMICS.md) | Formulas with a worked example |
| [What to buy](docs/BUYING.md) | How RAW cards worth buying are found |
| [Market intelligence](docs/research/TCG_MARKET_INTELLIGENCE_BRAIN.md) | How cards are ranked for a budget, and how that was tested |
| [Audit of market intelligence](docs/audits/tcg-market-intelligence-brain/00_EXECUTIVE_AUDIT_REPORT.md) | What an independent audit found, and why it did not approve the ranking |
| [Market analysis](docs/MARKET_ANALYSIS.md) | Ranges, volatility, unusual sales and confidence |
| **Change it** | |
| [Way of working](docs/WORKFLOW.md) | Epics, stories, branches, labels and versions |
| [Architecture](docs/ARCHITECTURE.md) | Structure, rules, market data and matching design |
| [Decisions](docs/adr/README.md) | Why things are the way they are |
| [Database](docs/DATABASE.md) | Schema and conventions |
| [API](docs/API.md) | Conventions and errors |
| [Design system](docs/DESIGN_SYSTEM.md) | Colours, type, components and rules of the interface |
| [Testing](docs/TESTING.md) | What is tested feature by feature, and what is not |
| [Sources](docs/SOURCES.md) | What happens when a source of prices fails, and how to replace one |
| [Standing review](docs/REVIEW.md) | How all code is read again, a part every night |
| [Roadmap](docs/ROADMAP.md) | What was built, acceptance criteria, risks |

## Licence

© 2026 Almogma. All rights reserved. The code is public to read, but there is no licence to use, change or
distribute it.
