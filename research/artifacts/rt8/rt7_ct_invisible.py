#!/usr/bin/env python3
"""RT7: which invisible or combining characters after a digit make CoreText take the digit from a fallback font
(splitting the GlyphCalc run), for the RC and v2.1 fonts. Each character X is tested in `1234X5678+1=` and
`=1234X5678+1=`; the line also goes through uharfbuzz (one run).

Usage: python3 research/artifacts/rt7/ct_invisible.py
"""

import json
import os
import sys
import unicodedata

import ct_rt7
import rt7lib

CANDIDATES = [0x200D, 0x200C, 0x200B, 0x2060, 0x034F, 0x180E, 0x00AD, 0xFE00, 0xFE0D, 0xFE0E, 0xFE0F, 0x20E3,
              0x20DD, 0x20E0, 0x0301, 0x0308, 0xE0020, 0xE0031, 0xE007F, 0xE0100, 0x1F3FB, 0x1F3FF, 0x200E,
              0x200F, 0x061C, 0x2061, 0x2062, 0x2063, 0x2064, 0xFEFF, 0x1D173, 0x115F, 0x3164, 0xFFA0]


def main():
    """Shape the candidate lines on CoreText and uharfbuzz; print and save the results."""
    try:
        report = []
        for style in rt7lib.STYLES:
            prefix = rt7lib.style_prefix(style)
            lines = [f"{prefix}1234{chr(code)}5678+1=" for code in CANDIDATES]
            fonts = {release: rt7lib.Font(release, style) for release in rt7lib.RELEASES}
            shaped = {release: ct_rt7.coretext(fonts[release].paths["ttf"], lines) for release in rt7lib.RELEASES}
            for index, (code, text) in enumerate(zip(CANDIDATES, lines)):
                entry = {"style": style, "code": f"U+{code:04X}", "name": unicodedata.name(chr(code), "?"),
                         "category": unicodedata.category(chr(code))}
                for release in rt7lib.RELEASES:
                    names, clusters = shaped[release][index]
                    entry[f"ct_{release}"] = ct_rt7.render(fonts[release], text, names, clusters)
                entry["hb_rc"] = fonts[rt7lib.RELEASE_RC].shape(text)[0]
                entry["in_cmap_rc"] = code in fonts[rt7lib.RELEASE_RC].shaper.face.unicodes
                report.append(entry)
                print(f"[{style[:3]}] {entry['code']} {entry['category']} {entry['name'][:28]:28} cmap={int(entry['in_cmap_rc'])} "
                      f"ct rc: {rt7lib.short(entry['ct_rc'], 60):60} ct v21: {rt7lib.short(entry['ct_v21'], 50):50} hb: {rt7lib.short(entry['hb_rc'], 50)}")
        with open(os.path.join(rt7lib.ensure_dir(rt7lib.RESULTS), "ct_invisible.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"ct_invisible failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
