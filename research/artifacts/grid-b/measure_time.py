#!/usr/bin/env python3
"""Median microseconds per shaping on uharfbuzz, fonts interleaved run by run (research/grid-b.md §4).

Every run shapes each line once on each font in turn (a fresh buffer per shaping, default features, the
shaping alone timed with perf_counter); the order of the fonts rotates every run, so neither drift nor the
first-in-line position favours a font. Reports the median, the 10th percentile and the glyph count.

Usage:
    python3 research/artifacts/grid-b/measure_time.py --font v30=A.ttf --font v31=B.ttf [--repeat 301]
        [--line '1000/37='] [--report PATH.json]
"""

import argparse
import json
import statistics
import sys
import time

DEFAULT_LINES = ("1000/37=", "1/97=", "17/50=", "1000/123=", "1/128=", "999/999=", "129+871=", "512*512=")
DEFAULT_REPEAT = 301
FONT_SEPARATOR = "="
DECILE_COUNT = 10


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", action="append", required=True, help="LABEL=TTF; repeat")
        parser.add_argument("--line", action="append", default=None)
        parser.add_argument("--repeat", type=int, default=DEFAULT_REPEAT)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def shape_timed(harfbuzz, font, text):
    """Shape one line; return (microseconds, glyph count).

    Args:
        harfbuzz: the uharfbuzz module.
        font: uharfbuzz Font.
        text: the line.
    """
    try:
        buffer = harfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        started = time.perf_counter()
        harfbuzz.shape(font, buffer, {})
        elapsed = time.perf_counter() - started
        return elapsed * 1e6, len(buffer.glyph_infos)
    except Exception as error:
        raise RuntimeError(f"shape_timed failed: {error}") from error


def measure(font_paths, lines, repeat):
    """Return {line: {label: {median_us, p10_us, glyphs}}}.

    Args:
        font_paths: {label: TTF path}.
        lines: lines to shape.
        repeat: runs.
    """
    try:
        import uharfbuzz

        fonts = {}
        for label, path in font_paths.items():
            with open(path, "rb") as font_file:
                fonts[label] = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
        labels = list(fonts)
        results = {}
        for text in lines:
            samples = {label: [] for label in labels}
            glyphs = {}
            for label in labels:
                shape_timed(uharfbuzz, fonts[label], text)
            for run in range(repeat):
                shift = run % len(labels)
                for label in labels[shift:] + labels[:shift]:
                    microseconds, glyph_count = shape_timed(uharfbuzz, fonts[label], text)
                    samples[label].append(microseconds)
                    glyphs[label] = glyph_count
            results[text] = {label: {"median_us": round(statistics.median(values), 1),
                                     "p10_us": round(statistics.quantiles(values, n=DECILE_COUNT)[0], 1),
                                     "glyphs": glyphs[label]}
                             for label, values in samples.items()}
            print(f"{text:12s} " + "  ".join(f"{label} {results[text][label]['median_us']:8.1f}"
                                             for label in labels), flush=True)
        return results
    except Exception as error:
        raise RuntimeError(f"measure failed: {error}") from error


def main(argv=None):
    """Measure and print / write the report.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        font_paths = dict(entry.split(FONT_SEPARATOR, 1) for entry in arguments.font)
        results = measure(font_paths, arguments.line or list(DEFAULT_LINES), arguments.repeat)
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump({"repeat": arguments.repeat, "fonts": font_paths, "results": results}, report_file, indent=1)
        return 0
    except Exception as error:
        print(f"measure_time failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
