#!/usr/bin/env python3
"""RT7: sort the flagged lines of the browser leg (results/browser-<set>.json) into what the browser did against
the uharfbuzz single run: an extra result, an extra `=?`, a lost result or a lost `=?`.

Usage: python3 research/artifacts/rt7/browser_tally.py [main|guard]
"""

import collections
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOLERANCE = 0.05


def classify(entry):
    """Return the class of one flagged entry.

    Args:
        entry: a flagged line of browser_rt7's report.
    """
    try:
        result_cells = entry["result_cells"]
        expected_cells = entry["single_result_cells"]
        if abs(result_cells - round(result_cells)) > TOLERANCE:
            return "fractional_width"
        if result_cells > TOLERANCE and abs(result_cells - expected_cells) > TOLERANCE:
            return "extra_or_other_result" if expected_cells == 0 else "different_result"
        if entry["marks"] > entry["single_marks"] + TOLERANCE:
            return "extra_mark"
        if expected_cells > 0 and result_cells <= TOLERANCE:
            return "lost_result"
        if entry["single_marks"] > entry["marks"] + TOLERANCE:
            return "lost_mark"
        return "fractional_width"
    except Exception as error:
        raise RuntimeError(f"classify failed: {error}") from error


def main(argv=None):
    """Print the class counts per browser and style.

    Args:
        argv: argument list (the set name).
    """
    try:
        arguments = argv if argv is not None else sys.argv[1:]
        set_name = arguments[0] if arguments else "main"
        with open(os.path.join(HERE, "results", f"browser-{set_name}.json"), encoding="utf-8") as handle:
            report = json.load(handle)
        for browser_name, entry in report["browsers"].items():
            tally = collections.Counter((line["style"][:3], line["variant"], classify(line)) for line in entry["flagged"])
            print(browser_name, entry["counts"])
            for key, count in sorted(tally.items()):
                print("   ", key, count)
        return 0
    except Exception as error:
        print(f"browser_tally failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
