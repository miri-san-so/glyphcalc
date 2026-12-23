#!/usr/bin/env python3
"""Forced-abort sweep (decision D33 / D37) on the v2 multiplication prototype.

Usage:
    python3 research/artifacts/v2-mul/abort_mul.py [--width 16] [--sweep 400] [--style Regular]

Re-uses glyphcalc/tests/test_abort_safety.py unchanged (burner passes in front of the pipeline,
binary search for the abort threshold, then a sweep that moves the abort point back through every
lookup), with the x rule of the oracle updated (test_mul.MulOracle) and lines that exercise the
grid: corner multiplications, mixed lines with + - / and several x per line. The verdict must be
fail-closed or abort-exact: no expression may ever show a wrong result.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mul_constants  # noqa: E402
import constants  # noqa: E402

sys.path.insert(0, mul_constants.GLYPHCALC_TESTS_DIR)
import testlib  # noqa: E402
import test_abort_safety  # noqa: E402
import test_mul  # noqa: E402

DEFAULT_SWEEP = 400
REPORT_TEMPLATE = os.path.join(mul_constants.RESULTS_DIR, "abort_mul_N{width}_{style}.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=mul_constants.DEFAULT_MUL_DIGITS)
        parser.add_argument("--sweep", type=int, default=DEFAULT_SWEEP)
        parser.add_argument("--style", default=constants.STYLE_REGULAR)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def abort_lines(width, prefix):
    """Return the sweep lines: grid corners, mixed operators, several x per line.

    Args:
        width: N.
        prefix: strict sentinel or nothing.
    """
    try:
        nines = "9" * width
        half = "7" * (width // 2)
        bodies = [
            f"{nines}\u00d7{nines}=", f"1\u00d7{nines}=", f"{nines}*1=", "12\u00d734=", "0\u00d70=",
            f"{half}\u00d7{half}9=", f"1{'0' * (width - 1)}\u00d71{'0' * (width - 1)}=",
            f"1\u00d7{nines}9=",
        ]
        lines = [prefix + body for body in bodies]
        lines.append(f"{prefix}12\u00d734= {prefix}129+871= {prefix}{half}\u00d7{half}= {prefix}17/5=")
        lines.append(f"{prefix}{nines}\u00d7{nines}= {prefix}{nines}*{nines}= {prefix}1-{nines}=")
        lines.append(f"{prefix}3\u00d77= {prefix}45\u00d767= {prefix}891\u00d7234= {prefix}5678\u00d79012=")
        lines += test_abort_safety.test_lines(width, prefix)
        return [line.ljust(test_abort_safety.MINIMUM_LINE_LENGTH) for line in lines]
    except Exception as error:
        raise RuntimeError(f"abort_lines failed: {error}") from error


def main(argv=None):
    """Run the sweep; return 0 when no aborted shaping shows a wrong result.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        font_path = test_mul.font_path(arguments.width, arguments.style)
        widths, display_map = testlib.load_display_map(font_path.replace(".ttf", ".display.json"))
        boundary_mode = constants.BOUNDARY_STRICT if arguments.style == constants.STYLE_STRICT else constants.BOUNDARY_LOOSE
        oracle = test_mul.MulOracle(widths, boundary_mode)
        shaper = testlib.HarfBuzzShaper(font_path)
        burner_font = shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(test_abort_safety.build_burner_font(font_path)))
        prefix = constants.CHAR_SPACE if boundary_mode == constants.BOUNDARY_STRICT else ""
        totals = {outcome: 0 for outcome in (test_abort_safety.OUTCOME_CORRECT, test_abort_safety.OUTCOME_NO_RESULT,
                                             test_abort_safety.OUTCOME_PARTIAL, test_abort_safety.OUTCOME_WRONG)}
        lines_report = []
        clean_failures = 0
        for text in abort_lines(arguments.width, prefix):
            summary = test_abort_safety.sweep_line(shaper, burner_font, display_map, oracle, text, arguments.sweep)
            lines_report.append(summary)
            for outcome, count in summary["outcomes_after_abort"].items():
                totals[outcome] += count
            clean_failures += summary["clean_outcome"] != test_abort_safety.OUTCOME_CORRECT
            outcomes = summary["outcomes_after_abort"]
            print(f"[abort N={arguments.width}] {text.strip()[:50]:50s} aborted {summary['aborted_runs']:4d}: "
                  + " ".join(f"{name} {count}" for name, count in outcomes.items()))
            for example in summary["wrong_examples"][:2]:
                print(f"      WRONG with {example['burners']} burners: {example['shown']!r}")
        verdict = ("unsafe" if totals[test_abort_safety.OUTCOME_WRONG]
                   else "fail-closed" if totals[test_abort_safety.OUTCOME_NO_RESULT] + totals[test_abort_safety.OUTCOME_PARTIAL]
                   else "abort-exact")
        report = {"font": font_path, "harfbuzz": shaper.uharfbuzz.version_string(), "sweep": arguments.sweep,
                  "totals": totals, "clean_failures": clean_failures, "verdict": verdict, "lines": lines_report}
        report_path = REPORT_TEMPLATE.format(width=arguments.width, style=arguments.style)
        os.makedirs(os.path.dirname(report_path), exist_ok=True)
        with open(report_path, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"ABORT SAFETY N={arguments.width} {arguments.style}: {sum(totals.values())} aborted shapings -> "
              f"{totals} => {verdict.upper()}; lines wrong without abort: {clean_failures}")
        return 0 if verdict != "unsafe" and clean_failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"abort_mul main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
