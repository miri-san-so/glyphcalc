"""Time one worst-case max-length addition in fixed-frame vs transport fonts with the same HarfBuzz."""
import time, sys, uharfbuzz as hb
from fontTools.ttLib import TTFont
P = "/Users/miri/Desktop/apps/font-calculator/prototype/build/GlyphCalc-N%d.ttf"
def load(path):
    blob = hb.Blob.from_file_path(path); face = hb.Face(blob); return hb.Font(face)
def run(font, text, reps):
    best = 1e9
    for _ in range(5):
        t = time.perf_counter()
        for _ in range(reps):
            buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties()
            hb.shape(font, buf, {})
        best = min(best, (time.perf_counter() - t) / reps)
    return best, buf
def names(path, buf):
    order = TTFont(path).getGlyphOrder(); return [order[i.codepoint] for i in buf.glyph_infos]
for N in (10, 20, 50, 100, 200):
    text = "9" * N + "+" + "0" * (N - 1) + "1="
    reps = max(3, 2000 // N)
    ff = f"ff{N}.ttf"; tr = P % N
    tf, bf = run(load(ff), text, reps); tt, bt = run(load(tr), text, reps)
    gsub_ff = len(TTFont(ff).reader["GSUB"]) ; gsub_tr = len(TTFont(tr).reader["GSUB"])
    nf = names(ff, bf); 
    print(f"N={N:4d} fixed-frame {tf*1e6:9.0f} us  GSUB {gsub_ff:8d} B | transport {tt*1e6:9.0f} us  GSUB {gsub_tr:7d} B | ratio ff/tr {tf/tt:5.2f} | ff tail {nf[-3:]}")
