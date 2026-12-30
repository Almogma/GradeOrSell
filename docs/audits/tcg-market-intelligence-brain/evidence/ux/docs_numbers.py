"""The prose of docs/research and of the page against the printed tables of BACKTESTING_RESULTS.md."""
import re
T = open("/home/user/GradeOrSell/docs/research/BACKTESTING_RESULTS.md").read()
rows = {}; weeks = None; key = None
part = T.split("### Ten cards")[1].split("### Other assumptions")[0]
for line in part.splitlines():
    if m := re.match(r"Ten cards, held (\d+)", line): weeks = int(m[1])
    m = re.match(r"(?:(pokemon en|one-piece en|pokemon ja)\s+(\d)\s+)?\s*(random|momentum_4|momentum_13|breadth|comparables|asked_for|score)\s+(-?\d\.\d+)\s+(-?\d\.\d+)\s+(\d\.\d+)\s+(-?\d\.\d+)", line)
    if m:
        if m[1]: key = m[1], int(m[2])
        rows[(weeks, *key, m[3])] = tuple(map(float, m.group(4, 5, 6, 7)))
cases = [(w, m, h) for w in (13, 26, 52) for m in ("pokemon en", "one-piece en", "pokemon ja") for h in (1, 2)]
print("cases", len(cases), "rows", len(rows))
print("\nscore: net, more (against same price), all")
for c in cases: r = rows[(*c, "score")]; print(c, r[0], r[1], r[3])
more = [rows[(*c, "score")][1] for c in cases]
print("positive more:", sum(x > 0 for x in more), "of 18; range", min(more), max(more))
long = [rows[(*c, "score")][1] for c in cases if c[0] > 13]
print("26/52 weeks: all", sorted(long), "in 5..30 points:", sum(.05 <= x <= .30 for x in long), "of 12")
for w in (13, 26, 52): print(w, "net>0:", sum(rows[(w, m, h, 'score')][0] > 0 for _, m, h in cases[:6]), "net<0", sum(rows[(w, m, h, 'score')][0] < 0 for _, m, h in cases[:6]), "all:", [rows[(w, m, h, 'score')][3] for _, m, h in cases[:6]])
for mom in ("momentum_4", "momentum_13"):
    for col, n in ((0, "net"), (1, "more")):
        worse = [c for c in cases if rows[(*c, mom)][col] < rows[(*c, "random")][col]]
        ja = sum(c[1] == "pokemon ja" for c in worse)
        print(mom, n, "worse than random in", len(worse), "of 18; ja", ja, "of 6; en", len(worse) - ja, "of 12")
print("breadth beats score (net):", sum(rows[(*c, 'breadth')][0] > rows[(*c, 'score')][0] for c in cases), "ties", sum(rows[(*c, 'breadth')][0] == rows[(*c, 'score')][0] for c in cases))
print("winners of score 13w:", [rows[(13, m, h, 'score')][2] for _, m, h in cases[:6]])
print("score better than all market, 52w:", [round(rows[(52, m, h, 'score')][0] - rows[(52, m, h, 'score')][3], 2) for _, m, h in cases[:6]])
print("asked_for more en 26/52:", [rows[(w, 'pokemon en', h, 'asked_for')][1] for w in (26, 52) for h in (1, 2)])
print("held:", re.findall(r"(\S+ \S+), (\d+) weeks; .* held (\d+)%", T))
