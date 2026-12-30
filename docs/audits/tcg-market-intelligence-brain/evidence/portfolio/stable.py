import pickle,random,re
from collections import Counter,defaultdict
from common import *
from common import _value,_total
from gradeorsell.modules.intelligence.basket import _fits
C,N=pickle.load(open('cand.pkl','rb'))
B_=(50,100,250,500,1000,2500,5000,10000)
print('KEPT though a card still fits the page limits (independent test on all worth cards)')
for risk,p in PROFILES.items():
    for B in B_:
        b=choose(C[risk,52],D(B),p); ks={c.key for c in b.cards}
        add=[c for c in C[risk,52] if c.key not in ks and _fits([*b.cards,c],D(B),p)]
        print(B,risk,'cards',len(b.cards),'left %.0f'%b.left,'cards that could still be added',len(add), 'best adds middle %.0f'%max([c.net.middle for c in add],default=0))
print('ONE ORDER: all from one seller: sum(pay)+one $5, all taxed; and with 5 dollars a card')
for risk in PROFILES:
    for B in B_:
        b=choose(C[risk,52],D(B),PROFILES[risk]); pay=sum((D(str(N[c.key][3])) for c in b.cards),D(0)); n=len(b.cards)
        o1=pay+5; o2=pay+5*n; f=lambda o:o*D('1.18') if o>75 else o
        print(B,risk,n,'taxed cards',sum(D(str(N[c.key][3]))+5>75 for c in b.cards),'cost %.0f'%b.cost,'| one parcel, one postage %.0f (over budget %+.0f)'%(f(o1),f(o1)-B),'| one parcel, $5 each %.0f (over budget %+.0f, %.0f%% more than shown)'%(f(o2),f(o2)-B,100*(f(o2)/b.cost-1)))
print('BUDGET STEPS OF $1, 52 weeks')
for risk,p in PROFILES.items():
    for lo,hi,st in((30,300,1),(300,1100,1),(1100,8000,25)):
        prev=None; jac=[]; down=[]; big=0; worst=0
        for B in range(lo,hi,st):
            b=choose(C[risk,52],D(B),p); s={c.key for c in b.cards}; v=_total(b.cards,p)
            if prev:
                if prev[0]|s: jac.append(len(prev[0]&s)/len(prev[0]|s)); 
                if v<prev[1]-D('0.005'): down.append((B,float(prev[1]-v),float(prev[2]-b.net.middle)))
                elif b.net.middle<prev[2]-D('0.005'): big+=1
            prev=(s,v,b.net.middle)
        print(risk,lo,hi,'steps',len(jac),'unchanged %.0f%%'%(100*sum(j==1 for j in jac)/len(jac)),'less than half the same cards',sum(j<.5 for j in jac),'| value fell',len(down),'largest %.1f'%max([d[1] for d in down],default=0),max(down,key=lambda d:d[1],default=''),'| only the usual result fell',big)
print('CONCENTRATION of today\'s baskets')
for risk,p in PROFILES.items():
    for B in (500,1000,2500,10000):
        b=choose(C[risk,52],D(B),p); m=defaultdict(D); 
        for c in b.cards: m[c.market[0]+'/'+c.market[1]]+=c.cost
        don=[c for c in b.cards if 'don!!' in N[c.key][0].lower()]; wc=[c for c in b.cards if 'world champ' in N[c.key][1].lower()]; pr=[c for c in b.cards if re.search('promo|prize',N[c.key][1],re.I)]
        print(B,risk,len(b.cards),{k:f'{v/b.cost:.0%} of spent, {v/B:.0%} of budget' for k,v in m.items()},'DON',len(don),'WCD',len(wc),'promo sets',len(pr),'%.0f%%'%(100*sum(c.cost for c in pr)/b.cost))
b=choose(C['balanced',52],D(2500),PROFILES['balanced'])
for c in b.cards: print('  ',c.score,c.character,'|',N[c.key][0],'|',N[c.key][1],N[c.key][3],'low',N[c.key][4])
