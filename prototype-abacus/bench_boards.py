"""Benchmark multi-board fonts against the single-frame split variant at the same total width.

Usage:
    python3.12 bench_boards.py --configs 1x64 2x32 4x16 8x8 [--json-out results/bench-boards.json]
A config "1xW" means the single-frame split font AbacusCalc-W{W}-split.ttf.
"""

import argparse
import json
import os
import random
import sys
import time

import uharfbuzz

import build_boards
import build_font
import constants as const

REPEATS = 30
SAMPLES = 20
CONFIG_SEPARATOR = "x"


def font_for_config(boards, board_width):
    """Return the font path for a config, building the font when it is missing."""
    try:
        if boards == 1:
            frame_width = board_width
            path = os.path.join(const.BUILD_DIR, const.FONT_FILE_TEMPLATE.format(width=frame_width,
                                                                                variant=const.VARIANT_SPLIT))
            if not os.path.exists(path):
                build_font.build_font(frame_width, const.BUILD_DIR, const.VARIANT_SPLIT)
            return path
        path = os.path.join(const.BUILD_DIR, const.BOARDS_FONT_FILE_TEMPLATE.format(boards=boards,
                                                                                   board_width=board_width))
        if not os.path.exists(path):
            build_boards.build_boards_font(boards, board_width, const.BUILD_DIR)
        return path
    except Exception as error:
        raise RuntimeError(f"font_for_config({boards}, {board_width}) failed: {error}") from error


def mean_microseconds(font, texts):
    """Return the mean shaping time in microseconds per text."""
    try:
        started = time.perf_counter()
        for repetition_index in range(REPEATS):
            for text in texts:
                buffer = uharfbuzz.Buffer()
                buffer.add_str(text)
                buffer.guess_segment_properties()
                uharfbuzz.shape(font, buffer, {})
        return 1e6 * (time.perf_counter() - started) / (REPEATS * len(texts))
    except Exception as error:
        raise RuntimeError(f"mean_microseconds failed: {error}") from error


def random_expressions(generator, digits):
    """Return SAMPLES random `a+b=` / `a-b=` texts with `digits`-digit operands."""
    try:
        texts = []
        for sample_index in range(SAMPLES):
            left = "".join(generator.choice(const.DIGIT_CHARS) for digit_index in range(digits))
            right = "".join(generator.choice(const.DIGIT_CHARS) for digit_index in range(digits))
            operator_char = const.CHAR_PLUS if sample_index % 2 == 0 else const.CHAR_MINUS
            texts.append(f"{left}{operator_char}{right}=")
        return texts
    except Exception as error:
        raise RuntimeError(f"random_expressions({digits}) failed: {error}") from error


def bench_config(config):
    """Benchmark one "BxWb" config and return a result row."""
    try:
        boards, board_width = (int(part) for part in config.split(CONFIG_SEPARATOR))
        frame_width = boards * board_width
        font = uharfbuzz.Font(uharfbuzz.Face(open(font_for_config(boards, board_width), "rb").read()))
        generator = random.Random(const.DEFAULT_RANDOM_SEED)
        return {
            "config": config,
            "boards": boards,
            "board_width": board_width,
            "frame_width": frame_width,
            "microseconds_one_digit": round(mean_microseconds(font, random_expressions(generator, 1)), 1),
            "microseconds_full_width": round(mean_microseconds(font, random_expressions(generator, frame_width)), 1),
        }
    except Exception as error:
        raise RuntimeError(f"bench_config({config}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--configs", nargs="+", required=True)
        parser.add_argument("--json-out", default=None)
        arguments = parser.parse_args()
        rows = []
        for config in arguments.configs:
            row = bench_config(config)
            rows.append(row)
            print(json.dumps(row))
        if arguments.json_out:
            with open(arguments.json_out, "w", encoding="utf-8") as json_file:
                json.dump(rows, json_file, indent=2)
        return 0
    except Exception as error:
        print(f"benchmark failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
