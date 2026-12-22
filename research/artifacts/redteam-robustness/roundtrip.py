"""WOFF2 round trip and re-save; report whether GSUB bytes change."""
import sys, io
from fontTools.ttLib import TTFont
for path in sys.argv[1:]:
    orig = TTFont(path); gs0 = orig.reader['GSUB']
    buf = io.BytesIO(); woff = TTFont(path); woff.flavor = 'woff2'; woff.save(buf); size = buf.tell()
    buf.seek(0); back = TTFont(buf); back.flavor = None
    gs1 = back.reader['GSUB']
    out = path.replace('.ttf', '-w2rt.ttf').replace('fonts/', 'variants/')
    back.save(out)
    gs2 = TTFont(out).reader['GSUB']
    print(f"{path}: woff2 {size} B; GSUB raw-in-woff2 identical={gs0 == gs1}; after decode+resave identical={gs0 == gs2} ({len(gs0)} -> {len(gs2)})")
