import pandas as pd
t=pd.read_parquet('/home/user/audit/lab/marketdata/raw/stale.parquet')
print(t.groupby('market')[['still4','still8','still13','lowmoved4','lowmoved8','lowmoved13']].mean().mul(100).round(1).to_string())
print(t.groupby('era')[['still4','still8','still13']].mean().mul(100).round(1).to_string())
s=t[t.rec&t.still8]; print(len(s)); print('rec low>mkt & stale4',((t.rec)&t.still4&(t.lowratio>1)).sum())
# offers part if the market price had moved: how many top-fifth stale cards have low >= mkt
print('stale top fifth',(t.still4&(t.score>=80)).sum(),'low>=mkt',(t.still4&(t.score>=80)&(t.lowratio>=1)).sum(),'moving top fifth low>=mkt',((~t.still4)&(t.score>=80)&(t.lowratio>=1)).sum(),((~t.still4)&(t.score>=80)).sum())
