# Instructions for coding agents

GradeOrSell tells card collectors whether to grade, hold or sell a card. People sell cards because of
these numbers, so **a missing price is better than a wrong one**. `apps/api` is a Python API with its
workers, `apps/web` a Next.js application. Each has an `AGENTS.md` of its own.

## Before you start

- [docs/WORKFLOW.md](docs/WORKFLOW.md): work belongs to an issue; one branch and one pull request per
  story, with `Closes #<issue>` and labels for kind and area.
- [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#code-structure): where code goes.
  [docs/GLOSSARY.md](docs/GLOSSARY.md): what the words mean.
- [docs/adr/](docs/adr/README.md): look for a decision on the subject before you change how something works.
- [docs/REVIEW.md](docs/REVIEW.md): only when your task is the review of the night.
- Several agents work at the same time. Fetch `main` before you take the number of a migration or of
  a decision, and again before you merge.

## Commands

Setup is in [CONTRIBUTING.md](CONTRIBUTING.md#setup). Speed comes first: run only what
belongs to your change, once, after your last edit. Never run all tests, all browser tests or the update
of a full database unless the owner asks ([what is tested, and when](docs/WORKFLOW.md#what-is-tested-and-when)).

| Where | While you work | Before the pull request |
| --- | --- | --- |
| `apps/api` | `uv run pytest tests/test_cards.py -k name` | `uv run ruff format . && uv run ruff check . && uv run mypy && uv run pytest $(python3 ../../scripts/related_tests.py)` |
| `apps/web` | `pnpm test src/lib/api/error.test.ts` | `pnpm lint && pnpm typecheck && pnpm test --changed origin/main` |
| Browser | `pnpm e2e e2e/lists.spec.ts -g "name"` | Only the test of the page you changed |
| Documents | | `python3 scripts/check_docs.py` |

## Rules

- **This repository is public.** No collection, price paid, server address, key or personal detail in
  code, tests, documents, issues or screenshots. Market data in tests is obviously invented.
- Never show an asking price as a sale, or an estimate as a fact. A number says where it comes from.
- Use only sources and rights that [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#marketplace-provider-interface)
  allows. eBay's pages are never read, only its API.
- A fault gets a test first that fails because of it. Do not skip or weaken a test to get green.
- Generated files are not edited by hand: `apps/api/openapi.json`, `apps/web/src/lib/api/schema.d.ts`,
  the lock files and `docs/adr/README.md`.

## Ask the owner first

- A new service that costs money, or a new source of prices.
- A licence, payments, or opening the application to other people.
- Deleting or rewriting anything that a user recorded.

## Done

- Checks are green, and what a user notices is in `CHANGELOG.md` under "Unreleased".
- A new feature has its line in [docs/TESTING.md](docs/TESTING.md), also with what no test shows.
- Documents that the change made wrong are corrected in the same pull request.
