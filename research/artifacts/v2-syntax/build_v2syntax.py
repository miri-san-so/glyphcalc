#!/usr/bin/env python3
"""Build one v2-syntax prototype font (research/v2-syntax.md) with the glyphcalc/src build helpers.

Usage:
    python3 build_v2syntax.py [--rods 169] [--fraction 8] [--chain 4] [--no-negative]
                              [--no-hyphen-guard] [--no-sign-guard] [--boundary loose|strict] [--output-dir DIR]
"""

import argparse
import json
import os
import time

import syntax_constants as names
from syntax_constants import constants
import build_font
import inventory_v2syntax
import gsub_v2syntax

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont

PROTOTYPE_FAMILY = "GlyphCalc V2Syntax"
PROTOTYPE_BASENAME = "GlyphCalc-V2Syntax"


def build_font_v2(params, output_dir):
    """Build the prototype TTF and WOFF2; return {"ttf", "display", "stats"}.

    Args:
        params: inventory_v2syntax.SyntaxParams.
        output_dir: directory for every output file.
    """
    try:
        started = time.perf_counter()
        os.makedirs(output_dir, exist_ok=True)
        paths = {
            "ttf": os.path.join(output_dir, PROTOTYPE_BASENAME + ".ttf"),
            "woff2": os.path.join(output_dir, PROTOTYPE_BASENAME + ".woff2"),
            "fea": os.path.join(output_dir, PROTOTYPE_BASENAME + ".fea"),
            "display": os.path.join(output_dir, PROTOTYPE_BASENAME + ".display.json"),
        }
        glyph_specs = inventory_v2syntax.build_inventory_v2(params)
        glyph_order = [spec.name for spec in glyph_specs]
        builder = FontBuilder(constants.UNITS_PER_EM, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(dict(constants.CMAP_ENTRIES))
        builder.setupGlyf(build_font.build_glyphs(glyph_specs))
        builder.setupHorizontalMetrics(build_font.compute_metrics(builder.font, glyph_specs))
        builder.setupHorizontalHeader(ascent=constants.ASCENT, descent=constants.DESCENT)
        builder.setupNameTable({
            "familyName": PROTOTYPE_FAMILY, "styleName": constants.STYLE_NAME,
            "uniqueFontIdentifier": f"{PROTOTYPE_BASENAME};{constants.FONT_VERSION}",
            "fullName": f"{PROTOTYPE_FAMILY} {constants.STYLE_NAME}", "psName": PROTOTYPE_BASENAME,
            "version": constants.FONT_VERSION,
        })
        builder.setupOS2(sTypoAscender=constants.ASCENT, sTypoDescender=constants.DESCENT, sTypoLineGap=0,
                         usWinAscent=constants.ASCENT, usWinDescent=-constants.DESCENT, achVendID="NONE", fsType=0)
        builder.setupPost(keepGlyphNames=True, isFixedPitch=1)
        fea_text, writer, lookups = gsub_v2syntax.generate_fea_v2(params, glyph_order)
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
            json.dump({"max_digits": params.mul_digits, "addsub_digits": params.integer_digits,
                       "boundary": params.boundary_mode, "style": PROTOTYPE_BASENAME,
                       "result_glyphs": [spec.name for spec in glyph_specs if spec.is_result],
                       "display": {spec.name: spec.display for spec in glyph_specs}}, display_file, ensure_ascii=False)
        compiled = TTFont(paths["ttf"])
        gsub = compiled["GSUB"].table
        stats = {
            "params": params.__dict__,
            "glyph_count": len(glyph_order),
            "lookup_count_total": len(gsub.LookupList.Lookup),
            "top_level_lookups": lookups,
            "subtable_count": sum(lookup.SubTableCount for lookup in gsub.LookupList.Lookup),
            "rule_count_total": sum(writer.rule_counts.values()),
            "gsub_bytes": len(compiled.reader["GSUB"]),
            "ttf_bytes": os.path.getsize(paths["ttf"]),
            "woff2_bytes": os.path.getsize(paths["woff2"]),
            "fea_bytes": len(fea_text.encode("utf-8")),
            "seconds_feaLib_compile": round(compile_seconds, 2),
            "seconds_total": round(time.perf_counter() - started, 2),
        }
        return {"ttf": paths["ttf"], "display": paths["display"], "stats": stats}
    except Exception as error:
        raise RuntimeError(f"build_font_v2({params}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--rods", type=int, default=names.DEFAULT_ROD_COUNT)
        parser.add_argument("--fraction", type=int, default=names.DEFAULT_FRACTION_DIGITS)
        parser.add_argument("--chain", type=int, default=names.DEFAULT_CHAIN_OPERANDS)
        parser.add_argument("--no-negative", action="store_true")
        parser.add_argument("--no-hyphen-guard", action="store_true")
        parser.add_argument("--no-sign-guard", action="store_true")
        parser.add_argument("--boundary", choices=constants.BOUNDARY_MODES, default=constants.BOUNDARY_LOOSE)
        parser.add_argument("--output-dir", default=os.path.join(names.SCRATCH_DIR, "manual"))
        arguments = parser.parse_args()
        params = inventory_v2syntax.SyntaxParams(
            rod_count=arguments.rods, fraction_digits=arguments.fraction, chain_operands=arguments.chain,
            negative_first=not arguments.no_negative, hyphen_guard=not arguments.no_hyphen_guard,
            sign_guard=not arguments.no_sign_guard, boundary_mode=arguments.boundary)
        result = build_font_v2(params, arguments.output_dir)
        print(json.dumps({key: value for key, value in result["stats"].items() if key != "top_level_lookups"}))
        print(result["ttf"])
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    raise SystemExit(main())
