import random, json, sys, itertools, collections
from lib import *

UNI = {'ZWJ':'\u200d','ZWNJ':'\u200c','SHY':'\u00ad','WJ':'\u2060','VS16':'\ufe0f','acute':'\u0301','strike':'\u0336',
       'fw1':'\uff11','arab1':'\u0661','sup2':'\u00b2','minus2212':'\u2212','times':'\u00d7','divide':'\u00f7','LRM':'\u200e','RLM':'\u200f','BOM':'\ufeff','NBSP':'\u00a0','a':'a','nl':'\u2028'}

def fixed(n):
    L = []
    for ln in (n-1, n, n+1, n+2):
        if ln < 1: continue
        for d in '90':
            a = d*ln
            for op in '+-*/':
                for b in ('1','0','9', d*ln, d*n, d*(n+1), '5', '7', '2'):
                    L.append(f'{a}{op}{b}=')
        for d in '9':
            for b in ('1', '9'): L.append(f'1+{d*ln}='); L.append(f'{b}*{d*ln}=')
        L.append('0'+ '1'*ln + '+1='); L.append('0'+ '9'*ln + '*9='); L.append('0'+'9'*ln+'*0'+'9'*ln+'=')
        L.append('1+0'+'9'*ln+'='); L.append('9'*ln+'/0'+'='); L.append('0'*ln+'/7=')
    L += ['0*0=','0/7=','5/0=','0/0=','9/1=','1/1=','7/1=','12/1=','0+0=','0-0=','0*5=','5*0=']
    L += ['x/1=']
    ops = ['1++2=','1+-2=','1-+2=','1*-2=','1+2*3=','1*2+3=','1/2*3=','--1=','1+2+3=','1--2=','1-2-3=','1*2*3=','1/2/3=','1/2+3=','1+2/3=','1-2*3=','2*3-1=','+1+2=','-1+2=','*1+2=','1+2=+','1+2=-',
            '1+2=3+4=','1+2=+3=','1+2==3+4=','12+34=56+78=','1+1=1+1=','1+2=3','1+2=3=','1+2=a','a1+2=','1+2=.5','1+2=,5','.1+2=',',1+2=','1.+2=','1+.2=','1+2.=','1,2+3=',
            '=1+2=','=','==','1+2==','1+2=1','1+2=a3+4=','=1+2','1+2=\n'.strip(),'1*2=2*3=','2*3=3*4=','1+2=3*4=','1*2=3+4=','1/2=3/4=','1/2=3+4=','1*2=1+2=','1+2=2*3=',
            '(1+2=)','(1+2=)(3+4=)','1+2=,3+4=','1+2=.3+4=','1+2=;3+4=','1+2=\u00a03+4=','1+2=a3+4=','1+2=x3+4=','1+2=(3+4=)','1+2= 3+4=','1+2=  3+4=','x1+2=','1+2=x','1+2 =','1 +2=','1+ 2=',
            '1\u00d72=','1\u00f72=','1\u22122=','1\u22122=','\u22121+2=','1+2\uff1d','1\uff0b2=',
            '1+2=3=','1*2=3=','1/2=3=','1*2=3*4=','12*34=56*78=','5*3=5*3=','1*1=1*1=','2+2=2+2=','4/2=2/1=','8/2=4/2=']
    return L

