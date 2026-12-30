import re,textwrap
A='/home/user/audit/out/02_MATHEMATICAL_FORMULA_AUDIT.md';B='/home/user/audit/out/06_MARKET_MANIPULATION_TESTING.md'
R={A:[('| Same 7,649 cards; largest difference 0.70 points |','| Same cards; largest difference 0.70 |'),('| No limit; 273 suspect prices move 214 cards over 80 |','| 273 suspect prices move 214 cards over 80 |'),('| 59% of the basket changes in a week; not shown |','| 59% of the basket changes in a week |'),('| 155 of 950 buyable EN stood still 80% of weeks |','| 155 of 950 buyable EN stood still |'),('| Rarity and set; TC-05 |','| TC-05 |'),('| Only One Piece -50% | 6,506 |','| Only One Piece -50% | 7,391 |'),
('worse later in 5 of 6 halves','worse later in all six halves'),
('52 weeks: within 0.04 with my own scores','52 weeks: within 0.06 with my own scores'),
('With my own scores the 52-week table is equal within 0.04 for EN, OP and JA, lower half by lower half.','With my own scores the 52-week numbers (weaker half) are equal within 0.03, one of OP within 0.06.'),
('| Market Confidence | Does not exist; unknown parts are named | How sure the score is; see MF-05 |','| Market Confidence | Does not exist; unknown parts are named | How sure the score is, MF-05 |'),
('`days` every two or four weeks.','I used every second or fourth week.'),
('by 11. The reason','by 11 (15% then fall below $20 and leave the ranking). The reason')],
B:[('End to end on "Kyogre - 117" (score 97.2): a rise of 1.6 times 20 days ago is\nmarked; the same rise 32 days ago, and a threefold rise 32 days ago, are not, and the score stays 97.1. No caution is shown;\nonly',
 'End to end on "Ampharos GX", $63.72, a card of the default basket (`c5_basket_card.py`): after a rise of 1.6 times 20 days ago it is marked and leaves the basket. After the same rise 32 days ago, and after a threefold rise 32 days ago, it is not marked, scores 99.5 and stays in the basket, with "0% in a month". No caution is shown; only'),
('End to end it works (sold = 0.6 of the\nprice: not chosen).','End to end it works: with sales at 0.6 of the price Ampharos GX leaves the basket.'),
('- A card that rose over 25% itself within 30 days was withheld in every test, whatever else was done to it.','- A card that rose over 25% itself within 30 days is withheld: Ampharos GX left the basket at once.'),
('One card unseen for 90 days: still 97.2','Unseen for 90 days: still in the basket'),
('`ranking._products` never reads `currency`.','`ranking._products` never reads `currency`: Ampharos GX with its price labelled JPY stays in the basket, in dollars.'),
('(`c1_pure.py`, `c2_e2e.py`, `c3_e2e.py`, `b2_outcome.py`)','(`c1_pure.py`, `c2_e2e.py`, `c3_e2e.py`, `c5_basket_card.py`, `b2_outcome.py`). Run `a1_independent.py` and `b0_panel.py` first'),
('- No offer, or one above 1.1 times the price, removes the card from the ranking.','- No offer, or one above 1.1 times the price, removes the card from the ranking and the basket.'),
('| One high sale of another card of the character |','| One high sale of another of the character |'),
('| Part 100; "Few cheap copies are left" |','| "Few cheap copies are left" |'),
('| The card is withheld; its sibling goes 73 to 94.5 |','| Withheld; its sibling goes 73 to 94.5 |'),
('| High popularity with poor economics | No recommendation |','| High popularity, poor economics | Not chosen |'),
('hints that three weeks before a copy cost $28.','hints that a copy cost $28 the day before.'),
('In the last row all three others were marked `jumped` by the app itself, because they had already risen a little before. They\nstill lifted','In the last row the app itself marked all three others as `jumped` afterwards (they had also moved before). They\nstill lifted'),
('None of the single attacks brings more than 4% of the cards into the top 10 of a market, except doubling all others in OP.','No single attack brings more than 5% of these cards into the top 10 of a market, except doubling all others in OP (12%).'),
('nearly all cards count as jumped, 38 of 7,649 stay buyable.','nearly all cards count as jumped and only 38 stay buyable.'),
('- One dollar amount never outranks another by popularity alone (MM-16).\n',''),
('give 6 to 13.','give 6 to 13. End to end, 23 Unown lifted\n  from $7-10 to $10.01 ($40 in fees) moved another Unown from 67.6 to 81.5, but mostly through `character`.'),
('| Offers bought out | No | No, it is a reason for the card | No |','| Offers bought out | No | No, a reason for the card | No |'),
('| Others jumped, or one of them absurd | No | No, it is a reason for the card | No |','| Others jumped, or one is absurd | No | No, a reason for the card | No |')]}
for f,rs in R.items():
    t=open(f).read()
    for a,b in rs: assert a in t,a; t=t.replace(a,b)
    out=[];para=[]
    def flush():
        if para:
            m=re.match(r'- ',para[0]); out.extend(textwrap.wrap(' '.join(x.strip() for x in para),118,subsequent_indent='  ' if m else '',break_long_words=False,break_on_hyphens=False)); para.clear()
    for l in t.split('\n'):
        if l.startswith(('|','#')) or not l.strip(): flush(); out.append(l)
        elif l.startswith('- '): flush(); para.append(l)
        else: para.append(l)
    flush(); open(f,'w').write('\n'.join(out).rstrip()+'\n')
