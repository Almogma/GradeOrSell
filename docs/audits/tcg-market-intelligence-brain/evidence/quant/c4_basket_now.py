import sys; sys.path.insert(0,'/home/user/audit/lab/quant')
from e2e import *
refresh(); x=get()
for o in x['chosen']: print(o['printing']['name'],o['printing']['set_name'],o['score'],'price',o['price'][:6],'low',o['lowest_offer'][:6],'month',o['month_change'][:6],'char',o['character_change'],{k:round(v) for k,v in o['parts'].items()},'comparable',o['comparable'][:6],'peers',o['peers'],'usual',o['change']['middle'])
