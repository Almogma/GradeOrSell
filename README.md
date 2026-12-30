# GradeOrSell

**Grade Smarter. Sell Better. Know Your Collection.**

GradeOrSell helps trading card collectors decide whether to grade, hold or sell
their cards raw, using verified completed sales and transparent grading maths.

**Status:** the foundation is in place: accounts, private workspaces, collections,
background jobs and the interface in English and Hebrew. You can keep
your cards and sealed products, import them from a spreadsheet, and see estimated prices
for ungraded items once you [turn on a source](docs/DEPLOYMENT.md#prices). A simulator shows whether grading a card pays off with
your own costs and odds. You can record completed sales, and
fixed rules say whether to grade, hold or sell. Submissions keep track of cards at a
grading company. See the
[roadmap](docs/ROADMAP.md).

## Run it

You need Docker.

```sh
docker compose up --build
```

Open <http://localhost:8080> and create the first account. It becomes the
administrator, and registration then closes.

`docker compose down` stops it and keeps your data. Adding `--volumes` deletes the data.

On a computer without Docker, see [Run it locally](docs/LOCAL.md). To try it without
installing anything, [open it in GitHub Codespaces](https://codespaces.new/Almogma/GradeOrSell):
[how that works](docs/DEPLOYMENT.md#try-it-without-a-server).

## Develop

You need [uv](https://docs.astral.sh/uv/) and Node.js 26. See
[CONTRIBUTING.md](CONTRIBUTING.md) for setup, checks and conventions.

## Documentation

| Document | Contents |
| --- | --- |
| [Way of working](docs/WORKFLOW.md) | Epics, stories, branches, labels and versions |
| [Architecture](docs/ARCHITECTURE.md) | Structure, rules, market data and matching design |
| [Database](docs/DATABASE.md) | Schema and conventions |
| [Grading economics](docs/GRADING_ECONOMICS.md) | Formulas with a worked example |
| [Recommendations](docs/RECOMMENDATIONS.md) | The rules behind grade, hold or sell |
| [Market analysis](docs/MARKET_ANALYSIS.md) | Ranges, volatility, unusual sales and confidence |
| [Design system](docs/DESIGN_SYSTEM.md) | Colours, type, components and rules of the interface |
| [Roadmap](docs/ROADMAP.md) | Phases, acceptance criteria, risks |
| [API](docs/API.md) | Conventions and errors |
| [Testing](docs/TESTING.md) | What is tested feature by feature, and what is not |
| [Local installation](docs/LOCAL.md) | One computer without Docker, with daily backups |
| [Deployment](docs/DEPLOYMENT.md) | Server setup, updates, backup, rollback |
| [Security](SECURITY.md) | Protections, known gaps, reporting |
| [Decisions](docs/adr/) | Why things are the way they are |
