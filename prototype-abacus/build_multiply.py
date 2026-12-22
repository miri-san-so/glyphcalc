"""Build the multiplication prototype font (2-D soroban grid, 7 GSUB passes).

Usage:
    python3.12 build_multiply.py --width 8 [--out-dir build]
"""

import argparse
import json
import os
import sys
import time

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder

import build_font
import constants as const
import fea_multiply
import glyph_names as names
import glyph_outlines as outlines

ZERO_WIDTH_PREFIXES = ("hid.", "cell.", "fa.", "fb.", "s.", "t.")


def build_multiply_glyphs(frame_width):
    """Return (glyphs, advances) for the multiplication font."""
    try:
        glyphs, advances = build_font.build_glyphs(frame_width, const.VARIANT_MERGED)
        glyphs[const.GLYPH_ASTERISK] = outlines.multiply_sign_glyph(with_horizontal_bar=True)
        glyphs[const.GLYPH_TIMES] = outlines.multiply_sign_glyph(with_horizontal_bar=False)
        for raw_glyph in fea_multiply.MULTIPLY_OPERATOR_GLYPHS:
            glyphs[fea_multiply.operator_tag(raw_glyph)] = outlines.composite_glyph(raw_glyph, glyphs)
        order = fea_multiply.multiply_glyph_order(frame_width)
        for glyph_name in order:
            if glyph_name not in glyphs:
                glyphs[glyph_name] = outlines.glyph_from_rectangles([])
        glyphs = {glyph_name: glyphs[glyph_name] for glyph_name in order}
        advances = {}
        for glyph_name in order:
            hidden = glyph_name.startswith(ZERO_WIDTH_PREFIXES) or glyph_name == const.RESULT_BLANK
            advances[glyph_name] = const.ZERO_WIDTH if hidden else const.ADVANCE_WIDTH
        return glyphs, advances
    except Exception as error:
        raise RuntimeError(f"build_multiply_glyphs({frame_width}) failed: {error}") from error


def build_multiply_font(frame_width, out_dir):
    """Build the multiplication font into `out_dir` and return its stats dict."""
    try:
        os.makedirs(out_dir, exist_ok=True)
        started = time.perf_counter()
        order = fea_multiply.multiply_glyph_order(frame_width)
        glyphs, advances = build_multiply_glyphs(frame_width)
        builder = FontBuilder(const.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(order)
        cmap = build_font.character_map()
        cmap[ord(const.CHAR_ASTERISK)] = const.GLYPH_ASTERISK
        cmap[ord(const.CHAR_TIMES)] = const.GLYPH_TIMES
        builder.setupCharacterMap(cmap)
        builder.setupGlyf(glyphs)
        builder.setupHorizontalMetrics({glyph_name: (advances[glyph_name], getattr(glyphs[glyph_name], "xMin", 0))
                                        for glyph_name in order})
        builder.setupHorizontalHeader(ascent=const.ASCENT, descent=const.DESCENT)
        builder.setupNameTable({"familyName": const.MULTIPLY_FAMILY_NAME, "styleName": const.STYLE_NAME,
                                "version": const.FONT_VERSION})
        builder.setupOS2(sTypoAscender=const.ASCENT, sTypoDescender=const.DESCENT,
                         usWinAscent=const.ASCENT, usWinDescent=-const.DESCENT)
        builder.setupPost()
        fea_text = fea_multiply.generate_multiply_fea(frame_width)
        fea_path = os.path.join(out_dir, const.MULTIPLY_FEA_FILE_TEMPLATE.format(width=frame_width))
        with open(fea_path, "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        generated = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, filename=fea_path)
        compiled = time.perf_counter()
        font_path = os.path.join(out_dir, const.MULTIPLY_FONT_FILE_TEMPLATE.format(width=frame_width))
        builder.save(font_path)
        lookups = build_font.lookup_statistics(builder.font)
        stats = {
            "frame_width": frame_width,
            "glyph_count": len(order),
            "lookup_count": len(lookups),
            "top_level_passes": len(const.MULTIPLY_LOOKUP_ORDER),
            "subtable_count": sum(row["subtables"] for row in lookups),
            "file_size_bytes": os.path.getsize(font_path),
            "seconds_feaLib": round(compiled - generated, 3),
            "font_path": font_path,
            "lookups": lookups,
        }
        stats_path = os.path.join(out_dir, const.MULTIPLY_STATS_FILE_TEMPLATE.format(width=frame_width))
        with open(stats_path, "w", encoding="utf-8") as stats_file:
            json.dump(stats, stats_file, indent=2)
        return stats
    except Exception as error:
        raise RuntimeError(f"build_multiply_font({frame_width}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=8)
        parser.add_argument("--out-dir", default=const.BUILD_DIR)
        arguments = parser.parse_args()
        stats = build_multiply_font(arguments.width, arguments.out_dir)
        print(json.dumps({key: value for key, value in stats.items() if key != "lookups"}, indent=2))
        return 0
    except Exception as error:
        print(f"build failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
