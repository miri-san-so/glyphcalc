#!/usr/bin/env python3
"""grid-a (research/grid-a.md): where a division's shaping time goes, lookup by lookup (uharfbuzz).

For each top-level lookup L of a font (in LookupList order), a copy of the font whose features keep only the
lookups up to and including L is shaped; the cost of L is the median time of that prefix minus the median
time of the previous prefix. Prefixes are interleaved round by round. The outputs of a truncated font are
not the final result (later passes are missing), so a prefix measures exactly the work up to L.

Usage: python3 profile_lookups.py --font F.ttf --names F.display.json --text 1000/37= [--rounds 41]
"""

import argparse
import io
import json
import statistics
import sys
import time

import uharfbuzz
from fontTools.ttLib import TTFont


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", required=True)
        parser.add_argument("--names", required=True, help="display map with top_level_lookups")
        parser.add_argument("--text", default="1000/37=")
        parser.add_argument("--rounds", type=int, default=41)
        parser.add_argument("--first", default="KDIV_COPY", help="first lookup name to profile")
        parser.add_argument("--last", default="ZEROS", help="last lookup name to profile")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def truncated_font(font_bytes, keep_count):
    """Return a uharfbuzz Font whose features reference only the first ``keep_count`` top-level lookups.

    Args:
        font_bytes: the TTF bytes.
        keep_count: number of top-level lookups (in feature order) to keep.
    """
    try:
        font = TTFont(io.BytesIO(font_bytes))
        gsub = font["GSUB"].table
        top_level = sorted({index for record in gsub.FeatureList.FeatureRecord
                            for index in record.Feature.LookupListIndex})
        kept = set(top_level[:keep_count])
        for record in gsub.FeatureList.FeatureRecord:
            record.Feature.LookupListIndex = [index for index in record.Feature.LookupListIndex if index in kept]
            record.Feature.LookupCount = len(record.Feature.LookupListIndex)
        stream = io.BytesIO()
        font.save(stream)
        return uharfbuzz.Font(uharfbuzz.Face(stream.getvalue()))
    except Exception as error:
        raise RuntimeError(f"truncated_font({keep_count}) failed: {error}") from error


def shape_micros(font, text):
    """Return the microseconds of one shaping.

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
        return (time.perf_counter() - started) * 1e6
    except Exception as error:
        raise RuntimeError(f"shape_micros failed: {error}") from error


def main(argv=None):
    """Profile the lookups from --first to --last."""
    try:
        arguments = parse_arguments(argv)
        with open(arguments.font, "rb") as handle:
            font_bytes = handle.read()
        with open(arguments.names, encoding="utf-8") as handle:
            names = json.load(handle)["top_level_lookups"]
        first = names.index(arguments.first)
        last = names.index(arguments.last)
        counts = list(range(first, last + 2))
        fonts = {count: truncated_font(font_bytes, count) for count in counts}
        samples = {count: [] for count in counts}
        for _round in range(arguments.rounds):
            for count, font in fonts.items():
                samples[count].append(shape_micros(font, arguments.text))
        medians = {count: statistics.median(values) for count, values in samples.items()}
        print(f"{'before ' + names[first]:24s} {medians[first]:8.1f} us")
        for count in counts[1:]:
            print(f"{names[count - 1]:24s} {medians[count] - medians[count - 1]:8.1f} us")
        print(f"{'total to ' + names[last]:24s} {medians[last + 1]:8.1f} us")
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
