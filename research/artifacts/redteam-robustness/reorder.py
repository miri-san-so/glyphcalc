"""Re-save a font with a different glyph order (alphabetical / random / reversed) to test sanitizer-cost sensitivity."""
import sys, random
from fontTools.ttLib import TTFont
from fontTools.ttLib.reorderGlyphs import reorderGlyphs

src, mode, dst = sys.argv[1:4]
font = TTFont(src)
order = font.getGlyphOrder()
rest = order[1:]
if mode == 'alpha':
    rest = sorted(rest)
elif mode == 'random':
    random.Random(1).shuffle(rest)
elif mode == 'reverse':
    rest = rest[::-1]
elif mode == 'same':
    pass
reorderGlyphs(font, [order[0]] + rest)
font.save(dst)
