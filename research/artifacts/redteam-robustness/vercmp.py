"""Shape the same lines under 6 HarfBuzz versions; diff against 15.2.0; report failures and min ops headroom."""
import subprocess, sys, os
V = ['2.6.4', '3.4.0', '8.0.0', '11.0.0', '14.2.1', '15.2.0']
font, lines = sys.argv[1], sys.argv[2]
res = {}
for ver in V:
    out = subprocess.run([f'hb/shape2-{ver}', font, lines], capture_output=True, text=True).stdout.splitlines()
    res[ver] = [o.split('\t') for o in out]
ref = res['15.2.0']
src = open(lines).read().splitlines()
for ver in V:
    rows = res[ver]
    fails = sum(1 for r in rows if r[0] == '0')
    diffs = [i for i, r in enumerate(rows) if r[4] != ref[i][4]]
    head = [(float(r[1].split('/')[0]) / float(r[1].split('/')[1])) for r in rows]
    slow = max(float(r[3]) for r in rows)
    print(f"{os.path.basename(font):22s} {ver:7s} shape_full=false:{fails:4d}  differs-from-15.2:{len(diffs):4d}  min ops-left fraction:{min(head):7.3f}  max ms:{slow:8.2f}")
    for i in diffs[:2]:
        print('    e.g.', src[i][:70], '\n      ', ver, rows[i][4][-160:], '\n       15.2', ref[i][4][-160:])
