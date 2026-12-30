import pandas as pd,numpy as np
from sample import R
h=pd.read_parquet('/home/user/audit/lab/marketdata/raw/hist.parquet')
mk=h.pivot(index='day',columns='k',values='mkt'); lo=h.pivot(index='day',columns='k',values='low'); D=list(mk.index)
rows=[]
for r in R:
    k=r['external_id']; m=mk[k].values; l=lo[k].values; n=0
    while n+1<len(m) and m[-1-(n+1)]==m[-1]: n+=1          # weeks without any change until now
    d=dict(id=r['id'],k=k,market=r['market'],band=r['band'],era=r['era'],rec=r['rec'],chosen=r['chosen'],jumped=r['jumped'],score=float(r['score']),mkt=float(r['amount']),low=float(r['low']),weeks=n,offers=r['facts']['parts']['offers'],unk='character' in r['facts']['unknown'])
    for w in(4,8,13):
        d[f'still{w}']=n>=w; seg=l[-1-w:]; seg=seg[~np.isnan(seg)]; d[f'lowmoved{w}']=n>=w and len(set(seg))>1
        d[f'low5_{w}']=n>=w and len(seg)>1 and abs(l[-1]/l[-1-w]-1)>.05 if not np.isnan(l[-1-w]) else False
    d['lowratio']=d['low']/d['mkt']; rows.append(d)
t=pd.DataFrame(rows); t.to_parquet('/home/user/audit/lab/marketdata/raw/stale.parquet')
if __name__=='__main__':
    pd.set_option('display.width',200)
    print(D[-1],'weeks back:',[D[-1-w] for w in(4,8,13)])
    c=[x for w in(4,8,13) for x in(f'still{w}',f'lowmoved{w}',f'low5_{w}')]
    for g in('market','band','era'): print((t.groupby(g)[c].mean()*100).round(1).assign(n=t.groupby(g).size()))
    print('all',(t[c].mean()*100).round(1).to_dict(), t[c].sum().to_dict())
    print('top fifth',(t[t.score>=80][c].mean()*100).round(1).to_dict(), 'top tenth',(t[t.score>=90][c].mean()*100).round(1).to_dict())
    print('recommended',t[t.rec][c].sum().to_dict(),'of',t.rec.sum(),'chosen',t[t.chosen][c].sum().to_dict(),t.chosen.sum())
    s=t[t.still4]; f=t[~t.still4]
    print('offers part, median: stale',s.offers.median(),'moving',f.offers.median(),'| low/mkt',s.lowratio.median(),f.lowratio.median(),'| score',s.score.median(),f.score.median(), '| share>=80',(s.score>=80).mean(),(f.score>=80).mean())
    print('round-price share (…99 or .00) stale vs moving', ((s.mkt*100).round()%100).isin([0,99]).mean(),((f.mkt*100).round()%100).isin([0,99]).mean())
    print('low<=0.5 mkt', (t.lowratio<=.5).mean(),'low>mkt',(t.lowratio>1).mean(),'rec low>mkt',(t[t.rec].lowratio>1).sum())
    print(t[t.rec&t.still4].merge(pd.DataFrame([{k:r[k] for k in('id','name','set_name','finish')} for r in R]),on='id')[['name','set_name','finish','mkt','low','weeks','offers','score','chosen']].sort_values('weeks').to_string())
