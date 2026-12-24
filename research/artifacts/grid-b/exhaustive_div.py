#!/usr/bin/env python3
"""Every `A/B=` with A and B of 0..999 (as typed, no leading zeros) on one font (research/grid-b.md §5).

Each line goes through test_div_v2.run_lines: the decoded text must equal testlib.Oracle, and (plain) every grid
division's shown result is also checked by exact rational arithmetic (fractions.Fraction) and a long-division
simulation (test_div_v2.property_problem). With --ss02 the remainder form is checked against the remainder Oracle.

Usage:
    python3 research/artifacts/grid-b/exhaustive_div.py --font F.ttf --display F.display.json [--ss02]
        [--style Regular|Strict] [--shard 0 --shards 1] [--report PATH.json]
"""

import argparse
import json
import os
import sys
import time

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR)))
sys.path.insert(0, os.path.join(REPO_DIR, "research", "artifacts", "v3", "div-v2"))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "tests"))

import test_div_v2  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

OPERAND_LIMIT = 1000
MAX_FAILURES_SHOWN = 10


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", required=True)
        parser.add_argument("--display", required=True)
        parser.add_argument("--style", default=constants.STYLE_REGULAR,
                            choices=(constants.STYLE_REGULAR, constants.STYLE_STRICT))
        parser.add_argument("--ss02", action="store_true")
        parser.add_argument("--shard", type=int, default=0)
        parser.add_argument("--shards", type=int, default=1)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def all_lines(prefix, shard, shards):
    """Return this shard's lines `A/B=` for A, B in 0..999.

    Args:
        prefix: the Strict style's leading space, else "".
        shard: this shard's index.
        shards: number of shards (split by A).
    """
    try:
        return [f"{prefix}{left}/{right}=" for left in range(OPERAND_LIMIT) if left % shards == shard
                for right in range(OPERAND_LIMIT)]
    except Exception as error:
        raise RuntimeError(f"all_lines failed: {error}") from error


def main(argv=None):
    """Run the check; exit status 1 on any failure or abort.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        widths, display_map = testlib.load_display_map(arguments.display)
        boundary_mode = constants.BOUNDARY_STRICT if arguments.style == constants.STYLE_STRICT \
            else constants.BOUNDARY_LOOSE
        form = constants.DIVISION_FORM_REMAINDER if arguments.ss02 else None
        oracle = testlib.Oracle(widths, boundary_mode, division_form=form) if form else \
            testlib.Oracle(widths, boundary_mode)
        features = test_div_v2.REMAINDER_FEATURES if arguments.ss02 else None
        shaper = testlib.HarfBuzzShaper(arguments.font)
        prefix = constants.CHAR_SPACE if boundary_mode == constants.BOUNDARY_STRICT else ""
        lines = all_lines(prefix, arguments.shard, arguments.shards)
        started = time.perf_counter()
        failures, aborts, property_checks = test_div_v2.run_lines(shaper, display_map, oracle, lines,
                                                                  widths.divisor, features)
        summary = {"font": os.path.basename(arguments.font), "style": arguments.style, "ss02": arguments.ss02,
                   "shard": arguments.shard, "shards": arguments.shards, "cases": len(lines),
                   "failures": len(failures), "aborts": aborts, "property_checks": property_checks,
                   "seconds": round(time.perf_counter() - started, 1), "examples": failures[:MAX_FAILURES_SHOWN]}
        print(json.dumps({key: value for key, value in summary.items() if key != "examples"}))
        for failure in failures[:MAX_FAILURES_SHOWN]:
            print(f"  {failure}")
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(summary, report_file, indent=1, ensure_ascii=False)
        return 1 if failures or aborts else 0
    except Exception as error:
        print(f"exhaustive_div failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
