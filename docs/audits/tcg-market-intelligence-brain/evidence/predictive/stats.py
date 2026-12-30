"""Does the score add to breadth, price, momentum and beta? Rank correlations, weekly regressions, calendar-time portfolios."""
from common import *
r = load(); r = r[r.paid.notna() & r.offered & ~r.jumped].copy()
rk = lambda a: a.rank(pct=True)
print('== S1 weekly rank correlation with the change paid -> exit: mean [90% t, non-overlapping], share of weeks > 0, periods')
sig = ['score', 'breadth', 'offers', 'comparables', 'character', 'mom4', 'mom13', 'asked_for']
for h in H:
    r['g'] = np.log(exits(r, h)/r.paid)
    for c in MK:
        q = r[(r['cat'] == c) & r.g.notna()]; o = {}; par = []
        for d, x in q.groupby('day'):
            z = x[sig+['g']].rank(); o[d] = z[sig].corrwith(z.g)
            # partial: score rank against outcome rank, holding breadth and log price ranks
            Y = np.column_stack([z.g, z.score]); X = np.column_stack([np.ones(len(z)), z.breadth, rk(x.now)*len(z)])
            e = Y-X@np.linalg.lstsq(X, Y, rcond=None)[0]; par.append(np.corrcoef(e.T)[0, 1])
        o = pd.DataFrame(o).T; o['score|breadth,price'] = par
        print(h, MK[c], f'n={indep(len(o), h)}', ' '.join(f'{s} {o[s].mean():+.2f}' for s in sig[1:]), '\n     ', ' ; '.join(f'{s} {o[s].mean():+.3f} [{both(o[s], h)[0]}] {np.mean(o[s] > 0):.0%}' for s in ('score', 'score|breadth,price')))
print('\n== S2 weekly regression of log change (cut 1%/99%) on z-scores of score, breadth, log price, mom13: mean slope, change in % per standard deviation')
for h in (4, 13, 26, 52):
    r['g'] = np.log(exits(r, h)/r.paid)
    for c in MK:
        B = []
        for d, x in r[(r['cat'] == c) & r.g.notna()].groupby('day'):
            X = pd.DataFrame({'score': x.score, 'breadth': np.log1p(x.breadth), 'price': np.log(x.now), 'mom13': x.mom13.fillna(0)}); X = (X-X.mean())/X.std()
            if X.isna().any().any(): continue
            B.append(np.linalg.lstsq(np.column_stack([np.ones(len(X)), X]), x.g.clip(*x.g.quantile([.01, .99])), rcond=None)[0][1:])
        B = np.array(B); print(h, MK[c], ' '.join(f'{n} {B[:, i].mean()*100:+.1f} [{both(B[:, i]*100, h)[0]}]' for i, n in enumerate(['score', 'breadth', 'price', 'mom13'])))
print('\n== S3 calendar time: each week hold all cards bought in the last 26 weeks from band 80+; weekly log change against the index of all eligible; Newey-West 13 lags')
P = np.log(pd.DataFrame(np.load(C/'panel.npz')['mkt'].astype(float)).ffill(limit=2).to_numpy()); dP = np.diff(P, axis=0, prepend=np.nan); T = len(P)
def nw(y, X, L=13):
    X = np.column_stack([np.ones(len(y)), *X]); b = np.linalg.lstsq(X, y, rcond=None)[0]; e = y-X@b; u = X*e[:, None]; S = u.T@u
    for l in range(1, L+1): w = 1-l/(L+1); G = u[l:].T@u[:-l]; S += w*(G+G.T)
    I = np.linalg.inv(X.T@X); return b, b/np.sqrt(np.diag(I@S@I))
for c in MK:
    q = r[r['cat'] == c]; by = {n: {t: x.k.to_numpy() for t, x in m.groupby('t')} for n, m in {'top': q[q.score >= 80], 'bot': q[q.score < 20], 'fam': q[q.breadth >= 80], 'all': q}.items()}
    R = {n: [] for n in by}; W = []
    for t in range(13+3+26, T):
        W.append(t)
        for n in by: R[n].append(np.nanmean([np.nanmean(np.clip(dP[t, by[n][s]], -1, 1)) for s in range(t-26, t-1) if s in by[n]] or [np.nan]))
    R = pd.DataFrame(R, index=W).dropna(); lag = R['all'].shift(1)
    z = R.assign(l1=lag, l2=R['all'].shift(2)).dropna(); b, t = nw(z.top.to_numpy(), [z['all'], z.l1, z.l2]); bf, tf = nw(z.top.to_numpy(), [z['all'], z.fam])
    f = nw((z.top-z.fam).to_numpy(), [])
    print(MK[c], f'{len(z)} weeks; per year: top {z.top.mean()*52:+.2f} famous {z.fam.mean()*52:+.2f} index {z["all"].mean()*52:+.2f} bottom fifth {z.bot.mean()*52:+.2f}; beta (with 2 lags) {b[1:].sum():.2f}, alpha a year {b[0]*52:+.3f} t {t[0]:.1f}; alpha with breadth portfolio {bf[0]*52:+.3f} t {tf[0]:.1f}; top minus famous {f[0][0]*52:+.3f} t {f[1][0]:.1f}')
    dn, up = z[z['all'] <= 0], z[z['all'] > 0]; print('    weeks the index fell', len(dn), f'top {dn.top.mean()*100:+.2f}% index {dn["all"].mean()*100:+.2f}% a week; rose', len(up), f'top {up.top.mean()*100:+.2f}% index {up["all"].mean()*100:+.2f}%')
print('\n== S4 "a year old" by the list date though first priced under a year ago (promo groups keep one date)')
for c in (3, 68, 85):
    q = r[(r['cat'] == c)]; n = q[q.hidden_new]; print(MK[c], f'{len(n)/len(q):.1%} of rows,', n.groupby('set').k.nunique().sort_values(ascending=False).head(6).to_dict())
    for h in (13, 26):
        g = exits(q, h)/q.paid-1; print('   ', h, f'median new {g[q.hidden_new].median():+.3f} old {g[~q.hidden_new].median():+.3f}; score>=80 new {g[q.hidden_new & (q.score >= 80)].median():+.3f} old {g[~q.hidden_new & (q.score >= 80)].median():+.3f}')
L = pd.read_parquet(C/'meta.parquet'); print('listed with a release date on or after the last day:', L[L.released >= '2026-12-29'].groupby('cat')['set'].agg(['size', 'nunique']).to_dict())
print('\n== S5 whom the ten highest are, all weeks')
for c in MK: print(MK[c], r.loc[ten(r[r['cat'] == c], 'score')].whom.value_counts().head(8).to_dict())