def inj(fam):
    bases = ['12+34=','12*3=','12*34=','12/3=','12-34=','9+9=','99*9=','99*99=','99/9=','5+5=5+5=']
    out = []
    for nm, u in UNI.items():
        for b in bases:
            for pos in range(len(b)+1):
                out.append(b[:pos]+u+b[pos:])
        # also two-char
        for b in bases[:5]:
            out.append(u+b+u); out.append(b+u+'7')
        # number-length large with unicode in operand
        big = '9'*(fam.n)
        for pos in (1, fam.n//2, fam.n, fam.n+1, fam.n+2):
            for op in '+*/-':
                for r in ('1', '9', big):
                    s = f'{big}{op}{r}='
                    out.append(s[:pos]+u+s[pos:])
                    s2 = f'{r}{op}{big}='
                    out.append(s2[:pos]+u+s2[pos:])
    return out

def rnd(fam, count, seed):
    R = random.Random(seed)
    alpha = list('0123456789+-*/=.,x ') + ['\u00a0','\u200d']
    out = []
    for _ in range(count):
        out.append(''.join(R.choice(alpha) for _ in range(R.randint(1, 80))))
    # structured fuzz: tokens
    def num():
        ln = R.choice([1,1,2,3,fam.n-1,fam.n,fam.n,fam.n+1,fam.n+2, R.randint(1,fam.n+2)])
        ln = max(1, ln)
        st = R.random()
        if st < .3: return '9'*ln
        if st < .4: return '0'*ln
        if st < .5: return '0'+''.join(R.choice('0123456789') for _ in range(ln))
        return ''.join(R.choice('0123456789') for _ in range(ln))
    toks = ['+','-','*','/','=','=','=',' ','\u00a0','\u200d','.',',','x','(',')','a']
    for _ in range(count):
        parts = []
        for _ in range(R.randint(1, 8)):
            parts.append(num() if R.random() < .5 else R.choice(toks))
        if R.random() < .5:
            op = R.choice('+-*/')
            parts = [num(), op, num(), '='] + parts
        out.append(''.join(parts)[:200])
    return out

def long_tests(fam):
    n = fam.n
    L = []
    k = fam.kind
    if k == 'mulnn': ex = lambda i: f"{'9'*n}*{'9'*n}="
    elif k == 'addmul': ex = lambda i: f"{'9'*n}+{'9'*n}="
    elif k == 'div': ex = lambda i: f"{'9'*n}/7="
    else: ex = lambda i: f"{'9'*n}+{'9'*n}="
    for sep in (' ', '\u00a0', 'x', '.', ''):
        # sep '' yields adjacency
        L.append(('many-expr-sep%r' % sep, sep.join(ex(i) for i in range(2000))))
    R = random.Random(7)
    def rn(): return ''.join(R.choice('0123456789') for _ in range(R.randint(1, n)))
    op = {'addmul':'+','mulnn':'*','div':'/','glyphcalc':'+'}[k]
    L.append(('rand-many', ' '.join(f"{rn()}{op}{(rn() if k!='div' else str(R.randint(1,9)))}=" for _ in range(3000))))
    if k=='addmul':
        L.append(('rand-many-mul', ' '.join(f"{rn()}*{R.randint(0,9)}=" for _ in range(3000))))
        L.append(('add50x5000', ' '.join(f"{'9'*fam.n}+{'1'.rjust(fam.n,'0')}=" for _ in range(5000))))
    # 100k digits with + in the middle and = at end
    for tot in (100000, 100001):
        h = tot//2
        L.append(('100k-digits', '1'*h+op+'2'*(tot-h)+'='))
        L.append(('100k-digits-prefix', '1'*(tot)+op+'2='))
        L.append(('100k-digits-suffix', '1'+op+'2'*(tot)+'='))
        L.append(('100k-digits-then-valid', '7'*tot+' 1'+op+'2='))
        L.append(('100k-digits-then-valid-nosep', '7'*tot+'1'+op+'2='))
    return L

def main():
    results = []; seen = set(); stats = collections.Counter()
    only = sys.argv[1:]
    for fam in FAMS:
        if only and fam.name not in only: continue
        cases = [('fixed', s) for s in fixed(fam.n)] + [('unicode', s) for s in inj(fam)] + [('random', s) for s in rnd(fam, 3000, 1000+fam.n)]
        tot = 0
        for tag, s in cases:
            check(fam, s, results, tag, seen); tot += 1
        for tag, s in long_tests(fam):
            before = len(results)
            act = fam.actual(s); exp = fam.expected(s)
            if act != exp:
                # find first diff
                i = next((i for i,(a,b) in enumerate(zip(act,exp)) if a!=b), min(len(act),len(exp)))
                # count of expressions wrong: split on separators
                results.append(dict(font=fam.name, tag='long:'+tag, input=esc(s,120), cls='LONG', note=f'first diff at {i}; actual[...]={esc(act[max(0,i-60):i+80])} expected[...]={esc(exp[max(0,i-60):i+80])}; len act={len(act)} exp={len(exp)}'))
            tot += 1
        print(fam.name, tot, 'cases', flush=True)
    json.dump(results, open(f'results{"_"+"_".join(only) if only else ""}.json', 'w'), indent=1)
    c = collections.Counter((r['font'], r['cls']) for r in results)
    for k_, v in sorted(c.items()): print(k_, v)
main()
