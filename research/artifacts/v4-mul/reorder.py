"""Move the register's cell glyphs to the end of the glyph order (division-cost experiment, scratch)."""
import json
import re
import sys
from fontTools.ttLib import TTFont
source = "/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/fonts/GlyphCalc-Regular.ttf"
font = TTFont(source)
order = font.getGlyphOrder()
pattern = re.compile(r"^(mBo\d|mBd\d|mZ|mEND|mM\d_\d|mP\d_\d_\d|mL\d_\d_\d|mC\d_\d_\d|mF\d|mK\d_\d)$")
for tag in font.keys():
    font[tag]  # decompile every table by name
internal = json.load(open("/private/tmp/claude-501/s/017868631822/scratchpad/wt/v4-mul/glyphcalc/build/GlyphCalc-Regular.glyphids.json"))["glyph_names_by_id"]
cells = [name for name, inner in zip(order, internal) if pattern.match(inner)]
rest = [name for name, inner in zip(order, internal) if not pattern.match(inner)]
first = [index for index, inner in enumerate(internal) if pattern.match(inner)]
print("cell ids", first[0], first[-1], "blocks of 512", sorted({index >> 9 for index in first}))
pad_count = int(sys.argv[2]) if len(sys.argv) > 2 else 0
print("cells", len(cells), "rest", len(rest), "first cell id", len(rest))
font.setGlyphOrder(rest + cells)
font["maxp"].numGlyphs = len(rest + cells)
font.save(sys.argv[1])
