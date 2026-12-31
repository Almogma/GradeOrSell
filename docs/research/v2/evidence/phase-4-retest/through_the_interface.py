"""Copy into apps/api/tests to run. Two questions through the interface; they print and do not judge."""
from test_market_intelligence import *  # noqa
from test_market_intelligence import market, ada, to_grade, publish, source  # noqa
for _n in [n for n in dir() if n.startswith("test_")]: del globals()[_n]

def test_one_validated_engine_does_not_vouch_for_another(market, ada, monkeypatch):
    sell(4, low="0.76", part="1.24"); ranked()
    proven = {n: replace(m, state="validated" if n in ("valuation","grading") else m.state) for n, m in registry.MODELS.items()}
    monkeypatch.setattr(registry, "MODELS", proven)
    f = seen(ada, budget="1000", mode="validated")
    print("ONLY GRADING VALIDATED:", [(m["engine"], m["state"]) for m in f["models"]], [c["status"] for c in f["explorer"]["cards"]], [c["status"] for c in f["undervalued"]])

def test_pause_leaks_the_grading_verdict(to_grade, ada, monkeypatch):
    collect(get_redis())
    with session_scope() as s:
        card = s.scalars(select(MarketCard.product_id).where(MarketCard.facts.is_not(None))).one()
    monkeypatch.setattr(service, "IS_PAUSED", True)
    c = evidence(ada, str(card))["card"]
    print("PAUSED: grading", c["grading"], "score", c["scores"]["grading_economics"])
