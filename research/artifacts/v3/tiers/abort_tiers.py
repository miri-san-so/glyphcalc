#!/usr/bin/env python3
"""Forced-abort safety of the tiered + / - rods (glyphcalc/tests/test_abort_safety.py adapted).

Usage:
    python3 research/artifacts/v3/tiers/abort_tiers.py [--fonts 20] [--sweep 600] [--report PATH]

A copy of each font gets 13 feature-switchable burner groups in front of the pipeline
(test_abort_safety.build_burner_font); every line is shaped with every burner count from the
first one that aborts up to --sweep more, and each aborted shaping is classified per expression
(test_abort_safety.classify): correct, no result, partial (some expressions exact, the others
blank) or WRONG (digits that are not the result). WRONG must be 0.

Lines: test_abort_safety's standard set plus 21-digit and 169-digit operands, the W1 / W1+1
boundary of the font, the 170-digit overflow and lines mixing short- and long-tier expressions.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tiers_constants  # noqa: E402
import testlib  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import test_tiers  # noqa: E402

DEFAULT_FONTS = "20"
REPORT_PATH = os.path.join(tiers_constants.RESULTS_DIR, "abort_tiers.json")
OUTCOMES = (test_abort_safety.OUTCOME_CORRECT, test_abort_safety.OUTCOME_NO_RESULT,
            test_abort_safety.OUTCOME_PARTIAL, test_abort_safety.OUTCOME_WRONG)


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--fonts", default=DEFAULT_FONTS, help="comma-separated font labels (test_tiers.font_entry)")
        parser.add_argument("--sweep", type=int, default=test_abort_safety.DEFAULT_SWEEP)
        parser.add_argument("--report", default=REPORT_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def tier_lines(tier1_digits, prefix):
    """Return the extra lines of the tiered rods: W1 boundary, 21 and 169 digits, overflow, mixes.

    Args:
        tier1_digits: W1.
        prefix: strict sentinel or nothing.
    """
    try:
        nines_21, nines_169 = "9" * 21, "9" * 169
        boundary = "9" * (tier1_digits + 1)
        bodies = [
            f"{nines_21}+{nines_21}=", f"1-{nines_21}=", f"1{'0' * 20}-1=", f"{'8' * 21}+1=",
            f"{nines_169}+{nines_169}=", f"1-{nines_169}=", f"{'1' + '0' * 168}-{'9' * 168}=",
            f"{boundary}+1=", f"1-{boundary}=", f"{'9' * tier1_digits}+1=",
            f"{'9' * 170}+1=",
            f"12345678901234567890123-98765432109876543210987=",
        ]
        lines = [prefix + body for body in bodies]
        lines.append(f"{prefix}1+1= {prefix}{nines_21}+1= {prefix}3-5= {prefix}1-{nines_21}=")
        lines.append(f"{prefix}{nines_169}+1= {prefix}12\u00d79= {prefix}7-9= {prefix}{boundary}-2=")
        return [line.ljust(test_abort_safety.MINIMUM_LINE_LENGTH) for line in lines]
    except Exception as error:
        raise RuntimeError(f"tier_lines failed: {error}") from error


def sweep_font(label, sweep_count):
    """Run the abort sweep on one font; return its report.

    Args:
        label: font label.
        sweep_count: burner counts per line past the first abort.
    """
    try:
        font_path, display_path, style = test_tiers.font_entry(label)
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[style]
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        widths, display_map = testlib.load_display_map(display_path)
        oracle = testlib.build_oracle_pattern(widths, boundary_mode)
        shaper = testlib.HarfBuzzShaper(font_path)
        burner_font = shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(test_abort_safety.build_burner_font(font_path)))
        tier1_digits = test_tiers.tier1_of(display_path) or tiers_constants.DEFAULT_TIER1_DIGITS
        lines = test_abort_safety.test_lines(int(widths), prefix) + tier_lines(tier1_digits, prefix)
        totals = {outcome: 0 for outcome in OUTCOMES}
        results, clean_failures = [], 0
        for text in lines:
            summary = test_abort_safety.sweep_line(shaper, burner_font, display_map, oracle, text, sweep_count)
            results.append(summary)
            for outcome, count in summary["outcomes_after_abort"].items():
                totals[outcome] += count
            if summary["clean_outcome"] != test_abort_safety.OUTCOME_CORRECT:
                clean_failures += 1
            counts = summary["outcomes_after_abort"]
            print(f"[abort {label}] {text.strip()[:40]:40s} aborted {summary['aborted_runs']:4d}: "
                  + " ".join(f"{outcome} {counts[outcome]}" for outcome in OUTCOMES))
            for example in summary["wrong_examples"][:2]:
                print(f"      wrong with {example['burners']} burners: {example['shown'][:100]!r}")
        verdict = "unsafe" if totals[test_abort_safety.OUTCOME_WRONG] else "fail-closed"
        print(f"ABORT {label}: {sum(totals.values())} aborted shapings -> {totals}, clean failures "
              f"{clean_failures} => {verdict.upper()}")
        return {"font": os.path.relpath(font_path, tiers_constants.PROTOTYPE_DIR), "lines": len(lines),
                "harfbuzz": shaper.uharfbuzz.version_string(), "sweep_per_line": sweep_count,
                "aborted_runs_total": sum(totals.values()), "outcomes_after_abort": totals,
                "lines_wrong_without_abort": clean_failures, "verdict": verdict, "per_line": results}
    except Exception as error:
        raise RuntimeError(f"sweep_font({label}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        report = {}
        if os.path.exists(arguments.report):
            with open(arguments.report, encoding="utf-8") as report_file:
                report = json.load(report_file)
        for label in arguments.fonts.split(","):
            report[label] = sweep_font(label, arguments.sweep)
            os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(report, report_file, indent=1, ensure_ascii=False)
        unsafe = any(entry["verdict"] == "unsafe" or entry["lines_wrong_without_abort"] for entry in report.values())
        return 1 if unsafe else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
