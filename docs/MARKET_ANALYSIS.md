# Market analysis

What GradeOrSell says about the price of one printing, and how it gets there. The code is
`modules/pricing/analysis.py` and `modules/pricing/sales.py`. Everything here describes the
past. Nothing is a forecast, and a number that is not known is left out.

## From the estimate

The estimate of a source is kept as a list of changes, so a price is valid until the next one.

- **Change** over 7, 30, 90, 180 and 365 days: the price now against the one valid then.
- **Lowest and highest** in 90 and 365 days. The price that was valid when the period began
  is in it. A period that is not known from its start is left out.
- **How much it moves**: the standard deviation of the weekly changes of the last 13 weeks,
  with at least 8 of them. Below 3% is steady, from 10% is unstable. A price that rises by
  the same percentage every week is steady: the change says that it rises.

A price that stands still for a quarter is not a calm market. A source's price follows its sales,
so none may have happened. Cheap cards stand still because of rounding and are left out.

## From recorded sales

Only sales of the same printing, grade, company or condition, and currency are compared.

- **Value**: the median of the last 90 days, from three sales. With fewer, of the last 365 days.
- **Sales in 90 days**: how many the user recorded. It is not the volume of the market, which
  no source that we may use tells us.
- **Far from the others**: from five sales, a sale is marked when its distance from the median
  is more than three times the usual distance (the scaled median absolute deviation) and
  more than 20% of the median. It may be a typing mistake, another printing or a real
  exception, so it is not removed. The median hardly feels it.

## Confidence

High when nothing speaks against the value, medium with one doubt, low with more. The page
always names the doubts.

| Doubt | Estimate | Sales |
| --- | --- | --- |
| Not confirmed by its source for 14 days. Low by itself | yes | |
| The source does not say for which condition | yes | |
| Less than 90 days of prices | yes | |
| Unstable, as above | yes | |
| The lowest and the highest price of 90 days are within 0.5%, from a price of 5 | yes | |
| More than 15% above the median of what the raw card sold for lately | yes | |
| Fewer than 5 sales behind the value | | yes |
| No sale in 90 days | | yes |
| Only for a source's median: its sales go back more than 90 days | | yes |
| Only for a source's median: it holds the first and the corrected print of the card | | yes |
| Only for a source's median: another source's price of a PSA 10 is at least 15% away | | yes |
| The usual distance from the median is over 25% of it | | yes |

The limits are judgement, not fitted to results. The confidence is shown next to the value.
The advice has its own data quality score, see [RECOMMENDATIONS.md](RECOMMENDATIONS.md).
