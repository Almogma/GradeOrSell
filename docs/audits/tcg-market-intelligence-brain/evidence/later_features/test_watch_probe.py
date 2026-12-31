from test_watchlist import *; from test_watchlist import nami, watch  # noqa
from decimal import Decimal
def setp(pid, **v):
    with session_scope() as s: s.execute(update(PriceProduct).where(PriceProduct.id == pid).values(**v))
def test_rise_told_as_fall(watch, nami, ada):
    setp(nami, amount=Decimal(114), sold=Decimal(100)); watch("raw","below","105")
    print("before", watched(ada)[0]["now"], check())
    setp(nami, amount=Decimal(116)); print("market price rose 114->116:", watched(ada)[0]["now"], check())
    print(alerts(ada, kind="watch")[0]["watch"])
def test_already_there(watch, ada):
    watch("raw","below","150"); print("already below 150 at 100 ->", check(), alerts(ada, kind="watch")[0]["watch"]["direction"])
def test_no_entry(ada, nami, market):
    plain=[x for x in found(ada,"nami") if x["printing"]["id"]!=nami][0]; pid=plain["printing"]["id"]
    assert ada.post(LIST,json={"product_id":pid,"grade":"10","direction":"below","amount":"5"}).status_code==204
    with session_scope() as s: s.execute(__import__("sqlalchemy").delete(MarketCard).where(MarketCard.product_id==pid))
    for _ in range(3): look_up()
    print("unmatched:", watched(ada)[0]["now"], [k for k in watched(ada)[0]])
def test_stale(watch, nami, ada):
    print("columns", [c.name for c in PriceProduct.__table__.columns]); watch("raw","below","150"); print(watched(ada)[0]["now"])
