import random,sys
sys.path.insert(0,'/home/user/audit/lab/grading')
from fractions import Fraction as F
from decimal import Decimal as D
from datetime import date
from collections import Counter
import oracle
from gradeorsell.modules.buying.rules import *
from gradeorsell.modules.grading.fees import charge_for
from gradeorsell.modules.grading.worth import Graded
R=random.Random(20261230); T=date(2026,12,30)
edge=[500,D('500.01'),D('499.99'),1000,D('1000.01'),1500,D('1500.01'),2500,D('2500.01'),5000,D('5000.01'),10000,D('10000.01'),350000,D('350000.01'),360000,D('360000.01')]
n=20000; c=Counter(); worst=0; bad=[]
for i in range(n):
    m=lambda a,b:D(str(round(10**R.uniform(a,b),2)))
    raw=R.choice([m(0.4,3.5),D(70),D('70.01'),D('69.99'),D(75),D(500),D('500.01')]); v10=R.choice([m(1,5),m(1,3),D(R.choice(edge)),raw/2])
    v9=R.choice([None,m(1,3),D(R.choice(edge)),v10,v10+D('.01'),v10*2]); ok=R.random()<.6
    total=R.choice([0,1,29,30,31,R.randint(30,9000)]); ten=R.choice([0,total,R.randint(0,total)]); nine=R.choice([0,total-ten,R.randint(0,total-ten)])
    share=D(R.choice(['0','0.25','0.4','0.6','1','1'])); bulk=R.random()<.5
    rate=D(R.choice(['0.1325','0','0.2','1'])); fx=D(R.choice(['0.4','0','25'])); ship=D(R.choice(['5','0','4.99','20'])); others=D(R.choice(['8.2','0']))
    level=charge_for(raw,has_bulk=bulk).amount
    up=lambda v:max(D(0),charge_for(v,has_bulk=bulk).amount-level)
    card=Card(raw,Price(v10,9,True) if R.random()>.03 else None,None if v9 is None else Price(v9,5,ok),Graded(ten,nine,total) if R.random()>.03 else None,None,None)
    o=judge(card,Costs(others+level,rate,fx),up,Terms(share,D('.5'),ship,D('.18'),D(75)),T)
    q=None if card.ten is None or card.graded is None else oracle.enp(F(raw),F(v10),None if v9 is None else F(v9),ok,ten,nine,total,F(share),F(others),F(rate),F(fx),F(ship),F(18,100),75,bulk)
    if (o is None)!=(q is None): bad.append(('none',i)); continue
    if o is None: c['none']+=1; continue
    for a,b in [(o.profit,'profit'),(o.paid,'paid'),(o.rate,'rate'),(o.if_ten,'if_ten'),(o.if_nine,'if_nine'),(o.if_lower,'if_low'),(o.odds.ten,'p10'),(o.odds.nine,'p9'),(o.odds.lower,'pl'),(o.gain,'gain')]:
        d=abs(float(a)-float(q[b])); worst=max(worst,d)
        if d>1e-9: bad.append((b,i,float(a),float(q[b])))
    if (o.needed is None)!=(q['needed'] is None): bad.append(('needed-none',i,o.needed,q['needed']))
    elif o.needed is not None:
        d=abs(float(o.needed)-float(q['needed']))
        if d>1e-7: (c.update(['needed differs, p10=1']) if o.odds.ten==1 else bad.append(('needed',i,float(o.needed),q['needed'])))
    c['ok']+=1; c['taxed']+=raw+ship>75; c['atlimit']+=raw+ship==75; c['nine>ten']+=v9 is not None and v9>v10; c['ten<paid']+=o.if_ten<0; c['total ten']+=ten==total; c['zero nine']+=nine==0; c['v10 at level']+=v10 in edge
    # most: paying it gives exactly the least gain
    if o.most>0:
        p=Terms(share,D('.5'),ship,D('.18'),D(75)); 
        if p.landed(o.most)-(p.landed(o.most))!=0: pass
        lt=left(v10,Costs(others+level,rate,fx),up); g=(lt-p.landed(o.most)-others-level)/(p.landed(o.most)+others+level); c['most>0']+=1
        if g<D('.4999999'): bad.append(('most',i,float(g)))
print(dict(c),'worst abs diff',worst,'bad',len(bad),Counter(b[0] for b in bad),bad[:8])
for x in ('500','500.01','1000','1000.01'): print(x,charge_for(D(x),has_bulk=False),charge_for(D(x),has_bulk=True))
p=Terms(shipping=D(5),tax_rate=D('.18'),tax_from=D(75)); print('landed 70',p.landed(D(70)),'70.01',p.landed(D('70.01')))
