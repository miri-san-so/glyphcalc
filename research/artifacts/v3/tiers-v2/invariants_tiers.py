#!/usr/bin/env python3
"""Run glyphcalc/tests/test_invariants.py's checks on a tiered-rod prototype build (research/v3-tiers-v2.md).

Usage:
    python3 research/artifacts/v3/tiers-v2/invariants_tiers.py --dir BUILD_DIR [--report PATH]

BUILD_DIR holds GlyphCalcTiers-Regular.{ttf,woff2,fea,stats.json,display.json} from
`build_font.py --boundary loose --tier1-digits 20 --output-dir BUILD_DIR`. The checks are test_invariants'
own functions with the prototype's lookup list (EXPAND Type 2, UNHIDE Type 1, FETCH_1L..FETCH_ML Type 8
with IgnoreLigatures), the prototype's glyph inventory and its font paths. GDEF is checked here instead,
because the prototype adds the short tier's hidden operands hd{t}* to the ligature class on purpose
(HANDOFF §2 lists only dH*, ptH, padH there): the expected ligature set is main's plus hd{t}*, hpt{t}, hpad{t}.
"""

import argparse
import functools
import json
import os
import sys

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR))))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import test_invariants  # noqa: E402
from testlib import constants  # noqa: E402
import glyph_inventory as inventory  # noqa: E402
import gsub_program  # noqa: E402

