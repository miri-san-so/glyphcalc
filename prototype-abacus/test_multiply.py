"""Tests for the multiplication prototype font (A*B= and A×B=).

Usage:
    python3.12 test_multiply.py --width 8 --count 2000 [--backend uharfbuzz|hb-shape|coretext] [--exhaustive]
"""

import argparse
import itertools
import json
import os
import random
import sys
import time

import constants as const
import test_font

HIDDEN_PREFIX = "hid."
MULTIPLY_CHARS = (const.CHAR_ASTERISK, const.CHAR_TIMES)


def render_rows(glyph_rows):
    """Return the rendered string of shaped rows: hidden glyphs dropped, operators as typed."""
    try:
        operator_text = {const.GLYPH_ASTERISK: const.CHAR_ASTERISK, const.GLYPH_TIMES: const.CHAR_TIMES}
        pieces = []
        pending_rows = []
        for glyph_name, advance in glyph_rows:
            if glyph_name.startswith(HIDDEN_PREFIX):
                if advance != const.ZERO_WIDTH:
                    pieces.append(test_font.render_glyphs(pending_rows))
                    pending_rows = []
                    pieces.append(f"<hidden-advance:{glyph_name}>")
                continue
            if glyph_name in operator_text:
                pieces.append(test_font.render_glyphs(pending_rows))
                pending_rows = []
                pieces.append(operator_text[glyph_name])
                continue
            pending_rows.append((glyph_name, advance))
        pieces.append(test_font.render_glyphs(pending_rows))
        return "".join(pieces)
    except Exception as error:
        raise RuntimeError(f"render_rows failed: {error}") from error


def reference_multiply(text, frame_width):
    """Return the expected rendering: like test_font.reference_render but for * and ×."""
    try:
        insertions = {}
        for equal_index, char in enumerate(text):
            if char != const.CHAR_EQUAL:
                continue
            if equal_index + 1 < len(text) and text[equal_index + 1].isdigit():
                continue
            b_start = test_font.digit_run_left(text, equal_index)
            if not 1 <= equal_index - b_start <= frame_width or b_start == 0:
                continue
            if text[b_start - 1] not in MULTIPLY_CHARS:
                continue
            a_end = b_start - 1
            a_start = test_font.digit_run_left(text, a_end)
            if not 1 <= a_end - a_start <= frame_width:
                continue
            if a_start > 0 and text[a_start - 1] != const.CHAR_SPACE:
                continue
            product = int(text[a_start:a_end]) * int(text[b_start:equal_index])
            insertions[equal_index] = f"{test_font.RESULT_OPEN}{product}{test_font.RESULT_CLOSE}"
        return "".join(char + insertions.get(index, "") for index, char in enumerate(text))
    except Exception as error:
        raise RuntimeError(f"reference_multiply({text!r}) failed: {error}") from error


def generate_cases(generator, frame_width, count):
    """Return valid, invalid, multi-expression and fuzz cases."""
    try:
        nines = "9" * frame_width
        valid = [f"{nines}*{nines}=", f"{nines}\u00d7{nines}=", "0*0=", f"0*{nines}=", f"1*{nines}=",
                 f"{'0' * frame_width}*7=", "12*34=", "129\u00d7871="]
        while len(valid) < count:
            operator_char = generator.choice(MULTIPLY_CHARS)
            valid.append(f"{test_font.random_operand(generator, frame_width)}{operator_char}"
                         f"{test_font.random_operand(generator, frame_width)}=")
        too_long = "1" * (frame_width + 1)
        invalid = ["1*2", "1*2=3", "*1=", "1*=", "1**2=", "1*2*3=", "1.5*2=", f"{too_long}*1=", f"1*{too_long}=",
                   "-1*2=", "1 * 2 =", "x1*2=", "1*2=3*4="]
        multi = []
        for repetition_index in range(max(10, count // 10)):
            parts = [f"{test_font.random_operand(generator, frame_width)}{generator.choice(MULTIPLY_CHARS)}"
                     f"{test_font.random_operand(generator, frame_width)}=" for part_index in range(generator.randint(2, 3))]
            multi.append(" ".join(parts))
        fuzz = []
        alphabet = "0123456789*=. x\u00d7+"
        for repetition_index in range(max(10, count // 2)):
            length = generator.randint(1, 3 * frame_width + 6)
            fuzz.append("".join(generator.choice(alphabet) for char_index in range(length)))
        return {"valid": valid[:count], "invalid": invalid, "multi": multi, "fuzz": fuzz}
    except Exception as error:
        raise RuntimeError(f"generate_cases failed: {error}") from error


def exhaustive_cases(frame_width):
    """Return every A*B= with operands of 1..W digits (leading zeros included)."""
    try:
        operands = []
        for length in range(1, frame_width + 1):
            operands.extend("".join(digits) for digits in itertools.product(const.DIGIT_CHARS, repeat=length))
        return {"exhaustive": [f"{left}*{right}=" for left in operands for right in operands]}
    except Exception as error:
        raise RuntimeError(f"exhaustive_cases({frame_width}) failed: {error}") from error


def run(font_path, frame_width, groups, backend):
    """Shape every group and return a summary dict."""
    try:
        shaper = test_font.make_shaper(backend, font_path)
        summary = {"font": os.path.basename(font_path), "backend": backend, "frame_width": frame_width, "groups": {}}
        for group_name, texts in groups.items():
            started = time.perf_counter()
            shaped = shaper.shape_many(texts)
            elapsed = time.perf_counter() - started
            failures = []
            for text, rows in zip(texts, shaped):
                expected = reference_multiply(text, frame_width)
                actual = render_rows(rows)
                if expected != actual:
                    failures.append({"input": text, "expected": expected, "actual": actual})
            summary["groups"][group_name] = {
                "cases": len(texts), "passed": len(texts) - len(failures),
                "microseconds_per_case": round(1e6 * elapsed / max(1, len(texts)), 1),
                "first_failures": failures[:5],
            }
        return summary
    except Exception as error:
        raise RuntimeError(f"run({font_path}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=8)
        parser.add_argument("--count", type=int, default=2000)
        parser.add_argument("--backend", default=test_font.BACKEND_UHARFBUZZ,
                            choices=[test_font.BACKEND_UHARFBUZZ, test_font.BACKEND_HB_SHAPE, test_font.BACKEND_CORETEXT])
        parser.add_argument("--exhaustive", action="store_true")
        parser.add_argument("--no-unmapped", action="store_true")
        parser.add_argument("--json-out", default=None)
        arguments = parser.parse_args()
        font_path = os.path.join(const.BUILD_DIR, const.MULTIPLY_FONT_FILE_TEMPLATE.format(width=arguments.width))
        generator = random.Random(const.DEFAULT_RANDOM_SEED)
        if arguments.exhaustive:
            groups = exhaustive_cases(arguments.width)
        else:
            groups = generate_cases(generator, arguments.width, arguments.count)
        if arguments.no_unmapped:
            groups = {name: [text for text in texts if "x" not in text] for name, texts in groups.items()}
        summary = run(font_path, arguments.width, groups, arguments.backend)
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        if arguments.json_out:
            with open(arguments.json_out, "w", encoding="utf-8") as json_file:
                json.dump(summary, json_file, indent=2, ensure_ascii=False)
        return 0 if all(group["passed"] == group["cases"] for group in summary["groups"].values()) else 1
    except Exception as error:
        print(f"multiply test failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
