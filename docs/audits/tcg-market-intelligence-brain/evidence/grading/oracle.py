"""Independent implementation from docs/BUYING.md + GRADING_ECONOMICS.md only, in floats/Fractions. No app import."""
from fractions import Fraction as F
LV=[(31.99,500,True),(39.99,500,False),(59.99,1000,False),(79.99,1500,False),(199,2500,False),(349,5000,False),(599,10000,False),(999,25000,False),(1999,50000,False),(2999,100000,False),(4999,250000,False),(9999,None,False)]
LV=[(F(str(a)),b,c) for a,b,c in LV]
def psa_fee(v,bulk):
    ok=[f for f,l,m in LV if (bulk or not m) and (l is None or v<=l)]
    f=min(ok)
    if v>350000:
        import math; f+=399*math.ceil((v-350000)/F(10000))
    return f
def net_sale(v,rate,fixed,extra):      # left(V) = V - selling fees - what PSA adds
    return max(v*(1-rate)-fixed,0)-extra
def enp(raw,v10,v9,v9_ok,ten,nine,total,share,others,rate,fixed,ship,tax,tax_from,bulk):
    """v9 None = fewer than 3 known sales -> lower grade. v9_ok = surely priced. returns dict"""
    if total<30 or v10 is None: return None
    fee=psa_fee(raw,bulk); G=others+fee
    order=raw+ship; landed=order+(order*tax if order>tax_from else 0)
    paid=landed+G
    low=raw/2
    if v9 is None: n9=low
    elif v9_ok and v9<=v10: n9=v9
    else: n9=min(v9,raw)
    p10=min(F(1),F(ten,total)*share)
    below=total-ten-nine
    p9=(1-p10)*F(nine,nine+below) if nine+below else 1-p10
    pl=1-p10-p9
    L=lambda v: net_sale(v,rate,fixed,max(0,psa_fee(v,bulk)-fee))
    a,b,c=L(v10),L(n9),L(low)
    e=p10*a+p9*b+pl*c-paid
    # break-even by bisection on the definition: relative odds of the others fixed, E(p)=0
    q=p9/(p9+pl) if p9+pl else F(0)
    W=q*b+(1-q)*c
    f=lambda p:p*a+(1-p)*W-paid
    if a<=paid: be=None
    elif f(0)>=0: be=0.0
    else:
        lo,hi=0.0,1.0
        for _ in range(60):
            m=(lo+hi)/2
            if float(f(F(m)))<0: lo=m
            else: hi=m
        be=hi
    return dict(p10=p10,p9=p9,pl=pl,profit=e,paid=paid,rate=e/paid,if_ten=a-paid,if_nine=b-paid,if_low=c-paid,needed=be,gain=(a-paid)/paid)
