"""Compare displayed numbers between two HarfBuzz versions; classify LEADING-ZEROS vs WRONG-DIGITS."""
import sys, subprocess
font, lines, va, vb = sys.argv[1:5]
def disp(ver):
    out = subprocess.run([f'hb/shape3-{ver}', font, lines], capture_output=True, text=True).stdout.splitlines()
    rows = []
    for o in out:
        parts = o.split('\t'); g = parts[4].split()
        rows.append((parts[1], ''.join('_' if x == 'bq' else x[1] for x in g if x == 'bq' or (x.startswith('R') and '_' in x))))
    return rows
A, B = disp(va), disp(vb)
src = open(lines).read().splitlines()
lead = wrong = 0
for i, (a, b) in enumerate(zip(A, B)):
    if a[1] == b[1]: continue
    sa = a[1].replace('_', '').lstrip('0') or '0'; sb = b[1].replace('_', '').lstrip('0') or '0'
    if sa == sb: lead += 1
    else:
        wrong += 1
        if wrong <= 5: print('WRONG', src[i][:60], va, a, vb, b)
print(f'{font} {va} vs {vb}: {lead} leading-zero-only diffs, {wrong} wrong-digit diffs of {len(A)}')
