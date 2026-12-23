#!/usr/bin/env python3
"""Build GlyphCalc prototype fonts with the v3 multi-digit division grid.

Usage:
    python3 research/artifacts/v3/div/build_div_font.py [--div-digits 2,4,8] [--boundary loose|strict]

Writes per K into research/artifacts/v3/div/build/:
    GlyphCalcDiv-K{K}-{style}.ttf, .fea, .display.json (same format as glyphcalc/build), .stats.json

The font is the shipping font (glyphcalc/src, N = 20, W = 169) with / replaced by the grid: the
generator is div_gsub_program.py / div_glyph_inventory.py, edited copies of gsub_program.py /
glyph_inventory.py. Outlines, metrics and Extension wrapping come from glyphcalc/src/build_font.py.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import div_constants  # noqa: E402  (also puts glyphcalc/src on sys.path)
import constants  # noqa: E402
import build_font  # noqa: E402
import div_glyph_inventory  # noqa: E402
import div_gsub_program  # noqa: E402

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString  # noqa: E402
from fontTools.fontBuilder import FontBuilder  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

STATS_FILE_SUFFIX = ".stats.json"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--div-digits", default=",".join(str(value) for value in div_constants.SWEEP_DIV_DIGITS),
                            help="comma-separated K values (maximum digits of the divisor)")
        parser.add_argument("--boundary", choices=constants.BOUNDARY_MODES, default=constants.BOUNDARY_LOOSE)
        parser.add_argument("--max-digits", type=int, default=constants.DEFAULT_MAX_DIGITS)
        parser.add_argument("--addsub-digits", type=int, default=constants.DEFAULT_ADDSUB_DIGITS)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def font_paths(div_digits, boundary_mode):
    """Return the output paths of one prototype font.

    Args:
        div_digits: K.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        style = constants.BOUNDARY_STYLE_NAMES[boundary_mode]
        base = os.path.join(div_constants.BUILD_DIR,
                            div_constants.FONT_BASENAME_TEMPLATE.format(divisor_digits=div_digits, style=style))
        return {"ttf": base + ".ttf", "woff2": base + ".woff2", "fea": base + ".fea",
                "display": base + ".display.json", "stats": base + STATS_FILE_SUFFIX, "style": style}
    except Exception as error:
        raise RuntimeError(f"font_paths({div_digits}) failed: {error}") from error


def lookup_statistics(font_path):
    """Return lookup / subtable counts and the GSUB size of a compiled font.

    Args:
        font_path: path of the TTF.
    """
    try:
        font = TTFont(font_path)
        lookups = font["GSUB"].table.LookupList.Lookup
        return {
            "glyph_count": len(font.getGlyphOrder()),
            "lookup_count_total": len(lookups),
            "lookup_count_top_level": len(div_constants.TOP_LEVEL_LOOKUPS),
            "subtable_count": sum(lookup.SubTableCount for lookup in lookups),
            "gsub_bytes": len(font.reader["GSUB"]),
            "gdef_bytes": len(font.reader["GDEF"]),
        }
    except Exception as error:
        raise RuntimeError(f"lookup_statistics({font_path}) failed: {error}") from error


def build_div_font(div_digits, boundary_mode=constants.BOUNDARY_LOOSE, max_digits=constants.DEFAULT_MAX_DIGITS,
                   addsub_digits=constants.DEFAULT_ADDSUB_DIGITS):
    """Build one prototype font and return its statistics.

    Args:
        div_digits: K, maximum digits of the divisor.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        max_digits: N (A of x and /).
        addsub_digits: W of + and -.
    """
    try:
        started = time.perf_counter()
        paths = font_paths(div_digits, boundary_mode)
        os.makedirs(div_constants.BUILD_DIR, exist_ok=True)
        glyph_specs = div_glyph_inventory.build_inventory(max_digits, div_digits)
        glyph_order = [spec.name for spec in glyph_specs]
        basename = os.path.splitext(os.path.basename(paths["ttf"]))[0]
        family_name = f"{constants.FAMILY_NAME} Div K{div_digits}"
        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(dict(constants.CMAP_ENTRIES))
        builder.setupGlyf(build_font.build_glyphs(glyph_specs))
        builder.setupHorizontalMetrics(build_font.compute_metrics(builder.font, glyph_specs))
        builder.setupHorizontalHeader(ascent=constants.ASCENT, descent=constants.DESCENT)
        builder.setupNameTable({
            "familyName": family_name, "styleName": constants.STYLE_NAME,
            "uniqueFontIdentifier": f"{basename};{constants.FONT_VERSION}",
            "fullName": f"{family_name} {constants.STYLE_NAME}", "psName": basename,
            "version": constants.FONT_VERSION,
        })
        builder.setupOS2(sTypoAscender=constants.ASCENT, sTypoDescender=constants.DESCENT, sTypoLineGap=0,
                         usWinAscent=constants.ASCENT, usWinDescent=-constants.DESCENT, achVendID="NONE", fsType=0)
        builder.setupPost(keepGlyphNames=True, isFixedPitch=1)
        fea_text, writer = div_gsub_program.generate_fea(max_digits, boundary_mode, addsub_digits, div_digits)
        with open(paths["fea"], "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        compile_started = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, tables=["GSUB", "GDEF"])
        compile_seconds = time.perf_counter() - compile_started
        build_font.wrap_lookups_in_extension(builder.font)
        if boundary_mode == constants.BOUNDARY_STRICT:
            build_font.disable_rtl_scripts(builder.font)
        builder.save(paths["ttf"])
        woff2_font = TTFont(paths["ttf"])
        woff2_font.flavor = "woff2"
        woff2_font.save(paths["woff2"])
        with open(paths["display"], "w", encoding="utf-8") as display_file:
            json.dump({"max_digits": max_digits, "addsub_digits": addsub_digits, "div_digits": div_digits,
                       "boundary": boundary_mode, "style": paths["style"],
                       "result_glyphs": [spec.name for spec in glyph_specs if spec.is_result],
                       "display": {spec.name: spec.display for spec in glyph_specs}},
                      display_file, indent=0, ensure_ascii=False)
        stats = {"div_digits": div_digits, "style": paths["style"], "max_digits": max_digits,
                 "addsub_digits": addsub_digits}
        stats.update(lookup_statistics(paths["ttf"]))
        stats.update({
            "rule_counts": dict(writer.rule_counts),
            "ttf_bytes": os.path.getsize(paths["ttf"]),
            "woff2_bytes": os.path.getsize(paths["woff2"]),
            "seconds_feaLib_compile": round(compile_seconds, 2),
            "seconds_total": round(time.perf_counter() - started, 2),
        })
        with open(paths["stats"], "w", encoding="utf-8") as stats_file:
            json.dump(stats, stats_file, indent=2)
        return stats
    except Exception as error:
        raise RuntimeError(f"build_div_font(K={div_digits}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        for div_digits in [int(value) for value in arguments.div_digits.split(",")]:
            stats = build_div_font(div_digits, arguments.boundary, arguments.max_digits, arguments.addsub_digits)
            print(f"K={div_digits:2d} {stats['style']}: {stats['glyph_count']} glyphs, "
                  f"{stats['lookup_count_total']} lookups, {stats['subtable_count']} subtables, "
                  f"GSUB {stats['gsub_bytes']} B, WOFF2 {stats['woff2_bytes']} B, "
                  f"compile {stats['seconds_feaLib_compile']} s")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
