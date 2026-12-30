from common import *
from collections import Counter
import runpy,io,contextlib
from gradeorsell.modules.intelligence.basket import *
from gradeorsell.modules.intelligence.appraisal import appraise
from gradeorsell.modules.buying.rules import Terms
from gradeorsell.modules.buying import service as bs
from gradeorsell.modules.grading.economics import Costs
with contextlib.redirect_stdout(io.StringIO()): who=runpy.run_path('/home/user/audit/lab/tcg/truth.py')['who']
r=pd.read_pickle('/tmp/tc_r.pkl')
AL={'monkey.d.luffy':'luffy','luffy-tarou':'luffy','lucy':'luffy','ace & sabo & luffy':'luffy','roronoa zoro':'zoro','zoro-juurou':'zoro','nami':'nami','o-nami':'nami','sanji':'sanji','sanji & pudding':'sanji','vinsmoke sanji':'sanji','san-gorou':'sanji','nico robin':'robin','ms. all sunday':'robin','o-robi':'robin','usopp':'usopp','uso-hachi':'usopp','sogeking':'usopp','tony tony.chopper':'chopper','chopa-emon':'chopper','brook':'brook','hone-kichi':'brook','trafalgar law':'law','nefeltari vivi':'vivi','ms. wednesday':'vivi','eustass"captain"kid':'kid','kid & killer':'kid','charlotte pudding':'pudding','portgas.d.ace':'ace','franky':'franky','general franky':'franky','gum-gum giant':'luffy'}
DON={'luffy':'luffy','zoro':'zoro','nami':'nami','sanji':'sanji','robin':'robin','chopper':'chopper','law':'law','ace':'ace','pudding':'pudding','usopp':'usopp','kid':'kid','vivi':'vivi'}
def true_chars(row):
    if row['cat']==68:
        ch=row.char; n=row['name'].casefold()
        if 'don!!' in n:
            b=' '.join(re.findall(r'\(([^)]*)\)',n)); return tuple(v for k,v in DON.items() if k in b) or (n,)
        if ch.startswith('gum-gum') or 'luffy' in ch: return ('luffy',)
        return (AL.get(ch,ch),)
    return who(row['name']) or (row.char,)
r['true']=[true_chars(x) for _,x in r.iterrows()]
M={3:('pokemon','en'),68:('one-piece','en'),85:('pokemon','ja')}
T=bs.usual_terms.__globals__; terms=Terms(shipping=T['SHIPPING'],tax_rate=T['TAX_RATE'],tax_from=T['TAX_FROM']); costs=Costs(Decimal(0),Decimal('0.1325'),Decimal('0.40'))
print(terms)
def cands(risk,weeks,x=r):
    out=[]
    for k,v in x.iterrows():
        pay=max(money(v.mkt),money(v.low)); p=PROFILES[risk]
        if v.jumped or pay>250 or v.score<p.least_score: continue
        a=appraise(pay,v.score,M[v['cat']],weeks,costs,terms)
        out.append(Candidate(k,v.score,a.cost,a.net,v.char,v.set,M[v['cat']],4-len([u for u in v.unknown.split(',') if u])))
    return out
if __name__=='__main__':
    for risk in PROFILES:
        c=cands(risk,52)
        for game in (None,'pokemon','one-piece'):
            cc=[x for x in c if not game or x.market[0]==game]
            for b in (300,500,1000,2500,5000):
                k=choose(cc,Decimal(b),PROFILES[risk]); t=Counter(w for x in k.cards for w in set(r.loc[x.key,'true']))
                dup={w:[r.loc[x.key,'name'] for x in k.cards if w in r.loc[x.key,'true']] for w,n in t.items() if n>PROFILES[risk].per_character}
                print(risk,game,b,len(k.cards),float(k.cost),'DUP',dup,'DON',sum(x.character=='don!! card' for x in k.cards))
    k=choose(cands('balanced',52),Decimal(1000),PROFILES['balanced'])
    for x in k.cards: print(round(x.score,1),r.loc[x.key,'name'],'|',r.loc[x.key,'set'],r.loc[x.key,'mkt'])
    # Constructed worst case: only real Charizard candidates of score>=80
    for sp in ('charizard','pikachu','mewtwo','luffy','gengar'):
        c=[x for x in cands('balanced',52) if sp in r.loc[x.key,'true']]
        k=choose(c,Decimal(2000),PROFILES['balanced']); print('only',sp,'candidates',len(c),'names',Counter(x.character for x in c),'-> balanced buys',[r.loc[x.key,'name'] for x in k.cards])
    # what share of ranked has wrong/no character, OP
    o=r[r['cat']==68]
    print('OP alias split',o.char.isin([k for k,v in AL.items() if k!=v and k not in('monkey.d.luffy','roronoa zoro','nico robin','tony tony.chopper','trafalgar law','nefeltari vivi','eustass"captain"kid','charlotte pudding','portgas.d.ace')]).sum(),'don',(o.char=='don!! card').sum(),'events/stages',o.ct.isin(['Event','Stage']).sum(),len(o))
