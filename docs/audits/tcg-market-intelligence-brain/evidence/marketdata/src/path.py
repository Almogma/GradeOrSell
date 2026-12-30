import pandas as pd
from sample import R
h=pd.read_parquet('/home/user/audit/lab/marketdata/raw/hist.parquet')
W=['84785:Holofoil','86441:Holofoil','107282:Holofoil','90325:Holofoil','275061:Holofoil','84484:Reverse Holofoil','86125:Holofoil','86881:Reverse Holofoil','83649:Holofoil','86448:Holofoil','89123:Reverse Holofoil','90540:Normal','86005:Reverse Holofoil','89931:Reverse Holofoil','84766:Normal','85842:Reverse Holofoil','86554:Holofoil','86203:Normal','514044:Foil','89495:Reverse Holofoil','86244:Reverse Holofoil','83906:Reverse Holofoil','87243:Reverse Holofoil','83908:Holofoil','563318:Holofoil','85319:Normal','656800:Holofoil','84838:Normal','89341:Reverse Holofoil','626015:Holofoil','87028:Reverse Holofoil','88510:Holofoil','89314:Reverse Holofoil','87917:Holofoil','670140:Holofoil','517046:Holofoil']
n={r['external_id']:r['name'] for r in R}
for k in W:
    x=h[h.k==k].set_index('day'); y=x[x.day if 0 else x.index>='2025-08-01']; ch=y.mkt[y.mkt.shift()!=y.mkt]
    print(n[k],k,'| changes in 74 wks',len(ch),'| last',[(d[2:],v) for d,v in ch.items()][-6:],'| Sep25',[y.mkt.get(d) for d in('2025-09-23','2025-12-09','2025-12-30')],'low',y.low.iloc[-1],'mid',y.mid.iloc[-1])
