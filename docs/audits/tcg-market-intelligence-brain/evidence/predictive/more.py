"""Published table = min of the printed halves? Own numbers on the team's grid. Newest regime without the week of delay. Profit the app promises against profit made."""
import re
from common import *
from gradeorsell.modules.intelligence.outlook import past_range, BANDS
KEY = {3: ('pokemon', 'en'), 68: ('one-piece', 'en'), 85: ('pokemon', 'ja')}; NAME = {'pokemon en': 3, 'one-piece en': 68, 'pokemon ja': 85}
pr = lambda c, h, b: [float(x) for x in (lambda p: (p.low, p.middle, p.high))(past_range(KEY[c], h, b))]
bad = n = 0; cur = None
for l in open('/home/user/audit/lab/backtest_repro.txt'):
    m = re.match(r"(.+), (\d+) weeks; the first", l)
    if m: cur = (NAME[m[1]], int(m[2])); continue
    v = l.split()
    if cur and len(v) == 7 and v[0] in ('0', '50', '80', '90'):
        x = [float(a) for a in v[1:]]; n += 3; bad += sum(abs(min(x[i], x[i+1])-p) > .0051 for i, p in zip((0, 2, 4), pr(*cur, int(v[0]))))
print(f'M1 published cells that are not the lower of the two printed halves: {bad} of {n}')
r = load(); r = r[r.paid.notna() & r.offered & ~r.jumped & (r.now <= 250)].copy(); r['band'] = np.select([r.score >= 90, r.score >= 80, r.score >= 50], [90, 80, 50], 0); r['half'] = np.where(r.day < HALF, 1, 2)
for lab, q in {'team grid (from week 26, every second)': r[(r.t >= 26) & (r.t % 2 == 0)], 'from week 26, the other weeks': r[(r.t >= 26) & (r.t % 2 == 1)], 'from week 13, all': r}.items():
    d = []
    for h in (13, 26, 52):
        for c in MK:
            z = q[q['cat'] == c]; g = exits(z, h, 'drop')/z.paid-1
            for b in BANDS:
                k = z.band == b; d.append(np.array([min(g[k & (z.half == i)].quantile(p) for i in (1, 2)) for p in (.1, .5, .9)])-pr(c, h, b))
    d = np.array(d); print('M2', lab, 'mean abs difference low/mid/high', np.abs(d).mean(0).round(3), 'max', np.abs(d).max(0).round(2), 'mean', d.mean(0).round(3))
R = load(); R = R[~R.jumped & (R.now <= 250)]; M = np.load(C/'panel.npz')['mkt'].astype(float); 
print('\nM3 score 80+, bought on the day of the signal at max(market, lowest offer), change after h weeks: median (n), lowest tenth shown, middle shown')
for h in (13, 26):
    for c in MK:
        out = []
        for t in range(150-h-5, 151-h):
            q = R[(R['cat'] == c) & (R.t == t) & (R.score >= 80)]; g = M[t+h, q.k.to_numpy()]/np.fmax(q.now, q.now_low).to_numpy()-1; out.append(f'{q.day.iloc[0].date()} {np.nanmedian(g):+.2f} ({np.isfinite(g).sum()})')
        print(h, MK[c], out, '| 90+', pr(c, h, 90)[:2], '80+', pr(c, h, 80)[:2])
print('\nM4 what the app shows as profit in the middle (its costs, tax, $5 in, no postage out) for cards of 80+ against what was made; US$ a card, weekly means; share of cards with a profit; with $5 postage and 10% under market')
for h in (13, 26, 52):
    for c in MK:
        q = r[(r['cat'] == c) & (r.score >= 80) & r[f'due{h}']]; mid = np.array([pr(c, h, b)[1] for b in q.band]); cost = landed(q.paid); shown = proceeds(q.paid*(1+mid))-cost; x = exits(q, h); made = proceeds(x)-cost; hard = proceeds(x*.9, 5)-cost
        rec = q[shown > 0]; print(h, MK[c], f'cards the app calls worth buying {len(rec)/len(q):.0%}; shown {shown[shown > 0].median():+.1f} made median {made[rec.index].median():+.1f} mean {made[rec.index].mean():+.1f}, profitable {(made[rec.index] > 0).mean():.0%}; harder costs median {hard[rec.index].median():+.1f}, profitable {(hard[rec.index] > 0).mean():.0%}' if len(rec) else 'none worth buying', '| half 1/2 profitable', [f"{(made[rec.index[rec.half == i]] > 0).mean():.0%}" for i in (1, 2)])
print('\nM5 one month of One Piece signals 80+, 26 weeks, day by day of 2025H2-2026: weekly median against shown 0.00/0.04')
q = r[(r['cat'] == 68) & (r.score >= 80)]; g = (exits(q, 26, 'drop')/q.paid-1); s = g.groupby(q.day).median().dropna(); print({str(k.date()): round(v, 2) for k, v in s.items()})
print('\nM6 stale: age of the change. Share of ranked card-weeks whose market price did not move at all in 4 weeks', {MK[c]: round((r[r['cat'] == c].back4 == r[r['cat'] == c].now).mean(), 2) for c in MK})
print('M7 entry: paid above the market because the lowest offer is higher', {MK[c]: round((r[r['cat'] == c].e_low > r[r['cat'] == c].e_mkt).mean(), 2) for c in MK}, 'median of median offer / market', {MK[c]: round((r[r['cat'] == c].e_mid/r[r['cat'] == c].e_mkt).median(), 2) for c in MK}, 'median lowest / market', {MK[c]: round((r[r['cat'] == c].e_low/r[r['cat'] == c].e_mkt).median(), 2) for c in MK})
