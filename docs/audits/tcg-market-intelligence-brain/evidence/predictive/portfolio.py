"""Ten cards per week: own selection, costs, survivors, robustness."""
from common import *
r = load(); r = r[r.paid.notna() & r.offered].copy()
def bins(q): return q.groupby([q.day, q.cat]).now.transform(lambda v: pd.qcut(v.rank(method='first'), 10 if len(v) >= 200 else 5, labels=False))
def series(q, picks, net, bench=None):
    """weekly mean net, mean excess over same-price cards, index"""
    q = q.assign(net=net); fx = q.groupby(['cat', 'day', 'bin']).net.transform('mean')
    idx = q.groupby(['cat', 'day']).net.mean(); p = q.loc[picks]
    p = p.assign(more=p.net-fx.loc[picks]); g = p.groupby(['cat', 'day'])
    o = pd.DataFrame({'net': g.net.mean(), 'more': g.more.mean(), 'win': g.net.apply(lambda v: (v > 0).sum()/max(1, v.notna().sum()))})
    o['index'] = idx; return o.dropna(subset=['net'])
def net(q, h, how='last', tax=True, post=0., f=1., low=False, clip=3., e=None, ship=5.):
    x = exits(q, h, how)
    if low: x = np.minimum(x, q[f'l{h}'].fillna(np.inf))   # NaN in x stays NaN: not due yet
    c = landed(q.paid if e is None else e, tax, ship); return pd.Series((proceeds(x*f, post)/c-1), index=q.index).clip(-1, clip)
def table(q, P, h, **kw):
    n = net(q, h, **kw); out = []
    for s in P:
        a = series(q, P[s], n)
        for c in MK:
            if c not in a.index.get_level_values(0): continue
            v = a.loc[c]; out.append(dict(cat=MK[c], strat=s, net=v.net.mean(), index=v['index'].mean(), more=v.more.mean(), win=v.win.mean(), wk=len(v), v=v))
    return pd.DataFrame(out)
