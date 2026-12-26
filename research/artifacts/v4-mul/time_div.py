"""Interleaved timing of division / addition lines on three fonts (scratch, MEASURED)."""
import random
import statistics
import sys
import time
import uharfbuzz as hb
fonts = {"v3.4": "/private/tmp/claude-501/s/017868631822/scratchpad/v4/check/old34/GlyphCalc-Regular.ttf",
         "v4": "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/fonts/GlyphCalc-Regular.ttf",
         "v4-no-x": "v4_nomul.ttf",
         "ripple": "/private/tmp/claude-501/s/017868631822/scratchpad/v4/mulprod/ripple2/GlyphCalc-Regular.ttf"}
loaded = {name: hb.Font(hb.Face(hb.Blob.from_file_path(path))) for name, path in fonts.items()}
lines = ["123/45=", "987/65=", "1000/37=", "12345678901234567890/123=", "129+871=", "12345678901234567890+98765432109876543210="]
for line in lines:
    samples = {name: [] for name in loaded}
    for _ in range(301):
        for name, font in loaded.items():
            buffer = hb.Buffer(); buffer.add_str(line); buffer.guess_segment_properties()
            start = time.perf_counter(); hb.shape(font, buffer); samples[name].append(time.perf_counter() - start)
    print(f"MEASURED {line[:28]:30}", "  ".join(f"{name} {statistics.median(values) * 1e6:8.1f}" for name, values in samples.items()))
