"""Exhaustive test for small frame widths: every operand string of 1..W digits
(leading zeros included), both operators, i.e. (sum_{k=1..W} 10^k)^2 * 2 cases.

Usage:
    python3.12 exhaustive_test.py --width 3 --variant compact
    python3.12 exhaustive_test.py --width 3 --font build/AbacusBoards-3x1.ttf
"""

import argparse
import itertools
import json
import os
import sys
import time

import constants as const
import test_font

BATCH_SIZE = 20000


def operand_strings(frame_width):
    """Return every digit string of length 1..W."""
    try:
        strings = []
        for length in range(1, frame_width + 1):
            strings.extend("".join(digits) for digits in itertools.product(const.DIGIT_CHARS, repeat=length))
        return strings
    except Exception as error:
        raise RuntimeError(f"operand_strings({frame_width}) failed: {error}") from error


def run(frame_width, variant, font_path=None):
    """Shape every case and return (case count, failure count, first failures, seconds)."""
    try:
        font_path = font_path or os.path.join(const.BUILD_DIR, const.FONT_FILE_TEMPLATE.format(
            width=frame_width, variant=variant))
        shaper = test_font.UharfbuzzShaper(font_path)
        operands = operand_strings(frame_width)
        case_count = 0
        failures = []
        started = time.perf_counter()
        batch = []
        for left, right, operator_char in itertools.product(operands, operands, (const.CHAR_PLUS, const.CHAR_MINUS)):
            batch.append(f"{left}{operator_char}{right}=")
            if len(batch) >= BATCH_SIZE:
                case_count += len(batch)
                failures.extend(check_batch(shaper, batch, frame_width))
                batch = []
        if batch:
            case_count += len(batch)
            failures.extend(check_batch(shaper, batch, frame_width))
        return case_count, len(failures), failures[:5], time.perf_counter() - started
    except Exception as error:
        raise RuntimeError(f"run({frame_width}, {variant}) failed: {error}") from error


def check_batch(shaper, texts, frame_width):
    """Return the failures of one batch of texts."""
    try:
        failures = []
        for text, rows in zip(texts, shaper.shape_many(texts)):
            expected = test_font.reference_render(text, frame_width)
            actual = test_font.render_glyphs(rows)
            if expected != actual:
                failures.append({"input": text, "expected": expected, "actual": actual})
        return failures
    except Exception as error:
        raise RuntimeError(f"check_batch failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=3)
        parser.add_argument("--variant", default=const.DEFAULT_VARIANT, choices=const.VARIANTS)
        parser.add_argument("--font", default=None, help="explicit font path (e.g. a multi-board font)")
        arguments = parser.parse_args()
        case_count, failure_count, first_failures, seconds = run(arguments.width, arguments.variant, arguments.font)
        print(json.dumps({"frame_width": arguments.width, "variant": arguments.variant, "font": arguments.font, "cases": case_count,
                          "failures": failure_count, "first_failures": first_failures,
                          "seconds": round(seconds, 1)}))
        return 0 if failure_count == 0 else 1
    except Exception as error:
        print(f"exhaustive test failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
