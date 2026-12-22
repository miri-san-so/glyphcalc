"""Compare glyph-name output of two fonts over a case file (first K lines)."""
import sys, subprocess
a, b, cases, k = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4])
lines = [l.rstrip('\n') for l in open(cases)][:k]
def shape(font, text):
    return subprocess.run(['hb-shape', font, '--no-positions', '--no-clusters', '--text=' + text], capture_output=True, text=True).stdout.strip()
diff = 0
for line in lines:
    sa, sb = shape(a, line), shape(b, line)
    if sa != sb:
        diff += 1
        if diff <= 3: print('DIFF', line, '\n  orig', sa[-200:], '\n  sub ', sb[-200:])
print(f'{diff}/{len(lines)} lines differ')
