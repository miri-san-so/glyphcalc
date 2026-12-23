#!/usr/bin/env python3
"""Engine budgets of the v3 division prototype on the six HarfBuzz builds.

Usage:
    python3 research/artifacts/v3/div/measure_div.py [--div-digits 2,4,8] [--random 200] [--seed S]

Per K (and for the shipping font, on the lines it can compute):
    ops        nested-call / span ops per line on 2.6.4 .. 15.2.0 (HBOPS_UNLIMITED), worst ops per
               character as a share of each version's budget
    growth     output glyphs / input characters (HarfBuzz 14.2.1)
    versions   corner + random lines decoded against the oracle on all six versions (normal budget)
    packed     K copies of the worst unit in one run, normal budget, every version
    time       median microseconds per corner line (HBOPS_REPEAT) on 14.2.1 and 15.2.0
    sanitizer  GSUB sanitizer use per version (RT2 patch)
Reuses research/artifacts/v2-mul/measure_mul.py (run_hbops, sanitizer_table, packed_table) with the
ops-instrumented builds of the v2-mul worktree (div_constants.HBOPS_BIN_DIR).
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import div_constants  # noqa: E402
import constants  # noqa: E402

V2_MUL_DIR = os.path.join(div_constants.REPO_DIR, "research", "artifacts", "v2-mul")
sys.path.insert(0, V2_MUL_DIR)
sys.path.insert(0, div_constants.GLYPHCALC_TESTS_DIR)
import mul_constants  # noqa: E402
import measure_mul  # noqa: E402
import testlib  # noqa: E402
import test_div  # noqa: E402

mul_constants.HBOPS_BIN_DIR = div_constants.HBOPS_BIN_DIR
DEFAULT_SEED = 11
DEFAULT_RANDOM = 200
TIMING_REPEAT = 21
TIMING_VERSIONS = ("14.2.1", "15.2.0")
GROWTH_VERSION = "14.2.1"
BASELINE_FONT = os.path.join(div_constants.REPO_DIR, "glyphcalc", "fonts", "GlyphCalc-Regular.ttf")
REPORT_PATH = os.path.join(div_constants.RESULTS_DIR, "measure_div.json")
NINES_A = "9" * constants.DEFAULT_MAX_DIGITS
MIXED_A = "12345678901234567890"[:constants.DEFAULT_MAX_DIGITS]


def corner_lines(div_digits):
    """Return the named corner lines for K (the first five are computable by the shipping font too).

    Args:
        div_digits: K.
    """
    try:
        return {
            "1/1": "1/1=",
            "17/5": "17/5=",
            "A20_nines/9": f"{NINES_A}/9=",
            "A20_mixed/7": f"{MIXED_A}/7=",
            "A3/7": "123/7=",
            "A20_nines/BK_nines": f"{NINES_A}/{'9' * div_digits}=",
            "A20_mixed/BK_mixed": f"{MIXED_A}/{('98765432' * 3)[:div_digits]}=",
            "1/BK_nines": f"1/{'9' * div_digits}=",
            "1000/37": "1000/37=",
            "A10/B2": "1234567890/97=",
        }
    except Exception as error:
        raise RuntimeError(f"corner_lines({div_digits}) failed: {error}") from error


def ops_and_growth(font_path, lines, names):
    """Return per version the ops per line (unlimited budget) and the worst share; plus growth.

    Args:
        font_path: TTF path.
        lines: input lines (named corners first, then random ones).
        names: names of the leading corner lines.
    """
    try:
        table = {}
        growth = {}
        for version in div_constants.HB_VERSIONS:
            rows = measure_mul.run_hbops(version, font_path, lines, {mul_constants.ENV_UNLIMITED: "1"})
            factor = measure_mul.BUDGET_FACTORS[version]
            shares = [100.0 * row["ops"] / (row["budget"] or factor * len(text)) for row, text in zip(rows, lines)]
            worst_index = max(range(len(lines)), key=lambda index: shares[index])
            table[version] = {
                "corners": {name: {"ops": row["ops"], "share_percent": round(share, 2)}
                            for name, row, share in zip(names, rows, shares)},
                "worst_share_percent": round(shares[worst_index], 2),
                "worst_line": lines[worst_index],
            }
            if version == GROWTH_VERSION:
                ratios = [row["glyphs"] / len(text) for row, text in zip(rows, lines)]
                growth_worst = max(range(len(lines)), key=lambda index: ratios[index])
                growth = {"corners": {name: round(ratio, 2) for name, ratio in zip(names, ratios)},
                          "worst": round(ratios[growth_worst], 2), "worst_line": lines[growth_worst],
                          "max_glyphs": max(row["glyphs"] for row in rows)}
        return table, growth
    except Exception as error:
        raise RuntimeError(f"ops_and_growth({os.path.basename(font_path)}) failed: {error}") from error


def versions_table(font_path, lines, display_map, oracle):
    """Return per version how many lines decode to the oracle with the normal budget.

    Args:
        font_path: TTF path.
        lines: input lines.
        display_map: display map.
        oracle: DivOracle.
    """
    try:
        expected = [oracle.render(text, mark_results=True) for text in lines]
        result = {}
        for version in div_constants.HB_VERSIONS:
            rows = measure_mul.run_hbops(version, font_path, lines)
            decoded = measure_mul.decode_rows(rows, lines, display_map)
            correct = sum(1 for actual, wanted in zip(decoded, expected) if actual == wanted)
            failures = [{"input": text, "actual": actual, "expected": wanted}
                        for text, actual, wanted in zip(lines, decoded, expected) if actual != wanted][:3]
            result[version] = {"correct": f"{correct}/{len(lines)}", "examples": failures}
        return result
    except Exception as error:
        raise RuntimeError(f"versions_table failed: {error}") from error


def timing(font_path, corners):
    """Return median microseconds per corner line on the timing versions.

    Args:
        font_path: TTF path.
        corners: {name: line}.
    """
    try:
        table = {}
        for version in TIMING_VERSIONS:
            rows = measure_mul.run_hbops(version, font_path, list(corners.values()),
                                         {mul_constants.ENV_REPEAT: str(TIMING_REPEAT)})
            table[version] = {name: round(row["us"], 1) for name, row in zip(corners, rows)}
        return table
    except Exception as error:
        raise RuntimeError(f"timing failed: {error}") from error


def measure_font(div_digits, arguments):
    """Measure one prototype font; return its report.

    Args:
        div_digits: K.
        arguments: parsed arguments.
    """
    try:
        font_path = test_div.font_path(div_digits, constants.STYLE_REGULAR)
        widths, display_map = testlib.load_display_map(font_path.replace(".ttf", ".display.json"))
        oracle = test_div.DivOracle(widths, constants.BOUNDARY_LOOSE, div_digits)
        random_source = testlib.make_random_source(arguments.seed + div_digits)
        sample = test_div.random_lines(random_source, int(widths), div_digits, arguments.random, "")
        corners = corner_lines(div_digits)
        lines = list(corners.values()) + sample
        ops, growth = ops_and_growth(font_path, lines, list(corners))
        report = {
            "div_digits": div_digits,
            "stats": json.load(open(font_path.replace(".ttf", ".stats.json"), encoding="utf-8")),
            "ops": ops,
            "growth": growth,
            "versions": versions_table(font_path, lines, display_map, oracle),
            "packed": {name: measure_mul.packed_table(font_path, corners[name], display_map, oracle)
                       for name in ("1/1", "A20_nines/9", "A20_nines/BK_nines")},
            "time_us": timing(font_path, corners),
            "sanitizer": measure_mul.sanitizer_table(font_path, div_constants.SANITIZER_BIN_DIR),
        }
        return report
    except Exception as error:
        raise RuntimeError(f"measure_font(K={div_digits}) failed: {error}") from error


def measure_baseline():
    """Measure the shipping font on the one-digit-divisor corners (the lines it can compute)."""
    try:
        corners = dict(list(corner_lines(1).items())[:5])
        ops, growth = ops_and_growth(BASELINE_FONT, list(corners.values()), list(corners))
        return {"ops": ops, "growth": growth, "time_us": timing(BASELINE_FONT, corners),
                "sanitizer": measure_mul.sanitizer_table(BASELINE_FONT, div_constants.SANITIZER_BIN_DIR)}
    except Exception as error:
        raise RuntimeError(f"measure_baseline failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--div-digits", default=",".join(str(value) for value in div_constants.SWEEP_DIV_DIGITS))
        parser.add_argument("--random", type=int, default=DEFAULT_RANDOM)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        os.makedirs(div_constants.RESULTS_DIR, exist_ok=True)
        report = {"baseline": measure_baseline(), "prototypes": {}}
        for div_digits in [int(value) for value in arguments.div_digits.split(",")]:
            report["prototypes"][str(div_digits)] = measure_font(div_digits, arguments)
            entry = report["prototypes"][str(div_digits)]
            print(f"K={div_digits}: worst ops share " + ", ".join(
                f"{version} {entry['ops'][version]['worst_share_percent']}%" for version in div_constants.HB_VERSIONS)
                + f"; growth worst {entry['growth']['worst']}x; versions "
                + ", ".join(f"{version} {entry['versions'][version]['correct']}" for version in div_constants.HB_VERSIONS),
                flush=True)
        with open(REPORT_PATH, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1)
        print(f"wrote {REPORT_PATH}")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
