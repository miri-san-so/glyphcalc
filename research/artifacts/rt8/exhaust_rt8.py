#!/usr/bin/env python3
"""RT8 focus 1: every A of 1 and 2 typed digits (0..9, 00..99) over every B typed with exactly 3 digits (000..999),
plain and ss02, one style per run, checked against arith_rt8.expected_result (fractions.Fraction and an own long
division; not the testlib Oracle).

Usage: python3 research/artifacts/rt8/exhaust_rt8.py [--style Regular] [--out exhaust]
"""

import argparse
import json
import os
import sys

import rt8lib
from arith_rt8 import expected_line

EXAMPLES = 40


def main(argv=None):
    """Shape every pair and write results/<out>-<style>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--style", default="Regular")
        parser.add_argument("--out", default="exhaust")
        arguments = parser.parse_args(argv)
        font = rt8lib.Font(rt8lib.RELEASE_K3, arguments.style)
        prefix = rt8lib.style_prefix(arguments.style)
        lefts = [str(value) for value in range(10)] + [str(value).zfill(2) for value in range(100)]
        tally = {"shapes": 0, "mismatch": 0, "examples": []}
        for left_text in lefts:
            for right_value in range(1000):
                right_text = str(right_value).zfill(3)
                for ss02 in (False, True):
                    text, wanted = expected_line(prefix, left_text, "/", right_text, ss02)
                    seen, _aborted = font.shape(text, {"ss02": True} if ss02 else None)
                    tally["shapes"] += 1
                    if seen != wanted:
                        tally["mismatch"] += 1
                        if len(tally["examples"]) < EXAMPLES:
                            tally["examples"].append({"input": text, "ss02": ss02, "seen": seen, "wanted": wanted})
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}-{arguments.style}.json"), "w",
                  encoding="utf-8") as handle:
            json.dump(tally, handle, ensure_ascii=False, indent=1)
        print(arguments.style, tally["shapes"], "mismatch", tally["mismatch"], tally["examples"][:5])
        return 0
    except Exception as error:
        print(f"exhaust_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
