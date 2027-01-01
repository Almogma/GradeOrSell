# Raw cards that pay with a PSA 10

`GET /worth-buying` answers one question for every printing it knows, whether or not it is in a
collection: **what does a raw copy bring when it gets a PSA 10?** The user moves a scale from 50% to
500%. The best cards fit at every step, so a list that begins with them looks the same however the scale
is moved. Above 50% the page therefore begins with the cards next to the chosen gain (`sort=near`), unless another order
was chosen, and `spread` holds the number of cards at each step, by game, for the bars and the counts. The rules are `modules/buying/rules.py`, the reasons are in
[ADR 0056](adr/0056-what-to-buy-raw.md), [ADR 0057](adr/0057-the-gain-of-a-ten.md),
[ADR 0058](adr/0058-estimates-until-checked.md) and
[ADR 0062](adr/0062-promos-by-their-occasion.md).

## The formula

```
gain       =  (left(PSA 10) - paid) / paid
paid       =  raw price + shipping + tax + G
left(V)    =  V - selling fees - what PSA adds for a value of V
pay up to  =  left(PSA 10) / (1 + the gain that is wanted)  -  G  -  shipping  -  tax
```

Most copies get no 10, so each card also says what is left with a 9 and what it brings on average:

```
average    =  p10 x left(PSA 10)  +  p9 x left(PSA 9)  +  p<9 x left(half the raw price)  -  paid
p10        =  PSA's share of tens for this printing  x  share
```

The list starts with the best average among the cards that bring the gain. It can be sorted by the
gain or by the money, and can leave out cards that do not pay on average.

| Symbol | Meaning | Start |
| --- | --- | --- |
| `G` | Grading: fee, both ways and other costs | The user's usual costs |
| share | How much of PSA's rate a copy bought unseen is given | 60%, or by own results, see below |
| shipping | From the seller, per card | $5, an estimate |
| tax | On orders above a limit | 18% above $75 |

The tens that are taken away become nines and lower grades in the proportion in which PSA gives
these. The list also shows the chance of a 10 from which a card pays on average.

**Prices are careful.** A grade is worth the median of its sales in 90 days, or that of the newest
five when it is lower. Months pass until a card is sold, so a falling price counts as it is now, and a
rising one does not count yet. A 9 with fewer than three known sales counts like a lower grade.
One with fewer than three in the 90 days, with prices far apart, or dearer than a 10 counts as the
raw price at most: what is known of it is often from the first weeks of the set.

## What speaks against a price

The first that fits is named beside the card.

| State | When |
| --- | --- |
| Price not sure | Fewer than five PSA 10 sales in 90 days, or prices far apart |
| New set | Released less than 90 days ago |
| RAW price not sure | The price check of [the ranking](research/v2/04_TRANSACTION_LEVEL_ARCHITECTURE.md) found a fault in it, or it is above what raw copies really sold for |
| Supply is growing fast | The number of tens grew by more than 15% in 30 days |

A price of a PSA 10 is also not sure:

- **Under $75.** Since May 2026 the source has hardly any sale under $50. The middle of the rest is then too high: 24% above a
  second source below this price, and 3% below it from there on.
- **When fewer than three copies were sold in the three months before.** Then there is nothing to hold the price against. A card that is new
  to the source has no sure price at first.
- **When it is more than 25% above these three months.** The newest ten sales can all be of one
  week, and six of them at a made up price. Of 305 cards this held back 14 while it asked for five earlier copies.
- **When more than half of five or more sales are of one day.** One seller can make those up. This does not count for a
  card with 360 or more counted sales of the grade in 90 days, four a day. The source names the ten newest, and of such a card these are always
  of a day or two ([R5-03](research/v2/reviews/phase-5-to-8.md)).

### A second source for One Piece

OnePrice counts completed sales of English One Piece cards by itself. Its median of a PSA 10 is held against ours
([ADR 0080](adr/0080-a-second-source-in-what-to-buy.md)) when it rests on at least five sales of at most 90 days:

- **Within 25% of each other**, the price is sure, also when our source alone knows too few sales or is under $75.
  What speaks against a price stays: sales far apart, of one day, or far above the months before.