DEFAULT_REPORT = os.path.join(ARTIFACT_DIR, "results", "invariants_tiers.json")
STYLE = constants.STYLE_REGULAR
TYPE_SINGLE = 1
TYPE_MULTIPLE = 2
TYPE_REVERSE = 8


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--dir", required=True)
        parser.add_argument("--report", default=DEFAULT_REPORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def tiers_font_paths(build_dir):
    """Return a font_paths replacement that points the Regular style at the prototype build.

    Args:
        build_dir: the prototype's --output-dir.
    """
    try:
        basename = f"{constants.FAMILY_NAME}{constants.TIERS_FAMILY_SUFFIX}-{STYLE}"

        def font_paths(style_name):
            """Return the prototype's artefact paths (any style name maps to the one prototype font)."""
            try:
                stem = os.path.join(build_dir, basename)
                return {"ttf": stem + ".ttf", "woff2": stem + ".woff2", "fea": stem + ".fea",
                        "display_map": stem + ".display.json", "stats": stem + ".stats.json"}
            except Exception as inner_error:
                raise RuntimeError(f"font_paths({style_name}) failed: {inner_error}") from inner_error
        return font_paths
    except Exception as error:
        raise RuntimeError(f"tiers_font_paths failed: {error}") from error


def configure(build_dir, tier1_digits):
    """Point test_invariants at the prototype: lookup list, types, flags, inventory and paths.

    Args:
        build_dir: the prototype's --output-dir.
        tier1_digits: W1 of the build.
    """
    try:
        constants.TOP_LEVEL_LOOKUPS = constants.TIERED_TOP_LEVEL_LOOKUPS
        constants.FORWARD_LOOKUPS = constants.TIERED_FORWARD_LOOKUPS
        constants.font_paths = tiers_font_paths(build_dir)
        test_invariants.EXPECTED_INNER_TYPES.update({constants.LOOKUP_EXPAND: TYPE_MULTIPLE,
                                                     constants.LOOKUP_UNHIDE: TYPE_SINGLE})
        test_invariants.EXPECTED_INNER_TYPES.update({name: TYPE_REVERSE for name in constants.LOOKUP_FETCH_LONG_PASSES})
        test_invariants.EXPECTED_LOOKUP_FLAGS.update({name: test_invariants.FLAG_IGNORE_LIGATURES
                                                      for name in constants.LOOKUP_FETCH_LONG_PASSES})
        inventory.build_inventory = functools.partial(inventory.build_inventory, tier1_digits=tier1_digits)
    except Exception as error:
        raise RuntimeError(f"configure failed: {error}") from error


def check_gdef_tiers(results, label, font):
    """GDEF of the prototype: ligatures = main's set plus the short tier's hidden operands; marks unchanged.

    Args:
        results: list collecting results.
        label: font label.
        font: TTFont.
    """
    try:
        class_defs = font[test_invariants.TABLE_GDEF].table.GlyphClassDef.classDefs
        glyph_order = font.getGlyphOrder()
        actual_ligatures = {name for name in glyph_order if class_defs.get(name, 0) == test_invariants.GDEF_CLASS_LIGATURE}
        actual_marks = {name for name in glyph_order if class_defs.get(name, 0) == test_invariants.GDEF_CLASS_MARK}
        ligatures = set([inventory.hidden_operand_digit(value) for value in range(constants.RADIX)]
                        + [inventory.GLYPH_HIDDEN_POINT, inventory.GLYPH_HIDDEN_PAD, gsub_program.BLANK]
                        + gsub_program.mul_b_digits())
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
            ligatures |= set(gsub_program.tier_hidden_glyphs(operand_index)[0])
        marks = {constants.GLYPH_COMBINING_MARK} | set(gsub_program.mul_mark_cells())
        test_invariants.record(results, label, "6' GDEF ligature class = main's set + hd{t}*, hpt{t}, hpad{t}",
                               actual_ligatures == ligatures,
                               f"font {len(actual_ligatures)} glyphs, expected {len(ligatures)}")
        test_invariants.record(results, label, "6' GDEF mark class unchanged", actual_marks == marks,
                               f"font {len(actual_marks)} glyphs, expected {len(marks)}")
    except Exception as error:
        raise RuntimeError(f"check_gdef_tiers({label}) failed: {error}") from error


def main(argv=None):
    """Run the checks and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        with open(tiers_font_paths(arguments.dir)(STYLE)["display_map"], encoding="utf-8") as display_file:
            tier1_digits = json.load(display_file)[constants.DISPLAY_KEY_TIER1_DIGITS]
        configure(arguments.dir, tier1_digits)
        results, fonts = [], {}
        stats = test_invariants.load_stats(STYLE)
        for source in test_invariants.SOURCES:
            fonts[source] = test_invariants.load_font(STYLE, source)
            label = f"{STYLE}Tiers/{source}"
            font = fonts[source]
            test_invariants.check_features(results, label, font)
            test_invariants.check_lookup_order(results, label, font)
            test_invariants.check_tables(results, label, STYLE, font, stats)
            test_invariants.check_advances(results, label, font, stats)
            test_invariants.check_export_names(results, label, STYLE, source, stats)
            test_invariants.check_wildcard_ranges(results, label, STYLE, font)
            check_gdef_tiers(results, label, font)
            test_invariants.check_rtl_scripts(results, label, STYLE, font)
            if source == test_invariants.SOURCE_TTF:
                test_invariants.report_lookups(results, label, font)
        test_invariants.check_woff2_round_trip(results, STYLE, fonts[test_invariants.SOURCE_TTF],
                                               fonts[test_invariants.SOURCE_WOFF2])
        test_invariants.check_shaping_sanity(results, STYLE)
        test_invariants.check_sanitizer(results, STYLE)
        failures = [entry for entry in results if entry["status"] == test_invariants.STATUS_FAIL]
        report = {"checks": len(results), "passed": len(results) - len(failures), "failed": len(failures),
                  "results": results}
        os.makedirs(os.path.dirname(os.path.abspath(arguments.report)), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=2)
        print(f"[invariants tiers] {report['passed']}/{report['checks']} checks passed, {len(failures)} failed")
        for entry in failures:
            print(f"  FAILED [{entry['font']}] {entry['check']}: {entry['detail']}")
        for entry in results:
            if "range" in entry["check"] or "sanitizer" in entry["check"]:
                print(f"  {entry['status']} {entry['check']}: {entry['detail']}")
        return 1 if failures else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
