"""Static analysis: for each GSUB, count coverage/classdef references and their byte sizes as sanitizer sees them."""
import sys
from collections import Counter
from fontTools.ttLib import TTFont

def cov_bytes(cov):
    """Approximate serialized size of a Coverage table (fontTools picks the smaller format)."""
    gids = sorted(cov.glyphs_gids)
    ranges = 0
    prev = None
    for gid in gids:
        if prev is None or gid != prev + 1:
            ranges += 1
        prev = gid
    return min(4 + 2 * len(gids), 4 + 6 * ranges), len(gids), ranges

def main(path):
    font = TTFont(path)
    order = {name: idx for idx, name in enumerate(font.getGlyphOrder())}
    gsub = font['GSUB'].table
    refs = Counter(); sizes = {}
    fmt = Counter(); maxback = 0; maxahead = 0
    for lookup in gsub.LookupList.Lookup:
        for sub in lookup.SubTable:
            real = sub.ExtSubTable if lookup.LookupType == 7 else sub
            ltype = real.LookupType if hasattr(real, 'LookupType') else lookup.LookupType
            fmt[(ltype, getattr(real, 'Format', None))] += 1
            covs = []
            for attr in ('Coverage', 'InputCoverage', 'BacktrackCoverage', 'LookAheadCoverage'):
                val = getattr(real, attr, None)
                if val is None: continue
                covs.extend(val if isinstance(val, list) else [val])
            if hasattr(real, 'BacktrackCoverage') and real.BacktrackCoverage:
                maxback = max(maxback, len(real.BacktrackCoverage))
            if hasattr(real, 'LookAheadCoverage') and real.LookAheadCoverage:
                maxahead = max(maxahead, len(real.LookAheadCoverage))
            for cov in covs:
                key = tuple(cov.glyphs)
                refs[key] += 1
                if key not in sizes:
                    cov.glyphs_gids = [order[g] for g in cov.glyphs]
                    sizes[key] = cov_bytes(cov)
    total = sum(refs[k] * sizes[k][0] for k in refs)
    print(f"{path}: subtable formats {dict(fmt)}; max backtrack {maxback}; max lookahead {maxahead}")
    print(f"  coverage refs {sum(refs.values())}, unique {len(refs)}, bytes charged by coverage refs ~{total}")
    for key, cnt in refs.most_common(5):
        print(f"   cov glyphs={sizes[key][1]} ranges={sizes[key][2]} bytes={sizes[key][0]} refs={cnt} -> {cnt*sizes[key][0]}")

for path in sys.argv[1:]:
    main(path)
