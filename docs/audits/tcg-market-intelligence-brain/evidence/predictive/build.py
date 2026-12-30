"""Own panel and weekly scores. Writes cache/rows.parquet: one line per ranked card and week, with its outcomes.
Only signals.rank (the audited code) is taken from the application. Nothing is filled: a price is this week's or absent."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from decimal import Decimal
from pathlib import Path
import numpy as np, pandas as pd
from gradeorsell.modules.intelligence.signals import PARTS, Listing, rank
D = Path('/home/user/audit/data'); C = Path(__file__).parent/'cache'
H = (1, 4, 13, 26, 52); FIRST = 13

def cards():
    out = []
    for cat in (3, 68, 85):
        L = json.loads((D/'lists'/f'{cat}.json').read_text()); g = {x['groupId']: x for x in L['groups']}
        for p in L['products']:
            e = {d['name']: d['value'] for d in p.get('extendedData', [])}
            if e.get('Number') or e.get('Rarity'):
                q = g[p['groupId']]
                out.append((p['productId'], p['name'], q['name'], q['publishedOn'][:10], e.get('Rarity', '')))
    return pd.DataFrame(out, columns=['pid', 'name', 'set', 'released', 'rarity']).drop_duplicates('pid').set_index('pid')

def score(task):
    day, cat, f = task
    d = lambda v: None if not v > 0 else Decimal(str(round(float(v), 2)))
    L = [Listing(r.k, r.name, r.set, r.rarity, r.fin, d(r.p), d(r.l), pd.Timestamp(r.released).date(), d(r.m), d(r.q))
         for r in f.itertuples(index=False)]
    return pd.DataFrame([dict(k=s.key, score=s.score, whom=s.character, jumped=s.jumped, unknown=len(s.unknown), **s.parts)
                         for s in rank(L, day.date())]).assign(day=day, cat=cat)

def main():
    files = sorted((D/'days').glob('*.parquet')); fr = [pd.read_parquet(f).assign(w=i) for i, f in enumerate(files)]
    days = pd.DatetimeIndex([pd.Timestamp(f.stem) for f in files]); assert (np.diff(days) == np.timedelta64(7, 'D')).all()
    x = pd.concat(fr); info = cards(); x = x[x.pid.isin(info.index)]
    x = x.assign(top=x.groupby(['pid', 'fin']).mkt.transform('max')); x = x[x.top >= 5]
    x['k'] = x.groupby(['pid', 'fin']).ngroup(); n = x.k.max()+1; T = len(days)
    A = {c: np.full((T, n), np.nan) for c in ('mkt', 'low', 'mid')}
    for c in A: A[c][x.w, x.k] = x[c].where(x[c] > 0)
    meta = x.drop_duplicates('k').set_index('k')[['pid', 'fin', 'cat']].sort_index().join(info, on='pid')
    meta['seen'] = x.groupby('k').w.min()              # first week with a line in the archive
    M, L, Q = A['mkt'], A['low'], A['mid']
    last = pd.DataFrame(M).ffill().to_numpy()           # last known price, however old
    ff2 = pd.DataFrame(M).ffill(limit=2).to_numpy()
    tasks = []
    for t in range(FIRST, T):
        f = meta.assign(p=M[t], l=L[t], m=ff2[t-4], q=ff2[t-13]); f = f[f.p >= 5].reset_index()
        tasks += [(days[t], c, g) for c, g in f.groupby('cat')]
    with ProcessPoolExecutor(3) as pool: r = pd.concat(pool.map(score, tasks), ignore_index=True)
    r = r.join(meta[['pid', 'name', 'set', 'released', 'rarity', 'fin', 'seen']], on='k')
    t, k = days.get_indexer(r.day), r.k.to_numpy(); r['t'] = t
    def at(a, s):
        o = np.full(len(r), np.nan); i = t+s; ok = (i >= 0) & (i < T); o[ok] = a[i[ok], k[ok]]; return o
    r['now'], r['now_low'] = at(M, 0), at(L, 0)
    r['e_mkt'], r['e_low'], r['e_mid'] = at(M, 1), at(L, 1), at(Q, 1)
    for b in (1, 4, 13, 26, 52): r[f'back{b}'] = at(ff2, -b)
    r['ma13'] = at(pd.DataFrame(M).rolling(13, min_periods=6).mean().to_numpy(), 0)
    for h in H:
        r[f'x{h}'], r[f'l{h}'], r[f'last{h}'] = at(M, 1+h), at(L, 1+h), at(last, 1+h)
        r[f'due{h}'] = t+1+h < T
    r['offered'] = r.e_low <= 1.1*np.fmin(r.e_mkt, 1.1*r.now)    # same rule as the team's
    r['paid'] = np.fmax(r.e_mkt, r.e_low)
    s = r['set'].str; rar = r.rarity.fillna('')
    r['odd'] = r.name.str.contains('DON!!') | rar.str.contains('DON') | s.contains('Promo|World Champ|Championship|Placement|League') | rar.str.contains('Promo')
    r['hidden_new'] = (r.seen > 0) & (r.t-r.seen < 52)           # called a year old, but first priced less than a year ago
    r.to_parquet(C/'rows.parquet'); np.savez_compressed(C/'panel.npz', mkt=M.astype('f4'), low=L.astype('f4')); meta.to_parquet(C/'meta.parquet')
    print(len(r), r.k.nunique(), days[FIRST], days[-1]); print(r.groupby('cat')[['odd', 'hidden_new', 'jumped', 'offered']].mean().round(3))
if __name__ == '__main__': main()
