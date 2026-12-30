import warnings; from pathlib import Path
import numpy as np, pandas as pd
warnings.simplefilter('ignore'); pd.set_option('display.width', 250, 'display.max_columns', 40, 'display.max_rows', 500)
C = Path(__file__).parent/'cache'; H = (1, 4, 13, 26, 52); MK = {3: 'PKM en', 68: 'OP en', 85: 'PKM ja'}
HALF = pd.Timestamp('2025-07-01'); rng = np.random.default_rng(11)
STRATS = ['random', 'breadth', 'breadth_tie_score', 'offers', 'character', 'comparables', 'mom4', 'mom13', 'asked_for', 'score']

def load():
    r = pd.read_parquet(C/'rows.parquet').reset_index(drop=True); M = np.load(C/'panel.npz')['mkt'].astype(float)
    L = pd.DataFrame(np.log(M)).ffill(limit=2); d = L.diff(); k, t = r.k.to_numpy(), r.t.to_numpy()
    g = lambda a: a.to_numpy()[t, k]
    still = g((d.abs() < 1e-6).where(d.notna()).rolling(13, min_periods=10).mean())
    fall, unrest = g(L-L.rolling(52, min_periods=20).max()), g(d.rolling(13, min_periods=10).std())
    grp = [r.day, r.cat]; pl = lambda v: pd.Series(v, index=r.index).groupby(grp).rank(pct=True).fillna(.5)*100
    for n in (4, 13): r[f'mom{n}'] = np.log(r.now/r[f'back{n}'])
    m = {n: pl(np.log(r.now/r[f'back{n}'])) for n in (1, 4, 13, 26)}
    base = (.2*(.35*m[1]+.3*m[4]+.2*m[13]+.15*m[26])+.15*r.comparables+.1*(100-pl(still))+.1*r.offers+.1*r.character+.05*pl(fall))/.7
    r['asked_for'] = (50+(1-pd.Series(still).fillna(1))*(base-50)-(pl(unrest)-80).clip(0, 20)*.75).clip(0, 100)
    r['random'] = rng.random(len(r)); r['breadth_tie_score'] = r.breadth+r.score/1e4
    r['tie'] = rng.random(len(r))
    return r

def landed(p, tax=True, ship=5.):
    o = p+ship; return np.where(tax & (o > 75), o*1.18, o)
def proceeds(p, post=0.): return p*(1-.1325)-.40-post

def exits(r, h, how='last'):
    """Sale at the market price of week 1+h. Missing there: 'drop', 'last' known price, or 'zero'."""
    x = r[f'x{h}'].where(r[f'due{h}'])
    if how == 'last': x = x.fillna(r[f'last{h}'].where(r[f'due{h}']))
    if how == 'zero': x = x.fillna(0.).where(r[f'due{h}'])
    return x

def ten(r, by, n=10):
    """Per day and market the n highest; one of a character, three of a set. Chosen without looking at the exit."""
    s = r[['day', 'cat', by, 'tie', 'whom', 'set']].dropna(subset=[by]).sort_values(['day', 'cat', by, 'tie'], ascending=[True, True, False, False])
    s = s[~s.duplicated(['day', 'cat', 'whom'])]; s = s[s.groupby(['day', 'cat', 'set']).cumcount() < 3]
    return s[s.groupby(['day', 'cat']).cumcount() < n].index

def boot(v, block, n=4000, q=(5, 95)):
    v = np.asarray(v, float); T = len(v)
    if T < 4*block: return np.nan, np.nan           # circular blocks; none when fewer than four fit
    s = rng.integers(0, T, (n, -(-T//block))); i = (s[..., None]+np.arange(block)).reshape(n, -1)[:, :T] % T
    return tuple(np.percentile(v[i].mean(1), q))
def indep(T, h): return round((T+h-1)/h, 1) if T else 0       # periods that do not overlap
_T = {1: 6.31, 2: 2.92, 3: 2.35, 4: 2.13, 5: 2.02, 6: 1.94, 7: 1.89, 8: 1.86, 9: 1.83, 10: 1.81}
def tci(v, h):
    """90% t interval from every h-th week only, middle over the h possible starts: windows do not overlap."""
    v = np.asarray(v, float); w = []
    for o in range(h):
        u = v[o::h]; n = len(u)
        if n >= 3: w.append(_T.get(n-1, 1.66 if n > 60 else 1.70)*u.std(ddof=1)/np.sqrt(n))
    return (v.mean()-np.median(w), v.mean()+np.median(w)) if w else (np.nan, np.nan)
def both(v, h):
    a, b = tci(v, h), boot(v, h+1); f = lambda x: '   none   ' if np.isnan(x[0]) else f'{x[0]:+.3f}..{x[1]:+.3f}'
    return f(a), f(b)
