#!/usr/bin/env python3
"""Cost of the v3 `=?` prototype (research/v3-qmark-v2.md): sizes from the build statistics and an interleaved
A/B timing of main's font against the qmark font on uharfbuzz (both shaped in the same process, alternately,
so machine load hits both the same way).

Usage:
    python3 research/artifacts/v3/qmark-v2/measure_qmark.py --baseline-dir DIR --qmark-dir DIR [--rounds 400]
                                                            [--report PATH]
Both directories hold GlyphCalc-{Regular,Strict,LCD}.{ttf,woff2,stats.json} (build_font.py --output-dir).
"""

import argparse
import json
import os
import statistics
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "tests"))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "src"))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT, constants.STYLE_LCD)
SIZE_KEYS = ("glyph_count", "lookup_count_total", "lookup_count_top_level", "subtable_count", "gsub_bytes",
             "ttf_bytes", "woff2_bytes", "worst_growth_ratio_addsub")
LONGEST_ADDSUB = "9" * constants.DEFAULT_ADDSUB_DIGITS
LONGEST_MUL = "9" * constants.DEFAULT_MAX_DIGITS
TIMING_LINES = {
    "one_plus_one": "1+1=",
    "short_add": "12+30=",
    "canary": "129+871=",
    "add_160_160": f"{LONGEST_ADDSUB}+{LONGEST_ADDSUB}=",
    "mul_20x20": f"{LONGEST_MUL}*{LONGEST_MUL}=",
    "mul_512": "512*512=",
    "div_22_7": "22/7=",
    "fifty_sums": " ".join(["12+30="] * 50),
    "over_limit_mul": "3*" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "=",
    "prose": "the quick brown fox jumps over the lazy dog " * 4,
}
REPORT_DEFAULT = os.path.join(HERE, "results", "measure_qmark.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--baseline-dir", required=True)
        parser.add_argument("--qmark-dir", required=True)
        parser.add_argument("--rounds", type=int, default=400)
        parser.add_argument("--report", default=REPORT_DEFAULT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def load_stats(directory, style):
    """Return the size keys of one build's statistics file.

    Args:
        directory: build output directory.
        style: font style name.
    """
    try:
        with open(os.path.join(directory, f"{constants.font_basename(style)}.stats.json"), encoding="utf-8") as handle:
            stats = json.load(handle)
        return {key: stats.get(key) for key in SIZE_KEYS}
    except Exception as error:
        raise RuntimeError(f"load_stats({directory}, {style}) failed: {error}") from error


def time_pair(baseline_shaper, qmark_shaper, text, rounds):
    """Return (baseline median us, qmark median us, ratio) of one line, shaping both fonts alternately.

    Args:
        baseline_shaper: testlib.HarfBuzzShaper of main's font.
        qmark_shaper: testlib.HarfBuzzShaper of the qmark font.
        text: input line.
        rounds: shapings per font.
    """
    try:
        baseline_times, qmark_times = [], []
        for round_index in range(rounds):
            order = ((baseline_shaper, baseline_times), (qmark_shaper, qmark_times))
            if round_index % 2:
                order = tuple(reversed(order))
            for shaper, times in order:
                started = time.perf_counter()
                shaper.shape(text)
                times.append(time.perf_counter() - started)
        baseline_median = statistics.median(baseline_times) * 1e6
        qmark_median = statistics.median(qmark_times) * 1e6
        return round(baseline_median, 1), round(qmark_median, 1), round(qmark_median / baseline_median, 3)
    except Exception as error:
        raise RuntimeError(f"time_pair({text[:20]!r}) failed: {error}") from error


def main(argv=None):
    """Measure sizes and timing; write the JSON report and print a table.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        report = {"sizes": {}, "timing_regular_us": {}}
        for style in STYLES:
            baseline = load_stats(arguments.baseline_dir, style)
            qmark = load_stats(arguments.qmark_dir, style)
            report["sizes"][style] = {key: {"main": baseline[key], "qmark": qmark[key],
                                            "delta": (None if baseline[key] is None or qmark[key] is None
                                                      else round(qmark[key] - baseline[key], 2))}
                                      for key in SIZE_KEYS}
            print(style, {key: value["delta"] for key, value in report["sizes"][style].items()})
        baseline_shaper = testlib.HarfBuzzShaper(os.path.join(arguments.baseline_dir, "GlyphCalc-Regular.ttf"))
        qmark_shaper = testlib.HarfBuzzShaper(os.path.join(arguments.qmark_dir, "GlyphCalc-Regular.ttf"))
        report["harfbuzz"] = f"uharfbuzz {baseline_shaper.uharfbuzz.__version__}"
        for label, text in TIMING_LINES.items():
            rounds = max(20, arguments.rounds // 10) if len(text) > 100 or "mul_20" in label else arguments.rounds
            baseline_us, qmark_us, ratio = time_pair(baseline_shaper, qmark_shaper, text, rounds)
            report["timing_regular_us"][label] = {"main": baseline_us, "qmark": qmark_us, "ratio": ratio,
                                                  "rounds": rounds}
            print(f"{label:16s} main {baseline_us:10.1f} us  qmark {qmark_us:10.1f} us  ratio {ratio}")
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
        print(f"report -> {arguments.report}")
        return 0
    except Exception as error:
        raise RuntimeError(f"measure_qmark main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
