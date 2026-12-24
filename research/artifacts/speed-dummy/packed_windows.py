#!/usr/bin/env python3
"""speed-dummy: HarfBuzz 2.6.4 packed long divisions, the fail-closed windows of each font.

For each unit (RT9's packed bodies) and n = 1..--max copies on one line (a leading space, as measure_div_v2's limit
section), every line is shaped in its own hbshape-2.6.4 process (measure_div_v2.shape_fresh), decoded with the font's
display map and classified by test_abort_safety.classify. Reported per font and unit: the n that are not correct,
grouped by outcome (a blank / no-result line is fail-closed; WRONG would be a bug).

Usage: python3 research/artifacts/speed-dummy/packed_windows.py --font v32=A.ttf --font shared=B.ttf [--max 80]
    [--report PATH.json]   (each TTF needs its .display.json beside it)
"""

import argparse
import json
import os
import sys

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR)))
sys.path.insert(0, os.path.join(REPO_DIR, "research", "artifacts", "v3", "div-v2"))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "tests"))

import measure_div_v2  # noqa: E402
import test_abort_engines  # noqa: E402
import test_abort_safety  # noqa: E402
import testlib  # noqa: E402

UNITS = ("12345678901234567890/77= ", "1/97= ", "1000/37= ", "1000/373= ", "12345678901234567890/373= ")
VERSION = "2.6.4"
SPACE = " "
TTF_SUFFIX = ".ttf"
DISPLAY_SUFFIX = ".display.json"


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", action="append", required=True, help="LABEL=PATH.ttf")
        parser.add_argument("--max", type=int, default=80)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def windows(numbers):
    """Return a list of numbers as runs: [10, 15, 22, 23] -> "10, 15, 22-23".

    Args:
        numbers: sorted integers.
    """
    try:
        runs = []
        for number in numbers:
            if runs and runs[-1][1] == number - 1:
                runs[-1][1] = number
            else:
                runs.append([number, number])
        return ", ".join(str(start) if start == end else f"{start}-{end}" for start, end in runs)
    except Exception as error:
        raise RuntimeError(f"windows failed: {error}") from error


def font_windows(path, max_copies, scratch_dir):
    """Return {unit: {outcome: [n, ...]}} for the lines that are not correct on one font.

    Args:
        path: TTF path (its display map beside it).
        max_copies: the largest n.
        scratch_dir: directory for the driver case files.
    """
    try:
        widths, display_map = testlib.load_display_map(path[:-len(TTF_SUFFIX)] + DISPLAY_SUFFIX)
        oracle = testlib.build_oracle_pattern(widths)
        result = {}
        for unit in UNITS:
            outcomes = {}
            for copies in range(1, max_copies + 1):
                text = SPACE + unit * copies
                _ok, names, clusters = measure_div_v2.shape_fresh(VERSION, path, text, scratch_dir)
                decoded = test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display_map),
                                                         False)
                outcome = test_abort_safety.classify(decoded, text, oracle)
                if outcome != test_abort_safety.OUTCOME_CORRECT:
                    outcomes.setdefault(outcome, []).append(copies)
            result[unit.strip()] = outcomes
        return result
    except Exception as error:
        raise RuntimeError(f"font_windows({path}) failed: {error}") from error


def main(argv=None):
    """Print and optionally save the windows of every font."""
    try:
        arguments = parse_arguments(argv)
        scratch_dir = os.path.join(test_abort_engines.WORK_DIR, "speed-dummy-packed")
        os.makedirs(scratch_dir, exist_ok=True)
        report = {"version": VERSION, "max": arguments.max, "fonts": {}}
        for entry in arguments.font:
            label, path = entry.split("=", 1)
            report["fonts"][label] = font_windows(path, arguments.max, scratch_dir)
            for unit, outcomes in report["fonts"][label].items():
                summary = "; ".join(f"{outcome}: {windows(numbers)}" for outcome, numbers in outcomes.items())
                print(f"{label:8s} {unit:28s} {summary or 'all correct'}", flush=True)
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1)
        return 0
    except Exception as error:
        print(f"packed_windows failed: {error}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
