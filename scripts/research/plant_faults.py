"""Breaks one rule at a time in a copy of the application, and sees whether a test notices.

The audit of 2026-12-30 did this with 66 faults, and 43 stayed unnoticed (SA-01). `AUDIT` has every
one of them by its name there: planted in the code of today, or with the reason why the rule is
gone. `NEW` and `PRICES` break the rules that version 2 added. Run it from the repository with the
test database up:

    python scripts/research/plant_faults.py [--of 2 --part 1] [name ...]

It needs the variables GOS_TEST_* that the tests need. Parts that run at once need a database each.
Prints one line for each fault, and "MISSED" when no test failed.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).parents[2]
API = ROOT / "apps/api"
MODULES = "src/gradeorsell/modules"
PURE = (
    "test_architecture",
    "test_card_identity",
    "test_engines",
    "test_golden_dataset",
    "test_market_signals",
    "test_price_integrity",
    "test_shadow",
    "test_valuation",
    "test_economics",
)
"""They need no database, and without the fixtures of the others they take seconds."""
STORED = (
    "test_market_lists",
    "test_own_share",
    "test_market_intelligence",
    "test_shadow_trading",
    "test_ready",
    "test_worth_buying",
    "test_buy_alerts",
    "test_market_sales",
)


class Fault(NamedTuple):
    file: str
    old: str
    new: str


SERVICE, SIGNALS, RANKING, GATES, BUDGET, TRADING = (
    f"intelligence/{name}.py"
    for name in ("service", "signals", "ranking", "gates", "budget", "trading")
)
HEAT, VALUATION, INTEGRITY, UNDERVALUED, RANGE, SHADOW, LABORATORY, WEEKLY, ASSESSMENT = (
    f"intelligence/{name}.py"
    for name in (
        "heat",
        "valuation",
        "integrity",
        "undervalued",
        "grading_range",
        "shadow",
        "laboratory",
        "shadow_trading",
        "assessment",
    )
)
NO_PAST = "No gain of the past is shown or used any more"
NO_BASKET = "The basket that was optimised is gone. Cards are taken in their order, see budget.py"

AUDIT: dict[str, Fault | str] = {
    "svc-jumped": Fault(ASSESSMENT, '(card.jumped, "jumped")', '(False, "jumped")'),
    "svc-near": Fault(SERVICE, "low > signal.price * NEAR", "low > signal.price * 10"),
    "svc-near-1.5": Fault(SERVICE, "low > signal.price * NEAR", "low > signal.price * 3 / 2"),
    "svc-above-sales": Fault(SERVICE, "        or signal.product.is_above_sales\n", ""),
    "svc-dearest": NO_PAST,
    "svc-pay-market-only": Fault(WEEKLY, "return max(price, product.low or price)", "return price"),
    "svc-least-score": "A score puts no card into a list of the page any more",
    "svc-known-parts": "It chose the words of a reason, and those sentences are gone",
    "svc-game-filter": Fault(
        SERVICE,
        """        .order_by(PriceProduct.id)
    )
    if asked.game:""",
        """        .order_by(PriceProduct.id)
    )
    if False:""",
    ),
    "svc-language-filter": Fault(
        SERVICE,
        """PriceProduct.language == asked.language)
    return list(""",
        """PriceProduct.language != "")
    return list(""",
    ),
    "svc-horizon": NO_PAST,
    "svc-grading-caution": Fault(
        ASSESSMENT, "self.pick.offer.caution if self.pick else None", "None"
    ),
    "svc-grading-profit": Fault(SERVICE, 'and card.grading.verdict == "pays"', "and card.grading"),
    "svc-grading-budget": Fault(
        SERVICE, "        asked.budget,\n    )", "        Decimal(10**6),\n    )"
    ),
    "svc-grading-language": "One question to the database filters all lists: svc-language-filter",
    "svc-fitting-budget": NO_BASKET,
    "svc-movers-believed": Fault(
        HEAT, "if not Decimal(1) / TIMES <= 1 + card.month <= TIMES:", "if False:"
    ),
    "svc-movers-falling-swapped": Fault(SERVICE, "reverse=is_rise", "reverse=not is_rise"),
    "svc-week-is-month": Fault(
        RANKING,
        "for days in (DAY, WEEK, MONTH, QUARTER)",
        "for days in (DAY, MONTH, MONTH, QUARTER)",
    ),
    "svc-owned-zero": "The list that showed owned copies is gone",
    "svc-record-28": Fault(SERVICE, "timedelta(days=28)", "timedelta(days=1)"),
    "svc-record-high-band": Fault(SERVICE, "MarketRecord.score >= HIGH", "MarketRecord.score >= 0"),
    "sig-near": Fault(SIGNALS, "card.low <= card.price * NEAR", "card.low <= card.price * 2"),
    "sig-near-1.11": Fault(SIGNALS, 'NEAR = Decimal("1.1")', 'NEAR = Decimal("1.12")'),
    "sig-old-enough": Fault(
        SIGNALS, "OLD_ENOUGH = timedelta(days=365)", "OLD_ENOUGH = timedelta(days=300)"
    ),
    "sig-settled": Fault(SIGNALS, "SETTLED = timedelta(days=60)", "SETTLED = timedelta(days=0)"),
    "sig-unknown-0": Fault(SIGNALS, "NEUTRAL = 50.0", "NEUTRAL = 0.0"),
    "sig-unknown-100": Fault(SIGNALS, "NEUTRAL = 50.0", "NEUTRAL = 100.0"),
    "sig-jump": Fault(
        SIGNALS, 'JUMP, LONG_JUMP = Decimal("0.25")', 'JUMP, LONG_JUMP = Decimal("0.32")'
    ),
    "sig-own-in-mean": Fault(
        SIGNALS,
        "for key, value in values.items() if key != own]",
        "for key, value in values.items()]",
    ),
    "sig-fewest-others": Fault(SIGNALS, "FEWEST_OTHERS = 5", "FEWEST_OTHERS = 1"),
    "sig-fewest-peers": Fault(SIGNALS, "FEWEST_PEERS = 4", "FEWEST_PEERS = 1"),
    "sig-drawn": Fault(SIGNALS, "DRAWN_TO_ZERO = 3", "DRAWN_TO_ZERO = 0"),
    "sig-comparables-sign": Fault(SIGNALS, "else fair - own)", "else own - fair)"),
    "sig-offers-sign": Fault(
        SIGNALS, "log(min(low, price) / price)", "log(price / min(low, price))"
    ),
    "sig-breadth-off": Fault(
        SIGNALS, "others_of_it if character else None)", "0 if character else None)"
    ),
    "sig-breadth-sign": Fault(
        SIGNALS, "others_of_it if character else None)", "-others_of_it if character else None)"
    ),
    "sig-compared": Fault(SIGNALS, "COMPARED = Decimal(10)", "COMPARED = Decimal(20)"),
    "sig-followed": Fault(SIGNALS, "FOLLOWED = Decimal(5)", "FOLLOWED = Decimal(20)"),
    "rank-quarter": Fault(HEAT, "QUARTER = 1, 7, 30, 91", "QUARTER = 1, 7, 30, 30"),
    "rank-month-is-quarter": Fault(
        RANKING, "month_ago=earlier.get(MONTH)", "month_ago=earlier.get(QUARTER)"
    ),
    "rank-no-delete-old": Fault(RANKING, "    session.execute(delete(MarketSignal))\n", ""),
    "rank-keeps-every": Fault(
        RANKING, "ranked_on >= now.date().replace(day=1)", "ranked_on > now.date()"
    ),
    "rank-sealed-too": Fault(RANKING, '            PriceProduct.kind == "card",\n', ""),
    "rank-other-source": Fault(RANKING, "            PriceProduct.provider == source,\n", ""),
    "bas-budget": Fault(BUDGET, "spent + card.cost > budget", "spent + card.cost > budget * 2"),
    "bas-character": Fault(BUDGET, ">= limits.per_character", ">= 99"),
    "bas-set": Fault(BUDGET, ">= limits.per_set", ">= 99"),
    "bas-most-cards": Fault(BUDGET, "most_cards: int = 25", "most_cards: int = 1000"),
    "bas-card-share": Fault(BUDGET, "card.cost > one_card", "False"),
    "bas-market-share": Fault(BUDGET, "markets[card.market] + card.cost > one_market", "False"),
    "bas-aversion": NO_BASKET,
    "bas-improve-off": NO_BASKET,
    "bas-considered": NO_BASKET,
    "bas-small": Fault(BUDGET, "SMALL = Decimal(50)", "SMALL = Decimal(110)"),
    "bas-range-low-is-middle": NO_PAST,
    "bas-range-high-low": NO_PAST,
    "out-dearest": NO_PAST,
    "out-op-en-52": NO_PAST,
    "out-band-off": NO_PAST,
    "app-landed": Fault(TRADING, "return self.terms.landed(price)", "return price"),
    "app-selling": Fault(TRADING, "return resale_of(value, self.costs)", "return value"),
    "buy-tax-rate": Fault(
        "buying/service.py", 'Decimal("0.18"), Decimal(75)', 'Decimal("0.08"), Decimal(75)'
    ),
    "buy-tax-from": Fault(
        "buying/service.py", 'Decimal("0.18"), Decimal(75)', 'Decimal("0.18"), Decimal(150)'
    ),
    "rul-tax-never": Fault(
        "buying/rules.py", "if order > self.tax_from else order", "if False else order"
    ),
    "api-budget-not-converted": Fault(
        "intelligence/api.py", "budget=query.budget / rate", "budget=query.budget"
    ),
}

NEW: dict[str, Fault] = {
    "gate-identity": Fault(GATES, "    if card.oddity:\n", "    if False:\n"),
    "gate-number": Fault(GATES, "elif not card.has_number:", "elif False:"),
    "gate-prints": Fault(GATES, 'elif "mixed_prints" in card.warnings:', "elif False:"),
    "gate-price": Fault(GATES, 'closed["price"] = refusal or "no_sales"', "pass"),
    "gate-fresh": Fault(
        GATES, 'if card.fault in ("stale", "currency", "no_history"):', "if False:"
    ),
    "gate-old-median": Fault(GATES, "today - value.until > MEDIAN_IS_OLD", "False"),
    "gate-confidence": Fault(GATES, 'value is None or value.confidence == "low"', "value is None"),
    "gate-sold": Fault(GATES, "card.sold is None or card.sold < SOME_SOLD", "False"),
    "gate-risk": Fault(
        GATES, "if serious := sorted(card.warnings & SERIOUS):", "if serious := []:"
    ),
    "gate-all-is-any": Fault(GATES, "return not self.closed", "return len(self.closed) < 5"),
    "gate-validated": Fault(
        GATES, 'return "verified" if is_validated else "experimental"', 'return "verified"'
    ),
    "gate-places": Fault(GATES, "HIGH_PLACE, MIDDLE = 80, 50", "HIGH_PLACE, MIDDLE = 60, 50"),
    "val-agrees": Fault(
        VALUATION, "is_same = agrees(evidence.price, found.amount)", "is_same = True"
    ),
    "val-fault": Fault(
        VALUATION,
        'if evidence.fault not in (None, "unconfirmed", "contradicted", "standing"):',
        "if False:",
    ),
    "val-few": Fault(VALUATION, "    if len(counted) < FEWEST:\n", "    if len(counted) < 2:\n"),
    "val-one-day": Fault(VALUATION, 'MOST_OF_A_DAY = Decimal("0.5")', "MOST_OF_A_DAY = Decimal(1)"),
    "val-recent": Fault(VALUATION, "if today - newest > RECENT:", "if False:"),
    "val-window": Fault(
        VALUATION, "if today - COUNTED <= sale.day <= today]\n    if not", "]\n    if not"
    ),
    "val-low-is-middle": Fault(VALUATION, "        low=low,\n", "        low=amount,\n"),
    "val-sure": Fault(VALUATION, "SURE = 0.9\n", "SURE = 0.5\n"),
    "val-mixed-conditions": Fault(
        VALUATION, "if sale.is_near_mint]\n    unstated", "]\n    unstated"
    ),
    "val-confident": Fault(VALUATION, "is_near_mint and sales >= MANY and places > 1 and", ""),
    "int-fresh": Fault(INTEGRITY, "FRESH = timedelta(days=3)", "FRESH = timedelta(days=30)"),
    "int-stands": Fault(INTEGRITY, "STANDS = timedelta(weeks=8)", "STANDS = timedelta(weeks=80)"),
    "int-agrees": Fault(INTEGRITY, 'AGREES = Decimal("0.25")', 'AGREES = Decimal("0.6")'),
    "int-older": Fault(INTEGRITY, "OLDER_THAN = 2017", "OLDER_THAN = 2000"),
    "deal-low": Fault(UNDERVALUED, "route.resale(value.low)", "route.resale(value.amount)"),
    "deal-cheap": Fault(UNDERVALUED, "self.gap > 0 and not self.is_too_cheap", "self.gap > 0"),
    "deal-cost": Fault(UNDERVALUED, "gap=resale - cost", "gap=resale - asked"),
    "trade-postage": Fault(TRADING, "else fixed + POSTAGE", "else fixed"),
    "range-careful": Fault(RANGE, "if self.careful.average > 0:", "if self.usual.average > 0:"),
    "range-rejected": Fault(RANGE, "+ refused * rejected", ""),
    "range-ten-low": Fault(RANGE, "min(low, middle)", "middle"),
    "heat-hype": Fault(HEAT, "if card.month > JUMP or week > SPIKE or", "if week > SPIKE or"),
    "heat-spike": Fault(HEAT, 'SPIKE = Decimal("0.15")', "SPIKE = Decimal(9)"),
    "heat-few-cards": Fault(HEAT, "if one.cards >= FEWEST_CARDS}", "}"),
    "svc-paused": Fault(SERVICE, "known = [] if IS_PAUSED else", "known ="),
    "svc-not-eligible": Fault(
        SERVICE, "card.deal.pays and card.verdict.is_eligible", "card.deal.pays"
    ),
    "svc-mode": Fault(SERVICE, '    if asked.mode == "validated":\n', "    if False:\n"),
    "bas-order": Fault(
        BUDGET, "    for card in choices:", "    for card in reversed(list(choices)):"
    ),
    "shadow-gates": Fault(SHADOW, "not self.has_gates or", "True or"),
    "shadow-dearer": Fault(SHADOW, "if next_look > pay * DEARER:", "if False:"),
    "shadow-best-price": Fault(
        SHADOW, '"bought", max(pay, next_look)', '"bought", min(pay, next_look)'
    ),
    "shadow-grading-free": Fault(
        SHADOW,
        "card.cost + ((card.grading_cost or Decimal(0)) if strategy.is_graded else Decimal(0))",
        "card.cost",
    ),
    "lab-slip": Fault(LABORATORY, "costs.resale(price * SLIP)", "costs.resale(price)"),
    "lab-gross": Fault(LABORATORY, "net = costs.resale(price * SLIP)", "net = price"),
    "lab-forgets-unpriced": Fault(
        LABORATORY,
        "paid, fees, is_priced=False)",
        "paid, fees, one.paid, one.paid, is_priced=False)",
    ),
    "lab-overspends": Fault(LABORATORY, "if paid > left:", "if False:"),
    "lab-overlap": Fault(LABORATORY, "if day >= free_from:", "if True:"),
    "lab-graded-early": Fault(LABORATORY, "not strategy.is_graded or days >= GRADED_AFTER", "True"),
    "weekly-late": Fault(WEEKLY, "<= passed <= timedelta(days=days) + LATE", "<= passed"),
    "weekly-no-prices": Fault(WEEKLY, "if priced < LEAST_PRICED * len(ids):", "if False:"),
    "weekly-old-price": Fault(WEEKLY, 'frozenset({"stale", ', "frozenset({"),
    "weekly-replay": Fault(WEEKLY, "is_replay=made_on != now.date()", "is_replay=False"),
    "weekly-every-day": Fault(WEEKLY, "if last and today - last < EVERY:", "if last == today:"),
}


PRICES = {
    "price-old-sales-count": Fault(
        "intelligence/valuation.py", "COUNTED = timedelta(days=90)", "COUNTED = timedelta(days=100)"
    ),
    "price-newest-sale": Fault(
        "intelligence/valuation.py", "    if today - newest > RECENT:", "    if False:"
    ),
    "price-fewest": Fault("intelligence/valuation.py", "FEWEST = 5", "FEWEST = 4"),
    "price-one-day": Fault(
        "intelligence/valuation.py",
        'MOST_OF_A_DAY = Decimal("0.5")',
        'MOST_OF_A_DAY = Decimal("0.7")',
    ),
    "price-contradicted": Fault(
        "intelligence/valuation.py",
        "is_same = agrees(evidence.price, found.amount)",
        "is_same = True",
    ),
    "price-fault": Fault(
        "intelligence/valuation.py",
        'if evidence.fault not in (None, "unconfirmed", "contradicted", "standing"):',
        "if False:",
    ),
    "price-fault-allowed-standing": Fault(
        "intelligence/valuation.py",
        '(None, "unconfirmed", "contradicted", "standing")',
        '(None, "unconfirmed")',
    ),
    "price-kinds-mixed": Fault(
        "intelligence/valuation.py",
        "unstated = [sale for sale in evidence.sales if not sale.is_near_mint]",
        "unstated = list(evidence.sales)",
    ),
    "price-range": Fault(
        "intelligence/valuation.py", "index = min(sure, quarter)", "index = quarter"
    ),
    "price-middle-age-of-the-sales": Fault(
        "intelligence/valuation.py", "    if found.days > COUNTED.days:", "    if False:"
    ),
    "price-middle-day-it-was-read": Fault(
        "intelligence/valuation.py", "    if today - found.seen_on > RECENT:", "    if False:"
    ),
    "price-high-needs-two-places": Fault("intelligence/valuation.py", " and places > 1", ""),
    "price-gather-near-mint": Fault(
        "intelligence/evidence.py",
        'is_near_mint=sale.condition == "near_mint"',
        "is_near_mint=True",
    ),
    "price-gather-mixed-prints": Fault("intelligence/evidence.py", " or found.mixes_prints", ""),
    "price-gather-currency-of-a-median": Fault(
        "intelligence/evidence.py", " or found.currency != CURRENCY", ""
    ),
    "price-gather-moved-on": Fault(
        "intelligence/evidence.py", "moved_on=moved.get(product.id)", "moved_on=None"
    ),
    "price-ranking-second": Fault(
        "intelligence/ranking.py",
        "            second=evidence.second(known[product.id], today),\n",
        "",
    ),
    "price-to-confirm-ranked-first": Fault(
        "intelligence/ranking.py",
        "[*ranked, *(item.id for item in dear)]",
        "[*(item.id for item in dear), *ranked]",
    ),
    "price-held-back-counted": Fault(
        "market_sales/service.py", "            MarketSale.held_back.is_(None),\n", ""
    ),
    "price-grade-not-checked": Fault(
        "market_sales/checking.py",
        "if sale.grading_company or sale.grade is not None:",
        "if False:",
    ),
    "price-language": Fault("market_sales/checking.py", " and speaks", ""),
    "price-repeated": Fault(
        "market_sales/checking.py", '"repeated" if same in seen else None', "None"
    ),
    "price-worn-at-tcgplayer": Fault(
        "market_sales/checking.py",
        'return None if sale.condition in (None, "near_mint") else "worn"',
        "return None",
    ),
    "price-strangers": Fault(
        "market_sales/registry.py", "None if settings.is_for_strangers else ", ""
    ),
    "price-budget": Fault(
        "market_sales/collect.py", "                budget.spend(utcnow())\n", ""
    ),
    "price-told-to-wait": Fault(
        "market_sales/collect.py",
        "                budget.wait(error.seconds)\n",
        "                pass\n",
    ),
    "price-refund-not-counted-by-source": Fault(
        "market_sales/pokeinvest.py", ' or sale["status"] != "counted"', ""
    ),
    "price-web-address": Fault(
        "market_sales/pokeinvest.py", ' if url.startswith("https://") else ""', ""
    ),
    "price-graded-sale-day": Fault(
        "buying/collect.py",
        "        sold_on=sale.sold_on,\n        price=sale.amount",
        "        sold_on=utcnow().date(),\n        price=sale.amount",
    ),
    "price-future-sale": Fault(
        "intelligence/valuation.py",
        "today - COUNTED <= sale.day <= today]\n    if not counted",
        "today - COUNTED <= sale.day]\n    if not counted",
    ),
    "price-future-sale-denies": Fault(
        "intelligence/valuation.py",
        "today - COUNTED <= sale.day <= today]\n    middle",
        "today - COUNTED <= sale.day]\n    middle",
    ),
    "price-failed-not-noted": Fault(
        "market_sales/collect.py", "                redis.set(failed, 1, ex=FAILED_AGAIN)\n", ""
    ),
    "price-failed-not-skipped": Fault(
        "market_sales/collect.py", "if redis.exists(failed):", "if False:"
    ),
    "price-one-failure-ends": Fault(
        "market_sales/collect.py",
        "if failures >= MOST_FAILURES:\n                    break",
        "if True:\n                    break",
    ),
    "price-never-gives-up": Fault(
        "market_sales/collect.py",
        "                if failures >= MOST_FAILURES:\n                    break\n",
        "",
    ),
    "price-silent-failure": Fault(
        "market_sales/collect.py",
        "if failures >= MOST_FAILURES or (failures and not asked):",
        "if False:",
    ),
    "price-row-not-reset": Fault("market_sales/collect.py", "            failures = 0\n", ""),
    "price-edition-said": Fault(
        "market_sales/checking.py", 'if said - wanted - {"unlimited"}:', "if False:"
    ),
    "price-edition-wanted": Fault(
        "market_sales/checking.py", 'return "unclear" if wanted - said else None', "return None"
    ),
    "price-another": Fault(
        "market_sales/checking.py",
        "    if {word.casefold() for word in _ANOTHER.findall(title)} - {",
        "    if False and {word.casefold() for word in _ANOTHER.findall(title)} - {",
    ),
    "price-not-understood": Fault(
        "market_sales/checking.py", 'if sale.condition == "not_understood":', "if False:"
    ),
    "price-gather-fault": Fault(
        "intelligence/evidence.py",
        "fault=price_fault(_Dated(product, moved.get(product.id)), today)",
        "fault=None",
    ),
    "price-gather-held-back": Fault(
        "intelligence/evidence.py", "held_back=held_back.get(product.id, {})", "held_back={}"
    ),
    "price-gather-asked": Fault("intelligence/evidence.py", "asked=product.low", "asked=None"),
    "price-gather-priced": Fault(
        "intelligence/evidence.py", "priced_on=product.seen_at.date(),", "priced_on=today,"
    ),
    "price-gather-day": Fault(
        "intelligence/evidence.py", "day=sale.sold_on", "day=sale.retrieved_at.date()"
    ),
    "price-gather-place": Fault(
        "intelligence/evidence.py", "marketplace=sale.marketplace", 'marketplace=""'
    ),
    "price-deny": Fault("intelligence/evidence.py", "else denied_by(evidence, today)", "else None"),
    "price-deny-few": Fault(
        "intelligence/valuation.py", "ENOUGH_TO_DENY = 3", "ENOUGH_TO_DENY = 2"
    ),
    "price-deny-agreeing": Fault(
        "intelligence/valuation.py",
        "found if found is not None and not agrees(evidence.price, found) else None",
        "found",
    ),
    "price-mixed-flag": Fault(
        "pricing/medians.py",
        "            mixes_prints=row.mixes_prints,\n        )\n        for ours",
        "            mixes_prints=False,\n        )\n        for ours",
    ),
    "price-graded-as-raw": Fault(
        "market_sales/service.py",
        "MarketSale.held_back.is_(None),\n            MarketSale.grade.is_(None),",
        "MarketSale.held_back.is_(None),",
    ),
}
"""How a price is held against real sales, and how those are read and checked."""


def _with(line: str) -> str:
    return f"\n\ndef _planted(session, product):\n    {line}\n\n\ndef "


ARCHITECTURE = {
    "arch-row-of-another": Fault(
        SERVICE, "\n\ndef is_available(", _with("product.amount = None") + "is_available("
    ),
    "arch-sql-as-text": Fault(
        RANKING,
        "\n\ndef refresh(",
        _with('session.execute(text("delete from price_products"))') + "refresh(",
    ),
    "arch-query-in-api": Fault(
        "intelligence/api.py",
        "\n\ndef printing_of(",
        _with("session.query(PriceProduct).delete()") + "printing_of(",
    ),
}
"""The three that the test of the architecture did not see (SA-09)."""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("names", nargs="*")
    parser.add_argument("--of", type=int, default=1)
    parser.add_argument("--part", type=int, default=0)
    asked = parser.parse_args()
    planted = {
        name: one
        for name, one in {**AUDIT, **NEW, **PRICES, **ARCHITECTURE}.items()
        if isinstance(one, Fault)
    }
    unknown = [
        name
        for name, one in planted.items()
        if (API / MODULES / one.file).read_text().count(one.old) != 1
    ]
    if unknown:
        sys.exit(f"The code of these has changed: {', '.join(unknown)}")
    names = asked.names or list(planted)[asked.part :: asked.of]
    with tempfile.TemporaryDirectory() as folder:
        # `tests/test_golden_dataset.py` and others read the documents of the repository.
        copy = Path(folder) / "apps/api"
        shutil.copytree(
            API, copy, ignore=shutil.ignore_patterns(".venv", "__pycache__", ".*_cache")
        )
        (Path(folder) / "docs").symlink_to(ROOT / "docs")
        if by := _noticed_by(copy):
            sys.exit(f"This one fails without any fault: {by}")
        for name in names:
            began, one = time.monotonic(), planted[name]
            path = copy / MODULES / one.file
            before = path.read_text()
            path.write_text(before.replace(one.old, one.new))
            by = _noticed_by(copy)
            path.write_text(before)
            print(f"{name:28} {by or 'MISSED':80} {time.monotonic() - began:4.0f} s", flush=True)


def _noticed_by(copy: Path) -> str:
    """The first test that fails, or nothing. Those without a database go first, in seconds."""
    for tests, options in ((PURE, ["--noconftest"]), (STORED, [])):
        # The interpreter of the environment, with the code of the copy.
        run = subprocess.run(  # noqa: S603
            [
                str(API / ".venv/bin/python"),
                *("-m", "pytest", "-qx", "--no-header", "--tb=no", "-p", "no:cacheprovider"),
                *options,
                *(f"tests/{name}.py" for name in tests),
            ],
            cwd=copy,
            env={**os.environ, "PYTHONPATH": str(copy / "src"), "PYTHONDONTWRITEBYTECODE": "1"},
            capture_output=True,
            text=True,
            check=False,
        )
        if run.returncode:
            lines = [
                line for line in run.stdout.splitlines() if line.startswith(("FAILED", "ERROR"))
            ]
            return lines[0].split(" - ")[0].split("/")[-1] if lines else run.stdout[-300:]
    return ""


if __name__ == "__main__":
    main()
