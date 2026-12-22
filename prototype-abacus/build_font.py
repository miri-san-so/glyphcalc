"""Build the fixed-frame ("abacus rods") calculator font for a given frame width W.

Usage:
    python3.12 build_font.py --width 16 [--variant merged|split] [--out-dir build]

Writes AbacusCalc-W{W}.ttf, the generated .fea and a .stats.json with glyph count,
lookup/subtable counts, file size and build time.
"""

import argparse
import json
import os
import sys
import time

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder

import constants as const
import fea_abacus
import glyph_names as names
import glyph_outlines as outlines


def build_glyphs(frame_width, variant):
    """Return (glyph dict, advance-width dict) for every glyph of the font."""
    try:
        glyphs = {}
        advances = {}
        glyphs[const.NOTDEF] = outlines.glyph_from_rectangles(outlines.notdef_rectangles())
        for value, digit_name in enumerate(const.DIGIT_NAMES):
            glyphs[digit_name] = outlines.glyph_from_rectangles(outlines.digit_rectangles(value))
            glyphs[names.result_digit(value)] = outlines.glyph_from_rectangles(
                outlines.digit_rectangles(value) + [outlines.RESULT_UNDERLINE]
            )
            glyphs[names.bead_digit(value)] = outlines.bead_glyph(value)
        for symbol_name in (const.GLYPH_PLUS, const.GLYPH_HYPHEN, const.GLYPH_EQUAL, const.GLYPH_PERIOD,
                            const.GLYPH_COMMA, const.RESULT_MINUS):
            glyphs[symbol_name] = outlines.glyph_from_rectangles(outlines.SYMBOL_RECTANGLES[symbol_name])
        glyphs[const.GLYPH_SPACE] = outlines.glyph_from_rectangles([])
        glyphs[const.RESULT_BLANK] = outlines.glyph_from_rectangles([])
        operands = (const.OPERAND_A, const.OPERAND_B)
        if variant == const.VARIANT_COMPACT:
            operands += (const.OPERAND_B_MINUS,)
            for value in const.DIGIT_VALUES:
                glyphs[names.result_digit_negative(value)] = outlines.composite_glyph(names.result_digit(value), glyphs)
            glyphs[const.RESULT_BLANK_NEGATIVE] = outlines.glyph_from_rectangles([])
        for operand in operands:
            for glyph_name in names.tagged_digits(operand, frame_width):
                value = int(glyph_name.split(".")[1])
                glyphs[glyph_name] = outlines.composite_glyph(const.DIGIT_NAMES[value], glyphs)
        for operator in const.OPERATORS:
            glyphs[names.tagged_operator(operator)] = outlines.composite_glyph(const.OPERATOR_RAW_GLYPH[operator], glyphs)
        glyphs[const.EQUAL_TAGGED] = outlines.composite_glyph(const.GLYPH_EQUAL, glyphs)
        for glyph_name in names.all_glyph_order(frame_width, variant):
            if glyph_name not in glyphs:
                # Internal rod states are never displayed; keep them empty.
                glyphs[glyph_name] = outlines.glyph_from_rectangles([])
        for glyph_name in glyphs:
            is_blank = glyph_name in (const.RESULT_BLANK, const.RESULT_BLANK_NEGATIVE)
            advances[glyph_name] = const.ZERO_WIDTH if is_blank else const.ADVANCE_WIDTH
        return glyphs, advances
    except Exception as error:
        raise RuntimeError(f"build_glyphs({frame_width}, {variant}) failed: {error}") from error


def character_map():
    """Return the cmap: code point -> glyph name."""
    try:
        cmap = {ord(char): const.DIGIT_NAMES[int(char)] for char in const.DIGIT_CHARS}
        cmap[ord(const.CHAR_PLUS)] = const.GLYPH_PLUS
        cmap[ord(const.CHAR_MINUS)] = const.GLYPH_HYPHEN
        cmap[ord(const.CHAR_EQUAL)] = const.GLYPH_EQUAL
        cmap[ord(const.CHAR_PERIOD)] = const.GLYPH_PERIOD
        cmap[ord(const.CHAR_COMMA)] = const.GLYPH_COMMA
        cmap[ord(const.CHAR_SPACE)] = const.GLYPH_SPACE
        return cmap
    except Exception as error:
        raise RuntimeError(f"character_map failed: {error}") from error


