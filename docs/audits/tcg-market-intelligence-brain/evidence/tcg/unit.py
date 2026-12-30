from decimal import Decimal as D
from gradeorsell.modules.intelligence.basket import *
from gradeorsell.modules.intelligence.signals import character_of,version_of
n=["Charizard ex - 199/165","Reshiram & Charizard GX","Mega Charizard X ex - 125/094","Blaine's Charizard","Special Delivery Charizard","Charizard G Lv.X"]
c=[Candidate(x,90.,D(60),Range(D(0),D(20),D(60)),character_of(x),f"set{i}",("pokemon","en"),4) for i,x in enumerate(n)]
for k,p in PROFILES.items(): print(k,[x.key for x in choose(c,D(1000),p).cards])
for x in ["Charizard ex (105 Full Art)","Karrablast (Championship Series) [Staff]","Portgas.D.Ace (Parallel) (Manga) (Alternate Art)","Salamence Lv.X","Salamence LV.X","Pikachu (Delta Species)","St. Ethanbaron V. Nusjuro (Parallel)"]: print(x,'|',character_of(x),'|',version_of(x))
