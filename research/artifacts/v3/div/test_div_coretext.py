#!/usr/bin/env python3
"""CoreText check of the v3 division prototype: correctness vs the oracle and glyph streams vs
HarfBuzz (uharfbuzz).

Usage:
    python3 research/artifacts/v3/div/test_div_coretext.py [--div-digits 2,4,8] [--cases 400] [--seed S]

Needs glyphcalc/build/ctbatch (compiled by tests/run_all.sh from glyphcalc/tests/coretext/ctbatch.swift).
Lines: the corner cases, edges, random A / B (1..N and 1..K digits), overflow lines, multi-expression lines. Only
characters the font covers are used, so CoreText (which does not decompose) shapes the same run.
"""

import argparse
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import div_constants  # noqa: E402
import constants  # noqa: E402

sys.path.insert(0, div_constants.GLYPHCALC_TESTS_DIR)
import testlib  # noqa: E402
import test_div  # noqa: E402
import measure_div  # noqa: E402

DEFAULT_CASES = 400
DEFAULT_SEED = 99
REPORT_PATH = os.path.join(div_constants.RESULTS_DIR, "test_div_coretext.json")
CORETEXT_BINARY = os.path.join(div_constants.REPO_DIR, "glyphcalc", "build", "ctbatch")
MULTI_LINES = 60
MAX_SHOWN = 4


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--div-digits", dest="widths", default="2,4,8")
        parser.add_argument("--cases", type=int, default=DEFAULT_CASES)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--report", default=REPORT_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def shape_coretext(font_path, lines):
    """Return (names, clusters) per line shaped by CoreText (ctbatch).

    Args:
        font_path: TTF path.
        lines: input texts.
    """
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as lines_file:
            lines_file.write("\n".join(lines) + "\n")
            lines_path = lines_file.name
        completed = subprocess.run([CORETEXT_BINARY, font_path, lines_path], capture_output=True,
                                   text=True, check=True)
        os.unlink(lines_path)
        results = []
        for output_line in completed.stdout.splitlines():
            body = output_line.strip()[1:-1]
            names, clusters = [], []
            for item in body.split("|") if body else []:
                name, cluster = item.rsplit("=", 1)
                names.append(name)
                clusters.append(int(cluster))
            results.append((names, clusters))
        if len(results) != len(lines):
            raise RuntimeError(f"{len(results)} CoreText outputs for {len(lines)} lines")
        return results
    except Exception as error:
        raise RuntimeError(f"shape_coretext failed: {error}") from error


def check_width(width, arguments):
    """Run the CoreText comparison for one divisor width; return its summary.

    Args:
        width: K.
        arguments: parsed arguments.
    """
    try:
        font_path = test_div.font_path(width, constants.STYLE_REGULAR)
        widths, display_map = testlib.load_display_map(font_path.replace(".ttf", ".display.json"))
        oracle = test_div.DivOracle(widths, constants.BOUNDARY_LOOSE, width, decomposes=False)
        max_digits = int(widths)
        random_source = testlib.make_random_source(arguments.seed + width)
        lines = list(measure_div.corner_lines(width).values())
        lines += test_div.edge_lines(max_digits, width, "")
        lines += test_div.random_lines(random_source, max_digits, width, arguments.cases, "")
        lines += test_div.overflow_lines(random_source, max_digits, width, "")
        lines += test_div.multi_lines(random_source, max_digits, width, MULTI_LINES, "")
        coretext = shape_coretext(font_path, lines)
        shaper = testlib.HarfBuzzShaper(font_path)
        wrong, stream_differences, growth = [], [], []
        for text, (names, clusters) in zip(lines, coretext):
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            if actual != expected:
                wrong.append({"input": text, "expected": expected, "actual": actual})
            harfbuzz_names, _clusters, _ok = shaper.shape_full(text)
            if harfbuzz_names != names:
                stream_differences.append(text)
            growth.append(len(names) / len(text))
        summary = {"cases": len(lines), "wrong": len(wrong), "glyph_stream_differences": len(stream_differences),
                   "max_growth": round(max(growth), 2), "examples": wrong[:MAX_SHOWN]}
        print(f"K={width}: CoreText {len(lines) - len(wrong)}/{len(lines)} correct, glyph streams identical to "
              f"HarfBuzz on {len(lines) - len(stream_differences)}/{len(lines)}, max growth {summary['max_growth']}x")
        for item in wrong[:MAX_SHOWN]:
            print(f"   {item['input'][:80]!r}\n     expected {item['expected'][:100]!r}\n     actual   {item['actual'][:100]!r}")
        return summary
    except Exception as error:
        raise RuntimeError(f"check_width({width}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        if not os.path.exists(CORETEXT_BINARY):
            raise RuntimeError(f"missing {CORETEXT_BINARY}; compile ctbatch.swift first")
        report = {width_text: check_width(int(width_text), arguments) for width_text in arguments.widths.split(",")}
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return 0 if all(item["wrong"] == 0 for item in report.values()) else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
