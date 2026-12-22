from lib import *
from attacks2 import shape_env
import collections
T={'addmul':['129+871=','12*3=','99+1='],'mulnn':['12*34=','99*99='],'div':['129/7=','100/3='],'glyphcalc':['129+871=','5-9=']}
for fam in FAMS:
    for sc in ('Latn','Arab'):
        for t in T[fam.kind]:
            sh=shape_env(fam,t,'rtl',sc); adv=fam._adv
            rev=list(reversed(sh)); fam._adv=list(reversed(adv))
            act=fam.render(t,rev); exp=fam.expected(t)
            if act!=exp: print(fam.name,sc,esc(t),'->',esc(act),'exp',esc(exp),classify(fam,t,act,exp))
