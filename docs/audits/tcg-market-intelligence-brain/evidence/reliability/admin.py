import json
from api import client, show
c = client()
r = c.get("/api/v1/admin/integrations").json()
rows = r if isinstance(r, list) else next(v for v in r.values() if isinstance(v, list))
print("integration", [ {k: s.get(k) for k in ("state","delivered_at","errors","past_days")} for s in rows if s.get("key") == "tcgcsv"])
print("alerts", json.dumps(c.get("/api/v1/alerts").json())[:600])
d = c.get("/api/v1/market-intelligence", params={"budget": 5000, "risk": "aggressive"}).json()
ids = {x["printing"]["id"] for x in d["opportunities"] + d["chosen"]}
from sqlalchemy import text
from gradeorsell.core.db import get_engine
with get_engine().connect() as k:
    try:
        j = {str(x) for x in k.scalars(text("select product_id from lab_before where jumped"))}
        print("shown that had jumped before the outage:", len(ids & j), "of", len(ids), "shown")
        print(" in the basket:", len({x["printing"]["id"] for x in d["chosen"]} & j), "of", len(d["chosen"]))
    except Exception as e: print(type(e).__name__)
