"""Decode divider results per expression (split on glyph 'x') and tally."""
import sys, subprocess
from collections import Counter
ver, font, lines = sys.argv[1:4]
out = subprocess.run([f'hb/shape3-{ver}', font, lines], capture_output=True, text=True).stdout.splitlines()
for row in out:
    parts = row.split('\t'); glyphs = parts[4].split()
    exprs, cur = [], []
    for g in glyphs:
        if g == 'x': exprs.append(cur); cur = []
        else: cur.append(g)
    exprs.append(cur)
    res = []
    for e in exprs:
        txt = ''
        for g in e:
            if g.startswith('q') and g.count('_') == 2: txt += g[-1]
            elif g == 'remsign': txt += 'r'
            elif g.startswith('rd'): txt += g[2:]
            elif g in ('E', 'errE'): txt += 'E'
        res.append(txt.lstrip('0') if not txt.startswith('0r') else txt)
    c = Counter(res)
    print(ver, font, 'ok', parts[0], 'distinct results:', c.most_common(6), 'n=', len(res))
    names = Counter(g for g in glyphs if not (g.startswith('q') or g in ('x', 'pad', 'bq', 'remsign') or g.startswith('rd')))
    print('   other glyphs:', names.most_common(8))
