"""Loads the lab's public PSA sales (555 printings) with the application's own reader."""
import json,subprocess
from datetime import date
from gradeorsell.modules.buying import facts
Q="select json_build_object('name',p.name,'set',p.set_name,'num',p.number,'game',p.game_slug,'lang',p.language,'raw',p.amount,'rel',p.released_on,'est',m.ten_estimate,'entry',m.entry,'facts',m.facts) from market_cards m join price_products p on p.id=m.product_id"
rows=[json.loads(l) for l in subprocess.run(['psql','postgresql://gos_owner:owner@localhost/gos_lab','-Atc',Q],capture_output=True,text=True,check=True).stdout.splitlines()]
TODAY=date(2026,12,30)
