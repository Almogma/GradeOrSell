# The API and its workers

The rules of the modules are in [ARCHITECTURE.md](../../docs/ARCHITECTURE.md#code-structure) and are
checked by `tests/test_architecture.py`. What that test cannot say:

- **Money** is `Decimal`. `Amount` is what someone may send, and has a limit. What an answer calculates
  (a sum, a median, another currency) has the type `Calculated`, or `Result` when it can be negative.
  With `Amount`, one value beyond the limit stops a whole list.
- **What a raw card is worth** is `PriceProduct.value`, not `amount`
  ([ADR 0060](../../docs/adr/0060-raw-cards-count-by-their-sales.md)).
- **Queries on copies** use `held_by`, or `ever_held_by` when sold ones count too.
- **Rules of the advice:** a change to them raises `METHOD` in `recommendations/rules.py` and the
  version in [RECOMMENDATIONS.md](../../docs/RECOMMENDATIONS.md).
- **`core/shared.py`** keeps a calculation while nothing was saved. An input that is not in the database
  has to go into its key.

A new private table, a new route with an id and a new migration each need more than the code: see
[Conventions](../../CONTRIBUTING.md#conventions). A migration also changes `schema_revision` in
`tests/test_platform.py`, and must work with the version before it.

After a change of the API, run both commands in
[After changing the API](../../CONTRIBUTING.md#after-changing-the-api).
