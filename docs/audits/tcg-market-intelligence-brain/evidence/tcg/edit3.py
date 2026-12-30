p='/home/user/audit/out/16_TCG_SPECIFICS.md'; t=open(p).read()
R=[("\nAll of them in a market that fell 31% in 13 weeks.\n",""),
("\nSix of these cost $20 to $22, where shipping of $5 takes a quarter.\n",""),
(". The first Prismatic reprint notice of 2025-01-15 [10]\n  is outside; that set was then too young to be ranked anyway.","."),
("10. [Nintendo Wire, Prismatic Evolutions](https://nintendowire.com/news/2025/01/15/the-pokemon-company-promises-theyre-printing-more-prismatic-evolutions/)\n",""),
("| Next | Mew 70, Rayquaza 69, Gyarados 67 | Law 47, Zoro 45, Chopper 41 | Rayquaza 39, Mewtwo 38, Raichu 29 |\n",""),
(" It cost $323, so the page\n  would not have offered it; its hyper rare \"247/191\" (87.7, $63) lost 21% in 8 weeks and was +6% after 52."," At $323\n  the page would not have offered it."),
("\n\nFor PRB-02 and the 30th set I chose cards by name, so those two rows are of mixed cards and not of the exact reprints.","\n- For PRB-02 and the 30th set I chose cards by name, so those two rows are mixed cards, not the exact reprints."),
("Charizard, Special Delivery Charizard, Charizard G Lv.X (`unit.py`).\n\nToday","Charizard, Special Delivery Charizard, Charizard G Lv.X (`unit.py`).\nToday"),
("\n\nThe careful profile asks for four known parts and accepts these. Remedy: leave the card out of its own middle, and call\nthe part unknown below four others.","\n\nThe careful profile accepts these as known. Remedy: leave the card out of its own middle; below four others: unknown."),
("\nWorst pairings among the top tenth:\n",""),
("look like a card of $136. The page says \"Cards of this rarity, set and character usually cost about ...\".\n","look like a card of $136. The worst pairings in the top tenth:\n"),
(" So are 1st Edition and\n  unlimited, and holofoil and reverse."," The same holds\n  for 1st Edition and unlimited, and for holofoil and reverse."),
("lost a median of 31% in the last 13 weeks. A basket for \"all markets\" still takes DON!! and SP cards today.","lost a median of 31% in the last 13 weeks."),
("- Production prices, the graded data and the live page were not checked.\n",""),
("- My baskets use the default costs and do not know cards that the app drops because raw sales are lower.","- My baskets use default costs, and not the raw sales by which the app drops cards. The live page was not checked."),
("In One Piece it is close to one. Unown (62 cards) is broad because it has 28 letters, not because it is loved: 18 of 41\nare in the EN top tenth, second after Mewtwo.","In One Piece it is close to one. Unown is broad (62 cards) because it has 28 forms: 18 of 41 are in the EN top tenth."),
("No name comes out empty. Trainers such as Iono are fair characters, so the third row is partly harmless. OP counts are\nfrom a list of aliases that I wrote by hand.\n\n","No name comes out empty. Trainers such as Iono are fair characters, so the third row is partly harmless.\n"),
("- **Would it have warned?**","- **Would it have warned?**"),
]
for a,b in R:
    assert a in t,a[:60]; t=t.replace(a,b)
import re; t=re.sub(r'\n{3,}','\n\n',t); open(p,'w').write(t); L=t.splitlines(); print(len(L)); print([(i+1,l) for i,l in enumerate(L) if len(l)>120 and 'http' not in l and l[0]!='|'])
