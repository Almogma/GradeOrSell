import gradeorsell.main; import pickle; from datetime import datetime,date,UTC; from sqlalchemy import create_engine; from sqlalchemy.orm import Session
from gradeorsell.modules.intelligence import ranking as K; from gradeorsell.modules.pricing import history; from gradeorsell.modules.intelligence.signals import rank
e=create_engine('postgresql+psycopg://gos_owner:owner@localhost/gos_lab'); now=datetime(2026,12,29,22,tzinfo=UTC); N=pickle.load(open('/tmp/new.pkl','rb'))
with Session(e) as s:
    src=s.connection().exec_driver_sql("select provider from price_products limit 1").scalar()
    for m,(g,v) in zip(K.MARKETS,N.items()):
        p=K._products(s,src,m); ea=history.earlier_prices(s,p,[K.WEEK,K.MONTH,K.QUARTER],now); f=history.first_priced(s,p)
        r=rank([K._listing(x,ea.get(x.id,{}),f.get(x.id,now.date())) for x in p],now.date()); a={str(x.key) for x in r}; b={k for k,*_ in v}
        by={x.id:x for x in p}; print(m,len(r),'young',sum((now.date()-f[x.key]).days<365 for x in r),'mine',len(b),'both',len(a&b))