def lookup_statistics(font):
    """Return per-lookup (name-less) statistics: type, subtable count, flag."""
    try:
        gsub_table = font["GSUB"].table
        lookup_rows = []
        for lookup_index, lookup in enumerate(gsub_table.LookupList.Lookup):
            lookup_rows.append({
                "index": lookup_index,
                "type": lookup.LookupType,
                "subtables": lookup.SubTableCount,
                "flag": lookup.LookupFlag,
                "formats": sorted({getattr(subtable, "Format", 0) for subtable in lookup.SubTable}),
            })
        return lookup_rows
    except Exception as error:
        raise RuntimeError(f"lookup_statistics failed: {error}") from error


def build_font(frame_width, out_dir, variant=const.DEFAULT_VARIANT):
    """Build the font for frame width `frame_width` and `variant` into `out_dir`; return stats."""
    try:
        os.makedirs(out_dir, exist_ok=True)
        started = time.perf_counter()
        glyph_order = names.all_glyph_order(frame_width, variant)
        glyphs, advances = build_glyphs(frame_width, variant)
        builder = FontBuilder(const.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(character_map())
        builder.setupGlyf(glyphs)
        builder.setupHorizontalMetrics({
            glyph_name: (advances[glyph_name], glyphs[glyph_name].xMin if hasattr(glyphs[glyph_name], "xMin") else 0)
            for glyph_name in glyph_order
        })
        builder.setupHorizontalHeader(ascent=const.ASCENT, descent=const.DESCENT)
        builder.setupNameTable({"familyName": const.FAMILY_NAME, "styleName": const.STYLE_NAME,
                                "version": const.FONT_VERSION})
        builder.setupOS2(sTypoAscender=const.ASCENT, sTypoDescender=const.DESCENT,
                         usWinAscent=const.ASCENT, usWinDescent=-const.DESCENT)
        builder.setupPost()
        fea_text = fea_abacus.generate_fea(frame_width, variant)
        fea_path = os.path.join(out_dir, const.FEA_FILE_TEMPLATE.format(width=frame_width, variant=variant))
        with open(fea_path, "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        generated = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, filename=fea_path)
        compiled = time.perf_counter()
        font_path = os.path.join(out_dir, const.FONT_FILE_TEMPLATE.format(width=frame_width, variant=variant))
        builder.save(font_path)
        saved = time.perf_counter()
        lookups = lookup_statistics(builder.font)
        stats = {
            "frame_width": frame_width,
            "variant": variant,
            "glyph_count": len(glyph_order),
            "lookup_count": len(lookups),
            "top_level_passes": len(const.LOOKUP_ORDER_BY_VARIANT[variant]),
            "subtable_count": sum(row["subtables"] for row in lookups),
            "file_size_bytes": os.path.getsize(font_path),
            "fea_size_bytes": len(fea_text.encode("utf-8")),
            "seconds_generate": round(generated - started, 3),
            "seconds_feaLib": round(compiled - generated, 3),
            "seconds_save": round(saved - compiled, 3),
            "lookups": lookups,
            "font_path": font_path,
        }
        stats_path = os.path.join(out_dir, const.STATS_FILE_TEMPLATE.format(width=frame_width, variant=variant))
        with open(stats_path, "w", encoding="utf-8") as stats_file:
            json.dump(stats, stats_file, indent=2)
        return stats
    except Exception as error:
        raise RuntimeError(f"build_font({frame_width}, {variant}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=const.DEFAULT_FRAME_WIDTH, help="frame width W (max digits)")
        parser.add_argument("--out-dir", default=const.BUILD_DIR)
        parser.add_argument("--variant", default=const.DEFAULT_VARIANT, choices=const.VARIANTS)
        arguments = parser.parse_args()
        stats = build_font(arguments.width, arguments.out_dir, arguments.variant)
        summary = {key: value for key, value in stats.items() if key != "lookups"}
        print(json.dumps(summary, indent=2))
        return 0
    except Exception as error:
        print(f"build failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
