"""Run every instrumented HarfBuzz build on every font; report GSUB sanitizer budget/used/margin."""
import subprocess, sys, os, re, glob
HB = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hb')
import os as _o
VERSIONS = _o.environ.get('HBV', '2.6.4,3.4.0,8.0.0,11.0.0,14.2.1,15.2.0').split(',')

def san(version, font, unlimited=False, text='1+2='):
    """Return dict tag->(bytes,budget,used,subtables,sane) for a font under a HarfBuzz version."""
    env = dict(os.environ, HB_SAN_REPORT='1')
    if unlimited:
        env['HB_SAN_UNLIMITED'] = '1'
    res = subprocess.run([f'{HB}/shape-{version}', font, '-t', text], env=env, capture_output=True, text=True)
    out = {}
    for line in res.stderr.splitlines():
        if line.startswith('SAN '):
            mtype = re.search(r'Type = ([A-Za-z:_0-9<>]+)', line)
            tag = mtype.group(1) if mtype else '?'
            vals = dict(kv.split('=') for kv in line.split()[ -5:])
            out.setdefault(tag, []).append({k: int(v) for k, v in vals.items()})
    return out, res.stdout.strip()

if __name__ == '__main__':
    fonts = sys.argv[1:]
    print(f"{'font':28s} {'hb':7s} {'GSUBbytes':>9s} {'budget':>10s} {'used(unlim)':>11s} {'used/budget':>11s} {'subtables':>9s} {'sane':>4s}")
    for font in fonts:
        for version in VERSIONS:
            rep, _ = san(version, font)
            repu, _ = san(version, font, unlimited=True)
            gs = [r for r in rep.get('OT::GSUB', [])] or [r for k, v in rep.items() if 'GSUB' in k for r in v]
            gsu = [r for r in repu.get('OT::GSUB', [])] or [r for k, v in repu.items() if 'GSUB' in k for r in v]
            if not gs:
                print(font, version, 'no GSUB report', list(rep.keys())); continue
            first = gs[0]; firstu = gsu[0]
            budget = first['budget']
            print(f"{os.path.basename(font):28s} {version:7s} {first['bytes']:9d} {budget:10d} {firstu['used']:11d} {firstu['used']/budget:11.3f} {firstu['subtables']:9d} {first['sane']:4d}")
