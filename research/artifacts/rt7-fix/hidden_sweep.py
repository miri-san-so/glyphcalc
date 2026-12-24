#!/usr/bin/env python3
"""RT7 F1 fix: every hidden default-ignorable (and a few neighbours) at every position of RT7's base lines, uharfbuzz.

Each line is judged twice:
    oracle  the drawn line equals the Oracle's rendering (the Oracle reads coverage from the cmap);
    hand    what a reader sees: the drawn line without the invisible characters. It is WRONG-looking when it shows a
            result that the Oracle's rendering of the line with the invisible characters removed does not show at the
            same place (a missing result is fail-closed, never WRONG).

Usage: python3 research/artifacts/rt7-fix/hidden_sweep.py [--fonts DIR] [--display DIR] [--label NAME]
       (DIR defaults to glyphcalc/fonts and glyphcalc/build of this checkout)
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "glyphcalc", "tests"))
sys.path.insert(0, os.path.join(REPO, "research", "artifacts", "rt7"))

import testlib  # noqa: E402
import test_harfbuzz  # noqa: E402
from testlib import constants  # noqa: E402
import engines_rt7  # noqa: E402

STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT)
EXTRA_BASES = ("1000/37=", "1/97=", "1000/37= 2+2=5")
NEIGHBOUR_PIECES = "\U000e0001\u180e\u3164\uffa0\u034f"
EXAMPLES = 12


def pieces():
    """Return every inserted character: the covered hidden set plus LANGUAGE TAG, U+180E, Hangul fillers, CGJ."""
    try:
        return constants.HIDDEN_IGNORABLE_CHARS + NEIGHBOUR_PIECES
    except Exception as error:
        raise RuntimeError(f"pieces failed: {error}") from error


def lines_for(style):
    """Return the lines of one style (engines_rt7's positions over its bases and the division bases).

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        saved = engines_rt7.BASES
        engines_rt7.BASES = saved + EXTRA_BASES
        try:
            return engines_rt7.lines_for(style, {f"U+{ord(piece):04X}": piece for piece in pieces()})
        finally:
            engines_rt7.BASES = saved
    except Exception as error:
        raise RuntimeError(f"lines_for failed: {error}") from error


def invisible_set():
    """Return the characters a reader does not see (hidden set, VS15/16, ZWJ, CGJ, LANGUAGE TAG, U+180E)."""
    try:
        return set(constants.HIDDEN_IGNORABLE_CHARS + "\U000e0001\u180e\u034f\ufe0e\ufe0f\u200d")
    except Exception as error:
        raise RuntimeError(f"invisible_set failed: {error}") from error


def placed_results(rendering):
    """Return the set of (plain text before the result, result) pairs of a marked rendering.

    Args:
        rendering: a line with results wrapped in RESULT_OPEN / RESULT_CLOSE.
    """
    try:
        placed = set()
        plain = []
        index = 0
        while index < len(rendering):
            if rendering[index] == testlib.RESULT_OPEN:
                end = rendering.index(testlib.RESULT_CLOSE, index)
                placed.add(("".join(plain), rendering[index + 1:end]))
                index = end + 1
                continue
            plain.append(rendering[index])
            index += 1
        return placed
    except Exception as error:
        raise RuntimeError(f"placed_results failed: {error}") from error


def main(argv=None):
    """Shape, judge and print the counts.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--fonts", default=os.path.join(REPO, "glyphcalc", "fonts"))
        parser.add_argument("--display", default=os.path.join(REPO, "glyphcalc", "build"))
        parser.add_argument("--label", default="after")
        parser.add_argument("--out", default=None)
        arguments = parser.parse_args(argv)
        hidden = invisible_set()
        report = {}
        for style in STYLES:
            widths, display_map = testlib.load_display_map(os.path.join(arguments.display, f"GlyphCalc-{style}.display.json"))
            shaper = testlib.HarfBuzzShaper(os.path.join(arguments.fonts, f"GlyphCalc-{style}.ttf"))
            oracle = testlib.build_oracle_pattern(widths, test_harfbuzz.STYLE_BOUNDARY[style])
            counts = {"lines": 0, "oracle_mismatch": 0, "hand_wrong": 0, "results": 0}
            examples = {"oracle_mismatch": [], "hand_wrong": []}
            for _name, text in lines_for(style):
                names, clusters, _ok = shaper.shape_full(text, None)
                seen = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
                want = oracle.render(text, mark_results=True)
                counts["lines"] += 1
                has_result = testlib.RESULT_OPEN in seen
                counts["results"] += int(has_result)
                if seen != want:
                    counts["oracle_mismatch"] += 1
                    if len(examples["oracle_mismatch"]) < EXAMPLES:
                        examples["oracle_mismatch"].append([ascii(text), seen, want])
                visible = "".join(character for character in seen if character not in hidden)
                stripped = "".join(character for character in text if character not in hidden)
                reader = oracle.render(stripped, mark_results=True)
                if not placed_results(visible) <= placed_results(reader):
                    counts["hand_wrong"] += 1
                    if len(examples["hand_wrong"]) < EXAMPLES:
                        examples["hand_wrong"].append([ascii(text), visible, reader])
            report[style] = {"counts": counts, "examples": examples}
            print(f"[{arguments.label} {style}] {counts}")
            for kind, rows in examples.items():
                for row in rows[:6]:
                    print(f"    {kind}: {row}")
        if arguments.out:
            with open(arguments.out, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"hidden_sweep failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