if __name__ == '__main__':
    print('== T1 the unequal jump filter (team grid: every 2nd week from week 26, no tax, drop missing), mean `more`, 26 and 13 wk')
    g = r[(r.t >= 26) & (r.t % 2 == 0)].copy(); g['bin'] = g.groupby([g.day, g.cat]).now.transform(lambda v: pd.qcut(v.rank(method='first'), 5, labels=False))
    for h in (13, 26, 52):
        n = net(g, h, 'drop', tax=False); known = g[n.notna()]; rec = {}
        for s in STRATS:
            for lab, pool in (('all', known), ('nojump', known[~known.jumped])):
                a = series(known, ten(pool, s), n.loc[known.index]).reset_index()
                a['half'] = np.where(a.day < HALF, 1, 2)
                for (c, hf), v in a.groupby(['cat', 'half']): rec[(s, lab, MK[c], hf)] = v.more.mean()
        print(h, 'weeks\n', pd.Series(rec).unstack([2, 3]).round(3).to_string())
    q = r[~r.jumped].copy(); q['bin'] = bins(q); P = {s: ten(q, s) for s in STRATS}
    print('\nshare of ten that jumped if not filtered', {s: round(r.loc[ten(r, s)].jumped.mean(), 3) for s in STRATS})
    print('\n== T2 fair: all strategies from the same pool, chosen blind to the exit; Israeli tax, $5 in, no postage out; missing exit = last known price; cut at +300%')
    keep = {}
    for h in H:
        a = table(q, P, h)
        a['more_t90'], a['more_boot90'] = zip(*[both(v.more, h) for v in a.v]); a['net_t90'], a['net_boot90'] = zip(*[both(v.net, h) for v in a.v]); a['periods'] = [indep(w, h) for w in a.wk]
        print(f'-- {h} weeks\n', a.drop(columns='v').set_index(['cat', 'strat']).round(3).to_string()); keep[h] = a
    print('\n== T3 score minus others, paired by week (90% t, non-overlapping)')
    for h in H:
        a = keep[h].set_index(['cat', 'strat']).v
        for c in MK.values():
            line = []
            for s in ('breadth', 'breadth_tie_score', 'asked_for', 'random'):
                d = (a[c, 'score'].net-a[c, s].net).dropna(); line.append(f'{s} {d.mean():+.3f} [{both(d, h)[0]}]')
            print(h, c, ' | '.join(line))
    print('\n== T4 score, assumptions: mean net / same-price excess'); q0 = q
    V = dict(base={}, no_tax=dict(tax=False), missing_dropped=dict(how='drop'), missing_worthless=dict(how='zero'), uncut=dict(clip=1e9), post5=dict(post=5.), post15=dict(post=15.),
             sell_90pct=dict(f=.9), sell_90pct_post5=dict(f=.9, post=5.), sell_low=dict(low=True), sell_low_post5=dict(low=True, post=5.),
             buy_median=dict(e=np.fmax(q.paid, q.e_mid)), buy_now=dict(e=np.fmax(q.now, q.now_low)))
    rec = {}
    for h in (4, 13, 26, 52):
        for n_, kw in V.items():
            for _, l in table(q, {'score': P['score']}, h, **kw).iterrows(): rec[n_, h, l['cat']] = f"{l.net:+.2f}/{l.more:+.2f}/{l['index']:+.2f}"
    print(pd.Series(rec).unstack([1, 2]).to_string())
    print('\n== T5 other pools: score, net/more/index')
    rec = {}
    for lab, m in {'all': q.now > 0, '<=250': q.now <= 250, '20-69 (no tax)': q.now <= 69, 'no DON/promo/WC': ~q.odd, '<=250 no odd': ~q.odd & (q.now <= 250), 'without late-first-priced': ~q.hidden_new, 'half1': q.day < HALF, 'half2': q.day >= HALF}.items():
        z = q[m].copy(); z['bin'] = z.groupby([z.day, z.cat]).now.transform(lambda v: pd.qcut(v.rank(method='first'), 5, labels=False) if len(v) >= 5 else 0)
        for h in (13, 26, 52):
            for s in ('score', 'breadth'):
                for _, l in table(z, {s: ten(z, s)}, h).iterrows(): rec[lab, s, h, l['cat']] = f"{l.net:+.2f}/{l.more:+.2f}/{l['index']:+.2f}"
    print(pd.Series(rec).unstack([2, 3]).to_string())
    print('\n== T6 missing at the exit, share of pool / of score ten / last known price against paid where missing')
    for h in H:
        for c in MK:
            a = q[(q.cat == c) & q[f'due{h}']]; m = a[f'x{h}'].isna(); b = a.index.intersection(P['score'])
            print(h, MK[c], f'{m.mean():.4f}', f'{m.loc[b].mean():.4f}', f"{(a[m][f'last{h}']/a[m].paid-1).median():+.2f} vs {(a[~m][f'x{h}']/a[~m].paid-1).median():+.2f}")
    print('\n== T7 multiple testing over 8 strategies x 3 markets = 24 cells: t of the same-price excess from non-overlapping weeks, one-sided p, Bonferroni')
    from math import gamma
    def p1(t, d):                     # one-sided p of Student's t by integration
        g = np.linspace(0, abs(t), 20001); f = gamma((d+1)/2)/np.sqrt(d*np.pi)/gamma(d/2)*(1+g*g/d)**(-(d+1)/2); p = .5-np.sum((f[1:]+f[:-1])/2)*(g[1]-g[0]); return p if t > 0 else 1-p
    for h in (4, 13, 26):
        for c, s, v in zip(keep[h]['cat'], keep[h].strat, keep[h].v):
            if s not in ('score', 'breadth', 'breadth_tie_score', 'asked_for'): continue
            x = v.more.to_numpy(); u = [x[o::h] for o in range(h)]; t = np.median([a.mean()/(a.std(ddof=1)/np.sqrt(len(a))) for a in u]); d = int(np.median([len(a) for a in u]))-1
            print(h, c, f'{s:18s} n={d+1} t={t:+.2f} p={p1(t, d):.4f} Bonferroni={min(1, 24*p1(t, d)):.3f}')
    print('\n== T8 rows with a market price missing at exit even after the team\'s two-week fill; share of ranked and offered rows dropped by the team')
    M = pd.DataFrame(np.load(C/'panel.npz')['mkt'].astype(float)).ffill(limit=2).to_numpy()
    for h in (13, 26, 52):
        a = r[r[f'due{h}'] & (r.t >= 26)]; m = np.isnan(M[a.t.to_numpy()+1+h, a.k.to_numpy()]); print(h, {MK[c]: round(m[a['cat'] == c].mean(), 3) for c in MK}, 'score>=90:', {MK[c]: round(m[(a['cat'] == c) & (a.score >= 90)].mean(), 3) for c in MK})
