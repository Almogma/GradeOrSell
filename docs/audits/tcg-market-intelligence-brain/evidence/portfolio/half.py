import pandas as pd,numpy as np
T=pd.read_parquet('hist.parquet'); T=T[(T.plan==T.w)|((T.plan==52)&(T.w==26))]
for sc in('app','sale-10%,post5'):
    print(sc,'mean dollars won: whole budget / half of it / nothing(0); share of days whole<half, whole<0')
    X=T.assign(net=T['net '+sc].fillna(0)).pivot_table(index=['plan','risk','w','day'],columns='B',values='net')
    for (p,r,w),g in X.groupby(level=[0,1,2]):
        for B,H in((500,250),(1000,500),(5000,2500)):
            z=g[[B,H]].dropna(); 
            if len(z): print(f'  plan {p} {r[:6]} held {w} ${B}: {z[B].mean():.0f} / {z[H].mean():.0f} | worst {z[B].min():.0f} / {z[H].min():.0f} | {(z[B]<z[H]).mean():.0%} {(z[B]<0).mean():.0%} n={len(z)}')
