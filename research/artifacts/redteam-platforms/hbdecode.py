"""Shape strings with uharfbuzz and decode glyphs to displayed text for the project fonts."""
import sys, json
import uharfbuzz as hb
sys.path.insert(0, '/Users/miri/Desktop/apps/font-calculator/research/artifacts/arith-design')
PROTO = '/Users/miri/Desktop/apps/font-calculator/prototype/build/GlyphCalc-N20.ttf'
ADDMUL = '/Users/miri/Desktop/apps/font-calculator/research/artifacts/arith-design/addmul20.ttf'

def load_display(font_path):
    """Return glyph name -> displayed text map for a font."""
    try:
        if 'GlyphCalc' in font_path:
            return json.load(open(font_path.replace('.ttf', '.display.json')))['display']
        import build_addmul
        _, disp = build_addmul.build_glyph_inventory(20)
        return disp
    except Exception as err:
        raise RuntimeError(err)

def shape(font_path, text, features=None):
    """Shape text, return decoded display string ('?' => source char of .notdef cluster)."""
    try:
        blob = hb.Blob.from_file_path(font_path)
        face = hb.Face(blob); font = hb.Font(face)
        buf = hb.Buffer(); buf.add_str(text); buf.guess_segment_properties(); buf.direction = 'ltr'
        hb.shape(font, buf, features or {})
        disp = load_display(font_path)
        out = []
        for info in buf.glyph_infos:
            name = font.get_glyph_name(info.codepoint)
            shown = disp.get(name, '')
            if name == '.notdef':
                shown = '[' + text[info.cluster] + ']'
            out.append(shown)
        return ''.join(out)
    except Exception as err:
        return 'ERR ' + str(err)

if __name__ == '__main__':
    for line in sys.stdin:
        text = line.rstrip('\n').encode().decode('unicode_escape')
        print(f'{line.rstrip():32s} PROTO={shape(PROTO, text)!r:40s} ADDMUL={shape(ADDMUL, text)!r}')
