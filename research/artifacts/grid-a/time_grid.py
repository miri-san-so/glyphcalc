#!/usr/bin/env python3
"""grid-a (research/grid-a.md): median microseconds per shaping on uharfbuzz, fonts interleaved.

Method: one uharfbuzz Font per TTF, loaded once; every line is shaped once per font to warm up, then
ROUNDS rounds, each shaping the line once per font in turn (interleaved, so drift and load hit every font
alike); a fresh Buffer per shaping; only hb.shape is timed (perf_counter). Reported: median and minimum
microseconds and the output glyph count.

Usage: python3 time_grid.py --rounds 301 LABEL=PATH [LABEL=PATH ...]
"""

import argparse
import json
import statistics
import sys
import time

import uharfbuzz

LINES = ["1000/37=", "1/97=", "17/50=", "1000/123=", "1/128=", "999/999=", "129+871=", "512*512="]


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--rounds", type=int, default=301)
        parser.add_argument("--report", default=None)
        parser.add_argument("--lines", nargs="+", default=LINES, help="the lines to time (default: LINES)")
        parser.add_argument("fonts", nargs="+", help="LABEL=PATH")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def load_font(path):
    """Return a uharfbuzz Font for a TTF.

    Args:
        path: TTF path.
    """
    try:
        with open(path, "rb") as handle:
            return uharfbuzz.Font(uharfbuzz.Face(handle.read()))
    except Exception as error:
        raise RuntimeError(f"load_font({path}) failed: {error}") from error


def shape_once(font, text):
    """Shape one line; return (microseconds, glyph count).

    Args:
        font: uharfbuzz Font.
        text: the line.
    """
    try:
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        started = time.perf_counter()
        uharfbuzz.shape(font, buffer, {})
        elapsed = time.perf_counter() - started
        return elapsed * 1e6, len(buffer.glyph_infos)
    except Exception as error:
        raise RuntimeError(f"shape_once failed: {error}") from error


def main(argv=None):
    """Time every line on every font and print a table."""
    try:
        arguments = parse_arguments(argv)
        fonts = {}
        for entry in arguments.fonts:
            label, path = entry.split("=", 1)
            fonts[label] = load_font(path)
        results = {}
        for text in arguments.lines:
            samples = {label: [] for label in fonts}
            glyphs = {}
            for label, font in fonts.items():
                shape_once(font, text)
            for _round in range(arguments.rounds):
                for label, font in fonts.items():
                    micros, count = shape_once(font, text)
                    samples[label].append(micros)
                    glyphs[label] = count
            results[text] = {label: {"median_us": round(statistics.median(values), 1),
                                     "min_us": round(min(values), 1), "glyphs": glyphs[label],
                                     "growth": round(glyphs[label] / len(text), 2)}
                             for label, values in samples.items()}
            print(f"{text:12s} " + "  ".join(f"{label} {row['median_us']:8.1f} ({row['glyphs']})"
                                              for label, row in results[text].items()), flush=True)
        if arguments.report:
            with open(arguments.report, "w") as handle:
                json.dump({"rounds": arguments.rounds, "results": results}, handle, indent=1)
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
