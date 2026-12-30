"""Which modules import which, and the cycles between them."""
import ast, sys
from collections import defaultdict
from pathlib import Path
R = Path("/home/user/GradeOrSell/apps/api/src/gradeorsell/modules"); g = defaultdict(lambda: defaultdict(set))
for f in R.rglob("*.py"):
    me = f.relative_to(R).parts[0]
    for n in ast.walk(ast.parse(f.read_text())):
        for m in ([n.module] if isinstance(n, ast.ImportFrom) and n.module else [a.name for a in n.names] if isinstance(n, ast.Import) else []):
            if m.startswith("gradeorsell.modules."):
                to = m.split(".")[2] if len(m.split(".")) > 2 else n.names[0].name
                if to != me: g[me][to].add(f.name)
print("intelligence ->", {k: sorted(v) for k, v in g["intelligence"].items()})
print("<- intelligence", [k for k in g if "intelligence" in g[k]])
def reach(a, seen=None):
    seen = seen or set()
    for b in g.get(a, {}):
        if b not in seen: seen.add(b); reach(b, seen)
    return seen
scc = {frozenset(b for b in reach(a) if a in reach(b)) for a in list(g) if a in reach(a)}
print("cycles:", [sorted(s) for s in scc]); print("reachable from intelligence:", len(reach("intelligence")), "of", len(list(R.iterdir())))
