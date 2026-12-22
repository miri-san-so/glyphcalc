"""Measure how much of the fixed-frame adder's rule space the shipped test cases exercise."""
import re, sys
N = int(sys.argv[2]); path = sys.argv[1]
pat = re.compile(r"(?<![0-9.\-+*/=])(?:([0-9]{1,%d})\+([0-9]{1,%d})|([0-9]{1,%d})\*([0-9]))=(?![0-9])" % (N, N, N))
padA=set(); padB=set(); lenpairs=set(); chains=set(); n=0; pairs=set()
for line in open(path):
    for m in pat.finditer(line.rstrip("\n")):
        if m.group(1) is None: continue
        a, b = m.group(1), m.group(2); n += 1
        padA.add((a[0], len(a))); padB.add((b[0], len(b))); lenpairs.add((len(a), len(b)))
        A = a.zfill(N); B = b.zfill(N)
        # carry chain: (start column from right, length) of maximal propagate runs ending in a generate
        carry = 0; run = 0; start = None
        for k in range(N):
            x = int(A[N-1-k]); y = int(B[N-1-k]); s = x + y + carry
            if carry and s >= 10 and x + y == 9: run += 1
            elif carry and s >= 10: pass
            if s >= 10:
                if x + y >= 10: start = k; run = 0
                chains.add((start, k - start))
            carry = 1 if s >= 10 else 0
print(f"N={N} valid additions={n}")
print(f"PAD entries for A covered: {len(padA)}/{10*N}  ({100*len(padA)/(10*N):.0f}%)")
print(f"PAD entries for B covered: {len(padB)}/{10*N}  ({100*len(padB)/(10*N):.0f}%)")
print(f"(|A|,|B|) length pairs covered: {len(lenpairs)}/{N*N} ({100*len(lenpairs)/(N*N):.0f}%)")
tot = N*(N+1)//2
print(f"carry (start, distance) pairs covered: {len(chains)}/{tot} ({100*len(chains)/tot:.0f}%)")
