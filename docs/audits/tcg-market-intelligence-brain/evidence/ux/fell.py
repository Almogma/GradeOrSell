"""After a fall of 5% or more in four weeks, and after a rise of more than 25%: the next 13 weeks. Recent weeks only."""
import sys, json
from pathlib import Path
import pandas as pd, numpy as np
D = Path("/home/user/audit/data"); fs = sorted((D/"days").glob("*.parquet"))
M, LW = {}, {}
for f in fs:
    x = pd.read_parquet(f); x["key"] = x.pid.astype(str)+":"+x.fin; x = x.drop_duplicates("key").set_index("key")
    M[f.stem], LW[f.stem] = x.mkt.where(x.mkt > 0), x.low
    cat = x.cat if f is fs[0] else pd.concat([cat, x.cat[~x.index.isin(cat.index)]])
m = pd.DataFrame(M).T.ffill(limit=2); l = pd.DataFrame(LW).T.ffill(limit=2).reindex(columns=m.columns)
rel = {}; names = {3: "pokemon en", 68: "one-piece en", 85: "pokemon ja"}
for c in names:
    p = D/"lists"/f"{c}.json"
    if p.exists():
        L = json.loads(p.read_text()); g = {q["groupId"]: q["publishedOn"][:10] for q in L["groups"]}
        rel.update({q["productId"]: g[q["groupId"]] for q in L["products"] if any(e["name"] in ("Number","Rarity") for e in q.get("extendedData", []))})
pid = pd.Series(m.columns, index=m.columns).str.split(":").str[0].astype(int); released = pd.to_datetime(pid.map(rel))
print(len(m), "weeks", m.index[0], m.index[-1]); out = []
for i in range(4, len(m)-14):
    p, before, paid = m.iloc[i], m.iloc[i-4], np.fmax(m.iloc[i+1], l.iloc[i+1]); day = pd.Timestamp(m.index[i])
    ok = (p >= 20) & (p <= 250) & (l.iloc[i] <= 1.1*p) & (l.iloc[i+1] <= 1.1*m.iloc[i+1]) & (day-released >= pd.Timedelta(days=365)) & before.notna()
    d = pd.DataFrame({"cat": cat.reindex(m.columns), "ch": p/before-1, "g": m.iloc[i+14]/paid-1, "day": day})[ok].dropna(); out.append(d)
d = pd.concat(out); print("start days", d.day.nunique())
for c, n in names.items():
    x = d[d.cat == c]
    if len(x) < 100: continue
    mid = lambda q: f"{x.g[q].median():+.1%} (n={q.sum()})"
    print(f"{n:13} fell 5%+: {mid(x.ch <= -.05)}  between: {mid((x.ch > -.05) & (x.ch < .05))}  rose 5-25%: {mid((x.ch >= .05) & (x.ch <= .25))}  rose over 25%: {mid(x.ch > .25)}")
