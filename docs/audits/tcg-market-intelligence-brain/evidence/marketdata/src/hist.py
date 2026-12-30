import pandas as pd,glob
from sample import R
P='/home/user/audit/lab/marketdata/'
keys={r['external_id'] for r in R}; pids={int(k.split(':')[0]) for k in keys}
fs=[]
for f in sorted(glob.glob('/home/user/audit/data/days/*.parquet')):
    d=pd.read_parquet(f); d=d[d.pid.isin(pids)].copy(); d['day']=f[-18:-8]; d['k']=d.pid.astype(str)+':'+d.fin; fs.append(d[d.k.isin(keys)][['day','k','low','mid','mkt']])
h=pd.concat(fs); h.to_parquet(P+'raw/hist.parquet'); print(h.day.nunique(),h.k.nunique(),len(h),sorted(h.day.unique())[-15:])
