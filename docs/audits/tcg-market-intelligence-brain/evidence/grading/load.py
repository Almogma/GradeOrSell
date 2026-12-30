"""Join shared graded facts to raw prices of 2026-12-29 by group, number, name and variety. Output joined.pkl"""
import gzip,json,re,unicodedata,sys
import pandas as pd
L={}
for c in (3,68,85):
    try: L[c]=json.load(open(f'/home/user/audit/data/lists/{c}.json'))
    except FileNotFoundError: pass
print({c:(len(v['groups']),len(v['products'])) for c,v in L.items()})
print(L[68]['products'][500]); d=pd.read_parquet('/home/user/audit/data/days/2026-12-29.parquet'); print(d.head(),d.groupby('cat').size())
for l in gzip.open('market.sql.gz','rt'):
    p=l.split('\t')
    if len(p)==5 and p[0]!='game_slug' and 'COPY' not in l: print(l[:160].strip()); 
