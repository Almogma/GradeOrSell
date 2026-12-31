"""The attacks of the audit with a better choice of target: cards from 60 to 80, and the neighbour that helps most of eight.

    PYTHONPATH=scripts/research python attack.py <directory>
"""
import sys,random; from dataclasses import replace; from datetime import timedelta; from decimal import Decimal as D; from pathlib import Path; from concurrent.futures import ProcessPoolExecutor
import pandas as pd
from panel import MARKETS,Panel,listings,week_of
from gradeorsell.modules.intelligence.identity import characters_of
from gradeorsell.modules.intelligence.signals import rank,left_out
def off(c,low,w): return replace(c,low=low,weekly_lows=c.weekly_lows[:-w]+(low,)*w)
def x(c,f,t): return replace(c,price=(c.price*D(f)).quantize(D('.01')),moved_on=t)
def held(c,f,t): return replace(x(c,f,t),month_ago=(c.month_ago*D(f)).quantize(D('.01')) if c.month_ago else None)
def one(a):
    m,cards,today,key,score,who=a; by={c.key:c for c in cards}; c=by[key]
    oth=[o for o in cards if o.key!=key and set(who)&set(characters_of(o.name,o.card_type)) and o.price>=5]
    pe=[o for o in cards if o.key!=key and (o.set_name,o.rarity,o.finish)==(c.set_name,c.rarity,c.finish) and o.price>=10]
    r=random.Random(5); some=r.sample(oth,min(4,len(oth)))+r.sample(pe,min(4,len(pe)))
    def go(ch):
        d={o.key:o for o in ch}; s={i.key:i for i in rank([d.get(o.key,o) for o in cards],today)}.get(key)
        return s.score if s and not s.jumped and not s.fell else 0
    P=c.price
    return m,score,{
      'offer bought, one look':go([off(c,P,1)]),'offer bought, two looks':go([off(c,P,2)]),
      'best of 8 neighbours x1.24':max([go([x(o,'1.24',today)]) for o in some] or [0]),
      'best of 8 neighbours x3':max([go([x(o,'3',today)]) for o in some] or [0]),
      'three neighbours x1.24':go([x(o,'1.24',today) for o in sorted(oth,key=lambda o:o.price)[:3]]),
      'three neighbours x1.24, held a month':go([held(o,'1.24',today) for o in sorted(oth,key=lambda o:o.price)[:3]]),
      'two looks and three neighbours held':go([off(c,P,2)]+[held(o,'1.24',today) for o in sorted(oth,key=lambda o:o.price)[:3]]),
      'own price -24%':go([x(c,'0.76',today)]),
      'own price +24%':go([x(c,'1.24',today)]),
      'own offer at 51% of price':go([off(c,P*D('.51'),1)])}
if __name__=='__main__':
    p=Panel(Path(sys.argv[1])); today=p.days[-1].date(); f=week_of(p,len(p.days)-1); T=[]
    for cat,part in f.groupby('cat'):
        m=MARKETS[cat]; cards=listings(part,today); s=rank(cards,today); print(m,len(s),'ranked',flush=True)
        a=[i for i in s if 60<=i.score<80 and not(i.jumped or i.fell)]
        for i in random.Random(904417).sample(a,int(sys.argv[2])): T.append((m,cards,today,i.key,i.score,i.characters[:1]))
    R=[]
    with ProcessPoolExecutor(3) as e:
        for m,s,d in e.map(one,T): R.append({'m':m,**{k:v>=80 for k,v in d.items()}})
    print((pd.DataFrame(R).groupby('m').mean()*100).round(0).T.to_string())
