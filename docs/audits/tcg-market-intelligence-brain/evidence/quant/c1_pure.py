"""Cost and success of attacks over all cards, pure (independent score)."""
import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from common import *
d=pd.read_pickle('/home/user/audit/lab/quant/market.pkl'); Q=score(d)
FEE=lambda v:.1325*v+.4
for mk in('pokemon en','one-piece en','pokemon ja'):
    r=Q[Q.mk==mk].reset_index(drop=True); a=d[d.mk==mk]; n=len(r); ms=np.sort(r.mean_.to_numpy()); O=np.sort(r.offers_raw); CH=np.sort(r.ochg.dropna()); CO=np.sort(r.cheap.dropna()); BR_=np.sort(r.breadth_n)
    pc=lambda S,v:(np.searchsorted(S,v,'left')+np.searchsorted(S,v,'right')+1)/2/len(S)*100
    tot=lambda m:np.minimum(100,pc(ms,m)); m0=r.mean_
    buy=(~r.jumped)&(r.price.clip(lower=r.low)<=250)&(r.unknown<=1); out=buy&(r.score<80); 
    s10=r[buy].score.nlargest(10).min()
    def line(name,new,cost=None,sel=out):
        s=new[sel]; c='' if cost is None else f" median cost of those ${np.nanmedian(cost[sel][s>=80]):.0f}, cheapest tenth ${np.nanpercentile(cost[sel][s>=80],10):.0f}" if (s>=80).any() else ''
        print(f'  {name}: of {sel.sum()} below 80 -> 80+ {100*(s>=80).mean():.1f}%, 90+ {100*(s>=90).mean():.1f}%, top 10 {100*(s>=s10).mean():.2f}%, median rise {np.median(s-r.score[sel]):.1f};{c}')
    print('##',mk,'n',n,'buyable below 80:',out.sum())
    for f in(.9,.99,1.05,1.099):
        lo=np.maximum(np.log(f),r.offers_raw); line(f'A1 cheapest offer raised to {f} of the price',tot(m0+(pc(O,lo)-r.offers)/4),(r.low+5))
    gap=(r.price-FEE(r.price)-r.low-5)[out]; print('   of these, buying one copy at the lowest offer and selling at the market price pays by itself:',round((gap>0).mean(),2),'net cost of one copy, median',round(-gap.median(),2))
    # A2: one sibling, market price x k. cheapest sibling >=5 (character) / >=10 (premium)
    g=a[a.price>=5].sort_values('price').groupby('whom'); 
    st=a[(a.price>=5)&((TODAY-a.rel).dt.days>=60)]; c10=st[st.price>=10]; cnt=c10.whom.value_counts()
    cheap=c10.sort_values('price').drop_duplicates('whom').set_index('whom').price
    m=r.others.where(r.others>=3); k10=(r.whom.map(cnt)-1); sib=r.whom.map(cheap).where(r.id.ne(''),np.nan); sib=sib.where(sib<r.price)
    for k in(1.5,2,3,5):
        dch=(np.log(k)/m); nch=np.where(m.notna(),pc(CH,(r.ochg+dch).fillna(0)),r.character); nco=np.where(r.cheap.notna(),pc(CO,(r.cheap+np.log(k)/(k10+3)).fillna(0)),r.comparables)
        new=np.where(sib.notna(),tot(m0+(nch-r.character)/4+(nco-r.comparables)/4),r.score); line(f'A2 one sale moves the cheapest sibling (from $10) x{k}',pd.Series(new),FEE(sib*k)+0*sib)
    # A3 all siblings +24% / +100%
    tots=st.groupby('whom').price.sum()
    for k in(1.24,2):
        nch=np.where(m.notna(),pc(CH,(r.ochg+np.log(k)).fillna(0)),r.character); nco=np.where(r.cheap.notna(),pc(CO,(r.cheap+np.log(k)*k10/(k10+3)).fillna(0)),r.comparables)
        cost=.1325*k*(r.whom.map(tots)-r.price)+.4*r.others; line(f'A3 all siblings x{k}',pd.Series(tot(m0+(nch-r.character)/4+(nco-r.comparables)/4)),cost)
    # A5 breadth: siblings between 7 and 10 lifted above 10
    near=st[st.price.between(7,9.999)].groupby('whom').price.agg(['size','sum']); j=r.whom.map(near['size']).fillna(0)
    line('A5 every sibling at $7-10 lifted to $10.01',pd.Series(tot(m0+(pc(BR_,r.breadth_n+j)-r.breadth)/4)),pd.Series(.1325*10.01*j+.4*j))
    u=r.groupby('whom').breadth_n.first(); print('   breadth: one more card is worth (points of the part) at breadth 1,3,10,30:',[round(float(pc(BR_,q+1)-pc(BR_,q)),1) for q in(1,3,10,30)])
    # A6 sabotage: a listing at $0.01
    ins=buy&(r.score>=80); s=tot(m0+(pc(O,-20)-r.offers)/4)[ins]; print(f'  A6 one listing at $0.01: of {ins.sum()} buyable from 80, {100*(s<80).mean():.0f}% fall out, median fall {np.median(r.score[ins]-s):.0f}')
    t=r[ins]; print('  economics: buyable 80+ with comparables part <40:',(t.comparables<40).sum(),'<20:',(t.comparables<20).sum(),'both offers and comparables <50:',((t.comparables<50)&(t.offers<50)).sum(),'of',len(t),'| breadth part >=90 with an average of the others <50:',((t.breadth>=90)&(t[['offers','character','comparables']].mean(axis=1)<50)).sum())
    print('  others needed for 80 with breadth 100:',round((r[r.score>=80].mean_.min()*4-100)/3,1),' with breadth 0:',round(r[r.score>=80].mean_.min()*4/3,1))
# A8 real prices that moved more than fourfold in 13 weeks among the cards that are followed
w=d[((TODAY-d.rel).dt.days>=60)&d.quarter.notna()]; q=(w.price/w.quarter); bad=w[(q>=4)|(q<=.25)]
print('## followed cards whose price is 4x or a quarter of 13 weeks ago:',len(bad),bad.mk.value_counts().to_dict(),'>=10x:',(q>=10).sum())
print(bad.assign(q=q).sort_values('q',ascending=False)[['name','set','quarter','price','low','q']].head(6).to_string())
y=d.copy(); y.loc[y.id.isin(bad.id),'quarter']=np.nan; c=score(y).set_index('id'); b=Q.set_index('id'); aff=set(bad.whom); f=b[b.whom.isin(aff)]
print('ranked cards that share a character with one of them:',len(f),'score change without these: median',(c.score.reindex(f.index)-f.score).abs().median().round(1),'max',(c.score.reindex(f.index)-f.score).abs().max().round(1),'; 80 band changes',((c.score.reindex(b.index)>=80)!=(b.score>=80)).sum())
med=d[((TODAY-d.rel).dt.days>=60)].assign(l=lambda t:np.log(t.price/t.quarter)); 
