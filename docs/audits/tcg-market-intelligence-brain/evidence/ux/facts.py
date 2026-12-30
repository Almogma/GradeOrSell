"""Which generated sentences are untrue for the card they stand under (all ranked cards of the invented market)."""
from collections import Counter, defaultdict
from statistics import median
import gradeorsell.models  # noqa
from gradeorsell.core.db import session_scope
from gradeorsell.modules.intelligence.models import MarketSignal
from gradeorsell.modules.intelligence.signals import version_of, character_of
from gradeorsell.modules.pricing.models import PriceProduct
with session_scope() as s:
    sig = s.query(MarketSignal).all(); c = Counter()
    allp = s.query(PriceProduct).all()
    kin = defaultdict(list); sets = defaultdict(int)
    for p in allp:
        kin[p.game_slug, p.language, p.rarity, p.set_name, character_of(p.name)].append(float(p.amount))
        if p.amount >= 10: sets[p.game_slug, p.language, p.set_name, p.rarity, p.finish, version_of(p.name)] += 1
    for x in sig:
        f, p = x.facts, x.product; part, un = f["parts"], f["unknown"]; price = float(x.price)
        hi = lambda k: k not in un and part[k] >= 60
        lo = lambda k: k not in un and part[k] < 40
        c["ranked"] += 1
        if hi("character"):
            c["for_character"] += 1; c["for_character but others FELL"] += f["character_change"] < 0
        if hi("comparables"):
            c["for_comparables"] += 1; c["for_comparables but comparable BELOW price"] += float(f["comparable"]) < price
            c["for_comparables: no other card of rarity+set+character"] += len(kin[p.game_slug, p.language, p.rarity, p.set_name, character_of(p.name)]) < 2
            c["for_comparables: market-wide fallback, not its set"] += sets[p.game_slug, p.language, p.set_name, p.rarity, p.finish, version_of(p.name)] < 4
        if lo("comparables"):
            c["against_dear"] += 1; c["against_dear but comparable ABOVE price"] += float(f["comparable"]) > price
        if hi("offers"):
            c["for_offers"] += 1; c["for_offers with offer >=5% below market"] += float(p.low) < price * .95
        if lo("offers"):
            c["against_crowded"] += 1; c["against_crowded with offer <5% below market"] += float(p.low) > price * .95
        if lo("character"): c["against_character"] += 1
        c["score 100"] += x.score == 100
    for k, v in c.items(): print(f"{v:4} {k}")
