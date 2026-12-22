import json
from lib import *
from attacks2 import shape_env
SCRIPTS = "Arab Syrc Mong Nkoo Mand Adlm Hebr Deva Beng Guru Gujr Orya Taml Telu Knda Mlym Sinh Thai Laoo Tibt Mymr Khmr Hang Hani Hira Kana Cyrl Grek Armn Geor Ethi Cher Zyyy Zinh Latn Brai Phag Samr Thaa Hmng Egyp Xsux Copt Goth Runr Ogam Zzzz".split()
out=[]
tests={'addmul':['129+871=','12*3='],'mulnn':['12*34='],'div':['129/7='],'glyphcalc':['129+871=','5-9=']}
for fam in FAMS:
    bad=collections.defaultdict(list) if False else {}
    for sc in SCRIPTS:
        for d in ('ltr','rtl'):
            for t in tests[fam.kind]:
                try: act=fam.render(t, shape_env(fam,t,d,sc))
                except Exception as e: act='CRASH'
                if act!=fam.expected(t):
                    bad.setdefault((d,act,t),[]).append(sc)
    for (d,act,t),scs in bad.items():
        if d=='ltr': print(fam.name,d,esc(t),'->',esc(act),scs)
        else: out.append(fam.name)
    print(fam.name,'rtl-fail scripts count',sum(len(v) for k,v in bad.items() if k[0]=='rtl'))
