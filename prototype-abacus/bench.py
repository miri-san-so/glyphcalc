"""Shaping-time benchmark for the fixed-frame calculator font (uharfbuzz, in-process).

For every frame width W given, measures the mean time to shape one expression whose
operands have N digits, for N in 1, 2, 4, ... W, plus a control string of the same
length that contains no expression (so only the TAG/CONFIRM scans run).

Usage:
    python3.12 bench.py --widths 8 16 32 64 --variant merged [--repeats 200]
"""

import argparse
import json
import os
import random
import sys
import time

import uharfbuzz

import constants as const

EXPRESSIONS_PER_POINT = 20


def load_font(font_path):
    """Return a uharfbuzz Font for the font file at `font_path`."""
    try:
        with open(font_path, "rb") as font_file:
            return uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
    except Exception as error:
        raise RuntimeError(f"load_font({font_path}) failed: {error}") from error


def shape_once(font, text):
    """Shape `text` once and return the number of output glyphs."""
    try:
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        uharfbuzz.shape(font, buffer, {})
        return len(buffer.glyph_infos)
    except Exception as error:
        raise RuntimeError(f"shape_once failed: {error}") from error


def mean_microseconds(font, texts, repeats):
    """Return the mean shaping time in microseconds per text over `repeats` rounds."""
    try:
        started = time.perf_counter()
        for repetition_index in range(repeats):
            for text in texts:
                shape_once(font, text)
        elapsed = time.perf_counter() - started
        return 1e6 * elapsed / (repeats * len(texts))
    except Exception as error:
        raise RuntimeError(f"mean_microseconds failed: {error}") from error


def digit_counts(frame_width):
    """Return the operand lengths to measure: powers of two up to W, plus W."""
    try:
        counts = []
        length = 1
        while length < frame_width:
            counts.append(length)
            length *= 2
        counts.append(frame_width)
        return counts
    except Exception as error:
        raise RuntimeError(f"digit_counts({frame_width}) failed: {error}") from error


def benchmark_width(frame_width, variant, repeats, generator):
    """Return benchmark rows for one font."""
    try:
        font_path = os.path.join(const.BUILD_DIR, const.FONT_FILE_TEMPLATE.format(width=frame_width, variant=variant))
        font = load_font(font_path)
        rows = []
        for operand_length in digit_counts(frame_width):
            expressions = []
            controls = []
            for expression_index in range(EXPRESSIONS_PER_POINT):
                left = "".join(generator.choice(const.DIGIT_CHARS) for digit_index in range(operand_length))
                right = "".join(generator.choice(const.DIGIT_CHARS) for digit_index in range(operand_length))
                operator_char = const.CHAR_PLUS if expression_index % 2 else const.CHAR_MINUS
                expressions.append(f"{left}{operator_char}{right}=")
                controls.append(f"{left} {right} ")
            rows.append({
                "frame_width": frame_width,
                "variant": variant,
                "operand_digits": operand_length,
                "microseconds_expression": round(mean_microseconds(font, expressions, repeats), 1),
                "microseconds_control": round(mean_microseconds(font, controls, repeats), 1),
                "output_glyphs": shape_once(font, expressions[0]),
            })
        return rows
    except Exception as error:
        raise RuntimeError(f"benchmark_width({frame_width}, {variant}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--widths", type=int, nargs="+", default=[8, 16, 32, 64])
        parser.add_argument("--variant", default=const.DEFAULT_VARIANT, choices=const.VARIANTS)
        parser.add_argument("--repeats", type=int, default=100)
        parser.add_argument("--json-out", default=None)
        arguments = parser.parse_args()
        generator = random.Random(const.DEFAULT_RANDOM_SEED)
        all_rows = []
        for frame_width in arguments.widths:
            rows = benchmark_width(frame_width, arguments.variant, arguments.repeats, generator)
            for row in rows:
                print(json.dumps(row))
            all_rows.extend(rows)
        if arguments.json_out:
            with open(arguments.json_out, "w", encoding="utf-8") as json_file:
                json.dump(all_rows, json_file, indent=2)
        return 0
    except Exception as error:
        print(f"benchmark failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
