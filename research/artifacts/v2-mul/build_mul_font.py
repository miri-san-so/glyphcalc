#!/usr/bin/env python3
"""Build GlyphCalc prototype fonts with the v2 multi-digit multiplication grid.

Usage:
    python3 research/artifacts/v2-mul/build_mul_font.py [--widths 2,4,8,12,16] [--boundary loose|strict]
                                                        [--addsub-digits 169]

Writes per width N into research/artifacts/v2-mul/build/:
    GlyphCalcMul-N{N}-{style}.ttf, .fea, .display.json (same format as glyphcalc/build), .stats.json

The font is the shipping v2 font (glyphcalc/src) with x replaced by the grid: the generator is
mul_gsub_program.py / mul_glyph_inventory.py, edited copies of gsub_program.py / glyph_inventory.py.
Every other piece (outlines, metrics, Extension wrapping) comes from glyphcalc/src/build_font.py.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mul_constants  # noqa: E402  (also puts glyphcalc/src on sys.path)
import constants  # noqa: E402
import build_font  # noqa: E402
import mul_glyph_inventory  # noqa: E402
import mul_gsub_program  # noqa: E402

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString  # noqa: E402
from fontTools.fontBuilder import FontBuilder  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

STATS_KEYS = ("width", "style", "glyph_count", "lookup_count_total", "subtable_count", "gsub_bytes",
              "ttf_bytes", "woff2_bytes", "seconds_feaLib_compile")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--widths", default=",".join(str(width) for width in mul_constants.SWEEP_WIDTHS),
                            help="comma-separated N values (digits of A and of B)")
        parser.add_argument("--boundary", choices=constants.BOUNDARY_MODES, default=constants.BOUNDARY_LOOSE)
        parser.add_argument("--addsub-digits", type=int, default=constants.DEFAULT_ADDSUB_DIGITS)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def font_paths(width, boundary_mode):
    """Return the output paths of one prototype font.

    Args:
        width: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        style = constants.BOUNDARY_STYLE_NAMES[boundary_mode]
        base = os.path.join(mul_constants.BUILD_DIR, mul_constants.FONT_BASENAME_TEMPLATE.format(width=width, style=style))
        return {"ttf": base + ".ttf", "woff2": base + ".woff2", "fea": base + ".fea",
                "display": base + ".display.json", "stats": base + ".stats.json", "style": style}
    except Exception as error:
        raise RuntimeError(f"font_paths({width}) failed: {error}") from error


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
            "subtable_count": sum(lookup.SubTableCount for lookup in lookups),
            "gsub_bytes": len(font.reader["GSUB"]),
            "gdef_bytes": len(font.reader["GDEF"]),
        }
    except Exception as error:
        raise RuntimeError(f"lookup_statistics({font_path}) failed: {error}") from error


def build_mul_font(width, boundary_mode=constants.BOUNDARY_LOOSE, addsub_digits=constants.DEFAULT_ADDSUB_DIGITS):
    """Build one prototype font and return its statistics.

    Args:
        width: N, digits of A and of B for x (and of A for /).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        addsub_digits: W of + and -.
    """
    try:
        started = time.perf_counter()
        paths = font_paths(width, boundary_mode)
        os.makedirs(mul_constants.BUILD_DIR, exist_ok=True)
        glyph_specs = mul_glyph_inventory.build_inventory(width)
        glyph_order = [spec.name for spec in glyph_specs]
        basename = os.path.splitext(os.path.basename(paths["ttf"]))[0]
        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(dict(constants.CMAP_ENTRIES))
        builder.setupGlyf(build_font.build_glyphs(glyph_specs))
        builder.setupHorizontalMetrics(build_font.compute_metrics(builder.font, glyph_specs))
        builder.setupHorizontalHeader(ascent=constants.ASCENT, descent=constants.DESCENT)
        builder.setupNameTable({
            "familyName": f"{constants.FAMILY_NAME} Mul N{width}", "styleName": constants.STYLE_NAME,
            "uniqueFontIdentifier": f"{basename};{constants.FONT_VERSION}",
            "fullName": f"{constants.FAMILY_NAME} Mul N{width} {constants.STYLE_NAME}", "psName": basename,
            "version": constants.FONT_VERSION,
        })
        builder.setupOS2(sTypoAscender=constants.ASCENT, sTypoDescender=constants.DESCENT, sTypoLineGap=0,
                         usWinAscent=constants.ASCENT, usWinDescent=-constants.DESCENT, achVendID="NONE", fsType=0)
        builder.setupPost(keepGlyphNames=True, isFixedPitch=1)
        fea_text, writer = mul_gsub_program.generate_fea(width, boundary_mode, addsub_digits)
        with open(paths["fea"], "w", encoding="utf-8") as fea_file:
            fea_file.write(fea_text)
        compile_started = time.perf_counter()
        addOpenTypeFeaturesFromString(builder.font, fea_text, tables=["GSUB", "GDEF"])
        compile_seconds = time.perf_counter() - compile_started
        build_font.wrap_lookups_in_extension(builder.font)
        builder.save(paths["ttf"])
        woff2_font = TTFont(paths["ttf"])
        woff2_font.flavor = "woff2"
        woff2_font.save(paths["woff2"])
        with open(paths["display"], "w", encoding="utf-8") as display_file:
            json.dump({"max_digits": width, "addsub_digits": addsub_digits, "boundary": boundary_mode,
                       "style": paths["style"],
                       "result_glyphs": [spec.name for spec in glyph_specs if spec.is_result],
                       "display": {spec.name: spec.display for spec in glyph_specs}},
                      display_file, indent=0, ensure_ascii=False)
        stats = {"width": width, "style": paths["style"], "addsub_digits": addsub_digits}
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
        raise RuntimeError(f"build_mul_font(N={width}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        for width_text in arguments.widths.split(","):
            stats = build_mul_font(int(width_text), arguments.boundary, arguments.addsub_digits)
            print(json.dumps({key: stats[key] for key in STATS_KEYS}))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
