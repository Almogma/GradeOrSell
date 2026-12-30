import re,textwrap
p='/home/user/audit/out/16_TCG_SPECIFICS.md'; t=open(p).read()
def w(s): return '\n'.join(textwrap.wrap(s,118,break_long_words=False,break_on_hyphens=False))
def cut(a,b,new):
    global t
    i=t.index(a); j=t.index(b,i+len(a)); t=t[:i]+new+t[j:]
# judgement tables -> grouped lines
for sec,end in (('### English Pokémon\n','### English One Piece'),('### English One Piece\n','### Japanese Pokémon'),('### Japanese Pokémon\n','## What holds')):
    i=t.index(sec); j=t.index(end,i); s=t[i:j]; g={'S':[],'D':[],'U':[]}
    for l in s.splitlines():
        m=re.match(r'\| (.+?) \| (\$[\d-]+) \| ([SDU]) \| (.+?) \|$',l)
        if m: g[m[3]].append(f"{m[1]} {m[2]} ({m[4]})")
    names={'S':'Suitable','D':'Doubtful','U':'Unsuitable'}; cnt={'### English One Piece\n':{'S':2,'D':13,'U':5}}.get(sec,{k:len(v) for k,v in g.items()})
    out=sec+'\n'+'\n'.join(w(f"- **{names[k]}, {cnt[k]}**: "+'; '.join(v)+'.') for k,v in g.items() if v)+'\n'
    if 'One Piece' in sec: out+='\nAll of them in a market that fell 31% in 13 weeks.\n'
    if 'Japanese' in sec: out+='\nSix of these cost $20 to $22, where shipping of $5 takes a quarter.\n'
    t=t[:i]+out+'\n'+t[j:]
t=t.replace("S suitable, D doubtful, U unsuitable to recommend. Cards that rose","In the order of the score within each group. Cards that rose")
cut('| Name | Becomes | Judgement |','**What follows is the opposite',w("Split: Mega Charizard X ex becomes \"charizard x\"; Blaine's Charizard, Team Rocket's Mewtwo ex, Reshiram & Charizard GX, Primal Groudon EX, Origin Forme Dialga V, Charizard G, Special Delivery Charizard and Pikachu with Grey Felt Hat keep the whole name. Zoro-Juurou, O-Nami, Ms. Wednesday and Sogeking are split from Zoro, Nami, Vivi and Usopp. Correct: Dark, Light, Shining, Alolan, δ, (TR), Staff.")+'\n\n')
for l in ('| Bellossom δ','| Usopp, 1st','| Nami, Treasure Cup May 2026 | $836 | $2,013'):
    t='\n'.join(x for x in t.split('\n') if not x.startswith(l))
cut('| Group | WotC','First Edition is a finish',w("In EN \"Holo Rare\" without a bracket the median from $10 up is $77 for WotC, $33 for EX/DP, $26 for BW/XY and $14 for SM; in EN \"Ultra Rare\" $180, $200, $25 and $24, and $25 for SwSh and later.")+'\n')
t='\n'.join(x for x in t.split('\n') if not x.startswith('| 2026-06-16 | 26'))
t=t.replace("Medians from $10 up in such groups:\n\n","\n")
t=t.replace("The\npublisher announces about four such changes a year for One Piece.","For One\nPiece I found three changes of the ban list in 2026.")
# remedies inline, no separate paragraph; no blank after headings
t=re.sub(r'\n\nRemedy',r'\nRemedy',t)
t=re.sub(r'(\n#{2,3} [^\n]+)\n\n(?=[^|\n#])',r'\1\n',t)
t=re.sub(r'\n{3,}','\n\n',t)
open(p,'w').write(t); print(len(t.splitlines()))
