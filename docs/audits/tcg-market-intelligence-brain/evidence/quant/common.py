"""Independent re-implementation of the market score (numpy/pandas). Does not import signals.py."""
import re, numpy as np, pandas as pd, psycopg
from datetime import date
TODAY=pd.Timestamp('2026-12-30'); DAY=pd.Timestamp('2026-12-29')
P=['offers','breadth','character','comparables']
def conn(db='gos_lab'): return psycopg.connect(f'postgresql://gos_owner:owner@localhost:5432/{db}')
BR=re.compile(r'\([^()]*\)|\[[^\[\]]*\]')
KIND={'ex','EX','GX','V','VMAX','VSTAR','LV.X','BREAK','Radiant','Shining','Dark','Light','Mega','M','Alolan','Galarian','Hisuian','Paldean','Star'}
def who(n):
    n=BR.sub('',n); n=re.sub(r'\s-\s*\S*\d\S*','',n)
    n=n.replace('Tag Team',' ')
    # a kind word stands alone, i.e. no word char or hyphen at its sides (it may touch punctuation such as &)
    out=re.split(r'([^\w.\-]+)',n)
    out=['' if w in KIND else w for w in out]
    s=' '.join(''.join(out).split())
    return s.strip(' -&').casefold()
def ver(n):
    f=[x.strip('()[] ') for x in BR.findall(n)]; f=[x for x in f if not x.isdigit()]
    return f[-1].casefold() if f else ''
def pct(v):
    v=pd.Series(v,dtype=float); return (v.rank(method='average')/v.notna().sum()*100)
def load(db='gos_lab',day='2026-12-30 12:00+00'):
    q="""select p.id::text id,external_id,game_slug game,language lang,set_name as set,name,number,rarity,finish,amount::float price,low::float low,
      released_on rel,%s from price_products p where kind='card' and provider='tcgcsv' and amount>=5 and released_on is not null"""
    ago=lambda d:f"(select nullif(amount,0)::float from price_snapshots s where s.product_id=p.id and observed_at<='{day}'::timestamptz-interval '{d} days' order by observed_at desc limit 1)"
    q%=f"{ago(7)} as week,{ago(30)} as month,{ago(91)} as quarter"
    with conn(db) as c:
        cur=c.execute(q); d=pd.DataFrame(cur.fetchall(),columns=[x.name for x in cur.description])
    d['rel']=pd.to_datetime(d.rel); d['mk']=d.game+' '+d.lang
    d['whom']=d.name.map(who); d['ver']=d.name.map(ver); return d
def raw_parts(d,today=TODAY):
    """One market. Returns the ranked cards with raw measures."""
    d=d[(d.price>=5)&d.rel.notna()&((today-d.rel).dt.days>=60)].copy()
    d['lp']=np.log(d.price); d['chg']=d.lp-np.log(d.quarter)
    g=d.groupby('whom').chg; n=g.transform('count'); s=g.transform('sum')
    k=n-d.chg.notna()
    d['others']=k; d['ochg']=(s-d.chg.fillna(0))/k.where(k>0); d['ochg']=d.ochg.where(k>=3)
    c=d[d.price>=10].copy()
    c['breadth_n']=c.groupby('whom').id.transform('count')
    kind=['rarity','finish','ver']
    a=c.groupby(['set',*kind]).lp; b=c.groupby(kind).lp
    an=a.transform('count'); near=an>=4
    c['mid_']=np.where(near,a.transform('median'),b.transform('median')); c['peers']=np.where(near,an,b.transform('count'))
    c['res']=c.lp-c.mid_
    g=c.groupby('whom').res; m=g.transform('count')-1; pr=((g.transform('sum')-c.res)/m.where(m>0)).fillna(0)
    c['fair']=c.mid_+pr*m/(m+3)
    c['cheap']=(c.fair-c.lp).where((c.peers>=4)|(m>=3))
    r=c[(c.price>=20)&(c.price<=2000)&((today-c.rel).dt.days>=365)&(c.low>0)&(c.low<=1.1*c.price+1e-9)].copy()
    r['offers_raw']=np.log(r.low/r.price)
    r['jumped']=r.price>r.month*1.25+1e-9
    return r
RAW=dict(offers='offers_raw',breadth='breadth_n',character='ochg',comparables='cheap')
def combine(r,w=(1,1,1,1),fill=50.):
    for p in P: r[p]=pct(r[RAW[p]].round(12)).fillna(fill)
    w=np.array(w,float); r['mean_']=(r[P].to_numpy()*w).sum(1)/w.sum()
    r['score']=pct(r.mean_.round(9)); r['unknown']=sum(r[RAW[p]].isna().astype(int) for p in P); return r
def score(d,today=TODAY,**k): return pd.concat([combine(raw_parts(x,today),**k) for _,x in d.groupby('mk')])
