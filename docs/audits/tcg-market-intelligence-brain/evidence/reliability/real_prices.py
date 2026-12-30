"""With the real archive (downloaded by someone else): what does a stale list, or a 17 weeks old
"13 weeks ago" price, change? Runs the app's own rank(). Read only."""
import sys, warnings
from datetime import timedelta
from pathlib import Path
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
sys.path.insert(0, "/home/user/GradeOrSell/scripts/research")
from panel import Panel, _ranked, MARKETS
root = Path("/tmp/gosrel-real"); src = Path("/home/user/audit/data/days")
files = sorted(src.glob("*.parquet")); want = [files[-1]]
have = {f.stem: f for f in files}
d = pd.Timestamp(files[-1].stem)
while (d - timedelta(weeks=1)).strftime("%F") in have:
    d -= timedelta(weeks=1); want.append(have[d.strftime("%F")])
for f in (root / "days").iterdir(): f.unlink()
for f in want: (root / "days" / f.name).symlink_to(f)
p = Panel(root); print(len(p.days), "weeks", p.days[0].date(), "to", p.days[-1].date())
def go(price_at, month_at, quarter_at, day):
    f = p.cards.assign(price=p.market.iloc[price_at], low=p.low.iloc[price_at], month=p.market.iloc[month_at], quarter=p.market.iloc[quarter_at])
    f = f[f.price >= 5]
    return pd.concat([_ranked((p.days[day], c, part)) for c, part in f.groupby("cat")]).set_index("key")
out = []
for t in range(len(p.days) - 1, 21, -6):
    good = go(t, t - 4, t - 13, t); old = go(t - 4, t - 4, t - 13, t); far = go(t, t - 4, t - 17, t)
    now, then = p.market.iloc[t], p.market.iloc[t - 4]
    for cat, name in MARKETS.items():
        g = good[good.market == cat]; o = old[old.market == cat]; q = far[far.market == cat]
        top, otop, qtop = (set(x.index[x.score >= 80]) for x in (g, o, q))
        if not (top and otop and qtop): continue
        off = (now / then - 1).reindex(list(otop)).dropna()
        both = g.index.intersection(q.index)
        out.append((name, len(g), len(otop - top) / len(otop), (off.abs() > .1).mean(), (off > .1).mean(), g.jumped[g.score >= 80].mean(),
                    len(otop & set(g.index[g.jumped])), len(qtop - top) / len(qtop), (g.score[both] - q.score[both]).abs().median(), (g.score[both] - q.score[both]).abs().quantile(.95)))
c = ["market", "ranked", "stale30_top80_wrong", "stale30_price_off_10pct", "of_which_dearer", "top80_jumped", "stale30_top80_that_jumped", "q17_top80_other", "q17_score_med", "q17_score_p95"]
print(pd.DataFrame(out, columns=c).groupby("market").mean().round(3).T.to_string())
