import json,subprocess,random,re
from datetime import date; from decimal import Decimal as D; from collections import Counter,defaultdict
from gradeorsell.modules.intelligence.identity import *
from gradeorsell.modules.intelligence.identity import _KNOWN,_plain,_DON
Q="""select json_build_object('id',p.id,'g',p.game_slug||' '||p.language,'name',p.name,'set',p.set_name,'code',p.set_code,'rar',p.rarity,'fin',p.finish,'t',p.traits->'type','a',p.amount,'low',p.low,'rel',p.released_on,'first',(select min(observed_at)::date from price_snapshots s where s.product_id=p.id and s.amount>0),'num',p.number) from price_products p where kind='card' and amount>=5"""
import os,pickle
F='/tmp/v2p1.pkl'
if not os.path.exists(F):
    o=subprocess.run(['psql','postgresql://gos_owner:owner@localhost/gos_lab','-Atc',Q],capture_output=True,text=True,check=True).stdout
    pickle.dump([json.loads(l) for l in o.splitlines()],open(F,'wb'))
R=pickle.load(open(F,'rb'))
ty=lambda r:' '.join(r['t'] or [])
