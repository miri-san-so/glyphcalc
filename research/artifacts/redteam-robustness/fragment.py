"""Fragment the largest wildcard coverage: move K glyphs that are NOT in it into evenly spaced spots inside it.
This is only a glyph-order permutation; GSUB semantics are unchanged."""
import sys
from collections import Counter
from fontTools.ttLib import TTFont
from fontTools.ttLib.reorderGlyphs import reorderGlyphs

src, count, dst = sys.argv[1], int(sys.argv[2]), sys.argv[3]
font = TTFont(src)
order = font.getGlyphOrder()
refs = Counter()
for lookup in font['GSUB'].table.LookupList.Lookup:
    for sub in lookup.SubTable:
        real = sub.ExtSubTable if lookup.LookupType == 7 else sub
        for cov in getattr(real, 'BacktrackCoverage', None) or []:
            refs[tuple(cov.glyphs)] += 1
big = set(refs.most_common(1)[0][0])
inside = [g for g in order[1:] if g in big]
outside = [g for g in order[1:] if g not in big]
movers, keep_out = outside[:count], outside[count:]
step = max(1, len(inside) // (count + 1))
new = [order[0]] + keep_out[:0]
merged = []
mover_iter = iter(movers)
for idx, name in enumerate(inside):
    if idx and idx % step == 0:
        nxt = next(mover_iter, None)
        if nxt: merged.append(nxt)
    merged.append(name)
merged.extend(mover_iter)
new = [order[0]] + keep_out + merged
assert sorted(new) == sorted(order)
reorderGlyphs(font, new)
font.save(dst)
print(f"class size {len(big)}, moved {count} foreign glyphs into it")
