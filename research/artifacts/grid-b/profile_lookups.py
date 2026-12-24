#!/usr/bin/env python3
"""Per-lookup time profile of a GlyphCalc font on uharfbuzz (research/grid-b.md §2).

For a font with n top-level lookups, builds n + 1 truncated copies in memory: copy k keeps, in every
feature, only the lookups whose index is below the (k+1)-th top-level lookup's index (copy 0 runs nothing,
copy n is the font). The time of lookup k is the median time of copy k minus the median time of copy k-1;
all copies and fonts are interleaved run by run, so machine load hits them alike. Nested lookups stay.

Usage:
    python3 research/artifacts/grid-b/profile_lookups.py --font v31=PATH.ttf [--font v30=PATH.ttf]
        [--line '1000/37='] [--repeat 41] [--report PATH.json]

The display map (PATH without .ttf + .display.json) gives the top-level lookup names.
"""

import argparse
import io
import json
import os
import statistics
import sys
import time

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR)))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "tests"))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "src"))

import testlib  # noqa: E402

DEFAULT_LINES = ("1000/37=", "1/97=", "1000/123=")
DEFAULT_REPEAT = 41
FONT_SEPARATOR = "="
TTF_SUFFIX = ".ttf"
DISPLAY_SUFFIX = ".display.json"
GRID_PREFIX = "KDIV_"


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", action="append", required=True, help="LABEL=TTF; repeat")
        parser.add_argument("--line", action="append", default=None, help="a line to shape; repeat")
        parser.add_argument("--repeat", type=int, default=DEFAULT_REPEAT)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def truncated_font_bytes(font_path):
    """Return ([font bytes of copy k for k = 0..n], [top-level lookup names]) for one TTF.

    Args:
        font_path: path of the TTF.
    """
    try:
        from fontTools.ttLib import TTFont

        display_path = font_path[:-len(TTF_SUFFIX)] + DISPLAY_SUFFIX
        names = list(testlib.top_level_lookups(display_path))
        probe = TTFont(font_path)
        indices = sorted({index for record in probe["GSUB"].table.FeatureList.FeatureRecord
                          for index in record.Feature.LookupListIndex})
        if len(indices) != len(names):
            raise RuntimeError(f"{len(indices)} feature lookups but {len(names)} top-level names")
        copies = []
        for keep in range(len(indices) + 1):
            limit = indices[keep] if keep < len(indices) else max(indices) + 1
            font = TTFont(font_path)
            for record in font["GSUB"].table.FeatureList.FeatureRecord:
                record.Feature.LookupListIndex = [index for index in record.Feature.LookupListIndex if index < limit]
                record.Feature.LookupCount = len(record.Feature.LookupListIndex)
            stream = io.BytesIO()
            font.save(stream)
            copies.append(stream.getvalue())
        return copies, names
    except Exception as error:
        raise RuntimeError(f"truncated_font_bytes({font_path}) failed: {error}") from error


def shape_seconds(harfbuzz, font, text):
    """Shape one line with the default features; return the elapsed seconds.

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
        return time.perf_counter() - started
    except Exception as error:
        raise RuntimeError(f"shape_seconds failed: {error}") from error


def profile(font_paths, lines, repeat):
    """Return {line: {label: {"total_us", "lookups": {name: delta_us}}}}.

    Args:
        font_paths: {label: TTF path}.
        lines: the lines to shape.
        repeat: runs per copy.
    """
    try:
        import uharfbuzz

        prepared = {}
        for label, path in font_paths.items():
            copies, names = truncated_font_bytes(path)
            prepared[label] = ([uharfbuzz.Font(uharfbuzz.Face(data)) for data in copies], names)
        results = {}
        for text in lines:
            samples = {label: [[] for _copy in fonts] for label, (fonts, _names) in prepared.items()}
            for label, (fonts, _names) in prepared.items():
                for font in fonts:
                    shape_seconds(uharfbuzz, font, text)
            for _run in range(repeat):
                for label, (fonts, _names) in prepared.items():
                    for copy_index, font in enumerate(fonts):
                        samples[label][copy_index].append(shape_seconds(uharfbuzz, font, text) * 1e6)
            results[text] = {}
            for label, (fonts, names) in prepared.items():
                medians = [statistics.median(values) for values in samples[label]]
                deltas = {names[index]: round(medians[index + 1] - medians[index], 1) for index in range(len(names))}
                results[text][label] = {"total_us": round(medians[-1], 1), "lookups": deltas}
        return results
    except Exception as error:
        raise RuntimeError(f"profile failed: {error}") from error


def print_table(results):
    """Print the grid lookups (and the rest summed) side by side per line.

    Args:
        results: profile() output.
    """
    try:
        for text, per_font in results.items():
            labels = list(per_font)
            print(f"\n== {text}  " + "  ".join(f"{label} total {per_font[label]['total_us']:.1f} us"
                                             for label in labels))
            names = list(per_font[labels[0]]["lookups"])
            for name in names:
                values = [per_font[label]["lookups"].get(name, 0.0) for label in labels]
                if max(abs(value) for value in values) < 3.0:
                    continue
                print(f"  {name:16s} " + "  ".join(f"{value:9.1f}" for value in values))
            grid = [sum(value for name, value in per_font[label]["lookups"].items() if name.startswith(GRID_PREFIX))
                    for label in labels]
            print(f"  {'KDIV_* sum':16s} " + "  ".join(f"{value:9.1f}" for value in grid))
    except Exception as error:
        raise RuntimeError(f"print_table failed: {error}") from error


def main(argv=None):
    """Run the profile and print / write the report.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        font_paths = dict(entry.split(FONT_SEPARATOR, 1) for entry in arguments.font)
        lines = arguments.line or list(DEFAULT_LINES)
        results = profile(font_paths, lines, arguments.repeat)
        print_table(results)
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump({"repeat": arguments.repeat, "fonts": font_paths, "results": results}, report_file, indent=1)
        return 0
    except Exception as error:
        print(f"profile_lookups failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
