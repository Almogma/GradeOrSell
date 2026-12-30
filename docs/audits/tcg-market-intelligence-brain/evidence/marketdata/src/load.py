import json,psycopg
def con(): 
    c=psycopg.connect("host=localhost dbname=gos_lab user=gos_owner password=owner"); c.read_only=True; return c
def ranked():
    with con() as c:
        cur=c.execute("""select p.id,p.external_id,p.game_slug,p.language,p.set_name,p.set_code,p.name,p.number,p.rarity,p.finish,p.released_on,p.amount,p.low,p.sold,
         m.score,m.jumped,m.week_ago,m.month_ago,m.facts,p.url from market_signals m join price_products p on p.id=m.product_id""")
        n=[d.name for d in cur.description]; return [dict(zip(n,r)) for r in cur.fetchall()]
def look(): return json.load(open('/home/user/audit/lab/look.json'))
