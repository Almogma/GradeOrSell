from load import *; from gradeorsell.modules.intelligence.signals import *; import pickle,sys
T=date(2026,12,29); num=lambda v:None if v is None else D(str(v))
P=defaultdict(dict)
import subprocess
def run(rows):
    out={}
    for g in ('one-piece en','pokemon en','pokemon ja'):
        L=[]
        for r in rows:
            if r['g']!=g: continue
            k=dict(key=r['id'],name=r['name'],set_name=r['set'],rarity=r['rar'] or '',finish=r['fin'] or '',price=num(r['a']),low=num(r['low']),released_on=r['rel'] and date.fromisoformat(r['rel']),month_ago=num(r['m']),quarter_ago=num(r['q']))
            if 'card_type' in Listing.__dataclass_fields__: k|=dict(card_type=ty(r),first_priced_on=date.fromisoformat(r['first']) if r['first'] else T)
            L.append(Listing(**k))
        out[g]=rank(L,T)
    return out
