"""One Piece without DON!! cards and promos: newest signals and coverage of the published ranges."""
from common import *
from gradeorsell.modules.intelligence.outlook import past_range, BANDS
R = load(); R = R[(R['cat'] == 68) & ~R.jumped & (R.now <= 250)]; M = np.load(C/'panel.npz')['mkt'].astype(float)
for h, t in ((26, 124), (13, 137)):
    q = R[R.t == t]; g = pd.Series(M[t+h, q.k.to_numpy()]/np.fmax(q.now, q.now_low).to_numpy()-1, index=q.index)
    for lab, m in (('all bands', q.score >= 0), ('80+', q.score >= 80), ('80+ no DON/promo', (q.score >= 80) & ~q.odd), ('all no DON/promo', ~q.odd)): print(q.day.iloc[0].date(), h, lab, f'median {g[m].median():+.2f} n={g[m].notna().sum()}')
r = R[R.paid.notna() & R.offered]
for h in (13, 26, 52):
    g = exits(r, h, 'drop')/r.paid-1
    for lab, m in (('all', r.now > 0), ('no DON/promo', ~r.odd)):
        z = r[m & g.notna() & (r.score >= 80)]; p = [past_range(('one-piece', 'en'), h, float(s)) for s in z.score]; lo = np.array([float(x.low) for x in p]); hi = np.array([float(x.high) for x in p]); v = g[z.index].to_numpy()
        print(h, lab, f'80+ n={len(z)} below {np.mean(v < lo):.2f} inside {np.mean((v >= lo) & (v <= hi)):.2f} median {np.median(v):+.2f}')
