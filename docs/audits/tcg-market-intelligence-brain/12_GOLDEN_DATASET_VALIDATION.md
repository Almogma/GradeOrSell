# 12. Golden dataset

**Result: the arithmetic of the application matches it in all 49 checks. In 8 more checks the application does what
the audit says it must not do; they are marked as known defects.**

[golden.json](golden/golden.json) holds 19 raw printings and 11 printings with PSA sales, all real, of 2026-12-29 and
2026-12-30. [market_sample.json](golden/market_sample.json) holds the larger sample of report
[01](01_MARKET_DATA_INTEGRITY_AUDIT.md): 186 raw cards and 171 graded prices with source, day and link. The test is
`apps/api/tests/test_golden_dataset.py` and runs with every change.

## Where each number is from
| Part | Source | Calculated by the application |
| --- | --- | --- |
| Price, lowest offer, past prices, set date | TCGCSV's files, read directly from the archive | No |
| Sales and numbers of PSA 9 and 10 | Assetra, public pages, as stored by a lab copy; link with each card | No, copied |
| Second opinion on the raw price | OnePrice, Cardmarket through TCGdex, PriceCharting; link with each card | No |
| Cost, sale, chances, profit, break-even | `evidence/grading/oracle.py`, exact fractions, written from the documents | No |
| May be ranked, jumped | The written rules, applied in `evidence/supervisor/golden.py` | No |
| Must be left out | Judgement of the audit, with the finding | No |

The sales were collected by the application's own reader, so an error in reading Assetra would be in the dataset too. 40
printings were read again for report 01, and their identity held.

## Assumptions
$5 shipping from the seller; 18% tax on the whole order above $75 with shipping, as the application counts it, though
the law leaves shipping out of the limit (GE-09); selling costs 13.25% and $0.40; $8.20 to and from PSA; 60% of PSA's
rate of tens; no membership. These are inputs, not truths: GE-01 and GE-02 dispute two of them.

## Cards by the kinds that were asked for
| Asked for | Card | Price | Second source |
| --- | --- | ---: | ---: |
| Low value | Bad Manners Kick Course, alternate art | $21.00 | $20.80 |
| High value | Trafalgar Law OP01-002, parallel | $470.76 | $466.97 |
| High value, thin | Monkey.D.Luffy, Dodgers promo | $1,491.79 | $1,073.38 |
| Trades often | Monkey.D.Luffy OP05-060, alternate art | $39.04 | $38.96 |
| Does not trade | Slugma 77/109 reverse, 23 weeks unchanged | $65.00 | $24.82 |
| Older | Kingdra H14, Aquapolis | $149.99 | $156.20 |
| Price above sales | Lugia EX BW83 | $76.46 | $28.35 |
| Sources disagree | Lugia V, full art | $20.75 | $16.55 |
| Possibly manipulated | Lucario 14/95 reverse, $37 to $100 in 13 weeks | $100.00 | $12.12 |
| Falling fast | DON!! card, judge promo | $40.99 | - |
| Rising fast | Shaymin, World Championship deck, offer at $5.05 | $44.66 | - |
| Newly released | Yamato OP16-098, SP | $171.67 | - |
| Affected by a reprint | Team Rocket's Crobat ex 234/182, reprinted July 2026 | $38.93 | - |
| Too little data | Mewtwo, Japanese, no price 13 weeks ago | $50.47 | - |
| Promo with a wrong date | Jewelry Bonney, Heroines Battle | $29.78 | $30.99 |
| Edges | Tax decided by the postage; no offer near the price; a character only in brackets; a tournament deck copy | | - |
| PSA 10 and PSA 9 | Magikarp 203/193, Gear Two, Gengar ex, Aipom, Drampa, two manga rares, four cheap cards | $3 to $837 | - |

"Possibly manipulated" means only that the pattern fits. Nobody is accused, and no proof exists.

## Known defects in the test
| Card | Finding |
| --- | --- |
| Lugia EX BW83, Lucario 14/95 | MD-01 |
| Slugma 77/109 | MD-04 |
| Jirachi and Shaymin, copies of tournament decks | TC-07 |
| Jewelry Bonney, DON!! judge promo | TC-02 |
| DON!! Card (Magellan) | TC-01 |

They are strict expected failures: when a defect is mended the test turns red until its mark is removed, so a repair
cannot go unnoticed and nothing was skipped to get a green run.

## Does the dataset catch mistakes?
Ten faults were planted in the code, one at a time: tax limit without shipping, no share of tens, no limit on a scarce
PSA 9, no fall to the newest sales, no upgrade fee, 60% for low grades, a wrong PSA fee, offers up to 1.5 times the
price, a jump of 80%, sets from 60 days. The first version caught eight. Two cards at the edges were added, and
after that all ten were caught.

## Limits
- It fixes one day. It proves that the calculation is right for these inputs, not that the prices are.
- For nine raw cards there is no second source.
- The project's rule asks for invented prices in tests. The owner asked for real ones here, so this file is the one
  exception. It holds public prices of 30 cards and nothing of a collection.
- Repeat it: `cd apps/api && uv run pytest tests/test_golden_dataset.py -rx`.
