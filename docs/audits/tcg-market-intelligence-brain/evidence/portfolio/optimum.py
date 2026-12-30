"""Exact optimum (HiGHS) of the app's own objective against the app's result, with and without the limit of 150 considered."""
import pickle,time,numpy as np
from collections import defaultdict
from scipy.optimize import milp,LinearConstraint,Bounds
from scipy.sparse import csr_matrix
from common import *
from common import _value,_total
C,names=pickle.load(open('/home/user/audit/lab/portfolio/cand.pkl','rb'))
def exact(cards,B,p,obj=None,cap=25):
    one=max(55.,B*float(p.card_share)); cards=[c for c in cards if float(c.cost)<=min(one,B)]
    if not cards: return []
    v=np.array([float(_value(c,p) if obj is None else obj(c)) for c in cards]); cost=np.array([float(c.cost) for c in cards]); n=len(cards)
    rows=[cost,np.ones(n)]; ub=[B+1e-9,cap]
    def groups(k,lim,w=None):
        g=defaultdict(list)
        for i,c in enumerate(cards): g[k(c)].append(i)
        for ix in g.values():
            if w is None and len(ix)<=lim: continue
            r=np.zeros(n); r[ix]=1 if w is None else w[ix]; rows.append(r); ub.append(lim)
    groups(lambda c:c.character,p.per_character); groups(lambda c:c.set_name,p.per_set); groups(lambda c:c.market,max(one,B*float(p.market_share))+1e-9,cost)
    r=milp(-v,constraints=LinearConstraint(csr_matrix(np.array(rows)),-np.inf,ub),integrality=np.ones(n),bounds=Bounds(0,1),options=dict(time_limit=8,mip_rel_gap=1e-6))
    return [c for c,x in zip(cards,r.x) if x>.5] if r.x is not None else None
if __name__=='__main__':
    print('budget risk weeks | app value,cards,cost,middle | best of 150 | best of all: value,cards,cost,middle | gap150 gapAll seconds')
    for w in(52,26):
        for risk,p in PROFILES.items():
            for B in(50,100,250,500,1000,2500,5000,10000):
                l=C[risk,w]
                if not l: continue
                t=time.time(); b=choose(l,D(B),p); ts=time.time()-t
                able=sorted([c for c in l if c.cost<=B],key=lambda c:(-c.score,c.cost))[:150]
                x,y=exact(able,B,p),exact(l,B,p); a=float(_total(b.cards,p))
                f=lambda z:(float(_total(z,p)),len(z),float(sum(c.cost for c in z)),float(sum(c.net.middle for c in z)))
                X,Y=f(x),f(y)
                print(f"{B:6d} {risk[:5]} {w} | {a:7.1f} {len(b.cards):2d} {float(b.cost):7.0f} {float(b.net.middle):6.0f} | {X[0]:7.1f} | {Y[0]:7.1f} {Y[1]:2d} {Y[2]:7.0f} {Y[3]:6.0f} | {1-a/X[0] if X[0] else 0:5.1%} {1-a/Y[0] if Y[0] else 0:5.1%} {ts:.2f}",flush=True)
