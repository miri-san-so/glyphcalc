#!/usr/bin/env python3
"""RT11 attack 6: adversarial long multiplications through Apple CoreText (file-URL loading, nothing installed).

Every line is decoded and compared with the Oracle and with HarfBuzz's glyph names, and any digit-only result is
checked against Python's exact product. Usage: rt11_coretext.py [Regular|Strict]. Labels: MEASURED.
"""

import os
import random
import sys

TESTS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS)

import test_coretext  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

TIMES = "\u00d7"


def make_lines(prefix):
    """Return adversarial multiplication lines (operand pairs of lengths 1..22).

    Args:
        prefix: sentinel prefix.
    """
    try:
        source = random.Random(1106)
        lines = []
        for left in range(1, 23):
            for right in range(1, 23):
                for make in (lambda n: "9" * n, lambda n: ("90" * n)[:n], lambda n: "1" + "0" * (n - 1),
                             lambda n: str(source.randint(1, 9)) + "".join(source.choice("0123456789") for _ in range(n - 1))):
                    for operator in ("*", TIMES):
                        lines.append(f"{prefix}{make(left)}{operator}{make(right)}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"make_lines failed: {error}") from error


def main():
    """Shape through CoreText and check."""
    try:
        style = sys.argv[1] if len(sys.argv) > 1 else "Regular"
        font = os.path.abspath(os.path.join(TESTS, "..", "fonts", f"GlyphCalc-{style}.ttf"))
        display = os.path.abspath(os.path.join(TESTS, "..", "build", f"GlyphCalc-{style}.display.json"))
        boundary = test_harfbuzz.STYLE_BOUNDARY[style]
        prefix = test_harfbuzz.sentinel_prefix(boundary)
        max_digits, display_map = testlib.load_display_map(display)
        pattern = testlib.build_oracle_pattern(max_digits, boundary, decomposes=False)
        lines = make_lines(prefix)
        results = test_coretext.shape_with_coretext(font, lines)
        harfbuzz = testlib.HarfBuzzShaper(font)
        bad_oracle = bad_engine = wrong = numeric = 0
        worst = 0.0
        for text, (names, clusters) in zip(lines, results):
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = testlib.expected_rendering(text, pattern, mark_results=True)
            if actual != expected:
                bad_oracle += 1
                print("ORACLE MISMATCH", text, actual[:80], expected[:80])
            hb_names, _ = harfbuzz.shape(text)
            if hb_names != names:
                bad_engine += 1
                print("ENGINE MISMATCH", text)
            body = text[len(prefix):].rstrip("=")
            operator = "*" if "*" in body else TIMES
            left, right = body.split(operator)
            tail = actual.replace(testlib.RESULT_OPEN, "").replace(testlib.RESULT_CLOSE, "")
            if tail.startswith(text) and tail[len(text):].strip().isdigit():
                numeric += 1
                if tail[len(text):].strip() != str(int(left) * int(right)):
                    wrong += 1
                    print("WRONG PRODUCT", text, tail[:100])
            worst = max(worst, len(names) / len(text))
        print(f"CoreText {style}: {len(lines)} lines, oracle mismatches {bad_oracle}, engine mismatches {bad_engine}, "
              f"numeric results {numeric}, wrong products {wrong}, worst output/input glyph ratio {worst:.2f}x")
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
