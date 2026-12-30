from api import *
for w in ("13", "26", "52"):
    for r in ("conservative", "balanced", "aggressive"):
        f = get(budget=1000, weeks=w, risk=r); print(w, r, "chosen", len(f["chosen"]), "fitting", f["fitting"], [round(float(f["basket"]["net"][k])) for k in ("low", "middle", "high")])
f = get(budget=10000, game="pokemon", language="ja"); print("JP $10000 balanced:", len(f["chosen"]), f["fitting"], [m["worth"] for m in f["markets"]])
f = get(budget=100); print("budget 100: fitting", f["fitting"], "with cost over the $55/25% limit of one card:", sum(float(o["cost"]) > 55 for o in f["opportunities"]), "of", len(f["opportunities"]), "listed; basket", [c["cost"] for c in f["chosen"]])
f = get(budget=1000); o = f["opportunities"]; ids = {c["printing"]["id"] for c in f["chosen"]}
print("budget 1000: ten highest cost", sum(float(c["cost"]) for c in o[:10]), "all listed", sum(float(c["cost"]) for c in o), "of the basket's", len(ids), "in the ten highest:", len(ids & {c["printing"]["id"] for c in o[:10]}))
rise = {m["printing"]["id"] for m in f["month"]}; print("'Stay away' list also recommended:", len(rise & {c["printing"]["id"] for c in o}), "max rise", max(float(m["change"]) for m in f["month"]))
for c in o: 
    if c["printing"]["game"] == "one-piece" and c["parts"]["character"] >= 60: print("  OP reason-for:", c["printing"]["name"], c["parts"]["character"], c["character_change"], "score", c["score"])
print("any date of the prices in the answer:", [k for k in f if "at" in k or "on" in k], [k for k in o[0] if "seen" in k or "_at" in k or "date" in k])
