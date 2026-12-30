"""Basket turnover and noise, missing data, crash, one market falling, spikes, own-price error."""
import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
from decimal import Decimal as D
from gradeorsell.modules.buying.rules import Terms; from gradeorsell.modules.grading.economics import Costs
from gradeorsell.modules.intelligence.appraisal import appraise; from gradeorsell.modules.intelligence.basket import *
T=Terms(shipping=D(5),tax_rate=D('0.18'),tax_from=D(75)); CO=Costs(grading=D(0),selling_rate=D('0.1325'),selling_fixed=D('0.4'))
rng=np.random.default_rng(1)
def basket(r,weeks=52,risk='balanced',budget=500):
    pr=PROFILES[risk]; e=r[(~r.jumped)&(r.price.clip(lower=r.low)<=250)&(r.score>=pr.least_score)]
    cs=[]
    for x in e.itertuples():
        a=appraise(D(str(round(max(x.price,x.low),2))),x.score,tuple(x.mk.rsplit(' ',1)) if 1 else 0,weeks,CO,T); cs.append(Candidate(x.id,x.score,a.cost,a.net,x.whom,x.set,x.mk,4-x.unknown))
    return choose([k for k in cs if is_worth(k,pr)],D(budget),pr)
d=pd.read_pickle('/home/user/audit/lab/quant/market.pkl'); base=score(d); b0=basket(base); K0={c.key for c in b0.cards}
print('base basket',[(base.set_index('id').price[c.key],round(c.score,1)) for c in b0.cards],b0.net)
print('## what decides the basket'); e=base[(~base.jumped)&(base.price<=250)&(base.score>=80)&(base.unknown<=1)&(base.mk!='pokemon ja')]
print('buyable >=80:',len(e),'priced 50-70:',e.price.between(50,70).sum(),'| of basket cards in 50-70:',sum(50<=base.set_index('id').price[c.key]<=70 for c in b0.cards),'/',len(b0.cards))
sn=0.09
def noisy(x,s=sn):
    y=x.copy(); y['low']=y.low*np.exp(s*rng.standard_t(4,len(y))/2**.5); return y
v=[]
for _ in range(25): v.append(len(K0&{c.key for c in basket(score(noisy(d))).cards})/len(K0))
print('basket cards that stay under offer noise 9%:',np.mean(v).round(2),'p10',np.percentile(v,10))
S=pd.read_pickle('/home/user/audit/lab/quant/scores.pkl'); L=S.t.max(); B={t:{c.key for c in basket(S[S.t==t]).cards} for t in range(L-26,L+1)}
for lag in(1,4,13): print('basket kept after',lag,'weeks',np.mean([len(B[t]&B[t-lag])/len(B[t-lag]) for t in B if t-lag in B]).round(2))
print('## missing data')
b80={i for i in e.id}
for name,f in {
 'quarter price missing, 30% at random':lambda y:y.assign(quarter=y.quarter.where(rng.random(len(y))>.3)),
 'quarter price missing for all':lambda y:y.assign(quarter=np.nan),
 'month price missing for all':lambda y:y.assign(month=np.nan),
 'offer missing, 30% at random':lambda y:y.assign(low=y.low.where(rng.random(len(y))>.3)),
 '30% of the cards missing':lambda y:y[rng.random(len(y))>.3]}.items():
    y=f(d.copy()); r=score(y); g=r[(~r.jumped)&(r.price<=250)&(r.score>=80)&(r.unknown<=1)]; m=base.set_index('id').score; x=r.set_index('id').score; m=m.reindex(x.index)
    k=basket(r); print(f'{name}: ranked {len(r)}, buyable now {len(g)}, jumped {int(r.jumped.sum())}, rank corr {x.corr(m,"spearman"):.3f}, of the old 80 band still in {np.isin(list(b80&set(x.index)),g.id).mean():.2f}; basket {len(k.cards)} cards, kept {len(K0&{c.key for c in k.cards})}/{len(K0)}')
print('## shocks (prices and offers together, history unchanged)')
def rep(name,y):
    r=score(y); k=basket(r); x=r.set_index('id').score; m=base.set_index('id').score; j=x.index.intersection(m.index)
    g=r[(~r.jumped)&(r.price<=250)&(r.score>=80)&(r.unknown<=1)]
    print(f'{name}: ranked {len(r)}; score corr {x[j].corr(m[j],"spearman"):.3f}; max |d score| of cards ranked in both {abs(x[j]-m[j]).max():.1f}; buyable by market {g.mk.value_counts().to_dict()}; basket {len(k.cards)} cards cost {k.cost:.0f} usual {k.net.middle:.0f} = {k.net.middle/max(k.cost,1):.2f} of cost, low {k.net.low/max(k.cost,1):.2f}; markets {pd.Series([c.market for c in k.cards]).value_counts().to_dict()}; month median {(r.price/r.month-1).median():.2f}')
sh=lambda y,f,mask=None:y.assign(price=np.where(mask if mask is not None else True,(y.price*f).round(2),y.price),low=np.where(mask if mask is not None else True,(y.low*f).round(2),y.low))
rep('today',d); rep('all -50%',sh(d,.5)); rep('all -20%',sh(d,.8)); rep('all +20%',sh(d,1.2)); rep('all x5',sh(d,5)); rep('One Piece -50%',sh(d,.5,d.game=='one-piece')); rep('English Pokemon -50%',sh(d,.5,(d.mk=='pokemon en')))
z=d.assign(month=d.month*2,quarter=d.quarter*2,week=d.week*2); rep('fell to today from twice as much (-50% with the same prices left)',z)
print('## the same card after a change of its own price only (price and offer move together), EN cards with score 60-80')
x=d[d.mk=='pokemon en']; r=base[base.mk=='pokemon en']; ids=r[(r.score.between(50,95))&(~r.jumped)&r.price.between(30,200)].id.sample(40,random_state=2)
for f in (.4,.6,.8,.9,1.1,1.24,1.6,3):
    o=[]
    for i in ids: y=sh(x,f,x.id==i); q=combine(raw_parts(y)).set_index('id'); o.append((q.score.get(i,np.nan)-r.set_index('id').score[i],bool(q.jumped.get(i,False))))
    o=np.array(o,float); print(f'x{f}: median d score {np.nanmedian(o[:,0]):+.1f}, up in {np.mean(o[:,0]>0):.2f}, marked jumped {o[:,1].mean():.2f}, still ranked {np.isfinite(o[:,0]).mean():.2f}')
print('price alone moves, offer stays'); 
for f in (.9,1.1,1.24):
    o=[]
    for i in ids: y=x.assign(price=np.where(x.id==i,x.price*f,x.price)); q=combine(raw_parts(y)).set_index('id'); o.append(q.score.get(i,np.nan)-r.set_index('id').score[i])
    print(f'x{f}: median d score {np.nanmedian(o):+.1f}')
