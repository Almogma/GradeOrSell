Q() { psql postgresql://gos_owner:owner@localhost:5432/gos_ux -qAtc "$1"; }
RR() { (cd /home/user/GradeOrSell/apps/api && uv run --no-sync python /home/user/audit/lab/ux/rerank.py 2>&1 | tail -1); }
cd /home/user/audit/lab/ux/web
echo "== flood: many new tens; and a checked card with only 20 graded copies"
A=$(Q "select product_id from market_signals s join price_products p on p.id=s.product_id where set_name='Invented Set 3' and p.number='PO02-001' and language='en'")
B=$(Q "select id from price_products where number='PO01-003' and language='en'")
Q "insert into market_cards(product_id,provider,entry,ten_estimate,facts,checked_at) select '$A',provider,entry,ten_estimate,jsonb_set(jsonb_set(facts,'{new_tens}','120'),'{sold,10}',(select jsonb_agg(jsonb_build_array((now()-interval '3 day')::date,'500')) from generate_series(1,7))),now() from market_cards where facts->'quarter'->>'10'='7' limit 1 on conflict(product_id) do update set facts=excluded.facts"
Q "insert into market_cards(product_id,provider,entry,ten_estimate,facts,checked_at) select '$B',provider,entry,ten_estimate,jsonb_set(facts,'{graded}','{\"ten\":9,\"nine\":9,\"total\":20,\"grades\":{}}'),now() from market_cards where facts->'quarter'->>'10'='7' limit 1 on conflict(product_id) do update set facts=excluded.facts"
node scen.mjs flood "budget=1000" "PO02-001" | grep -A4 "Keep it raw or"
node scen.mjs fewgraded "budget=1000" "PO01-003" | grep -A4 "Keep it raw or"
echo "== shekels: an order of \$45 pays no import tax"
Q "insert into exchange_rates values (current_date,'USD',1.1),(current_date,'ILS',4.07) on conflict do nothing"
python3 - <<'P'
import sys; sys.path.insert(0,"/home/user/audit/lab/ux")
from api import *
for cur in ("USD","ILS"):
    patch("/me/preferences", {"currency":cur}); f=get(budget=1000 if cur=="USD" else 3700)
    r=f["opportunities"]; t=[o for o in r if float(o["cost"])/float(o["pay"])>1.12 and float(o["cost"])>75]
    rate=1 if cur=="USD" else 3.7
    print(cur,"cards",len(r),"with the import tax caution",len(t),"of these really taxed (order over $75)",sum(float(o["pay"])/rate+5>75.001 for o in t))
P
node scen.mjs shekel "budget=3700" "PO01-000" | grep -B2 -A6 "go wrong"
node scen.mjs shekel-basket "budget=3700" | head -14
python3 -c "
import sys; sys.path.insert(0,'/home/user/audit/lab/ux')
from api import *; patch('/me/preferences', {'currency':'USD'})"
echo "== all prices last seen 45 days ago, ranked today"
Q "update price_products set seen_at=now()-interval '45 days'"; RR
node scen.mjs stale "budget=1000" "PO02-001" > /tmp/st.txt; grep -n -i "stale\|old\|days\|seen\|Nov\|Dec" /tmp/st.txt
python3 -c "
import sys; sys.path.insert(0,'/home/user/audit/lab/ux')
from api import *; f=get(budget=1000); print('ranked_on',f['ranked_on'],'chosen',len(f['chosen']),'keys',sorted(f))"
