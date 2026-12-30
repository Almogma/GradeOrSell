"""What the API says now. Prints the summary for the lab's database."""
import json, sys
from fastapi.testclient import TestClient
from gradeorsell.main import create_app
def client():
    from gradeorsell.core.redis import get_redis
    for k in get_redis().scan_iter('gos:rate:*'): get_redis().delete(k)
    c = TestClient(create_app(), raise_server_exceptions=False); c.__enter__()
    b = {"email": "lab@example.com", "password": "correct horse battery", "display_name": "lab"}
    if c.post("/api/v1/auth/register", json=b).status_code != 201:
        r = c.post("/api/v1/auth/login", json=b)
        if r.status_code >= 300:
            r = c.post("/api/v1/auth/login", json={k: b[k] for k in ("email", "password")})
        assert r.status_code < 300, r.text
    return c
def show(c, **q):
    q = {"budget": "1000", **q}
    r = c.get("/api/v1/market-intelligence", params=q); d = r.json()
    if r.status_code != 200: print(r.status_code, d); return d
    print({k: d[k] for k in ("is_on", "ranked_on", "fitting")}, "basket", len(d["chosen"]), "cards cost", d["basket"]["cost"], "middle", d["basket"]["net"]["middle"])
    print(" markets", [(m["game"], m["language"], m["ranked"], m["week"] and round(float(m["week"]), 4), m["month"] and round(float(m["month"]), 4), m["worth"]) for m in d["markets"]])
    print(" movers week/month/fallen", len(d["week"]), len(d["month"]), len(d["fallen"]), "records", d["records"])
    if d["chosen"]: x = d["chosen"][0]; print(" first", x["printing"]["name"], x["score"], x["price"], "unknown", x["unknown"], "last history", x["history"][-1]["at"] if x["history"] else None)
    return d
if __name__ == "__main__":
    c = client(); d = show(c); print(" keys", sorted(d))
    u = c.get("/api/v1/price-updates").json(); print(" price-updates", u)
    for s in c.get("/api/v1/admin/integrations").json():
        if isinstance(s, dict) and s.get("key") == "tcgcsv": print(" integration", {k: s[k] for k in ("state","delivered_at","errors","past_days")})
    a = c.get("/api/v1/alerts").json(); print(" alerts", json.dumps(a)[:500])
    s = c.get("/api/v1/admin/system"); print(" system", s.status_code, {k: s.json().get(k) for k in ("worker_last_seen",)}, "failed", [(j["job"], j["summary"]) for j in s.json().get("failed_jobs", [])])
    print(" ready", c.get("/api/health/ready").status_code)
