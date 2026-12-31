from gradeorsell.modules.intelligence.basket import *; from gradeorsell.modules.intelligence.outlook import Range; from decimal import Decimal as D
c=lambda k,ch:Candidate(k,95,D(40),Range(D(-4),D(20),D(40)),ch,f's{k}','m',4)
b=choose([c(1,('eevee','snorlax')),c(2,('snorlax',)),c(3,('eevee',))],D(500),PROFILES['balanced']); print([x.key for x in b.cards])
