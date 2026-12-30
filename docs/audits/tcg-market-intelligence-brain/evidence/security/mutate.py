"""Break one rule at a time in a private copy and see whether the tests notice.
usage: python mutate.py [name ...]   Results: mutants.json"""
import json, os, re, subprocess, sys, time
from pathlib import Path
LAB = Path(__file__).parent
API = LAB / "mut/api"
MOD = API / "src/gradeorsell/modules"
PY = "/home/user/GradeOrSell/apps/api/.venv/bin/python"
TESTS = ["tests/test_market_signals.py", "tests/test_architecture.py", "tests/test_market_intelligence.py",
         "tests/test_worth_buying.py", "tests/test_own_share.py", "tests/test_economics.py"]
S, B, V, O, R, A, BS = ("intelligence/signals.py", "intelligence/basket.py", "intelligence/service.py",
    "intelligence/outlook.py", "intelligence/ranking.py", "intelligence/appraisal.py", "buying/service.py")
BR, API_ = "buying/rules.py", "intelligence/api.py"
M = [
 # name, file, old, new
 ("svc-jumped", V, "if signal.jumped or low is None", "if low is None"),
 ("svc-near", V, "low > signal.price * NEAR", "low > signal.price * 10"),
 ("svc-near-1.5", V, "low > signal.price * NEAR", "low > signal.price * Decimal('1.5')"),
 ("svc-above-sales", V, "if signal.product.is_above_sales:", "if False:"),
 ("svc-dearest", V, "return pay if pay <= DEAREST else None", "return pay"),
 ("svc-pay-market-only", V, "pay = max(signal.price, low)", "pay = signal.price"),
 ("svc-least-score", V, "if signal.score >= profile.least_score and", "if"),
 ("svc-known-parts", V, 'len(PARTS) - len(signal.facts["unknown"])', "len(PARTS)"),
 ("svc-game-filter", V, "PriceProduct.game_slug == asked.game", "PriceProduct.game_slug != ''"),
 ("svc-language-filter", V, "PriceProduct.language == asked.language", "PriceProduct.language != ''"),
 ("svc-horizon", V, "asked.weeks, costs, terms", "52, costs, terms"),
 ("svc-grading-caution", V, "        and pick.offer.caution is None\n", ""),
 ("svc-grading-profit", V, "        and pick.offer.profit > 0\n", ""),
 ("svc-grading-budget", V, "        and pick.offer.paid <= asked.budget\n", ""),
 ("svc-grading-language", V, "        and asked.language in (None, pick.product.language)\n", ""),
 ("svc-fitting-budget", V, "if appraisal.cost <= asked.budget]", "if True]"),
 ("svc-movers-believed", V, "0 < change <= BELIEVED)", "0 < change)"),
 ("svc-movers-falling-swapped", V, "reverse=not falling", "reverse=falling"),
 ("svc-week-is-month", V, "return signal.change_since(signal.week_ago)", "return signal.change_since(signal.month_ago)"),
 ("svc-owned-zero", V, "owned.get(key, 0)", "0"),
 ("svc-record-28", V, "timedelta(days=28)", "timedelta(days=1)"),
 ("svc-record-high-band", V, "if score >= BANDS[0]]", "if score >= 0]"),
 ("sig-near", S, "0 < card.low <= card.price * NEAR", "0 < card.low <= card.price * 2"),
 ("sig-near-1.11", S, 'NEAR = Decimal("1.1")', 'NEAR = Decimal("1.12")'),
 ("sig-old-enough", S, "OLD_ENOUGH = timedelta(days=365)", "OLD_ENOUGH = timedelta(days=300)"),
 ("sig-settled", S, "SETTLED = timedelta(days=60)", "SETTLED = timedelta(days=0)"),
 ("sig-unknown-0", S, "NEUTRAL = 50.0", "NEUTRAL = 0.0"),
 ("sig-unknown-100", S, "NEUTRAL = 50.0", "NEUTRAL = 100.0"),
 ("sig-jump", S, 'JUMP = Decimal("0.25")', 'JUMP = Decimal("0.32")'),
 ("sig-own-in-mean", S, "return count, (self._sum[character] - (own or 0.0)) / count", "return count, self._sum[character] / count"),
 ("sig-fewest-others", S, "FEWEST_OTHERS = 3", "FEWEST_OTHERS = 1"),
 ("sig-fewest-peers", S, "FEWEST_PEERS = 4", "FEWEST_PEERS = 1"),
 ("sig-drawn", S, "DRAWN_TO_ZERO = 3", "DRAWN_TO_ZERO = 0"),
 ("sig-comparables-sign", S, 'raw["comparables"].append(fair - log(card.price)', 'raw["comparables"].append(log(card.price) - fair'),
 ("sig-offers-sign", S, 'log(card.low / card.price) if card.low', 'log(card.price / card.low) if card.low'),
 ("sig-breadth-off", S, 'raw["breadth"].append(breadth[character])', 'raw["breadth"].append(0)'),
 ("sig-breadth-sign", S, 'raw["breadth"].append(breadth[character])', 'raw["breadth"].append(-breadth[character])'),
 ("sig-compared", S, "COMPARED = Decimal(10)", "COMPARED = Decimal(20)"),
 ("sig-followed", S, "FOLLOWED = Decimal(5)", "FOLLOWED = Decimal(20)"),
 ("rank-quarter", R, "WEEK, MONTH, QUARTER = 7, 30, 91", "WEEK, MONTH, QUARTER = 7, 30, 30"),
 ("rank-month-is-quarter", R, "month_ago=earlier.get(MONTH)", "month_ago=earlier.get(QUARTER)"),
 ("rank-no-delete-old", R, "    session.execute(delete(MarketSignal))\n", ""),
 ("rank-keeps-every", R, "MarketRecord.ranked_on >= month", "MarketRecord.ranked_on > now.date()"),
 ("rank-sealed-too", R, '            PriceProduct.kind == "card",\n', ""),
 ("rank-other-source", R, "            PriceProduct.provider == source,\n", ""),
 ("bas-budget", B, "ZERO) > budget:", "ZERO) > budget * 2:"),
 ("bas-character", B, "        <= profile.per_character\n", "        <= 99\n"),
 ("bas-set", B, "<= profile.per_set", "<= 99"),
 ("bas-most-cards", B, "MOST_CARDS = 25", "MOST_CARDS = 1000"),
 ("bas-card-share", B, "if any(card.cost > one for card in cards):", "if False:"),
 ("bas-market-share", B, "all(cost <= max(one, budget * profile.market_share) for cost in markets.values())", "True"),
 ("bas-aversion", B, "profile.aversion * min(ZERO, card.net.low)", "ZERO"),
 ("bas-improve-off", B, "found = [_improved(_filled(order, budget, profile), able, budget, profile) for order in orders]", "found = [_filled(order, budget, profile) for order in orders]"),
 ("bas-considered", B, "CONSIDERED = 150", "CONSIDERED = 12"),
 ("bas-small", B, "SMALL = Decimal(55)", "SMALL = Decimal(110)"),
 ("bas-range-low-is-middle", B, "low=sum((card.net.low for card in best), ZERO)", "low=sum((card.net.middle for card in best), ZERO)"),
 ("bas-range-high-low", B, "high=sum((card.net.high for card in best), ZERO)", "high=sum((card.net.low for card in best), ZERO)"),
 ("out-dearest", O, "DEAREST = Decimal(250)", "DEAREST = Decimal(2000)"),
 ("out-op-en-52", O, '_range("-0.37", "0.59", "4.84")', '_range("-0.37", "0.95", "4.84")'),
 ("out-band-off", O, "if score >= band)", "if score >= 0)"),
 ("app-landed", A, "cost = terms.landed(price)", "cost = price"),
 ("app-selling", A, "left(price * (1 + part), costs, lambda _: Decimal(0)) - cost", "price * (1 + part) - cost"),
 ("buy-tax-rate", BS, 'Decimal("0.18"), Decimal(75)', 'Decimal("0.08"), Decimal(75)'),
 ("buy-tax-from", BS, 'Decimal("0.18"), Decimal(75)', 'Decimal("0.18"), Decimal(150)'),
 ("rul-tax-never", BR, "if order > self.tax_from else order", "if False else order"),
 ("api-budget-not-converted", API_, "budget=query.budget / rate", "budget=query.budget"),
]
def test(names, extra=()):
    env = dict(os.environ, PYTHONPATH=str(API / "src"), PYTHONDONTWRITEBYTECODE="1")
    out = subprocess.run([PY, "-m", "pytest", "-p", "no:cacheprovider", "-q", "-x", *extra, *names], cwd=API, env=env,
                         capture_output=True, text=True)
    return out.returncode, re.findall(r"^(?:FAILED|ERROR) (\S+)", out.stdout, re.M), out.stdout[-600:]
if __name__ == "__main__":
    where = subprocess.run([PY, "-c", "import gradeorsell;print(gradeorsell.__file__)"], text=True, capture_output=True,
                           env=dict(os.environ, PYTHONPATH=str(API / "src"))).stdout
    assert "/lab/security/mut/" in where, where
    file = LAB / "mutants.json"
    done = json.loads(file.read_text()) if file.exists() else {}
    if "baseline" not in done:
        code, failed, tail = test(TESTS); assert code == 0, tail; done["baseline"] = "pass"
    for name, path, old, new in M:
        if (sys.argv[1:] and name not in sys.argv[1:]) or name in done: continue
        target = MOD / path; before = target.read_text()
        assert before.count(old) == 1, (name, before.count(old))
        target.write_text(before.replace(old, new)); began = time.time()
        try: code, failed, tail = test(TESTS)
        finally: target.write_text(before)
        done[name] = {"killed": code == 1, "code": code, "by": failed, "s": round(time.time() - began)}
        if code not in (0, 1): done[name]["tail"] = tail
        print(name, done[name], flush=True); file.write_text(json.dumps(done, indent=1))
