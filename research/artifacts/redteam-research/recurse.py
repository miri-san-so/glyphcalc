"""Measure how far a single top-level GSUB lookup can walk by self-recursion in stock HarfBuzz."""
import uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
order = [".notdef", "s", "a", "b"]
fb = FontBuilder(1000, isTTF=True); fb.setupGlyphOrder(order)
fb.setupCharacterMap({ord("s"): "s", ord("a"): "a", ord("b"): "b"})
empty = TTGlyphPen(None).glyph(); fb.setupGlyf({name: empty for name in order})
fb.setupHorizontalMetrics({name: (500, 0) for name in order}); fb.setupHorizontalHeader(ascent=800, descent=-200)
fb.setupNameTable({"familyName": "R", "styleName": "R"}); fb.setupOS2(); fb.setupPost(keepGlyphNames=True)
fea = """
lookup TOB { sub a by b; } TOB;
lookup PH { sub b by b; } PH;
lookup R { sub a' lookup TOB a' lookup PH; } R;
lookup TOP { sub s a' lookup TOB a' lookup R; } TOP;
feature rlig { lookup TOP; } rlig;
"""
addOpenTypeFeaturesFromString(fb.font, fea)
lookups = fb.font["GSUB"].table.LookupList.Lookup
placeholder, recursive = 1, 2
for lookup in lookups:
    for sub in lookup.SubTable:
        for record in getattr(sub, "SubstLookupRecord", []) or []:
            if record.LookupListIndex == placeholder and lookup is lookups[recursive]:
                record.LookupListIndex = recursive
fb.save("recurse.ttf")
font = hb.Font(hb.Face(hb.Blob.from_file_path("recurse.ttf")))
for length in (10, 50, 70, 200):
    buf = hb.Buffer(); buf.add_str("s" + "a" * length); buf.guess_segment_properties(); hb.shape(font, buf, {})
    out = "".join(order[info.codepoint] for info in buf.glyph_infos)
    print(length, "a's ->", out.count("b"), "converted to b by ONE top-level lookup application")
print("hb version", hb.version_string())
