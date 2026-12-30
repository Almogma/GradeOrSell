import json, subprocess, sys, urllib.request, urllib.parse
S = json.load(open("/home/user/audit/lab/ux/state.json")); CK = "; ".join(f"{c['name']}={c['value']}" for c in S["cookies"])
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def get(**q):
    r = urllib.request.Request("http://localhost:8107/api/v1/market-intelligence?" + urllib.parse.urlencode(q), headers={"Cookie": CK})
    return json.load(op.open(r))
def patch(path, body):
    r = urllib.request.Request("http://localhost:8107/api/v1" + path, method="PATCH", data=json.dumps(body).encode(), headers={"Cookie": CK, "Content-Type": "application/json", "Origin": "http://localhost:3107"})
    return op.open(r).status
def sql(q):
    return subprocess.run(["psql", "postgresql://gos_owner:owner@localhost:5432/gos_ux", "-Atc", q], capture_output=True, text=True, check=True).stdout.strip()
