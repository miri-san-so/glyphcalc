#!/usr/bin/env python3
"""Build GlyphCalc prototype fonts with tiered + / - rods (v3 research).

Usage:
    python3 research/artifacts/v3/tiers/build_tiers_font.py [--tier1 10,20,40] [--boundary loose|strict]
                                                            [--addsub-digits 169] [--max-digits 20]

Writes per W1 into research/artifacts/v3/tiers/build/:
    GlyphCalcTiers-W1_{W1}-{style}.ttf, .woff2, .fea, .display.json (same format as glyphcalc/build),
    .stats.json

The font is the shipping v2 font (glyphcalc/src) with the + / - rods split into a short tier of
W1 rods and an on-demand long tier up to W2: the generator is tiers_gsub_program.py /
tiers_glyph_inventory.py, edited copies of gsub_program.py / glyph_inventory.py. Every other piece
(outlines, metrics, Extension wrapping, Strict's RTL scripts) comes from glyphcalc/src/build_font.py.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tiers_constants  # noqa: E402  (also puts glyphcalc/src on sys.path)
import constants  # noqa: E402
import build_font  # noqa: E402
import tiers_glyph_inventory  # noqa: E402
import tiers_gsub_program  # noqa: E402

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString  # noqa: E402
from fontTools.fontBuilder import FontBuilder  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

STATS_KEYS = ("tier1_digits", "style", "glyph_count", "lookup_count_total", "subtable_count", "gsub_bytes",
              "ttf_bytes", "woff2_bytes", "seconds_feaLib_compile")
LIST_SEPARATOR = ","


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--tier1", default=LIST_SEPARATOR.join(str(width) for width in tiers_constants.SWEEP_TIER1_DIGITS),
                            help="comma-separated W1 values (short-tier rods)")
        parser.add_argument("--boundary", choices=constants.BOUNDARY_MODES, default=constants.BOUNDARY_LOOSE)
        parser.add_argument("--addsub-digits", type=int, default=tiers_constants.DEFAULT_TIER2_DIGITS,
                            help="W2, the + / - operand limit (long tier)")
        parser.add_argument("--max-digits", type=int, default=tiers_constants.DEFAULT_MAX_DIGITS,
                            help="N, the x / / operand limit")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def font_paths(tier1_digits, boundary_mode):
    """Return the output paths of one prototype font.

    Args:
        tier1_digits: W1.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        style = constants.BOUNDARY_STYLE_NAMES[boundary_mode]
        base = os.path.join(tiers_constants.BUILD_DIR,
                            tiers_constants.FONT_BASENAME_TEMPLATE.format(tier1=tier1_digits, style=style))
        return {"ttf": base + tiers_constants.TTF_SUFFIX, "woff2": base + ".woff2", "fea": base + ".fea",
                "display": base + tiers_constants.DISPLAY_SUFFIX, "stats": base + tiers_constants.STATS_SUFFIX,
                "style": style}
    except Exception as error:
        raise RuntimeError(f"font_paths({tier1_digits}) failed: {error}") from error


def coverage_ranges(font):
    """Return, per top-level + / - read lookup, the worst number of glyph-ID ranges of any coverage.

    A wildcard class that is one contiguous ID range compiles to one RangeRecord (D21, RT2).

    Args:
        font: TTFont with a compiled GSUB (Extension-wrapped or not).
    """
    try:
        gsub = font["GSUB"].table
        glyph_ids = {name: index for index, name in enumerate(font.getGlyphOrder())}
        lookup_names = list(tiers_constants.TOP_LEVEL_LOOKUPS)
        feature_indices = []
        for feature_record in gsub.FeatureList.FeatureRecord:
            if feature_record.FeatureTag == constants.FEATURE_TAGS[0]:
                feature_indices = list(feature_record.Feature.LookupListIndex)
                break
        computing = [name for name in lookup_names if name not in constants.DISPLAY_LOOKUPS]
        report = {}
        for name, lookup_index in zip(computing, feature_indices):
            lookup = gsub.LookupList.Lookup[lookup_index]
            worst = 0
            for subtable in lookup.SubTable:
                inner = getattr(subtable, "ExtSubTable", subtable)
                coverages = list(getattr(inner, "BacktrackCoverage", []) or []) + list(getattr(inner, "LookAheadCoverage", []) or [])
                for coverage in coverages:
                    identifiers = sorted(glyph_ids[glyph] for glyph in coverage.glyphs)
                    ranges = 1 + sum(1 for previous, current in zip(identifiers, identifiers[1:]) if current != previous + 1)
                    worst = max(worst, ranges)
            report[name] = worst
        return report
    except Exception as error:
        raise RuntimeError(f"coverage_ranges failed: {error}") from error


