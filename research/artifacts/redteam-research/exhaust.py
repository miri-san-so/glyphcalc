"""Exhaustively test the fixed-frame +/x1 font (build_addmul.py) for small N with uharfbuzz."""
import itertools, sys, time, uharfbuzz as hb
from build_addmul import build_font
N = int(sys.argv[1]); path = f"ffx{N}.ttf"
display = build_font(N, path)
from fontTools.ttLib import TTFont
order = TTFont(path).getGlyphOrder()
font = hb.Font(hb.Face(hb.Blob.from_file_path(path)))
def shape(text):
    buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties(); hb.shape(font, buf, {})
    return "".join(display.get(order[info.codepoint], "?") for info in buf.glyph_infos)
ops = ["".join(chars) for length in range(1, N + 1) for chars in itertools.product("0123456789", repeat=length)]
start = time.time(); bad = []
for a in ops:
    for b in ops:
        text = f"{a}+{b}="; want = text + str(int(a) + int(b))
        got = shape(text)
        if got != want: bad.append((text, got, want))
    for d in "0123456789":
        text = f"{a}*{d}="; want = text + str(int(a) * int(d))
        got = shape(text)
        if got != want: bad.append((text, got, want))
total = len(ops) ** 2 + len(ops) * 10
print(f"N={N}: {total - len(bad)}/{total} correct in {time.time()-start:.0f}s; first failures: {bad[:8]}")