- **Further apart**, it is not sure, whatever our source says by itself.
- **The lower one counts** in both cases.
- **A card that is still an estimate** takes the median of these sales instead. Fewer or older sales only lower an estimate.

Each card shows what the second source says. Both sources see sales of eBay, so they can share a mistake of a seller, and not one of
matching a sale to a printing. Pokémon cards, promotional cards without enough sales and ready PSA 10 have no such comparison.

When the growth of the tens is not known, the page says that. It is no reason to leave the card out.

A card whose PSA 10 or RAW price is not sure is left out until it is asked for. The page says how many these are.

## What is assumed

- **60% of PSA's rate.** People send their best copies, and a copy for sale was often passed over.
  Nobody publishes how much that costs, so the number is a judgement and can be changed on the page.
  Own results replace it, see below.
- **Half the raw price below a 9**, 90 days for a new set and 15% growth are judgements as well.
- **Tax is Israel's**, because sending is estimated from there too: 18% VAT above $75 for an order.
  The limit was read on 2026-12-29 at
  [a tax adviser's page](https://cpa-dray.com/en/blog/vat-on-parcels-israel/); the rate is not on it.
- The raw price is TCGplayer's market price for a near mint copy, or its cheapest offer when that costs more, because nobody
  can pay less. It is an estimate.
- **The limit of the tax counts the shipping too.** The law does not when postage is billed apart, which a list cannot know. This is
  the careful side: it makes cards between $70 and $75 look up to $14 dearer.

### Own results

Recorded submissions to PSA say how the user's own cards did
([ADR 0064](adr/0064-own-results-for-the-chance-of-a-ten.md)):

```
share  =  (tens + 10 x 60%) / (tens expected at PSA's rates + 10),  at most 100%
```

`tens expected` adds up PSA's share of tens of each card that came back, as it is known today, so a
card that is hard to get in a 10 does not count against the user. Past results can be imported from a
file, see [ADR 0065](adr/0065-past-results-beside-the-collection.md). Below 20 results the 60% counts
alone. From there on, the assumption weighs as much as ten expected tens: 20 results on cards with an
even chance move the share half way to what they say, and 200 nearly all the way. A result counts when
PSA graded at least 30 copies of the printing and the source of graded sales knows it. The page says
how many count, how many do not, and which share is used. A share that is chosen on the page wins.

It is an average over many copies. Single cards lose money, and nothing here predicts a price. In the second half of 2026 the
price of a PSA 10 fell by about 40% on the middle card of a random sample ([research](research/BUYING_GRADED.md)), and months pass
until a card is graded and sold.

## Where the cards come from

One Piece and Pokémon, sets of the last six years that are out for 60 days, raw copies from $3 up
without a highest price. The raw prices come with the daily prices, so the gain follows them at once.

The background work runs every hour. First it reads PSA's list of whole sets at Assetra, about 60
printings a request, with the source's estimate of a PSA 10 for each. A card is in the list from then
on, marked as an estimate and without an average. The requests that are left go to single printings
that would bring 40% by that estimate, the most promising first, One Piece and Pokémon in turn. Their sales and grades replace the
estimate. A set is read again after 14 days, a card after 7. It uses at most 75 requests an hour and
300 a day; the rest is kept for the cards that users own. All sets take some days, and checking all
of their cards about a week more.

The estimate was compared on 2026-12-30 with the price of 360 cards whose sales are sure: half of the
estimates are within -1% and +9%, 90% within -11% and +35%. Of 157 cards that bring 50%, it missed one.
Of 203 that it named, 47 brought less, so it finds cards and does not decide about them.

A set is found at the source by its name, and a Japanese one also by its code, because its name is
translated in more than one way. Not covered: sets that the source does not have, and printings that
are not surely one entry there.

### Promotional cards of One Piece

The price source keeps all of them in one set, and the grading company has a list for almost every
occasion. They come after the sets, by the same rules. A list is read when its name fits an occasion
of ours (`modules/graded_sales/promos.py`), and one entry belongs to a card only when three things
are the same: the number, the name and the whole occasion, with its volume, season and rank. When two
cards or two entries fit, none is taken.

The list and the page with the sales can name two different cards: an entry called "Promotion Pack 2022"
led to the sales of the Bandai Card Games Fest 23-24 print. So an entry stays out too when its address
names another occasion, rank or language. That a word is missing there means nothing.

On 2026-12-30 this found 368 of the 713 English ones from $3 up, and none of them twice. Since 2027-01-01,
when the addresses are compared too, it is 354. An
address that says nothing of the occasion cannot confirm it either; there the list alone is believed.
The others stay out, because one text says less than the other:
regionals of 2023 without their number, a Treasure Cup without the place, "Judge" or "Alternate Art"
alone. A list that the company adds later is found by itself. Japanese ones have no raw price that
belongs to one version, so none is shown.

The picture is the one of the exact printing at the price source, never of a similar one. Where the
source has none (mostly Japanese Master Ball patterns), the number of the card stands in its place.

## Buying one that has its PSA 10

Three answers, by the same prices and costs. There is no score of a ready 10 and no forecast, because nothing of the kind
could be tested ([ADR 0070](adr/0070-graded-copies-below-real-sales.md), [research](research/BUYING_GRADED.md)).

```
pay up to      =  the price at which selling it again at today's usual price neither wins nor loses
own ten        =  what one 10 costs when raw copies are graded until one gets it and the others are sold
cheaper by     =  landed(usual price) - landed(asking price)
```

**Which copies are shown.** “Market and budget” lists offers of a PSA 10 (`buying/ready.py`) when all of this holds:

- They cost at least 10% less than the usual price, both by themselves and after shipping and tax. Around the limit of the tax
  only one of the two is taxed, and that is no bargain.
- None of the last sales, up to ten, was as low. Real sales do not all cost the same: of 1,224 judged by the ones before them, 22% would
  have been called cheap without this rule, 18% if a fifth may be as low, and [11%](research/v2/reviews/phase-5-to-8.md) this way. So **one ordinary
  sale in nine still looks like a bargain**, and this list never proves one.
- The usual price is sure and rests on at least five sales. It is the careful price from above.
- The title names this printing and a 10 of PSA (`buying/titles.py`). Only an unnamed language is told instead. “PSA 10 candidate”, an empty case, a label or a mystery pack is none.
- They cost more than 60% of the usual price and more than a raw copy. What is cheaper is mostly another card, or a fake.
- The source saw them in the last three days, and they fit the budget with all costs.

A warning stands beside those whose newest sales are lower than the ones before, whose tens grow fast in number, or whose set is
younger than 90 days. Shipping of a card in its case is $20, a judgement: it is insured and heavier than a raw card.

The offers come from the source of graded sales every six hours, at most 80 requests a day. Up to 60 cards on offer are
looked up before others, because an offer without known sales cannot be compared. The page says how many wait.

On 2026-12-30, 11 of the 12 real offers that were compared by hand were the right printing. Offers of known cards cost about what
others paid, so the list is often empty.

## When a price falls

An hourly check gives an alert when a card falls to the most to pay: it brings the gain that is wanted
today, and cost too much for it a week ago. The gain is chosen in the rules of the notifications, and
starts at 50%. Cards with anything against their price are not told, and each printing is told once in
30 days. The price is TCGplayer's market price, not an offer. See
[ADR 0061](adr/0061-an-alert-when-a-card-falls-to-its-price.md).

## What eBay offers now

With a key for eBay, each card has a button that asks eBay for raw copies at this moment, sent to
Israel, from a quarter of the market price up. Nothing of the answer is stored or used in a
calculation, as [ADR 0030](adr/0030-look-up-one-card-at-a-time.md) says. Asking prices and auctions
are no sales.

`buying/titles.py` compares each title with the printing. It leaves out graded copies, another number,
language, artwork or foil, several cards at once, proxies and signed ones. What a title does not say
is a doubt beside the offer: the version, the set when another one has the same number and artwork,
the language of a seller abroad, the condition, or a price under 60% of the market price. Only
offers whose title says that they are this very printing are listed; the others are behind a button.
Only those without any doubt are marked as within the most to pay. A title can still be wrong, so the
photos decide. For a promotional card the occasion is the version: another one is left out, and one
whose title does not name it is behind the button.

eBay gives the 200 cheapest offers. When cheaper versions of the card fill them, it is asked again with
the words that sellers have for the version, such as "TR" and "treasure". The links to eBay's own pages
carry these words too. What was sold there is only linked: eBay gives such data to selected partners.
