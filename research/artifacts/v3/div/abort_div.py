#!/usr/bin/env python3
"""Forced-abort sweep (decision D33 / D37) on the v3 division prototype.

Usage:
    python3 research/artifacts/v3/div/abort_div.py [--div-digits 8] [--sweep 400] [--style Regular]

Re-uses glyphcalc/tests/test_abort_safety.py unchanged (burner passes in front of the pipeline,
binary search for the abort threshold, then a sweep that moves the abort point back through every
lookup), with the / rule of the oracle updated (test_div.DivOracle) and lines that exercise the
grid: corner divisions, B = 0, mixed lines with + - x and several / per line. The verdict must be
fail-closed or abort-exact: no expression may ever show a wrong result.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import div_constants  # noqa: E402
import constants  # noqa: E402

sys.path.insert(0, div_constants.GLYPHCALC_TESTS_DIR)
import testlib  # noqa: E402
import test_abort_safety  # noqa: E402
import test_div  # noqa: E402

DEFAULT_SWEEP = 400
REPORT_TEMPLATE = os.path.join(div_constants.RESULTS_DIR, "abort_div_K{width}_{style}.json")
MAX_DIGITS = constants.DEFAULT_MAX_DIGITS


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--div-digits", dest="width", type=int, default=div_constants.DEFAULT_DIV_DIGITS)
        parser.add_argument("--sweep", type=int, default=DEFAULT_SWEEP)
        parser.add_argument("--style", default=constants.STYLE_REGULAR)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def abort_lines(width, prefix):
    """Return the sweep lines: grid corners, B = 0, mixed operators, several / per line.

    Args:
        width: K (maximum divisor digits).
        prefix: strict sentinel or nothing.
    """
    try:
        nines = "9" * MAX_DIGITS
        divisor = "9" * width
        bodies = [
            f"{nines}/{divisor}=", f"{nines}\u00f79=", f"1/{divisor}=", "1000/37=", f"{nines}/{'0' * width}=",
            f"12345678901234567890/{('98765432' * 3)[:width]}=", f"1{'0' * (MAX_DIGITS - 1)}/7=", "17/5=",
        ]
        lines = [prefix + body for body in bodies]
        lines.append(f"{prefix}1234/12= {prefix}129+871= {prefix}12\u00d734= {prefix}17/5=")
        lines.append(f"{prefix}{nines}/{divisor}= {prefix}{nines}/7= {prefix}1-{nines}=")
        lines.append(f"{prefix}7/2= {prefix}45/0= {prefix}891/23= {prefix}5678/9012=")
        lines += test_abort_safety.test_lines(MAX_DIGITS, prefix)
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
        font_path = test_div.font_path(arguments.width, arguments.style)
        widths, display_map = testlib.load_display_map(font_path.replace(".ttf", ".display.json"))
        boundary_mode = constants.BOUNDARY_STRICT if arguments.style == constants.STYLE_STRICT else constants.BOUNDARY_LOOSE
        oracle = test_div.DivOracle(widths, boundary_mode, arguments.width)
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
            print(f"[abort K={arguments.width}] {text.strip()[:50]:50s} aborted {summary['aborted_runs']:4d}: "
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
        print(f"ABORT SAFETY K={arguments.width} {arguments.style}: {sum(totals.values())} aborted shapings -> "
              f"{totals} => {verdict.upper()}; lines wrong without abort: {clean_failures}")
        return 0 if verdict != "unsafe" and clean_failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"abort_div main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
