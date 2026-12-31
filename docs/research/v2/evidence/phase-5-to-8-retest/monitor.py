"""Breaks the copy on purpose, one thing at a time, and asks the monitoring. Everything is rolled back."""
from datetime import timedelta
from sqlalchemy import text
from sqlalchemy.orm import Session
from sqlalchemy import create_engine; import os
from gradeorsell.core.clock import utcnow
from gradeorsell.core.config import get_settings
from gradeorsell.modules.intelligence import monitoring as m, ranking
from gradeorsell.modules.marketplaces.tcgcsv import _page_of
import gradeorsell.main  # all tables
e=create_engine(os.environ['GOS_MIGRATION_DATABASE_URL']); now=utcnow(); S=get_settings()
def ask(what,*sql):
    with Session(e) as s:
        for q in sql: r=s.execute(text(q)); 
        print(what,'|',{k:v for k,v in m.checks(s,now).items() if v},'| late or failing',[(j.worker,j.state) for j in m.jobs(s,S,now) if j.state in('late','failing')]); s.rollback()
ask('as it is')
ask('a fault on five ranked cards',"update price_products set fault='stale' where id in (select product_id from market_signals limit 5)")
ask('two rankings lost',"delete from market_rankings")
ask('half of the signals lost',"delete from market_signals where product_id in (select product_id from market_signals limit 500)")
ask('a price from next week',"update price_products set seen_at=now()+interval '7 days' where id in (select id from price_products limit 3)")
def again(what,*sql):
    with Session(e) as s:
        s.execute(text("update market_rankings set ranked_on=ranked_on-1")); s.execute(text("update market_signals set ranked_on=ranked_on-1"))
        for q in sql: s.execute(text(q))
        s.flush(); f=[n for n in dir(ranking) if n=='refresh']; ranking_fn=getattr(ranking,f[0]); print(what,f, ranking_fn(s,S,now)); print([(r.game_slug,r.language,str(r.kept),r.ranked,r.is_unusual) for r in m.latest_unusual(s)],[(h.ranking.game_slug,h.ranking.language,str(h.ranking.kept),h.ranking.ranked,h.ranking.is_unusual) for h in m.markets(s)]); s.rollback()
if __import__('sys').argv[1:]:
    again('nothing changed')
    again('every second card lost its price',"update price_products set amount=null where ('x'||right(id::text,1))::bit(4)::int%2=0")
for u in ('https://www.tcgplayer.com/product/5/x','javascript:alert(1)','https://www.tcgplayer.com.evil.example/p','https://evil.example/https://www.tcgplayer.com/','//evil.example',None,7,'https://www.tcgplayer.com@evil.example/'): print('address',u,'->',_page_of({'url':u,'productId':5}))
