"""The same questions on the newest real day (local copy of the lists; only sums are printed)."""
import json, sys
from collections import Counter, defaultdict
from datetime import timedelta
from decimal import Decimal
from pathlib import Path
import pandas as pd
from gradeorsell.modules.intelligence.signals import Listing, rank, version_of, character_of
D = Path("/home/user/audit/data"); days = sorted((D / "days").glob("*.parquet"))
dates = [pd.Timestamp(f.stem) for f in days]
def load(n):
    want = dates[-1] - timedelta(days=n)
    f = days[dates.index(want)]
    x = pd.read_parquet(f); x["key"] = x.pid.astype(str) + ":" + x.fin
    return x.drop_duplicates("key").set_index("key")
now, month, quarter = load(0), load(28), load(91)
money = lambda v: None if v is None or pd.isna(v) or v <= 0 else Decimal(str(round(float(v), 2)))
for cat, name in ((3, "pokemon en"), (68, "one-piece en"), (85, "pokemon ja")):
    file = D / "lists" / f"{cat}.json"
    if not file.exists(): print(name, "no list yet"); continue
    lists = json.loads(file.read_text()); groups = {g["groupId"]: g for g in lists["groups"]}
    products = {p["productId"]: p for p in lists["products"]}
    L = []
    for r in now[now.cat == cat].itertuples():
        p = products.get(r.pid)
        if not p or not money(r.mkt) or money(r.mkt) < 5: continue
        d = {e["name"]: e["value"] for e in p.get("extendedData", [])}
        if not d.get("Number") and not d.get("Rarity"): continue
        g = groups[p["groupId"]]
        q = lambda t: money(t.mkt.get(r.Index))
        L.append(Listing(r.Index, p["name"], g["name"], d.get("Rarity", ""), r.fin, money(r.mkt), money(r.low),
                         pd.Timestamp(g["publishedOn"][:10]).date(), q(month), q(quarter)))
    by = {x.key: x for x in L}; today = dates[-1].date()
    old = [x for x in L if (today - x.released_on).days >= 60 and x.price >= 10]
    kin = defaultdict(list); size = Counter()
    for x in old:
        kin[x.rarity, x.finish, x.set_name, character_of(x.name)].append(x.price); size[x.set_name, x.rarity, x.finish, version_of(x.name)] += 1
    S = rank(L, today); c = Counter(); errors = []
    top = [s for s in S if s.score >= 80]
    for s in S:
        x = by[s.key]; hi = lambda k: k not in s.unknown and s.parts[k] >= 60; lo = lambda k: k not in s.unknown and s.parts[k] < 40
        if hi("character"): c["for_character"] += 1; c["  others FELL"] += s.character_change < 0
        if hi("comparables"):
            c["for_comparables"] += 1; c["  comparable is BELOW the price"] += s.comparable < x.price
            c["  no other card >=$10 of its rarity, set and character"] += len(kin[x.rarity, x.finish, x.set_name, s.character]) < 2
            c["  median of the whole market, not of its set"] += size[x.set_name, x.rarity, x.finish, version_of(x.name)] < 4
        if lo("comparables"): c["against_dear"] += 1; c["  comparable is ABOVE the price"] += s.comparable > x.price
        if hi("offers"): c["for_offers"] += 1; c["  offer 5% or more below market"] += x.low < x.price * Decimal("0.95"); c["  offer 10% or more below market"] += x.low < x.price * Decimal("0.90")
        if lo("breadth"): c["against_narrow"] += 1; c["  5 or more other cards"] += s.others >= 0 and s.parts["breadth"] < 40 and sum(character_of(o.name) == s.character for o in old) >= 6
        if s.comparable: errors.append(abs(float(s.comparable / x.price) - 1))
    e = pd.Series(errors)
    print(f"\n{name} {today}: {len(S)} ranked"); [print(f"{v:6} {k}") for k, v in c.items()]
    print(f"   comparable misses the price by: median {e.median():.0%}, 90th percentile {e.quantile(.9):.0%}; within 20%: {(e<.2).mean():.0%}")
