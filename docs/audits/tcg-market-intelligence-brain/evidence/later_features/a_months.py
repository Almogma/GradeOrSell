import json; from collections import Counter,defaultdict
d=json.load(open('/home/user/audit/lab/marketdata/raw/assetra.json')); tot=Counter(); n=0; diff=[]; low=Counter(); lows=[]
from gradeorsell.modules.graded_sales.assetra import Assetra,_months,_counts
for k,v in d.items():
    h=v.get('value_history') or {}; ms=h.get('months') or []
    if (h.get('grader'),h.get('grade'))==('PSA','10'):
        n+=1
        for m in ms: tot[m['month']]+=m['sales'] or 0
    for g in v['sales_by_grade']:
        if g['label']=='PSA 10':
            q=(g.get('sales_by_days')or{}).get('90'); s=[x for x in g['sales']]
            c=[x for x in s if _counts(x,'10')]
            est=(g.get('estimate') or {}).get('value_usd'); lows.append((est,q,len(s),len(c)))
            low['shown']+=len(s); low['counted']+=len(c); low['copy']+=sum(bool(x['copy']) for x in s)
print(len(d),'cards; history PSA 10 for',n); print(sorted(tot.items())[-14:]); print(low)
print(sorted([x for x in lows if x[0]],key=lambda x:x[0])[:15])
mp=Counter(); 
for v in d.values():
    for g in v['sales_by_grade']:
        if g['grader']=='PSA': 
            for x in g['sales']: mp[(x['marketplace'],x['format'])]+=1
            for x in g['sales']:
                if x['price_usd']: low['under50' if x['price_usd']<50 else 'from50']+=1
print(mp,low)