def lookup_statistics(font_path):
    """Return lookup / subtable counts, table sizes and coverage ranges of a compiled font.

    Args:
        font_path: path of the TTF.
    """
    try:
        font = TTFont(font_path)
        lookups = font["GSUB"].table.LookupList.Lookup
        return {
            "glyph_count": len(font.getGlyphOrder()),
            "lookup_count_total": len(lookups),
            "lookup_count_top_level": len(tiers_constants.TOP_LEVEL_LOOKUPS),
            "subtable_count": sum(lookup.SubTableCount for lookup in lookups),
            "gsub_bytes": len(font.reader["GSUB"]),
            "gdef_bytes": len(font.reader["GDEF"]),
            "worst_coverage_ranges": coverage_ranges(font),
        }
    except Exception as error:
        raise RuntimeError(f"lookup_statistics({font_path}) failed: {error}") from error


def build_tiers_font(tier1_digits, boundary_mode=constants.BOUNDARY_LOOSE,
                     addsub_digits=tiers_constants.DEFAULT_TIER2_DIGITS, max_digits=tiers_constants.DEFAULT_MAX_DIGITS):
    """Build one prototype font and return its statistics.

    Args:
        tier1_digits: W1, short-tier rods of every + / - expression.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        addsub_digits: W2, the + / - operand limit.
        max_digits: N of x and /.
    """
    try:
        started = time.perf_counter()
        paths = font_paths(tier1_digits, boundary_mode)
        os.makedirs(tiers_constants.BUILD_DIR, exist_ok=True)
        glyph_specs = tiers_glyph_inventory.build_inventory(max_digits)
        glyph_order = [spec.name for spec in glyph_specs]
        basename = os.path.splitext(os.path.basename(paths["ttf"]))[0]
        family_name = f"{constants.FAMILY_NAME} Tiers W1 {tier1_digits}"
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
        builder.font["head"].fontRevision = constants.FONT_VERSION_NUMBER
        fea_text, writer = tiers_gsub_program.generate_fea(max_digits, boundary_mode, addsub_digits, tier1_digits)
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
            json.dump({"max_digits": max_digits, "addsub_digits": addsub_digits, "tier1_digits": tier1_digits,
                       "boundary": boundary_mode, "style": paths["style"],
                       "result_glyphs": [spec.name for spec in glyph_specs if spec.is_result],
                       "display": {spec.name: spec.display for spec in glyph_specs}},
                      display_file, indent=0, ensure_ascii=False)
        stats = {"tier1_digits": tier1_digits, "addsub_digits": addsub_digits, "max_digits": max_digits,
                 "style": paths["style"]}
        stats.update(lookup_statistics(paths["ttf"]))
        stats.update({
            "rule_counts": dict(writer.rule_counts),
            "ttf_bytes": os.path.getsize(paths["ttf"]),
            "woff2_bytes": os.path.getsize(paths["woff2"]),
            "fea_bytes": len(fea_text.encode("utf-8")),
            "growth_1plus1": round((4 + tier1_digits + 1) / 4, 2),
            "seconds_feaLib_compile": round(compile_seconds, 2),
            "seconds_total": round(time.perf_counter() - started, 2),
        })
        with open(paths["stats"], "w", encoding="utf-8") as stats_file:
            json.dump(stats, stats_file, indent=2)
        return stats
    except Exception as error:
        raise RuntimeError(f"build_tiers_font(W1={tier1_digits}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        for width_text in arguments.tier1.split(LIST_SEPARATOR):
            stats = build_tiers_font(int(width_text), arguments.boundary, arguments.addsub_digits, arguments.max_digits)
            print(json.dumps({key: stats[key] for key in STATS_KEYS}))
            print(json.dumps(stats["worst_coverage_ranges"]))
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
