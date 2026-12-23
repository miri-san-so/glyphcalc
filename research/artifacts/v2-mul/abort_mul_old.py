#!/usr/bin/env python3
"""Budget-exhaustion sweep on HarfBuzz 2.6.4 (and 3.4.0 / 11.0.0) for the v2 multiplication prototype.

Usage:
    python3 research/artifacts/v2-mul/abort_mul_old.py [--width 16] [--burners 0-72] [--versions 2.6.4,3.4.0]

HarfBuzz <= 11 has different failure semantics from 12+: when max_ops is used up, every LATER
nested lookup call is refused (the chain rule then does nothing) but shaping goes on, Type 8
lookups included, and hb_shape_full still reports success. 2.6.4's budget is only
max(64 x length, 1024). This test prepends K burner passes (a chain rule on every glyph calling an
identity lookup: exactly 1 op per glyph per pass on these versions; each burner is its own
LookupList entry, because HarfBuzz merges repeated indices of one feature) to the rlig feature of a copy
of the font, for every K in the range, so the exhaustion point moves back through the whole
pipeline. Every output line is classified like test_abort_safety (correct / no result / partial /
WRONG, per expression); WRONG must be 0.
"""

import argparse
import io
import json
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mul_constants  # noqa: E402
import constants  # noqa: E402

sys.path.insert(0, mul_constants.GLYPHCALC_TESTS_DIR)
import testlib  # noqa: E402
import test_abort_safety  # noqa: E402
import test_mul  # noqa: E402
import measure_mul  # noqa: E402
import abort_mul  # noqa: E402

from fontTools.ttLib import TTFont  # noqa: E402

DEFAULT_BURNERS = "0-72"
DEFAULT_VERSIONS = "2.6.4,3.4.0,11.0.0"
RANGE_SEPARATOR = "-"
PAD_TO = 24          # pad lines with spaces: 2.6.4's floor is 1024 ops (= 64 x 16 characters)
REPORT_TEMPLATE = os.path.join(mul_constants.RESULTS_DIR, "abort_mul_old_N{width}.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=mul_constants.DEFAULT_MUL_DIGITS)
        parser.add_argument("--burners", default=DEFAULT_BURNERS)
        parser.add_argument("--versions", default=DEFAULT_VERSIONS)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def burner_font_bytes(font_path, burner_count):
    """Return a copy of the font with ``burner_count`` burner passes first in rlig.

    Args:
        font_path: TTF path.
        burner_count: number of burner passes (aliases of one lookup).
    """
    try:
        font = TTFont(font_path)
        glyph_order = font.getGlyphOrder()
        gsub = font["GSUB"].table
        old_lookups = list(gsub.LookupList.Lookup)
        shift = 1 + burner_count
        for lookup in old_lookups:
            for lookup_type, subtable in test_abort_safety.inner_subtables(lookup):
                for record in test_abort_safety.substitution_records(lookup_type, subtable):
                    record.LookupListIndex += shift
        # Distinct LookupList entries: HarfBuzz merges repeated indices of one feature into one pass.
        burner = test_abort_safety.make_burner_lookup(glyph_order, 0)
        gsub.LookupList.Lookup = [test_abort_safety.make_identity_lookup(glyph_order)] + [burner] * burner_count + old_lookups
        gsub.LookupList.LookupCount = len(gsub.LookupList.Lookup)
        for feature_record in gsub.FeatureList.FeatureRecord:
            indices = [index + shift for index in feature_record.Feature.LookupListIndex]
            feature_record.Feature.LookupListIndex = list(range(1, 1 + burner_count)) + indices
            feature_record.Feature.LookupCount = len(feature_record.Feature.LookupListIndex)
        output = io.BytesIO()
        font.save(output)
        return output.getvalue()
    except Exception as error:
        raise RuntimeError(f"burner_font_bytes({burner_count}) failed: {error}") from error


def main(argv=None):
    """Run the sweep; return 0 when no output shows a wrong result.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        font_path = test_mul.font_path(arguments.width, constants.STYLE_REGULAR)
        widths, display_map = testlib.load_display_map(font_path.replace(".ttf", ".display.json"))
        oracle = test_mul.MulOracle(widths, constants.BOUNDARY_LOOSE)
        lines = [line.ljust(PAD_TO) for line in abort_mul.abort_lines(arguments.width, "")]
        first, last = (int(part) for part in arguments.burners.split(RANGE_SEPARATOR))
        report = {"width": arguments.width, "burners": [first, last], "versions": {}}
        exit_status = 0
        with tempfile.TemporaryDirectory() as scratch_dir:
            font_files = {}
            for burner_count in range(first, last + 1):
                path = os.path.join(scratch_dir, f"burn{burner_count}.ttf")
                with open(path, "wb") as font_file:
                    font_file.write(burner_font_bytes(font_path, burner_count))
                font_files[burner_count] = path
            for version in arguments.versions.split(","):
                totals = {outcome: 0 for outcome in (test_abort_safety.OUTCOME_CORRECT,
                                                     test_abort_safety.OUTCOME_NO_RESULT,
                                                     test_abort_safety.OUTCOME_PARTIAL,
                                                     test_abort_safety.OUTCOME_WRONG)}
                wrong_examples = []
                for burner_count, path in font_files.items():
                    rows = measure_mul.run_hbops(version, path, lines)
                    for row, text in zip(rows, lines):
                        decoded = test_abort_safety.visible_text(
                            testlib.decode_glyphs(row["names"], row["clusters"], text, display_map), False)
                        outcome = test_abort_safety.classify(decoded, text, oracle)
                        totals[outcome] += 1
                        if outcome == test_abort_safety.OUTCOME_WRONG and len(wrong_examples) < 5:
                            wrong_examples.append({"burners": burner_count, "input": text, "shown": decoded})
                report["versions"][version] = {"totals": totals, "wrong_examples": wrong_examples}
                print(f"[exhaust {version}] N={arguments.width} burners {first}..{last} x {len(lines)} lines: {totals}")
                for example in wrong_examples[:3]:
                    print(f"      WRONG {example}")
                if totals[test_abort_safety.OUTCOME_WRONG]:
                    exit_status = 1
        report_path = REPORT_TEMPLATE.format(width=arguments.width)
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return exit_status
    except Exception as error:
        raise RuntimeError(f"abort_mul_old main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
