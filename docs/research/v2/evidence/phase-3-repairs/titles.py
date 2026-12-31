from dataclasses import replace
from gradeorsell.modules.market_sales.checking import check
from gradeorsell.modules.buying.titles import doubts_of
from test_market_sales import PLAIN, SOLD, TODAY
def test_more():
    for t in ['Charizard 4/102 Base Set First Edition','Charizard 4/102 Base Set 1st Ed Holo','Charizard 4/102 Base Set 1. Edition','Charizard 4/102 Base Set no shadow','Charizard 4/102 4th print UK 1999-2000','Charizard 4/102 Base Set NM/LP','Charizard 4/102 Base Set NM-','Charizard 4/102 Base Set Near Mint','Charizard 4/102 Base Set EX','Charizard 4/102 Base Set EX-NM','Charizard 4/102 Base Set Good','Charizard 4/102 Base Set inked','Charizard 4/102 Base Set crease','Charizard 4/102 Base Set swirl','Charizard 4/102 Base Set water damage','Charizard 4/102 Base Set binder wear','Charizard 4/102 Base Set used','Charizard 4/102 Base Set C','Charizard 4/102 Base Set raw see photos','Charizard 4/102 25th Anniversary Holo','Charizard 4/102 Base Set Unlimited NM']:
        print('\nTITLE',t,'->',check([replace(SOLD,title=t)],{'p':PLAIN},TODAY)[0].reason)
