#!/usr/bin/env python3
"""RT7 F1 fix on CoreText: the hidden default-ignorables inside an operand and after '=', before and after the fix.

Lines per style: `1234X5678+1=` and `2+2=X5` (with the style's start marker) for every character of
constants.HIDDEN_IGNORABLE_CHARS, and every hand-written RT7 case (tests/rt7_cases.py). Each line is shaped by
CoreText (ctbatch) with the fixed fonts (this checkout) and the pre-fix fonts (--before DIR). A line computes when
a result glyph is drawn; a fallback glyph (a run split) is written [F:text].

Usage: python3 research/artifacts/rt7-fix/ct_hidden.py --before DIR [--out PATH]
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(REPO, "glyphcalc", "tests"))
sys.path.insert(0, os.path.join(REPO, "research", "artifacts", "rt7"))

import rt7lib  # noqa: E402
import ct_rt7  # noqa: E402
import rt7_cases  # noqa: E402
import testlib  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
from testlib import constants  # noqa: E402

LABEL_AFTER = "after"
LABEL_BEFORE = "before"
FALLBACK_MARK = "[F:"


class PathFont(rt7lib.Font):
    """rt7lib.Font loaded from explicit TTF and display-map paths."""

    def __init__(self, ttf, display_map, style):
        """Load the font.

        Args:
            ttf: TTF path.
            display_map: display-map JSON path.
            style: STYLE_REGULAR or STYLE_STRICT.
        """
        try:
            self.release, self.style = LABEL_BEFORE, style
            self.paths = {"ttf": ttf, "display_map": display_map}
            self.widths, self.display_map = testlib.load_display_map(display_map)
            self.shaper = testlib.HarfBuzzShaper(ttf)
            self.boundary = test_harfbuzz.STYLE_BOUNDARY[style]
            self.oracle = testlib.build_oracle_pattern(self.widths, self.boundary)
            self.oracle_ss02 = test_abort_safety.remainder_form_oracle(self.oracle)
            self.has_qmark = testlib.has_qmark(self.display_map)
        except Exception as error:
            raise RuntimeError(f"PathFont({ttf}) failed: {error}") from error


def lines_for(style):
    """Return the lines of one style.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        prefix = rt7lib.style_prefix(style)
        lines = []
        for piece in constants.HIDDEN_IGNORABLE_CHARS:
            lines += [f"{prefix}1234{piece}5678+1=", f"{prefix}2+2={piece}5"]
        return lines + [case[0] for case in rt7_cases.RT7_CASES]
    except Exception as error:
        raise RuntimeError(f"lines_for failed: {error}") from error


def main(argv=None):
    """Shape on CoreText, count computing and split lines, print the RT7 cases.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--before", required=True)
        parser.add_argument("--out", default=None)
        arguments = parser.parse_args(argv)
        report = {}
        for style in rt7lib.STYLES:
            lines = lines_for(style)
            mode = rt7_cases.STRICT if style == constants.STYLE_STRICT else rt7_cases.LOOSE
            expected = {case[0]: rt7_cases.expected_line(case, mode) for case in rt7_cases.RT7_CASES}
            fonts = {LABEL_AFTER: rt7lib.Font(rt7lib.RELEASE_RC, style),
                     LABEL_BEFORE: PathFont(os.path.join(arguments.before, f"GlyphCalc-{style}.ttf"),
                                            os.path.join(arguments.before, f"GlyphCalc-{style}.display.json"), style)}
            for label, font in fonts.items():
                shaped = ct_rt7.coretext(font.paths["ttf"], lines)
                counts = {"lines": len(lines), "computes": 0, "splits": 0, "hand_case_mismatch": 0}
                rows = []
                for index, text in enumerate(lines):
                    names, clusters = shaped[index]
                    seen = ct_rt7.render(font, text, names, clusters)
                    counts["computes"] += int(testlib.RESULT_OPEN in seen)
                    counts["splits"] += int(FALLBACK_MARK in seen)
                    if text in expected:
                        plain = rt7lib.strip_marks(seen)
                        agrees = plain == expected[text]
                        counts["hand_case_mismatch"] += int(not agrees)
                        rows.append([ascii(text), seen, agrees])
                    elif testlib.RESULT_OPEN in seen and len(rows) < 400:
                        rows.append([ascii(text), seen, False])
                report[f"{style} {label}"] = {"counts": counts, "rows": rows}
                print(f"[{style} {label}] {counts}")
                for row in rows:
                    if not row[2]:
                        print(f"    {row[0]} -> {rt7lib.short(row[1], 80)}")
        if arguments.out:
            with open(arguments.out, "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"ct_hidden failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
