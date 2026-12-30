"""The page's table 'One card or several' ($500, a year, 80+): own draws, from all known weeks, with harder sales and by market."""
from common import *
r = load(); r = r[r.paid.notna() & r.offered & ~r.jumped & (r.score >= 80) & r.due52].copy(); r['cost'] = landed(r.paid); x = exits(r, 52)
r['as page'] = proceeds(x).clip(0, 4*r.cost); r['-10%, $5 post'] = proceeds(x*.9, 5).clip(0, 4*r.cost); r['lowest offer, $5 post'] = proceeds(np.minimum(x, r.l52.fillna(np.inf)), 5).clip(0, 4*r.cost)
for n in (1, 5, 10):
    q = r[r.cost.between(.6*500/n, 500/n)]
    for lab, pool in {'all, from week 26': q[q.t >= 26], 'all, from week 13': q, **{MK[c]: q[q['cat'] == c] for c in MK}}.items():
        res = {k: [] for k in ('as page', '-10%, $5 post', 'lowest offer, $5 post')}; days = 0
        for _, g in pool.groupby('day'):
            g = g[~g.duplicated('whom')]
            if len(g) < max(n, 5): continue
            days += 1
            for _ in range(60):
                s = g.iloc[rng.choice(len(g), n, replace=False)]
                for k in res: res[k].append(s[k].sum()/s.cost.sum()-1)
        print(n, f'{lab:18s} days {days:3d}', ' | '.join(f"{k}: {np.percentile(v, 10):+.2f} {np.median(v):+.2f} {np.percentile(v, 90):+.2f} loss {np.mean(np.array(v) < 0):.0%}" for k, v in res.items() if v))
