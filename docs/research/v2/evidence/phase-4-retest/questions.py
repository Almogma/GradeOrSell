"""Questions to the engines without a database. Invented cards."""
from datetime import date,timedelta
from decimal import Decimal as D
from dataclasses import replace
from gradeorsell.modules.buying import service as b
from gradeorsell.modules.buying.rules import *
from gradeorsell.modules.buying.own_share import own_share
from gradeorsell.modules.grading.worth import Graded
from gradeorsell.modules.intelligence.trading import Route
from gradeorsell.modules.intelligence.undervalued import deal
from gradeorsell.modules.intelligence.valuation import *
from gradeorsell.modules.intelligence.evidence import second
from gradeorsell.modules.intelligence.grading_range import *
T=date(2026,12,31); C=b.standard_costs(); R=Route.of(b.STANDARD,C.others)
print('A. the highest offer that pays, as a part of the value, by how far the low end lies below the value')
for width in (0,.05,.1,.15,.25,.35):
    out=[]
    for v in (30,50,75,100,200,500,2000):
        val=Value(D(v),D(v)*D(str(1-width)),D(v),'near_mint',20,T,T,T,'medium')
        best=max((o for o in range(1,100) if (d:=deal(val,D(v)*o/100,R)) and d.pays),default=None); out.append(best)
    print(width,out)
print('B. a second source that contradicts, when single sales agree')
s=[Paid(T-timedelta(days=d),D(100),'ebay',True) for d in (2,9,20,30,44)]
e=Evidence(D(100),T,T,sales=s,middle=Middle(D(45),60,90,T)); print(valuation(e,T).value.amount, 'second',second(e,T))
s2=s+[Paid(T-timedelta(days=d),D(45),'ebay',False) for d in range(1,31)]
print('30 sales without a stated condition at 45:',valuation(replace(e,sales=s2,middle=None),T).value.amount)
print('C. tens pumped: five sales on one day by one seller')
tens=[Sold(T-timedelta(days=1),D(1000))]*5
ten=careful_price(tens,T,enough=ENOUGH_TENS); print(ten)
card=Card(D(40),ten,None,Graded(400,400,1000),None,None)
costs,up=C.at(D(40)); r=Route.of(b.STANDARD,costs)
q=Question(card,range_of([x.amount for x in tens]),r.costs,costs.grading-C.others.grading,up,b.STANDARD,own_share([]))
g=grading_range(q); print(g.verdict,g.careful.average,'caution',judge(card,costs,up,b.STANDARD,T).caution,'(growth and release unknown)')
print('D. pays by its nines: careful case')
card=Card(D(60),Price(D(210),20,True),Price(D(185),20,True),Graded(300,650,1000),D(0),date(2022,1,1))
costs,up=C.at(D(60)); r=Route.of(b.STANDARD,costs)
g=grading_range(Question(card,(D(200),D(220)),r.costs,costs.grading-C.others.grading,up,b.STANDARD,own_share([])))
print(g.verdict,round(g.careful.average,2),{k:round(v,2) for k,v in g.sensitivity},'needed',g.needed)
