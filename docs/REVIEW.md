# The standing review

The tests show that the application does what someone thought of. The review looks for what nobody
thought of: every night an agent reads a part of the code as if it had never seen it, without
believing the comments, the documents or the last review. In eleven nights it has read everything.

## One night

1. **What changed.** Read everything merged since the last review as a stranger would, whatever area it
   is in.
2. **The area of the night.** Read every file of the area that was read longest ago. Finish it; do not
   sample it.
3. **The checks.** The last complete run of CI on `main` must be green; do not start one. Run by hand what CI does not: `pnpm audit` without a
   level, and a vulnerability that CI ignores: is the reason still true?
4. **Try it.** What looks wrong is tried before it is called a fault: a request, a value or a second
   account. What could not be tried is written down as a suspicion.

| Area | Where |
| --- | --- |
| Accounts and who sees what | `core`, `main.py`, `api_deps.py`, `identity`, `plans`, `own_data`, `audit` |
| Cards and collections | `catalog`, `inventory`, `collections`, `card_list`, `saved_filters`, `checklists` |
| Files | `importing`, `inspection`, `core/storage.py`, `cli.py` |
| Prices | `pricing`, `marketplaces`, `price_updates`, `currencies` |
| Graded prices | `graded_sales`, `lookups` |
| Advice | `grading`, `recommendations`, `submissions` |
| Buying and selling | `buying`, `selling`, `purchases` |
| Messages and assistant | `messaging`, `notifications`, `daily_summary`, `assistant`, `integrations` |
| Interface, cards and money | `apps/web/src/lib`, the features for cards, files, prices, grading, buying and selling |
| Interface, the rest | the other features, `components`, `messages`, and the browser tests |
| Server | `infrastructure`, `scripts`, `.github`, the migrations, `worker`, `system` |

## What to look for

- **Security.** What can someone do without an account, or with one of their own? Another user's id,
  a file or link made to harm, a limit that can be passed, a secret in a log, an answer or a page.
- **Numbers.** Work an example out by hand and compare. Currencies, rounding, fees, missing values,
  a price that is old or of another card. A missing price is better than a wrong one.
- **Correct code.** The empty, the enormous, the repeated, the simultaneous, the interrupted. What
  happens when a source answers nonsense or nothing?
- **Generic code.** A rule that is written twice, a game or a shop named outside its profile, code
  that nobody calls, a module that knows too much of another.
- **Tests that prove nothing.** Break the rule in the code: does a test fail? If not, the test is
  missing or empty.
- **Documents** that say something else than the code does.

## What happens with a finding

- A fault is repaired the same night, in the way of [WORKFLOW.md](WORKFLOW.md): an issue, a test that
  fails because of it, a pull request, and a merge when it is green. One finding, one pull request.
- What needs a decision of the owner, or more than a night, becomes a story or a feature.
- **A weakness that can be used is never described in public before the repair is installed**: not in an
  issue, a branch, a commit or a pull request. The owner is told in private.
- Work that someone else has open is left alone. Whoever has it is told.
- Taste is not a finding. Without a consequence that can be named, the code stays as it is.

The owner hears only of what matters, in one short message. A night without that is silent. Which area
was read when, and up to which commit, is kept in the notes of the project and not here, together with
the suspicions that are still open.
