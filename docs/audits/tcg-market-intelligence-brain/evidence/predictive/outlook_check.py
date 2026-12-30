"""The published ranges and the implied point forecast, judged by market, horizon and quarter of the signal."""
from decimal import Decimal
from common import *
from gradeorsell.modules.intelligence.outlook import past_range, BANDS
KEY = {3: ('pokemon', 'en'), 68: ('one-piece', 'en'), 85: ('pokemon', 'ja')}
r = load(); ALL = r[['cat', 't', 'k']]; r = r[r.paid.notna() & r.offered & ~r.jumped & (r.now <= 250)].copy()
r['band'] = np.select([r.score >= 90, r.score >= 80, r.score >= 50], [90, 80, 50], 0); r['half'] = np.where(r.day < HALF, 1, 2)
for h in H: r[f'g{h}'] = exits(r, h, 'drop')/r.paid-1
print('== O1 the published table against my own min of both halves; cells of 36 where |difference| > 0.03, and which rule fits')
for h in (13, 26, 52):
    for c in MK:
        q = r[(r['cat'] == c) & r[f'g{h}'].notna()]; Q = q.groupby(['half', 'band'])[f'g{h}'].quantile([.1, .5, .9]).unstack()
        for b in BANDS:
            p = past_range(KEY[c], h, b); p = np.array([float(p.low), float(p.middle), float(p.high)]); m = np.minimum(Q.loc[(1, b)], Q.loc[(2, b)]).to_numpy(); A = q[q.band == b][f'g{h}'].quantile([.1, .5, .9]).to_numpy()
            print(h, MK[c], b, 'published', p, 'min of halves', m.round(2), 'both together', A.round(2), '<-- differs' if (abs(p-m) > .03).any() else '')
def pub(q, h): 
    a = np.array([[float(getattr(past_range(KEY[c], h, b), n)) for n in ('low', 'middle', 'high')] for c, b in zip(q['cat'], q.band)]); return a[:, 0], a[:, 1], a[:, 2]
def walk(h):
    """Bands from outcomes known on the day of the signal only: quantiles of all earlier weeks. Min 13 weeks of outcomes."""
    out = {}; 
    for (c, b), q in r[r[f'g{h}'].notna()].groupby(['cat', 'band']):
        for t in range(13+13+1+h, 151):
            z = q[q.t+1+h <= t][f'g{h}']
            if len(z) >= 200: out[c, b, t] = z.quantile([.1, .5, .9]).to_numpy()
    k = list(zip(r['cat'], r.band, r.t)); nan = np.full(3, np.nan); return np.array([out.get(i, nan) for i in k])
print('\n== O2 published 80% range: share below / inside / above, median outcome against shown median, by quarter of the signal, all bands and 80+')
for h in (13, 26, 52):
    r['lo'], r['mi'], r['hi'] = pub(r, h); g = r[f'g{h}']
    for c in MK:
        q = r[(r['cat'] == c) & g.notna()].assign(g=g, qtr=lambda d: d.day.dt.to_period('Q').astype(str))
        f = lambda x: pd.Series({'n': len(x), 'below': (x.g < x.lo).mean(), 'inside': ((x.g >= x.lo) & (x.g <= x.hi)).mean(), 'above': (x.g > x.hi).mean(), 'median': x.g.median(), 'shown': x.mi.median()})
        a = q.groupby('qtr').apply(f); b = q[q.score >= 80].groupby('qtr').apply(f); a.loc['all'] = f(q); b.loc['all'] = f(q[q.score >= 80])
        a.loc['weeks sd'] = q.groupby('day').apply(f).std(); print(h, MK[c], '\n', a.join(b, rsuffix=' 80+').round(2).to_string())
print('\n== O3 the most recent signals with a known outcome')
for h in (13, 26):
    for c in MK:
        q = r[(r['cat'] == c) & (r.score >= 80) & (r.t+1+h <= 150)]; m = q.groupby('day')[f'g{h}'].agg(['median', 'size']).tail(6)
        lo, mi, hi = pub(q.tail(1), h); allm = q.groupby('day')[f'g{h}'].median(); print(h, MK[c], 'shown (80) lo/mid', past_range(KEY[c], h, 80).low, past_range(KEY[c], h, 80).middle, {str(d.date()): (round(x['median'], 2), int(x['size'])) for d, x in m.iterrows()}, f'| weeks with median below the shown lowest tenth: {(allm < float(past_range(KEY[c], h, 80).low)).mean():.0%}; range of weekly medians {allm.min():+.2f}..{allm.max():+.2f}')
