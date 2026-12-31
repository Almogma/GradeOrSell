# 05. The value of a raw card

`intelligence/valuation.py` answers what a raw copy is worth, or says why nobody can know. It has no weights and nothing in
it was fitted. The market price of a source never becomes a value by itself.

## From evidence to a value
The first kind of evidence that there is enough of counts alone. Kinds are never mixed into one number.

| Order | Evidence | Enough |
| --- | --- | --- |
| 1 | Single sales that the marketplace calls near mint | 5 in 90 days, one of them in the last 45 |
| 2 | Single sales whose condition is not stated | The same |
| 3 | A median that a source took | At least 5 sales in at most 90 days, read in the last 45 |

The value is the median. The range is the wider of two: where the median of the whole market lies in nine of ten cases,
and the middle half of the sales. Both are found by counting sales from below and above, so no single price stretches them.
With 5 sales the range is the lowest and the highest one, which hold the true middle in 93.75% of all cases for any
distribution. A test draws 2,000 markets for 5, 8, 20 and 60 sales and finds at least 89% each time.

**What counts as the price of a sale** is what the buyer paid in all, because that is what a buyer pays for the card. At ALT this
includes the premium of 20%, at eBay there is none. What a seller keeps is counted apart, with the fees of the
place where the user sells. The source turns some sales into dollars at a rate that it does not name (124 of 7,500 in the
audit). They stay in, and a middle of at least five sales moves little by them.

## When it abstains
| Reason | Meaning |
| --- | --- |
| `no_sales` | Nobody told us of a sale. A price and an offer are not one |
| `too_few` | Fewer than 5. Four near mint and four others stay four and four. Three can still speak against a price, see [04](04_TRANSACTION_LEVEL_ARCHITECTURE.md) |
| `too_old` | The newest one is over 45 days old, or all are over 90 |
| `one_day` | More than half of them on one day: the cheapest way to make up a market |
| `contradicted` | More than 25% away from the market price, or from another kind of evidence in the table above that has enough sales. At least one of the two is of something else |
| `price_fault` | The market price itself is stale or in another currency |

`contradicted` is what [the test of the providers](03_DATA_PROVIDER_EVALUATION.md) showed: Lugia EX BW83 stood at $76.46
while the middle of 36 sales was $31.79. Both are true of different copies, and a buyer would pay the first for the second.

Since version 2 of this model the kinds of evidence are held against each other too ([R4-03](reviews/phase-4-engines.md)): five near mint
sales at $100 give no value while 60 others have their median at $45. Worn copies sell for less than near mint ones, so this will
also refuse some values that are right. Refusing is the cheaper mistake.

## Confidence
| Level | Condition |
| --- | --- |
| High | 20 near mint sales, on two marketplaces, and the range begins at most 15% below the value |
| Medium | The range begins at most 35% below. A median of a source: at least 20 sales |
| Low | Everything else that has a value |

A median of a source is never more than medium: nobody here has seen its sales, so its range is 25% each way, which is a
tolerance and not a measurement. The limits of 90 and 45 days, 5 and 20 sales, 15% and 35% are judgements. They can only
be tested once single sales have been collected for some months.

## Three days that are never mixed
| Day | Field |
| --- | --- |
| When we asked | `Evidence.priced_on` |
| When the source last changed its price | `Evidence.moved_on` |
| When a copy last changed hands | `Value.last_sold_on`. Unknown for a median |

## What it can value today
| Market | Evidence at hand | Result |
| --- | --- | --- |
| One Piece in English | Medians by OnePrice | A value, low or medium |
| Pokémon in English | None until PokeInvest is allowed | `no_sales` for every card |
| Japanese Pokémon | None | `no_sales` for every card |

So most cards have no value, and that is the honest state. How far values lie from later sales cannot be said before they
have been collected.
