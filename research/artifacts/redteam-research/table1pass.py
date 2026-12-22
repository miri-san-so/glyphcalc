"""One-pass lookup-table adder for operands of at most 2 digits: the 'trivial construction' baseline.

A single top-level Type 6 lookup holds one rule per (A, B) string; each calls a nested Type 2
lookup that inserts the precomputed sum after '='. Exhaustively tested with HarfBuzz.
"""
import itertools, time, uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
DIG = ["zero","one","two","three","four","five","six","seven","eight","nine"]
RES = [f"res{index}" for index in range(10)]
def strings(max_len):
    return ["".join(chars) for length in range(1, max_len + 1) for chars in itertools.product("0123456789", repeat=length)]
def build(max_len, path):
    order = [".notdef"] + DIG + ["plus", "equal"] + RES
    fb = FontBuilder(1000, isTTF=True); fb.setupGlyphOrder(order)
    cmap = {0x30 + index: name for index, name in enumerate(DIG)}; cmap[0x2B] = "plus"; cmap[0x3D] = "equal"
    fb.setupCharacterMap(cmap); empty = TTGlyphPen(None).glyph()
    fb.setupGlyf({name: empty for name in order}); fb.setupHorizontalMetrics({name: (500, 0) for name in order})
    fb.setupHorizontalHeader(ascent=800, descent=-200); fb.setupNameTable({"familyName": "T", "styleName": "R"})
    fb.setupOS2(); fb.setupPost(keepGlyphNames=True)
    ops = strings(max_len); values = sorted({int(a) + int(b) for a in ops for b in ops})
    lines = ["@DIG = [" + " ".join(DIG) + "];"]
    for value in values:
        lines.append(f"lookup R{value} {{ sub equal by equal {' '.join(RES[int(ch)] for ch in str(value))}; }} R{value};")
    lines.append("lookup CALC useExtension {")
    lines.append("  ignore sub equal' @DIG;")
    for la in range(max_len, 0, -1):
        for lb in range(1, max_len + 1):
            lines.append("  ignore sub @DIG " + " ".join(["@DIG"] * la) + " plus " + " ".join(["@DIG"] * lb) + " equal';")
        for a in [op for op in ops if len(op) == la]:
            for b in ops:
                seq = " ".join(DIG[int(ch)] for ch in a) + " plus " + " ".join(DIG[int(ch)] for ch in b)
                lines.append(f"  sub {seq} equal' lookup R{int(a) + int(b)};")
                if len(lines) % 400 == 0: lines.append("  subtable;")
    lines.append("} CALC;")
    lines.append("feature rlig { lookup CALC; } rlig;")
    addOpenTypeFeaturesFromString(fb.font, "\n".join(lines)); fb.save(path)
    return ops
start = time.time(); ops = build(2, "table2.ttf"); print(f"built in {time.time()-start:.1f}s")
font = hb.Font(hb.Face(hb.Blob.from_file_path("table2.ttf")))
order = ["notdef"] + DIG + ["plus", "equal"] + RES
def shape(text):
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties(); hb.shape(font, buf, {})
    out = []
    for info in buf.glyph_infos:
        name = order[info.codepoint]
        out.append(str(DIG.index(name)) if name in DIG else name[3] if name.startswith("res") else {"plus":"+","equal":"="}[name])
    return "".join(out)
bad = 0; total = 0
for a in ops:
    for b in ops:
        total += 1
        if shape(f"{a}+{b}=") != f"{a}+{b}={int(a)+int(b)}": bad += 1
for text, want in [("123+45=", "123+45="), ("12+34=5", "12+34=5"), ("12+34=56+7=", "12+34=56+7=")]:
    print(text, "->", shape(text), "ok" if shape(text) == want else "MISMATCH")
print(f"exhaustive: {total-bad}/{total} correct; top-level passes = 1")
import os; print("font bytes", os.path.getsize("table2.ttf"))
fails = [(a, b, shape(f"{a}+{b}=")) for a in ops for b in ops if shape(f"{a}+{b}=") != f"{a}+{b}={int(a)+int(b)}"]
print(fails[:5], fails[-3:])
