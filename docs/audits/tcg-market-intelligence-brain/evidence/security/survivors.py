"""All survivors that do not exclude each other, broken at once, against the whole suite."""
import json, re, subprocess, os, sys
import mutate as m
skip = {"sig-near-1.11", "sig-breadth-sign", "svc-dearest", "buy-tax-from", "svc-near-1.5"}
d = json.loads((m.LAB / "mutants.json").read_text()); alive = [x for x in m.M if x[0] in d and not d[x[0]]["killed"] and x[0] not in skip]
if len(sys.argv) > 1: alive = [x for x in alive if x[0] in sys.argv[1:]]
kept = {}
try:
    for n, p, o, w in alive:
        f = m.MOD / p; t = f.read_text(); kept.setdefault(f, t)
        if t.count(o) != 1: print("left out", n); continue
        f.write_text(t.replace(o, w))
    r = subprocess.run([m.PY, "-m", "pytest", "-p", "no:cacheprovider", "-q", "tests"], cwd=m.API, env=dict(os.environ, PYTHONPATH=str(m.API / "src"), PYTHONDONTWRITEBYTECODE="1"), capture_output=True, text=True)
    print(len(alive), "together:", re.findall(r"^(?:FAILED|ERROR) (.{0,150})", r.stdout, re.M), r.stdout[-200:])
finally:
    for f, t in kept.items(): f.write_text(t)
