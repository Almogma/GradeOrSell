import sys,pandas as pd,pickle
from pathlib import Path
sys.path.insert(0,'/home/user/GradeOrSell/scripts/research')
sys.dont_write_bytecode=True
from panel import Panel,signals
p=Panel(Path('/home/user/audit/data')); s=signals(p,2)
s.to_parquet('/home/user/audit/lab/portfolio/sig.parquet')
pickle.dump(p,open('/home/user/audit/lab/portfolio/panel.pkl','wb'),protocol=5); print(len(s))
