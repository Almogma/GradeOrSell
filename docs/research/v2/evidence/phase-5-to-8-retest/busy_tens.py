"""What the new rules for the price of a PSA 10 do to the 626 cards whose sales were read."""
from collections import Counter
from datetime import date
from decimal import Decimal as D
from statistics import median
import json,sys
from gradeorsell.modules.buying import facts
from gradeorsell.modules.buying.rules import *
from gradeorsell.modules.pricing.analysis import *
T=date(2026,12,31); C=Counter(); busy=Counter(); ex=[]
for l in open('/tmp/mc.tsv'):
    p=l.rstrip('\n').split('\t')
    if len(p)<6 or p[4]=='\\N': continue
    f=facts.from_store(json.loads(p[4].replace('\\\\','\\'))); s=f.sold.get('10',())
    n=[x for x in s if (T-x.day)<=RECENT_SALES]; q=f.price_of_ten(T); C['cards']+=1
    if not q: C['no price']+=1; continue
    mid=median([x.amount for x in n] or [x.amount for x in s]); spread=median(abs(x.amount-mid) for x in (n or s))
    old=len(n)>=ENOUGH_TENS and spread<=WIDE*mid
    C['sure before']+=old; C['sure now']+=q.is_sure
    if old and not q.is_sure:
        one=is_of_one_day([x.day for x in n]); C['one day']+=one; C['under 75']+=q.value<75; b=f._before(T); C['ahead']+=bool(b) and sum(m.sales for m in b)>=3 and q.value>median([m.value for m in b])*D('1.25')
        if one: busy[f.quarter.get('10',0)]+=1
    if q.is_sure and not f.has_past(T): C['sure, nothing before']+=1
print(dict(C)); print('one day, by sales of the quarter',dict(busy))
