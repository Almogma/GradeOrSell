import sys,math
sys.path.insert(0,'/home/user/audit/lab/grading')
from real import *
import numpy as np, pandas as pd, pathlib
V=lambda x:float(x)
with session_scope() as db:
    cards=db.scalars(select(s.MarketCard).join(s.MarketCard.product).where(*collect.looked_at(today))).all()
    C=[c for c in cards if c.facts]
    P=[p for p in allp(C,.6) if isinstance(p.offer,Offer)]; sure=[p for p in P if p.offer.caution is None]; pg=page(P)
    print('page n',len(pg),'avg profit',round(np.mean([V(p.offer.profit) for p in pg]),2),'avg paid',round(np.mean([V(p.offer.paid) for p in pg]),2))
    # break-even share of PSA rate over which list is empty
    for sh in (.5,.52,.55,.58,.6,.65,.7,.8): print('share',sh,'cards on page',len(page(allp(C,sh))),end='; ')
    print()
    # A. sunk-cost: keep raw vs grade
    f,k=.1325,.4; wrong=[]; right=[]
    for p in sure:
        o=p.offer; brings=V(o.profit)+V(o.paid); fee=V(o.paid)-V(terms(.6).landed(p.card.price)); D_=brings-fee-(V(p.card.price)*(1-f)-k)
        (wrong if V(o.profit)<=0 and D_>0 else right).append((nm(p),round(V(p.card.price),2),round(V(o.profit),2),round(D_,2)))
    print('SUNK: told keep raw/loses while grading beats selling raw:',len(wrong),'of',sum(V(p.offer.profit)<=0 for p in sure)); print(*sorted(wrong,key=lambda x:-x[3])[:8],sep='\n')
    # tax threshold incl shipping
    t=[p for p in P if 70<V(p.card.price)<=75]; print('raw 70.01-75 taxed only due to shipping',len(t),'in facts;',sum(1 for c in cards if c.product.amount and 70<V(c.product.amount)<=75),'of',len(cards)); 
    # no-grade share
    au=sum(c.facts['graded']['grades'].get('Auth',0) for c in C if c.facts['graded']); tot=sum(c.facts['graded']['total'] for c in C if c.facts['graded']); sg=sum(sum(c.facts['graded']['grades'].values()) for c in C if c.facts['graded']); print('Auth',au,'of',tot,'sum grades',sg)
    # reported mismatch upcharge  above 500
    print('sure cards whose 10 is above 500 (upcharge)',sum(V(p.ten.value)>500 for p in sure))
    # omissions
    def run(p,sh=.6,dten=1.,dall=1.,extra=0,rate_add=0,fixed_add=0,price=None,vat=None,bulk=False,cap=0,ng=0,sold=1.):
        c=costs(bulk); c=replace(c,others=replace(c.others,selling_rate=c.others.selling_rate+D(str(rate_add)),selling_fixed=c.others.selling_fixed+D(str(fixed_add)),grading=c.others.grading+D(str(extra))))
        card=p.card
        fee0=charge_for(card.price,has_bulk=bulk).amount
        up=lambda v:max(D(0),charge_for(v,has_bulk=bulk).amount-fee0)
        q=replace(card,price=price or card.price,ten=replace(card.ten,value=card.ten.value*D(str(dten*dall))),nine=card.nine and replace(card.nine,value=card.nine.value*D(str(dall))))
        o=judge(q,c.of(fee0),up,terms(sh),today); prof=V(o.profit)
        if vat=='full':
            v=V(o.odds.ten*q.ten.value+o.odds.nine*(q.nine.value if q.nine and q.nine.is_sure and q.nine.value<=q.ten.value else min(q.nine.value,q.price) if q.nine else q.price/2)+o.odds.lower*q.price/2); prof-=.18*v
        if vat=='service': prof-=.18*V(c.of(fee0).grading)
        prof-=cap*V(o.paid)
        if ng: prof-=ng*(prof+V(o.paid)-(V(q.price)*(1-f)-k))
        return prof
    from gradeorsell.modules.grading.fees import charge_for
    typ=sorted([p for p in sure if p.offer.gain>=D('.5')],key=lambda p:-p.offer.rate)[:30]
    def f5(n): return 1
    S=[('as the page',{}),('ship to buyer $5, not charged to buyer',dict(fixed_add=5)),('ship to buyer $15 tracked',dict(fixed_add=15)),('fee on buyer sales tax 8% (+1.06pt)',dict(rate_add=.0106)),('+1.65% international fee',dict(rate_add=.0165)),('VAT 18% on service+postage',dict(vat='service')),('VAT 18% on full graded value',dict(vat='full')),
       ('post for 1 card: 69.99+50',dict(extra=119.99-8.2)),('post for 5 cards: (79.99+50)/5',dict(extra=130/5-8.2)),('post for 10: (89.99+50)/10',dict(extra=14-8.2)),('Bulk 31.99 instead of Value',dict(bulk=True)),
       ('1% no grade',dict(ng=.01)),('5% no grade',dict(ng=.05)),('PSA10 price -10%',dict(dten=.9)),('PSA10 -20%',dict(dten=.8)),('all graded -20%',dict(dall=.8)),('haggle 5%',dict(dall=.95)),('capital 8%/yr x 7 months',dict(cap=.08*7/12)),('share .5',dict(sh=.5)),('share .4',dict(sh=.4))]
    print(f"{'':42}{'page6 mean d$':>14}{'still >0':>9}{'top30 mean d$':>14}{'>0 of 30':>9}")
    for n,a in S:
        x=[run(p,**a) for p in pg]; b=[run(p) for p in pg]; y=[run(p,**a) for p in typ]; b2=[run(p) for p in typ]
        print(f"{n:42}{np.mean(x)-np.mean(b):14.2f}{sum(i>0 for i in x):9}{np.mean(y)-np.mean(b2):14.2f}{sum(i>0 for i in y):9}")
    comb=dict(fixed_add=5,rate_add=.0106,vat='service',extra=26-8.2,cap=.08*7/12,ng=.01)
    print('all modest ones together (5 cards posted):',[round(run(p,**comb),1) for p in pg])
    comb=dict(fixed_add=5,rate_add=.0106,vat='service',cap=.08*7/12,ng=.01)
    print('same, 20 cards posted:',[round(run(p,**comb),1) for p in pg], 'at share 1:',[round(run(p,sh=1,**comb),1) for p in pg])
    print('gear two at low',[ (nm(p),round(run(p,price=p.product.low),2)) for p in pg if p.product.low>p.card.price])
    # drift of raw prices, 17 weeks
    fs=sorted(pathlib.Path('/home/user/audit/data/days').glob('*.parquet')); a,b=pd.read_parquet(fs[0]),pd.read_parquet(fs[-1]); m=a.merge(b,on=['pid','fin']); m=m[(m.mkt_x>=20)&(m.mkt_y>0)]; r=np.log(m.mkt_y/m.mkt_x); r=r[abs(r)<1.4]; print('raw drift',fs[0].stem,fs[-1].stem,len(r),'median',round(r.median(),3),'sd',round(r.std(),3),'IQR',r.quantile([.1,.25,.75,.9]).round(3).tolist())
    # Monte Carlo
    rng=np.random.default_rng(7); N=200_000
    def mc(p,mean_sh,sd_sh,mu,batch=20,ship=0,label=''):
        g=p.card.graded; o=p.offer; c=costs(False)
        k_=mean_sh*(1-mean_sh)/sd_sh**2-1; sh=rng.beta(mean_sh*k_,(1-mean_sh)*k_,N)
        rate10=rng.beta(g.ten+1,g.total-g.ten+1,N); p10=rate10*sh; r9=g.nine/(g.total-g.ten); u=rng.random(N); t=u<p10; n=(~t)&(rng.random(N)<r9)
        months=5+rng.gamma(4,.5,N) # 5 months + mean 2 of extra wait and sale
        mk=rng.normal(mu,1,N)*0+ mu*months/12+rng.normal(0,.35,N)*np.sqrt(months/12)
        nine=V(p.card.nine.value) if p.card.nine and p.card.nine.is_sure and p.card.nine.value<=p.ten.value else (min(V(p.card.nine.value),V(p.card.price)) if p.card.nine else V(p.card.price)/2)
        v=np.where(t,V(p.ten.value),np.where(n,nine,V(p.card.price)/2))*np.exp(mk-0.35**2*months/24+rng.normal(-.005,.10,N))
        L=[(500,39.99),(1000,59.99),(1500,79.99),(2500,199),(5000,349),(10000,599),(1e9,999)]; fee=np.select([v<=l for l,_ in L],[x for _,x in L]); base=V(charge_for(p.card.price,has_bulk=False).amount)
        net=np.maximum(v*(1-f)-k-ship,0)-np.maximum(fee-base,0)-V(o.paid)
        q=np.percentile(net,[5,25,50,75,95]); return f"{label:10}{nm(p)[:30]:32} page avg {V(o.profit):7.2f} | MC mean {net.mean():7.2f} loss {np.mean(net<0):.0%} p5 {q[0]:8.2f} median {q[2]:8.2f} p95 {q[4]:8.2f}; ten cards: loss {np.mean(net[:N//10*10].reshape(-1,10).sum(1)<0):.0%}"
    for lab,ms,sd,mu in (('A .60±.15',.6,.15,0.),('B .45±.15',.45,.15,-.10)):
        for p in pg: print(mc(p,ms,sd,mu,label=lab))
    # list of all six bought x1..: portfolio
    # population as probability (/worth-grading): cards positive with share 1 but not 0.6 vs selling raw, using verdict rule return>=10%
    from gradeorsell.modules.grading.worth import judge as wj, Result
    n1=n6=0; ex=[]
    for p in P:
        if not p.ten.is_sure: continue
        c=costs(False); base=charge_for(p.card.price,has_bulk=False).amount; G=c.of(base).grading; net_raw=p.card.price*(1-D('.1325'))-D('.4')
        def res(pr): 
            if pr is None: return None
            u=max(D(0),charge_for(pr.value,has_bulk=False).amount-base); return Result(pr.value*(1-D('.1325'))-D('.4')-G-u-net_raw,pr.is_sure)
        w=wj(res(p.ten),res(p.card.nine),net_raw,G,p.card.graded)
        gr=p.card.graded; g6=replace(gr,ten=round(gr.ten*.6),nine=round((gr.total-round(gr.ten*.6))*(gr.nine/(gr.total-gr.ten) if gr.total>gr.ten else 1)))
        w6=wj(res(p.ten),res(p.card.nine),net_raw,G,g6)
        a=w.verdict in('safe','likely'); b=w6.verdict in('safe','likely'); n1+=a; n6+=b
        if a and not b: ex.append((nm(p),w.verdict,round(V(w.average),2),round(V(w6.average),2)))
    print('worth-grading rule on known cards: recommended at PSA share',n1,'; at 60%',n6); print(*sorted(ex,key=lambda x:-x[2])[:6],sep='\n')
