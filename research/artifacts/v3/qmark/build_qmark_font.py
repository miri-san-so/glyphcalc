#!/usr/bin/env python3
"""Build GlyphCalc with the v3 `=?` signal: a wrapper around the shipping generator.

Usage:
    python3 research/artifacts/v3/qmark/build_qmark_font.py [--style Regular|Strict|both] [--baseline]
                                                           [--output-dir DIR] [--ignore-marks]

It monkeypatches glyphcalc/src in memory (nothing under glyphcalc/ is modified):
  * glyph_inventory.build_inventory: the '=' state glyphs get display `=?` and advance 1200, and
    the new glyph eqShown (display `=`, advance 600) is appended;
  * build_font.build_glyphs: the `=?` glyphs become composites of `equal` and `question`
    (offset by one advance), eqShown a composite of `equal`;
  * gsub_program.emit_reveal: also emits REVEAL_EQ (Type 8, IgnoreLigatures):
        rsub eqDone' @VISIBLE_FINAL by eqShown;
  * constants.TOP_LEVEL_LOOKUPS: REVEAL_EQ is registered right after REVEAL (rlig only).
Then build_font.build_font does the rest (CLOSURE enumerates the whole glyph order, so it covers
eqShown). --baseline builds the unpatched font for comparison.
"""

import argparse
import dataclasses
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402  (also puts glyphcalc/src on sys.path)
import build_font  # noqa: E402
import constants  # noqa: E402
import glyph_inventory  # noqa: E402
import gsub_program  # noqa: E402

from fontTools.pens.ttGlyphPen import TTGlyphPen  # noqa: E402

ORIGINAL_BUILD_INVENTORY = glyph_inventory.build_inventory
ORIGINAL_BUILD_GLYPHS = build_font.build_glyphs
ORIGINAL_EMIT_REVEAL = gsub_program.emit_reveal
ORIGINAL_TOP_LEVEL = constants.TOP_LEVEL_LOOKUPS
REVEAL_EQ_FLAG = {"value": qc.LOOKUP_FLAG_REVEAL_EQ}


def qmark_glyph_names():
    """Return the names of every '=' state glyph that draws as `=?`."""
    try:
        names = list(qc.EQ_STATE_GLYPHS_FIXED) + [constants.GLYPH_EQ_MUL]
        names += [f"{qc.EQ_DIVISION_FAMILY_PREFIX}{value}" for value in range(constants.RADIX)]
        return sorted(set(names))
    except Exception as error:
        raise RuntimeError(f"qmark_glyph_names failed: {error}") from error


def patched_build_inventory(max_digits):
    """Return the shipping inventory with `=?` state glyphs and the new eqShown glyph.

    Args:
        max_digits: N.
    """
    try:
        names = set(qmark_glyph_names())
        patched = []
        for spec in ORIGINAL_BUILD_INVENTORY(max_digits):
            if spec.name in names:
                spec = dataclasses.replace(spec, display=qc.DISPLAY_EQ_QMARK, advance=qc.QMARK_ADVANCE)
                names.discard(spec.name)
            patched.append(spec)
        if names:
            raise ValueError(f"glyphs not found in the inventory: {sorted(names)}")
        patched.append(glyph_inventory.GlyphSpec(qc.GLYPH_EQ_SHOWN, qc.DISPLAY_EQ_PLAIN, constants.GLYPH_EQUAL,
                                                 advance=constants.ADVANCE_WIDTH))
        return patched
    except Exception as error:
        raise RuntimeError(f"patched_build_inventory failed: {error}") from error


def patched_build_glyphs(glyph_specs):
    """Return the glyph objects; the `=?` glyphs are `equal` plus `question` shifted one advance.

    Args:
        glyph_specs: list of GlyphSpec (patched inventory).
    """
    try:
        glyph_objects = ORIGINAL_BUILD_GLYPHS(glyph_specs)
        for name in qmark_glyph_names():
            pen = TTGlyphPen(glyph_objects)
            pen.addComponent(constants.GLYPH_EQUAL, (1, 0, 0, 1, 0, 0))
            pen.addComponent(qc.GLYPH_QUESTION, (1, 0, 0, 1, qc.QUESTION_OFFSET, 0))
            glyph_objects[name] = pen.glyph()
        return glyph_objects
    except Exception as error:
        raise RuntimeError(f"patched_build_glyphs failed: {error}") from error


def patched_emit_reveal(writer):
    """Emit REVEAL, then REVEAL_EQ (Type 8): eqDone turns into eqShown once a result glyph is visible.

    Args:
        writer: FeaWriter.
    """
    try:
        ORIGINAL_EMIT_REVEAL(writer)
        writer.begin_lookup(qc.LOOKUP_REVEAL_EQ)
        writer.line(f"    lookupflag {REVEAL_EQ_FLAG['value']};")
        writer.rule(f"rsub {glyph_inventory.GLYPH_EQ_DONE}' @VISIBLE_FINAL by {qc.GLYPH_EQ_SHOWN}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"patched_emit_reveal failed: {error}") from error


def install_patches(ignore_marks=False):
    """Install the in-memory patches.

    Args:
        ignore_marks: also skip GDEF marks (the grid cells of x) in REVEAL_EQ.
    """
    try:
        if ignore_marks:
            REVEAL_EQ_FLAG["value"] = constants.LOOKUP_FLAG_GRID_VIEW
        glyph_inventory.build_inventory = patched_build_inventory
        build_font.build_glyphs = patched_build_glyphs
        gsub_program.emit_reveal = patched_emit_reveal
        top_level = list(ORIGINAL_TOP_LEVEL)
        top_level.insert(top_level.index(constants.LOOKUP_REVEAL) + 1, qc.LOOKUP_REVEAL_EQ)
        constants.TOP_LEVEL_LOOKUPS = tuple(top_level)
    except Exception as error:
        raise RuntimeError(f"install_patches failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--style", choices=("Regular", "Strict", "both"), default="Regular")
        parser.add_argument("--baseline", action="store_true", help="build the unpatched shipping font")
        parser.add_argument("--output-dir", default=None)
        parser.add_argument("--ignore-marks", action="store_true")
        parser.add_argument("--addsub-digits", type=int, default=constants.DEFAULT_ADDSUB_DIGITS)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Build the requested fonts and print one JSON summary line each.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        if not arguments.baseline:
            install_patches(arguments.ignore_marks)
        output_dir = arguments.output_dir or (qc.BASELINE_DIR if arguments.baseline else qc.QMARK_DIR)
        styles = ("Regular", "Strict") if arguments.style == "both" else (arguments.style,)
        for style in styles:
            boundary = constants.BOUNDARY_STRICT if style == "Strict" else constants.BOUNDARY_LOOSE
            stats = build_font.build_font(output_dir=output_dir, boundary_mode=boundary,
                                          addsub_digits=arguments.addsub_digits)
            keys = ("style", "glyph_count", "lookup_count_total", "subtable_count", "gsub_bytes", "ttf_bytes",
                    "woff2_bytes", "seconds_total")
            print(json.dumps({key: stats[key] for key in keys}))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
