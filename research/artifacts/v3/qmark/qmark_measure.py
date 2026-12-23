#!/usr/bin/env python3
"""Sizes, sanitizer budget (six HarfBuzz builds) and shaping time of the `=?` font vs the shipping font.

Usage: python3 qmark_measure.py [--styles Regular,Strict] [--rounds 7]
Timing is interleaved A/B (baseline, qmark, baseline, ...) and reported as the median of per-round
medians, because the machine is shared and loaded.
"""

import argparse
import json
import os
import statistics
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import qmark_constants as qc  # noqa: E402
import qmark_common  # noqa: E402
import test_hb_versions as hbv  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402

hbv.hb_constants.BIN_DIR = os.path.dirname(qc.HB_BIN_TEMPLATE.format(version="x"))


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--styles", default="Regular,Strict")
        parser.add_argument("--rounds", type=int, default=7)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def timing_samples(widths, prefix):
    """Return label -> input line for the timing samples.

    Args:
        widths: OperandWidths.
        prefix: strict sentinel or nothing.
    """
    try:
        longest = "9" * int(widths)
        wide = "9" * widths.addsub
        return {"short_add": prefix + "12+30=", "add_169": f"{prefix}{wide}+{wide}=", "sub_169": f"{prefix}1-{wide}=",
                "mul_20x20": f"{prefix}{longest}*{longest}=", "div": f"{prefix}{longest}/7=",
                "packed_47": prefix + "7-9= " * 47, "overflow_170": f"{prefix}{'1' * (widths.addsub + 1)}+1="}
    except Exception as error:
        raise RuntimeError(f"timing_samples failed: {error}") from error


def main(argv=None):
    """Measure and write the report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        report = {}
        for style in arguments.styles.split(","):
            fonts = {"baseline": os.path.join(qc.BASELINE_DIR, qc.FONT_NAME_TEMPLATE.format(style=style)),
                     "qmark": os.path.join(qc.QMARK_DIR, qc.FONT_NAME_TEMPLATE.format(style=style))}
            entry = {"sizes": {}, "budget": {}, "timing_microseconds": {}}
            for label, base in fonts.items():
                with open(base + ".stats.json", encoding="utf-8") as stats_file:
                    stats = json.load(stats_file)
                entry["sizes"][label] = {key: stats[key] for key in (
                    "glyph_count", "lookup_count_total", "subtable_count", "gsub_bytes", "ttf_bytes", "woff2_bytes")}
                entry["budget"][label] = {}
                for version in qc.HB_VERSIONS:
                    measured = hbv.measure_budget(version, base + ".ttf", qc.SCRATCH_DIR)
                    entry["budget"][label][version] = {key: measured.get(key) for key in (
                        "percent", "subtable_percent", "gsub_accepted")}
            widths, _display = testlib.load_display_map(fonts["baseline"] + ".display.json")
            prefix = test_harfbuzz.sentinel_prefix(test_harfbuzz.STYLE_BOUNDARY[style])
            samples = timing_samples(widths, prefix)
            shapers = {label: testlib.HarfBuzzShaper(base + ".ttf") for label, base in fonts.items()}
            rounds = {label: {name: [] for name in samples} for label in fonts}
            for _round in range(arguments.rounds):
                for name, text in samples.items():
                    for label, shaper in shapers.items():
                        durations = []
                        for _ in range(60):
                            started = time.perf_counter()
                            shaper.shape_full(text)
                            durations.append(time.perf_counter() - started)
                        rounds[label][name].append(statistics.median(durations) * 1e6)
            for name in samples:
                base_us = statistics.median(rounds["baseline"][name])
                qmark_us = statistics.median(rounds["qmark"][name])
                entry["timing_microseconds"][name] = {"baseline": round(base_us, 1), "qmark": round(qmark_us, 1),
                                                      "ratio": round(qmark_us / base_us, 3)}
            report[style] = entry
            print(style, json.dumps(entry["sizes"]), "\n  budget", json.dumps(entry["budget"]),
                  "\n  timing", json.dumps(entry["timing_microseconds"]), flush=True)
        qmark_common.write_json(os.path.join(qc.RESULTS_DIR, "measure.json"), report)
        return 0
    except Exception as error:
        raise RuntimeError(f"qmark_measure main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
