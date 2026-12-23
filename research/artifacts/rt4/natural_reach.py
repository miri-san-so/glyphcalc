#!/usr/bin/env python3
"""Natural (unforced) truncated results on HarfBuzz >= 15.2 with a very long line (RT4-B finding 1b).

HarfBuzz 15.2 clamps max_ops to 0x3FFFFFFF (about 1.07e9) for any buffer longer than 16,384
characters, and from 15.2 on NO lookup runs after an abort (Type 8 included). A periodic line of
`9×99999999999= ` costs a constant ~1,639 ops per character, so its cost crosses the clamp at
~655,000 characters; for a band of lengths the crossing falls inside SEAL/REVEAL and the line shows
truncated products, with the engine's DEFAULT budget (no override).

Usage: python3 natural_reach.py [--version 15.2.0] [--reps 43780] [--unit "9×99999999999= "] [--calibrate]
--calibrate only measures the per-character cost and window on a short line (fast) and prints the
predicted band of repetitions; without it the full line is shaped once (about 1 GB of memory).
"""

import argparse
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt4lib  # noqa: E402

DEFAULT_UNIT = "9\u00d799999999999= "
DEFAULT_REPS = 43780
CLAMPED_BUDGET = 0x3FFFFFFF
CALIBRATION_REPS = 40
RESULT_PREFIX = "res"
# D50: sealed glyphs that REVEAL has not reached draw a pending block (hs*); print them too.
# Shipped fonts since RT4-C C-1 name them `uni0020.res*` / `uni0020.hs*`; older builds `res*` / `hs*`.
VISIBLE_PREFIXES = "res,hs,uni0020.res,uni0020.hs"
ONLY_VARIABLE = "RT4_ONLY"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--version", default="15.2.0")
        parser.add_argument("--unit", default=DEFAULT_UNIT)
        parser.add_argument("--reps", type=int, default=DEFAULT_REPS)
        parser.add_argument("--calibrate", action="store_true")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def calibrate(version, unit, judge):
    """Measure ops per character and the WRONG window (fractions of the cost) on a short periodic line.

    Args:
        version: HarfBuzz version.
        unit: repeated text.
        judge: rt4lib.Judge.
    """
    try:
        text = unit * CALIBRATION_REPS
        cost = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [(text, rt4lib.UNLIMITED_OPS, None)])[0].ops_used
        budgets = list(range(cost - 1, int(cost * 0.95), -max(1, cost // 4000)))
        shaped = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [(text, budget, None) for budget in budgets])
        wrong = [budget for budget, result in zip(budgets, shaped) if judge.classify(result, text)[0] == rt4lib.OUTCOME_WRONG]
        per_char = cost / len(text)
        low, high = min(wrong) / cost, max(wrong) / cost
        first = int(CLAMPED_BUDGET / high / per_char / len(unit)) + 1
        last = int(CLAMPED_BUDGET / low / per_char / len(unit))
        print(f"ops/char {per_char:.2f}; WRONG when the budget is {low:.5f}..{high:.5f} of the cost; "
              f"predicted natural band: {first}..{last} repetitions ({first * len(unit)}..{last * len(unit)} chars)")
        return first, last
    except Exception as error:
        raise RuntimeError(f"calibrate failed: {error}") from error


def shape_long_line(version, unit, reps, judge):
    """Shape the long line with the default budget and summarise the visible results per expression.

    Args:
        version: HarfBuzz version.
        unit: repeated text (one expression and a space).
        reps: repetitions.
        judge: rt4lib.Judge.
    """
    try:
        text = unit * reps
        # The oracle recurses once per chained expression, so evaluate one unit and repeat it.
        unit_expressions = judge.oracle.expressions(unit)
        expected = {index * len(unit) + end: result for index in range(reps) for end, result in unit_expressions}
        os.environ[ONLY_VARIABLE] = VISIBLE_PREFIXES
        started = time.time()
        try:
            shaped = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [text], timeout=7200)[0]
        finally:
            del os.environ[ONLY_VARIABLE]
        elapsed = time.time() - started
        shown = {}
        for name, cluster in zip(shaped.names, shaped.clusters):
            shown.setdefault(cluster, []).append(judge.display_map.get(name, "?"))
        counts = {"full": 0, "truncated": 0, "pending": 0, "none": 0}
        samples = []
        pending_samples = []
        for end, result in expected.items():
            visible = "".join(shown.get(end - 1, []))
            if visible == result:
                counts["full"] += 1
            elif not visible:
                counts["none"] += 1
            elif visible in rt4lib.test_abort_safety.pending_forms(result):
                # D50: blocks, then (possibly) the true last digits: a pending result, not a wrong one.
                counts["pending"] += 1
                if len(pending_samples) < 3:
                    pending_samples.append(f"{unit.strip()}{visible}  (true {result})")
            else:
                counts["truncated"] += 1
                if len(samples) < 5:
                    samples.append(f"{unit.strip()}{visible}  (true {result})")
        print(f"HarfBuzz {version}: {len(text)} chars, status={int(shaped.status)}, budget={shaped.ops_budget}, "
              f"ops left={shaped.ops_left}, {elapsed:.1f} s; expressions: {counts}")
        for sample in samples:
            print("   shown:", sample)
        for sample in pending_samples:
            print("   pending:", sample)
        return counts
    except Exception as error:
        raise RuntimeError(f"shape_long_line failed: {error}") from error


def main(argv=None):
    """Entry point.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        if arguments.calibrate:
            calibrate(arguments.version, arguments.unit, judge)
            return 0
        shape_long_line(arguments.version, arguments.unit, arguments.reps, judge)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
