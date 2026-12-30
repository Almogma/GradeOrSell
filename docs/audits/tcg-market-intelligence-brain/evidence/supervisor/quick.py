from datetime import date,timedelta
from decimal import Decimal as D
from gradeorsell.modules.intelligence.signals import *
T=date(2026,12,30)
def L(n,p,**k):
    d=dict(key=n,name=n,set_name='S',rarity='R',finish='F',price=D(str(p)),low=D(str(p)),released_on=T-timedelta(800),month_ago=D(str(p)),quarter_ago=D(str(p)));d.update(k);return Listing(**d)
for n in ["Team Rocket's Mewtwo ex - 231/182","Mewtwo ex","Mega Charizard X ex","M Charizard EX","Charizard ex - 199/165","Pikachu & Zekrom GX","Monkey.D.Luffy (119) (Alternate Art)","Luffy & Ace","Nami","Umbreon VMAX (Alternate Art Secret)","Blaine's Charizard","Ash's Pikachu","Pikachu with Grey Felt Hat","Basic Fire Energy","Porygon-Z","Ho-Oh ex","Mr. Mime","Lillie's Clefairy ex","Charizard - 4/102","Charizard δ","Charizard V","Iono's Bellibolt ex","Portgas.D.Ace (Parallel) (Manga)","Lt. Surge's Raichu"]: print(n,'->',character_of(n))
# one spike on one other card of same character
base=[L(f"Hero ({i})",50) for i in 'abcd']+[L(f"P{i} ({j})",50) for i in range(30) for j in 'abcd']
print({s.key:round(s.score) for s in rank(base,T) if 'Hero' in s.key})
sp=[L("Hero (a)",1900,quarter_ago=D(50))]+base[1:]
print({s.key:(round(s.score),round(s.character_change or 0,2)) for s in rank(sp,T) if 'Hero' in s.key})
