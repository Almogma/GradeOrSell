"""Invented TCGCSV on 127.0.0.1. Mode is read from /tmp/gosrel-mode(.PORT) at each request."""
import io, json, random, sys, time
from datetime import date, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import py7zr
PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8990
MODE = Path("/tmp/gosrel-mode"); LOG = Path(f"/tmp/gosrel-source-{PORT}.log")
CATS = {3: 40, 68: 30, 85: 30, 93: 1, 27: 1, 80: 1, 71: 1}   # groups per category
NAMES = ["Nami","Zoro","Luffy","Robin","Sanji","Law","Ace","Shanks","Yamato","Kid","Pikachu","Mew"]
TODAY = date.today()
def price(cat, g, i, day):
    r = random.Random(f"{cat}-{g}-{i}")
    base = r.uniform(12, 120); drift = r.gauss(0.0012, 0.0015) + 0.0015 * (i % 12 < 3)
    n = (TODAY - day).days
    noise = random.Random(f"{cat}-{g}-{i}-{day}").gauss(0, 0.01)
    p = base * 2.718 ** (-drift * n + noise)
    if i == 5 and g % 4 == 0 and n <= 20: p *= 1.6      # cards that jumped 20 days ago
    return round(p, 2)
def mode():
    m = MODE.read_text().split() if MODE.exists() else ["ok"]
    return m
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): LOG.open("a").write(f"{time.time():.1f} {self.path}\n")
    def out(self, body, code=200, kind="application/json"):
        self.send_response(code); self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_GET(self):
        m = mode(); p = self.path.strip("/").split("/")
        if "down" in m: return self.out(b"no", 503)
        if "forbidden" in m: return self.out(b"expired", 403)
        if p[0] == "last-updated.txt":
            v = next((x[8:] for x in m if x.startswith("version=")), "v1")
            return self.out(v.encode(), kind="text/plain")
        if p[0] == "archive":
            day = date.fromisoformat(p[-1][7:17])
            if "nohistory" in m: return self.out(b"", 503)
            if f"corrupt={day}" in m: return self.out(b"not an archive at all")
            buf = io.BytesIO()
            with py7zr.SevenZipFile(buf, "w", filters=[{"id": py7zr.FILTER_ZSTD}]) as z:
                for cat, groups in CATS.items():
                    for g in range(groups):
                        z.writestr(json.dumps({"results": self.prices(cat, g, day)}), f"{day}/{cat}/{cat*1000+g}/prices")
            return self.out(buf.getvalue())
        cat = int(p[1])
        if f"downpart={cat}" in m: return self.out(b"no", 503)
        if p[2] == "groups":
            n = CATS[cat]
            if f"empty={cat}" in m: n = 0
            if f"truncated={cat}" in m: n = 1
            rel = "2024-01-15T00:00:00"
            return self.out(json.dumps({"results": [{"groupId": cat*1000+g, "name": f"Set {cat}-{g}", "abbreviation": f"S{g}", "publishedOn": rel} for g in range(n)]}).encode())
        g = int(p[2]) - cat*1000
        if "slow" in m: time.sleep(4)
        if p[3] == "prices":
            f = 100 if "cents" in m else 4 if "times4" in m else 0.25 if "quarter" in m else 1
            res = self.prices(cat, g, TODAY, f)
            if "null" in m: res = [{**x, "marketPrice": None, "lowPrice": None} for x in res]
            if "words" in m: return self.out(b"<html>maintenance</html>")
            if "gone" in m: res = [x for x in res if x["productId"] % 100 != 7]
            return self.out(json.dumps({"results": res}).encode())
        res = [{"productId": cat*100000+g*100+i, "name": f"{NAMES[i%12]} ({i:03})", "url": "https://example.com/x", "imageCount": 0,
                "extendedData": [{"name": "Number", "value": f"{i:03}"}, {"name": "Rarity", "value": "Super Rare"}]} for i in range(24)]
        if "gone" in m: res = [x for x in res if x["productId"] % 100 != 7]
        self.out(json.dumps({"results": res}).encode())
    def prices(self, cat, g, day, f=1):
        out = []
        for i in range(24):
            v = price(cat, g, i, day) * f
            low = v * random.Random(f"low{cat}-{g}-{i}").uniform(0.8, 1.05)
            out.append({"productId": cat*100000+g*100+i, "subTypeName": "Holofoil", "marketPrice": round(v, 2), "lowPrice": round(low, 2)})
        return out
ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
