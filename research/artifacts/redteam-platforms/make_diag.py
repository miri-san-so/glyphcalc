"""Make a diagnostic copy of GlyphCalc-N20 whose result glyphs have unique advances."""
from fontTools.ttLib import TTFont
SRC = '/Users/miri/Desktop/apps/font-calculator/prototype/build/GlyphCalc-N20.ttf'
try:
    font = TTFont(SRC)
    hmtx = font['hmtx']
    for digit in range(10):
        name = f'res.{digit}'
        adv, lsb = hmtx[name]
        hmtx[name] = (600 + 13 * (digit + 1), lsb)
    adv, lsb = hmtx['res.minus']
    hmtx['res.minus'] = (607, lsb)
    font['name'].setName('GlyphCalcDiag', 1, 3, 1, 0x409)
    font.save('GlyphCalcDiag.ttf')
    print('ok')
except Exception as err:
    print('fail', err)
