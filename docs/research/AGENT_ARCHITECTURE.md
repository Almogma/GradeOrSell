# Agent architecture

**Decision: scheduled workers with fixed rules. No language model chooses, scores or changes a number.**

| | Language-model agents | Fixed workers | Both |
| --- | --- | --- | --- |
| Same input, same answer | No | Yes | For numbers |
| Can be backtested | No: a model may know what happened later | Yes | The numbers can |
| Cost of ranking 7,600 cards four times a day | High | About three seconds | Low |
| Invents facts | Possible | No | Only in text |
| Reads news and rules | Yes | No | Yes |

A model that is asked today which cards rose in 2025 has read about it. A backtest of it would be worthless, and then so
would its recommendation.

## The roles that were asked for

| Role | Done by | State |
| --- | --- | --- |
| Research | Nobody by itself. These documents, and the owner | Not automated |
| Price | `price_updates`, `pricing`, `marketplaces` | Runs |
| Grading | `graded_sales`, `buying` | Runs |
| Trend and comparable cards | `intelligence/signals.py` in `ranking.py` | Runs |
| Risk | Limits and refusals in `service.py` and `basket.py` | Runs |
| Portfolio | `basket.py`, when the page is opened | Runs |
| Supervisor | Celery's timetable and `system/jobs.py`: once for each key, tries again, keeps the outcome | Runs |
| Monitor of all this | The page “System”, for administrators | Exists |

## Where a language model fits

The assistant of the application answers questions about the collection with a key of the user. Explaining a card of the
ranking in words can be added there, with these rules: it gets the finished numbers, repeats them, adds a source to every
fact from outside, and changes no score. The page itself needs none: its reasons are sentences chosen by the numbers.

Reading announcements of reprints is the most useful thing a model could do here. It needs a permitted source of news
first.
