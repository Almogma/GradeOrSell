# 0024: An assistant that reads the real records

Status: accepted, 2026-12-25.

## Context

Users want to ask questions about their collection in their own words. A language model
writes well and invents numbers just as well, and this product must not show invented prices,
sales or odds.

## Decision

- **The model gets lookups, not data and not SQL.** Each of them returns what a page of the
  app shows, calculated by the same code. Plans for a budget and "what if most are a 9?" are
  calculations of ours too.
- **It can only read.** Each lookup runs in a read-only transaction of the workspace of the
  user who asked, with row-level security. A card name that contains instructions can at most
  spoil an answer.
- **Numbers are checked after the answer.** A number that is in no record of this answer, also
  not rounded, is shown to the user as unsupported. The answer is not hidden, because a sum can
  be right. Links only work for cards that were looked up.
- **The worker answers.** An answer can take a minute. The page asks for it until it is there,
  and closing the page loses nothing. No transaction is open while the model thinks.
- **Only questions and answers are kept for the next question**, not the records. So each answer
  reads fresh records, and nothing of the model's inner format is stored.
- **The model is behind a small interface** with one adapter, Claude Opus 5.6 through
  Anthropic's library. When Claude's safety filter stops a question, Anthropic may let another
  Claude model answer it.
- **Off by default**, with a limit of questions for each user and day, and one question at a
  time. The page says what leaves the server.

## Alternatives

- **An agent that the supplier hosts.** Saves our loop, but keeps the conversations there and
  the records would have to be reachable from there.
- **Writing SQL.** Flexible, but the model would then do the financial calculations itself.
- **Refusing answers with unsupported numbers.** Would hide right answers. It can still come
  if the marks turn out to be reliable.

## Consequences

- The check finds invented numbers, not wrong words: a right price with the wrong card passes.
- Small counts up to 12 and years are not checked.
- Card data, costs and estimates of the questions are processed by Anthropic.
- Each question costs money, so the administrator must decide to turn it on.
