"""How often real weekly prices would be refused by "more than half of a set moved N times"."""
import json; from pathlib import Path; import pandas as pd, numpy as np
D=Path('/home/user/audit/data'); g={}; names={}; cat={}
for c in(3,68,85):
    j=json.loads((D/f'lists/{c}.json').read_text())
    for i in j['products']: g[i['productId']]=i['groupId']
    for x in j['groups']: names[x['groupId']]=x['name']; cat[x['groupId']]=c
P=Path('/tmp/mat.pkl')
if P.exists(): M=pd.read_pickle(P)
else:
    fr=[]
    for f in sorted((D/'days').glob('*.parquet')):
        d=pd.read_parquet(f,columns=['pid','fin','mkt']); d=d[(d.mkt>0)&d.pid.isin(g.keys())]; s=d.drop_duplicates(['pid','fin']).set_index(['pid','fin']).mkt.astype('float32'); s.name=f.stem; fr.append(s)
    M=pd.concat(fr,axis=1); M.to_pickle(P)
G=np.array([g[p] for p in M.index.get_level_values(0)]); u,inv=np.unique(G,return_inverse=True); A=M.to_numpy()
for gap in(1,2,4):
    out={}; tot=0
    for N in(2,5):
        h=[]
        for i in range(gap,A.shape[1]):
            r=A[:,i]/A[:,i-gap]; ok=~np.isnan(r); n=np.bincount(inv[ok],minlength=len(u))
            if N==2: tot+=(n>=20).sum()
            for w,x in(('up',r>=N),('down',r<=1/N)):
                k=np.bincount(inv[ok&x],minlength=len(u))
                for z in np.where((n>=20)&(k*2>n))[0]: h.append((M.columns[i],cat[u[z]],names[u[z]],int(n[z]),w))
        out[N]=h
    print('gap',gap,'set-weeks',tot,{N:len(h) for N,h in out.items()},'part-weeks',len({x[:2] for x in out[2]}),'of',3*(A.shape[1]-gap)); print(out[2][-14:])
