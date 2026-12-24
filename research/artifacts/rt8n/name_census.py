"""RT8-N name census: raw post names of a shared-names font, duplicates, and clashes with cmap glyph names.

Usage: python3 name_census.py FONT.ttf
"""

import collections
import struct
import sys

from fontTools.ttLib import TTFont
from fontTools.ttLib.standardGlyphOrder import standardGlyphOrder


def raw_post_names(font_path):
    """Return the post format 2 names by glyph ID, read from the raw bytes (no fontTools renaming).

    Args:
        font_path: path of a TTF.
    """
    try:
        font = TTFont(font_path, lazy=True)
        data = font.reader["post"]
        glyph_count = struct.unpack(">H", data[32:34])[0]
        indexes = struct.unpack(f">{glyph_count}H", data[34:34 + 2 * glyph_count])
        position = 34 + 2 * glyph_count
        strings = []
        while position < len(data):
            length = data[position]
            strings.append(data[position + 1:position + 1 + length].decode("ascii"))
            position += 1 + length
        names = []
        for index in indexes:
            names.append(standardGlyphOrder[index] if index < 258 else strings[index - 258])
        return names
    except Exception as error:
        raise RuntimeError(f"raw_post_names({font_path}) failed: {error}") from error


def main():
    """Print the census."""
    try:
        font_path = sys.argv[1]
        names = raw_post_names(font_path)
        font = TTFont(font_path)
        cmap = font.getBestCmap()
        raw_order = names
        cmap_ids = {}
        glyph_order = font.getGlyphOrder()
        for code_point, glyph_name in cmap.items():
            cmap_ids.setdefault(glyph_order.index(glyph_name), []).append(code_point)
        counts = collections.Counter(names)
        duplicates = {name: count for name, count in counts.items() if count > 1}
        print("glyphs", len(names), "distinct names", len(counts), "duplicated names", len(duplicates))
        for name, count in sorted(duplicates.items(), key=lambda item: -item[1])[:15]:
            print(f"  {name}: {count}")
        clashes = []
        for glyph_id, code_points in cmap_ids.items():
            if counts[raw_order[glyph_id]] > 1:
                first_id = raw_order.index(raw_order[glyph_id])
                clashes.append((raw_order[glyph_id], glyph_id, [hex(cp) for cp in code_points], first_id))
        print("cmap glyphs whose post name is shared with hidden glyphs:", len(clashes))
        for clash in clashes[:40]:
            print("  name", clash[0], "cmap gid", clash[1], clash[2], "first gid with this name", clash[3])
        print("fontTools glyph order sample (renamed):", [n for n in glyph_order if "#" in n][:5])
        space_ids = [glyph_id for glyph_id, code_points in cmap_ids.items() if 0x20 in code_points]
        print("space cmap gid", space_ids, "raw name", [raw_order[gid] for gid in space_ids])
        print("fontTools name of space:", cmap.get(0x20), " of '1':", cmap.get(0x31))
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