idx = {}
print('\nEqually weighted index of all cards of $20-2,000 from sets a year old, offered or not (cards leave the ranking while offers run ahead of the market price, so an index of ranked cards alone misses the rises), mean change over the 13 weeks to the end of each quarter')
P = pd.DataFrame(np.load(C/'panel.npz')['mkt'].astype(float)).ffill(limit=2).to_numpy(); dP = np.diff(np.log(P), axis=0, prepend=np.nan)
meta = pd.read_parquet(C/'meta.parquet'); born = pd.to_datetime(meta.released); START = pd.Timestamp('2024-02-13')
for c in MK:
    def e(t): return ((meta['cat'] == c) & (born <= START+pd.Timedelta(weeks=t-52))).to_numpy() & (P[t] >= 20) & (P[t] <= 2000)
    s = pd.Series({t+1: np.nanmean(np.clip(dP[t+1][e(t)], -1, 1)) for t in range(13, 150)}); idx[c] = s.cumsum()
    print(MK[c], {str(pd.Timestamp('2024-02-13')+pd.Timedelta(weeks=t))[:10]: round(float(np.exp(idx[c][t]-idx[c][t-13])-1), 2) for t in range(150, 27, -13) if t-13 in idx[c]})
print('\n== O4 walk-forward: ranges built from known outcomes only, against the published (hindsight) ones; point forecasts')
rnd = np.random.default_rng(3); rows = []
for h in H:
    W = walk(h); g = r[f'g{h}'] ; y = np.log1p(g)
    F = pd.DataFrame(index=r.index); lb = np.log(r.paid)
    F['no change'] = 0.; F['moving average'] = np.log(r.ma13)-lb
    F['momentum'] = (r.mom13.fillna(0)/13*h).clip(-1.5, 1.5)
    mkt = {(c, t): idx[c][t]-idx[c][t-13] for c in MK for t in range(28, 151) if t-13 in idx[c] and t in idx[c]}; F['market index'] = [mkt.get(k, np.nan)/13*h for k in zip(r['cat'], r.t)]
    known = {c: r[(r['cat'] == c) & y.notna()][['t']].assign(y=y).sort_values('t') for c in MK}; F['random card'] = np.nan
    for (c, t), x in r.groupby(['cat', 't']):
        k = known[c]; n = np.searchsorted(k.t.to_numpy(), t-1-h, side='right')
        if n >= 200: F.loc[x.index, 'random card'] = rnd.choice(k.y.to_numpy()[:n], len(x))
    F['app band, walk-forward'] = np.log1p(W[:, 1])
    if h in (13, 26, 52): lo, mi, hi = pub(r, h); F['app band, published'] = np.log1p(mi)
    ok = y.notna() & F.notna().all(axis=1)
    for c in MK:
        i = ok & (r['cat'] == c); wk = r.t[i].nunique()
        if wk < 4: print(h, MK[c], 'too few weeks', wk); continue
        for n in F:
            e = F[n][i]-y[i]; a, p = np.exp(y[i]), np.exp(F[n][i]); mv = y[i].abs() > .02
            z = pd.DataFrame({'f': F[n][i]+rnd.normal(0, 1e-9, i.sum()), 'y': y[i], 't': r.t[i]}); ic = z.groupby('t').apply(lambda v: v.f.rank().corr(v.y.rank())).mean() if n != 'no change' else np.nan
            d = {'h': h, 'market': MK[c], 'method': n, 'weeks': wk, 'MAE log': e.abs().mean(), 'RMSE log': np.sqrt((e**2).mean()), 'median APE': (abs(p-a)/a).median(), 'sMAPE': (2*abs(p-a)/(p+a)).mean(), 'direction': (np.sign(F[n][i])[mv] == np.sign(y[i])[mv]).mean() if n != 'no change' else np.nan, 'rank corr': ic, 'bias': e.mean()}
            if n.startswith('app'):
                L, U = (W[:, 0], W[:, 2]) if 'walk' in n else (lo, hi); M_ = W[:, 1] if 'walk' in n else mi; o = g[i].to_numpy(); j = i.to_numpy()
                b = [(o < v[j]).mean() for v in (L, M_, U)]; d |= {'cover80': b[2]-b[0], 'below q10/q50/q90': '/'.join(f'{v:.2f}' for v in b), 'calib err': np.mean(np.abs(np.array(b)-[.1, .5, .9]))}
            rows.append(d)
R = pd.DataFrame(rows); print(R.set_index(['h', 'market', 'method']).round(3).to_string(na_rep='-'))
R['rel'] = R['MAE log']/R.groupby(['h', 'market'])['MAE log'].transform('first'); print('\nMAE over that of no change\n', R.pivot(index=['h', 'market'], columns='method', values='rel').round(3).to_string())
print('\n== O5 leak in "the first half\'s range held x% of the second": share of first-half signals whose outcome lies after 2025-07-01')
for h in (13, 26, 52): q = r[(r.half == 1) & (r.t >= 26) & r[f'g{h}'].notna()]; print(h, f"{(q.day+pd.Timedelta(weeks=1+h) >= HALF).mean():.0%}")
