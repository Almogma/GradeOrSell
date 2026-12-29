# 0040. Which cards are worth sending

Status: accepted, 2026-12-29. Builds on [0039](0039-graded-prices-that-appear-by-themselves.md)

## Context

The list of graded prices shows every raw card. The owner asked for only the cards that pay to send
to PSA "by the percentages", after shipping, handling and all other costs, in a clear form. A price
for a PSA 10 alone does not answer that: it matters how often a card gets one.

## Decision

- **`/worth-grading` lists only what is worth sending**, in groups that differ in risk:
  - *Pays at PSA 9 too*, at a price that is sure.
  - *Pays with a PSA 10*, and also on average at the grades that PSA gave so far.
  - *Percentages not known yet*: pays with a 10 and needs no more than an even chance of one.
    These are not counted as worth sending.
- **The percentages are PSA's own counts of the same printing**, which Assetra sends along with the
  sales, so they cost no request. They are kept with the link of the printing. Fewer than 30 graded
  copies say nothing.
- **They are shown as what they are**, "80% of copies", and not as the chance of the user's card.
  People mostly send their best copies.
- **The average is on the strict side.** A copy below a 9, or a 9 without a price, counts as worth
  nothing, because no price is invented for it.
- **At least 10% return** on what is tied up: what selling raw would bring, and what grading costs.
- **A price that is not sure does not bring a card onto the list.**
- **Sending to PSA is a cost of its own**, $2.50 per card until the user fills in another: Israel Post
  asks up to 148.50 shekels for an air parcel of 1 kg, divided by 20 cards. Costs that were saved
  from the earlier estimates get it too, because these said that it was missing. Handling belongs
  to the other costs.
- **Cards that pay by a price we have are asked about first**, to learn their percentages.

## Rejected

- **Filling the odds of the calculator with the shares.** Odds there are the user's own assumption.
- **Correcting the shares for the choice that people make.** Nothing we have says by how much.

## Consequences

- Import tax on the way back and insurance on the way there are not included, and the form says so.
- In 2025 PSA stopped taking cards sent directly to the US from other countries, and we found no
  notice that it takes them again from Israel. Who sends through a dealer adds the dealer's fee to
  the other costs.
- Printings that Assetra does not know never get percentages.
