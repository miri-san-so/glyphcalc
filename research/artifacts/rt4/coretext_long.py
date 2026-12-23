#!/usr/bin/env python3
"""CoreText on long lines: per-expression results, run splits and time (RT4-B).

Runs ctlong (own Swift probe, build with: swiftc -O ctlong.swift -o build/bin/ctlong) on:
  * the Firefox 32,760 cut lines (does CoreText cut long runs too?),
  * periodic 100k-character lines of 1+1=, 169+169 sums and 20x20 products,
and reports, per line, how many expressions show their full result, a different result, or none.

Usage: python3 coretext_long.py
"""

import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt4lib  # noqa: E402

CTLONG = os.path.join(rt4lib.HERE, "build", "bin", "ctlong")
LONG_LENGTH = 100000
PERIODIC_UNITS = (("1+1=", "1+1= "), ("169+169", "9" * 169 + "+" + "9" * 169 + "= "),
                  ("20x20", "9" * 20 + "\u00d7" + "9" * 20 + "= "), ("9x11", "9\u00d799999999999= "))
CUT_CASES = (("sum cut at 32760", "a" * 32755 + " 123456+1="), ("sum cut at 65520", "a" * 65515 + " 123456+1="),
             ("short control", "a " + "123456+1="))


def run_ctlong(texts):
    """Shape texts with ctlong; return a list of (runs, glyphs, ms, {string index: shown text}).

    Args:
        texts: list of strings.
    """
    try:
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", dir=rt4lib.SCRATCH_DIR, delete=False) as handle:
            handle.write("\n".join(" ".join(f"{ord(character):x}" for character in text) for text in texts) + "\n")
            path = handle.name
        try:
            completed = subprocess.run([CTLONG, rt4lib.FONT_PATHS[rt4lib.STYLE_REGULAR], path], capture_output=True,
                                       text=True, check=True, timeout=3600)
        finally:
            os.unlink(path)
        results = []
        for line in completed.stdout.splitlines():
            runs, glyphs, elapsed, listing = (line.split("\t") + [""])[:4]
            shown = {}
            for item in listing.split("|") if listing else []:
                name, index = item.rsplit("=", 1)
                shown[int(index)] = shown.get(int(index), "") + judge.display_map.get(name, "?")
            results.append((int(runs), int(glyphs), float(elapsed), shown))
        return results
    except Exception as error:
        raise RuntimeError(f"run_ctlong failed: {error}") from error


def main():
    """Run both families and print the summaries."""
    try:
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        texts, labels, expectations = [], [], []
        for label, text in CUT_CASES:
            texts.append(text)
            labels.append(label)
            expectations.append({end - 1: result for end, result in judge.oracle.expressions(text)})
        for label, unit in PERIODIC_UNITS:
            reps = LONG_LENGTH // len(unit)
            unit_results = judge.oracle.expressions(unit)
            texts.append(unit * reps)
            labels.append(f"{label} x{reps}")
            expectations.append({index * len(unit) + end - 1: result for index in range(reps)
                                 for end, result in unit_results})
        for label, text, expected, (runs, glyphs, elapsed, shown) in zip(labels, texts, expectations, run_ctlong(texts)):
            counts = {"full": 0, "other": 0, "none": 0}
            others = []
            for index, result in expected.items():
                visible = shown.get(index, "")
                key = "full" if visible == result else ("none" if not visible else "other")
                counts[key] += 1
                if key == "other" and len(others) < 3:
                    others.append(f"{visible!r} (true {result!r})")
            stray = {index: value for index, value in shown.items() if index not in expected}
            print(f"{label:22} len {len(text):6}: runs {runs}, glyphs {glyphs} ({glyphs / len(text):.1f}x), "
                  f"{elapsed:.0f} ms; expressions {counts}; stray results {list(stray.items())[:3]} {others}")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
