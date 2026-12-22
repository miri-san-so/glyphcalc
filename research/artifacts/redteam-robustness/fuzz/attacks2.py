import random, json, sys, collections
import uharfbuzz
from lib import *

def shape_env(fam, text, direction='ltr', script='Latn', features=None):
    buf = uharfbuzz.Buffer(); buf.add_codepoints([ord(c) for c in text])
    buf.direction = direction; buf.script = script; buf.language = 'en'
    uharfbuzz.shape(fam.font, buf, features or {})
    fam._adv = [p.x_advance for p in buf.glyph_positions]
    return [(fam.names[i.codepoint], i.cluster) for i in buf.glyph_infos]

def valid(fam):
    n = fam.n
    base = {'addmul':['129+871=','99+1=','12*3=','5*0='],'mulnn':['12*34=','99*99=','7*8='],'div':['129/7=','100/3=','9/0='],'glyphcalc':['129+871=','5-9=','100-1=']}[fam.kind]
    return base

def main():
    name = sys.argv[1]
    fam = next(f for f in FAMS if f.name == name)
    res = []
    # environment attacks
    envs = [('rtl','Latn',None),('ltr','Arab',None),('rtl','Arab',None),('ltr','Hebr',None),('ltr','Deva',None),('ltr','Cyrl',None),('ltr','Grek',None),('ltr','Hani',None),('ltr','Zyyy',None),('ltr','Thai',None),
            ('ltr','Latn',{'calt':False}),('ltr','Latn',{'rlig':False}),('ltr','Latn',{'liga':False}),('ltr','Latn',{'kern':False}),('ltr','Latn',{'ccmp':True,'locl':True})]
    for d, sc, ft in envs:
        for t in valid(fam) + ['1+2=3+4=', '12+34=56+78=']:
            exp = fam.expected(t)
            try:
                act = fam.render(t, shape_env(fam, t, d, sc, ft))
            except Exception as e:
                act = 'CRASH '+str(e)
            if act != exp:
                res.append(dict(font=fam.name, tag=f'env:{d}/{sc}/{ft}', input=esc(t), actual=esc(act), expected=esc(exp), cls=classify(fam,t,act,exp)))
    # semantic oracle gaps: shown result where text is not a pure expression
    op = {'addmul':'+','mulnn':'*','div':'/','glyphcalc':'+'}[fam.kind]
    r2 = '7' if fam.kind=='div' else '2'
    sem = [f'1,000{op}{r2}=', f'1 000{op}{r2}=', f'a1{op}{r2}=', f'log10{op}{r2}=', f'Win10{op}{r2}=', f'1:30{op}{r2}=', f'\u221a9{op}{r2}=', f'1e3{op}{r2}=', f'0x1F{op}{r2}=', f'x{op}{r2}=',
           f'10%{op}{r2}=', f'$10{op}{r2}=', f'(10){op}{r2}=', f'10^2{op}{r2}=', f'10!{op}{r2}=', f'1_000{op}{r2}=', f'555-1234{op}{r2}=', f'2025-12{op}{r2}=', f'3\u00b2{op}{r2}=', f'\uff11\uff12{op}{r2}=', f'12{op}{r2}=3', f'10{op}{r2}=\u00bd']
    for t in sem:
        act = fam.actual(t)
        # semantic expectation: an inserted result only if the whole token (non-space run) is purely digits op digits =
        import re
        tokens_ok = re.fullmatch(r'\d+[-+*/]\d+=', t) is not None
        src = fam.canon(norm_src(fam, t))
        shown = len(act) > len(src) + 0 and act != src
        if shown and not tokens_ok:
            res.append(dict(font=fam.name, tag='semantic', input=esc(t), actual=esc(act), expected='no result (not a pure expression)', cls='SPURIOUS-SEMANTIC'))
    # bulk fuzz
    R = random.Random(sum(map(ord, name)))
    n = fam.n
    def num():
        ln = max(1, R.choice([1,1,2,3,n-1,n,n,n+1,n+2,R.randint(1,n+2)]))
        s = R.random()
        if s < .3: return '9'*ln
        if s < .4: return '0'*ln
        if s < .5: return '0'+''.join(R.choice('0123456789') for _ in range(ln))
        return ''.join(R.choice('0123456789') for _ in range(ln))
    toks = ['+','-','*','/','=','=','=',' ','\u00a0','\u200d','\u200c','\u00ad','\u2060','\ufeff','\u200e','\u200f','\ufe0f','\u0301','\u0336','.',',','x','(',')','a','\uff11','\u0661','\u00b2','\u2212','\u00d7','\u00f7','\n']
    opsel = {'addmul':'+*','mulnn':'*','div':'/','glyphcalc':'+-\u2212'}[fam.kind]
    seen = set(); count = int(sys.argv[2]) if len(sys.argv) > 2 else 60000
    for i in range(count):
        parts = []
        for _ in range(R.randint(1, 10)):
            r = R.random()
            if r < .35: parts.append(num())
            elif r < .5: parts.append(R.choice(opsel))
            elif r < .65:
                parts.append(num()+R.choice(opsel)+(num() if fam.kind not in('div',) else str(R.randint(0,9)))+'=')
            else: parts.append(R.choice(toks))
        t = ''.join(parts)
        if '\n' in t: t = t.replace('\n', ' ')
        check(fam, t, res, 'bulk', seen)
    json.dump(res, open(f'results2_{name}.json','w'), indent=1)
    print(name, collections.Counter(r['cls'] for r in res))
if __name__=="__main__": main()
