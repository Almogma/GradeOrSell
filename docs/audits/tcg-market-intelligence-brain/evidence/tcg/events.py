"""events.py <signal day (a Tuesday)> <regex set> <regex name> : score, safeguards then, price path after"""
from common import *
import warnings;warnings.filterwarnings('ignore')
def near(d):
    d=date.fromisoformat(d); fs=sorted(date.fromisoformat(x.stem) for x in (D/'days').glob('*.parquet')); return max(x for x in fs if x<=d)
def path(d,cat,sets,names,weeks=(4,8,13,20,26),n=14,minp=20):
    t=near(d); r=ranked(str(t)); f=frame(str(t)); m={w:day(t+timedelta(7*w)).mkt for w in weeks if (D/'days'/f'{t+timedelta(7*w)}.parquet').exists()}
    x=f[(f['cat']==cat)&f.set.str.contains(sets)&f.name.str.contains(names)&(f.mkt>=minp)].join(r[['score','jumped','p_comparables','p_offers']])
    for w,s in m.items(): x[f'w{w}']=(s.reindex(x.index)/x.mkt-1).round(2)
    x=x.sort_values('mkt',ascending=False); print('\n###',t,sets,names,'released',x.rel.unique()[:3]); c=['name','rarity','mkt','low','month','score','jumped']+[f'w{w}' for w in m]
    print(x[c].head(n).round(2).to_string(index=False))
    allr=r[(r['cat']==cat)]; print('n',len(x),'ranked',x.score.notna().sum(),'>=80',(x.score>=80).sum(),'median set', {w:round(float(x[f'w{w}'].median()),2) for w in m}, 'ranked of set',{w:round(float(x[x.score.notna()][f'w{w}'].median()),2) for w in m},'median market ranked',{w:round(float((s.reindex(allr.index)/allr.mkt-1).median()),2) for w,s in m.items()},'score>=80 market',{w:round(float((s.reindex(allr[allr.score>=80].index)/allr[allr.score>=80].mkt-1).median()),2) for w,s in m.items()})
    return x
if __name__=='__main__':
    path('2026-07-07',3,'Destined Rivals','')
    path('2026-08-11',3,'Shrouded Fable','')
    path('2026-09-08',3,'Prismatic Evolutions','')
    path('2026-06-02',3,'^(Base Set|Aquapolis|Neo Destiny|SM - Team Up|SV02|Fusion|SWSH08|Triumphant|EX Unseen Forces)','(^Charizard|Lugia|Shining Celebi|Pikachu & Zekrom|Magikarp|Scizor ex|Gengar|Mew VMAX|^Pikachu$)',n=40)
    path('2026-08-04',68,'','(When You|For Fun|Newgate|Sabo \(004)',n=10)
