#!/usr/bin/env python3
"""ss01 (bead display, D39) under every abort point: how are finished results drawn? (RT4-B)

With ss01 on, a finished result must be drawn as soroban rods (bead glyphs). After an abort, BEADS
(a forward Type 1 lookup that runs last) may be skipped or cut. This sweep shapes each line with ss01
under every max_ops budget and counts, per output, the visible result glyphs drawn as 7-segment
digits (res*) and as beads (bead*):
    beads-only  every visible result digit is a bead (as intended)
    digits-only the line shows results, but as 7-segment digits although ss01 is on
    mixed       the same line (or the same number) mixes beads and 7-segment digits
The digits themselves are judged by sweep_budget.py; this only looks at the drawing.

Usage: python3 sweep_beads.py [--versions 14.2.1,15.2.0] [--max-shapes 4000]
"""

import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt4lib  # noqa: E402

BEADS_FEATURE = "ss01"
BEAD_PREFIX = "bead"
DIGIT_RESULT_PREFIX = "res"
NON_DIGIT_RESULTS = ("resMinus", "resRem", "resErr")
LINES = ("129+871= 3-5= 12\u00d79= 17/5=", "45\u00d767= 891\u00d7234= 5678*9012= 1+1=", f"{'9' * 20}+{'9' * 20}=")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--versions", default="11.0.0,14.2.1,15.2.0")
        parser.add_argument("--max-shapes", type=int, default=4000)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def drawing_class(names):
    """Return the drawing class of one ss01 output, or None if it shows no result digit.

    Args:
        names: glyph names.
    """
    try:
        beads = sum(1 for name in names if name.startswith(BEAD_PREFIX))
        digits = sum(1 for name in names if name.startswith(DIGIT_RESULT_PREFIX) and name not in NON_DIGIT_RESULTS)
        if not beads and not digits:
            return None
        if beads and digits:
            return "mixed"
        return "beads-only" if beads else "digits-only"
    except Exception as error:
        raise RuntimeError(f"drawing_class failed: {error}") from error


def main(argv=None):
    """Run the sweep.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        for version in arguments.versions.split(","):
            for text in LINES:
                full = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [(text, rt4lib.UNLIMITED_OPS, None)], BEADS_FEATURE)[0]
                cost = full.ops_used
                budgets = list(range(cost - 1, max(-1, cost - 1 - arguments.max_shapes), -1))
                shaped = rt4lib.run_probe(version, rt4lib.STYLE_REGULAR, [(text, budget, None) for budget in budgets],
                                          BEADS_FEATURE)
                counts, example = {}, {}
                for budget, result in zip(budgets, shaped):
                    drawing = drawing_class(result.names)
                    if drawing is None:
                        continue
                    outcome, seen = judge.classify(result, text)
                    key = f"{drawing}/{outcome}"
                    counts[key] = counts.get(key, 0) + 1
                    example.setdefault(key, (budget, seen))
                print(f"{version:7} {text[:40]!r:44} unlimited={drawing_class(full.names)} {counts}", flush=True)
                for key, (budget, seen) in example.items():
                    if not key.startswith("beads-only"):
                        print(f"        {key}: budget {budget} (cost {cost}): {seen[:90]!r}")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
