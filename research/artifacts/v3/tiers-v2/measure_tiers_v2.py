#!/usr/bin/env python3
"""Measure the tiered + / - rods (research/v3-tiers-v2.md) against main on the same machine.

Usage:
    python3 research/artifacts/v3/tiers-v2/measure_tiers_v2.py --main M.ttf --tiers T.ttf
                                                               [--repeat 41] [--sections time,growth,ops]
                                                               [--report PATH]

Sections (every number lands in the JSON report):
    time     uharfbuzz (in process) microseconds per shaping of each line: median and minimum over
             --repeat runs, the two fonts interleaved run by run so machine load hits both alike
    growth   output glyphs / input characters for each line (uharfbuzz)
    ops      ops each HarfBuzz version charges for the line with an unlimited budget (the rt4probe
             binaries of test_abort_engines; GLYPHCALC_ABORT_PROBES_DIR), and the share of that
             version's default budget max(FACTOR x length, MIN)
"""

import argparse
import json
import os
import statistics
import sys
import time

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR))))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import test_abort_engines  # noqa: E402
import testlib  # noqa: E402

DEFAULT_REPEAT = 41
DEFAULT_REPORT = os.path.join(ARTIFACT_DIR, "results", "measure_tiers_v2.json")
ALL_SECTIONS = ("time", "growth", "ops")
FONT_MAIN = "main"
FONT_TIERS = "tiers"
SPACE = " "
RANDOM_SEED = 2027
LONG_DIGITS = 160
VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
# (HB_BUFFER_MAX_OPS_FACTOR, HB_BUFFER_MAX_OPS_MIN) of each version's src/hb-buffer.hh.
BUDGETS = {"2.6.4": (64, 1024), "3.4.0": (1024, 16384), "8.0.0": (1024, 16384), "11.0.0": (1024, 16384),
           "14.2.1": (4096, 65536), "15.2.0": (65536, 524288)}


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--main", required=True, help="main's Regular TTF (built from this branch without tiers)")
        parser.add_argument("--tiers", required=True, help="the tiered-rod prototype TTF")
        parser.add_argument("--repeat", type=int, default=DEFAULT_REPEAT)
        parser.add_argument("--sections", default=",".join(ALL_SECTIONS))
        parser.add_argument("--report", default=DEFAULT_REPORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def measured_lines():
    """Return [(label, text)]: the lines of the brief plus the tier boundary (21 + 21 digits)."""
    try:
        random_source = testlib.make_random_source(RANDOM_SEED)
        long_left = "".join(random_source.choice("123456789") for _index in range(LONG_DIGITS))
        long_right = "".join(random_source.choice("123456789") for _index in range(LONG_DIGITS))
        return [
            ("1+1=", "1+1="),
            ("12+30=", "12+30="),
            ("20+20 digits", "12345678901234567890+98765432109876543210="),
            ("21+21 digits", "123456789012345678901+987654321098765432109="),
            ("4-operand chain", "123+456-789\u22121011="),
            ("4-operand decimal chain, signed", " -12.5+3.25-0.75\u22121.125="),
            ("160+160 digits", f"{long_left}+{long_right}="),
            ("50 sums in one line", SPACE.join(["12+30="] * 50)),
            ("50 x 1+1= in one line", SPACE.join(["1+1="] * 50)),
        ]
    except Exception as error:
        raise RuntimeError(f"measured_lines failed: {error}") from error


def load_font(path):
    """Return a uharfbuzz Font for a TTF path.

    Args:
        path: TTF path.
    """
    try:
        shaper = testlib.HarfBuzzShaper(path)
        return shaper.uharfbuzz, shaper.uharfbuzz.Font(shaper.uharfbuzz.Face(open(path, "rb").read()))
    except Exception as error:
        raise RuntimeError(f"load_font({path}) failed: {error}") from error


def shape_once(harfbuzz, font, text):
    """Shape one line; return (seconds, glyph count).

    Args:
        harfbuzz: the uharfbuzz module.
        font: uharfbuzz Font.
        text: input line.
    """
    try:
        buffer = harfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        started = time.perf_counter()
        harfbuzz.shape(font, buffer, {})
        elapsed = time.perf_counter() - started
        return elapsed, len(buffer.glyph_infos)
    except Exception as error:
        raise RuntimeError(f"shape_once failed: {error}") from error


def measure_time_and_growth(font_paths, lines, repeat):
    """Return {label: {font: {median_us, min_us, glyphs, growth}}}, the fonts interleaved per run.

    Args:
        font_paths: {font label: TTF path}.
        lines: [(label, text)].
        repeat: runs per line and font.
    """
    try:
        fonts = {name: load_font(path) for name, path in font_paths.items()}
        results = {}
        for label, text in lines:
            samples = {name: [] for name in fonts}
            glyphs = {}
            for name, (harfbuzz, font) in fonts.items():
                shape_once(harfbuzz, font, text)
            for _run in range(repeat):
                for name, (harfbuzz, font) in fonts.items():
                    seconds, glyph_count = shape_once(harfbuzz, font, text)
                    samples[name].append(seconds * 1e6)
                    glyphs[name] = glyph_count
            results[label] = {name: {"median_us": round(statistics.median(values), 1),
                                     "min_us": round(min(values), 1),
                                     "glyphs": glyphs[name],
                                     "growth": round(glyphs[name] / len(text), 2)}
                              for name, values in samples.items()}
            print(f"[time] {label:34s} " + "  ".join(
                f"{name} {results[label][name]['median_us']:9.1f} us (min {results[label][name]['min_us']:9.1f}) "
                f"{results[label][name]['growth']:6.2f}x" for name in fonts))
        return results
    except Exception as error:
        raise RuntimeError(f"measure_time_and_growth failed: {error}") from error


def measure_ops(font_paths, lines):
    """Return {version: {label: {font: {ops, share_percent}}}} from the rt4probe binaries.

    Args:
        font_paths: {font label: TTF path}.
        lines: [(label, text)].
    """
    try:
        os.makedirs(test_abort_engines.WORK_DIR, exist_ok=True)
        results = {}
        for version in VERSIONS:
            probe = test_abort_engines.find_probe(version)
            if probe is None:
                results[version] = "SKIPPED: probe not built"
                continue
            factor, minimum = BUDGETS[version]
            per_font = {name: test_abort_engines.run_probe(probe, path, [(text, test_abort_engines.UNLIMITED)
                                                                        for _label, text in lines])
                        for name, path in font_paths.items()}
            results[version] = {}
            for line_index, (label, text) in enumerate(lines):
                budget = max(factor * len(text), minimum)
                results[version][label] = {name: {"ok": rows[line_index][0], "ops": rows[line_index][1],
                                                  "share_percent": round(100.0 * rows[line_index][1] / budget, 3)}
                                           for name, rows in per_font.items()}
            print(f"[ops] {version}: " + "; ".join(
                f"{label} " + "/".join(str(results[version][label][name]["ops"]) for name in font_paths)
                for label, _text in lines[:3]))
        return results
    except Exception as error:
        raise RuntimeError(f"measure_ops failed: {error}") from error


def main(argv=None):
    """Run the requested sections and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        sections = arguments.sections.split(",")
        font_paths = {FONT_MAIN: arguments.main, FONT_TIERS: arguments.tiers}
        lines = measured_lines()
        report = {"fonts": font_paths, "lines": {label: text[:120] for label, text in lines},
                  "harfbuzz": testlib.HarfBuzzShaper(arguments.main).uharfbuzz.version_string(),
                  "repeat": arguments.repeat, "load_average": os.getloadavg()}
        if "time" in sections or "growth" in sections:
            report["time_and_growth"] = measure_time_and_growth(font_paths, lines, arguments.repeat)
        if "ops" in sections:
            report["ops"] = measure_ops(font_paths, lines)
        report["load_average_after"] = os.getloadavg()
        os.makedirs(os.path.dirname(os.path.abspath(arguments.report)), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"report -> {arguments.report}")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
