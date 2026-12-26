"""Interleaved timing on v3.4, v4 and a reordered v4 (scratch, MEASURED)."""
import statistics
import sys
import time
import uharfbuzz as hb
from fontTools.ttLib import TTFont
fonts = {"v3.4": "/private/tmp/claude-501/s/017868631822/scratchpad/v4/check/old34/GlyphCalc-Regular.ttf",
         "v4": "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/fonts/GlyphCalc-Regular.ttf",
         "v4-reordered": sys.argv[1]}
loaded = {name: hb.Font(hb.Face(hb.Blob.from_file_path(path))) for name, path in fonts.items()}
orders = {name: TTFont(path).getGlyphOrder() for name, path in fonts.items()}
lines = ["123/45=", "1000/37=", "12345678901234567890/123=", "129+871=", "12345678901234567890+98765432109876543210=",
         "1234×5678=", "12345678901234567890×98765432109876543210=", "5*123456789012345678901="]
for line in lines:
    samples = {name: [] for name in loaded}
    outputs = {}
    for _ in range(201):
        for name, font in loaded.items():
            buffer = hb.Buffer(); buffer.add_str(line); buffer.guess_segment_properties()
            start = time.perf_counter(); hb.shape(font, buffer); samples[name].append(time.perf_counter() - start)
            outputs[name] = [orders[name][info.codepoint] for info in buffer.glyph_infos]
    same = outputs["v4"] == outputs["v4-reordered"]
    print(f"MEASURED {line[:28]:30}", "  ".join(f"{name} {statistics.median(values) * 1e6:8.1f}" for name, values in samples.items()), "same names" if same else "DIFFERENT")
