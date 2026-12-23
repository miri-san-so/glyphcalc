#!/usr/bin/env python3
"""Measure the multi-digit division grid (research/v3-div-v2.md) against main on the same machine.

Usage:
    python3 research/artifacts/v3/div-v2/measure_div_v2.py --font main=M.ttf --font K4=D.ttf [...]
                                                           [--repeat 41] [--sections time,growth,ops]
                                                           [--random 200] [--report PATH]

Sections (every number lands in the JSON report):
    time     uharfbuzz (in process) microseconds per shaping of each line: median and minimum over
             --repeat runs, the two fonts interleaved run by run so machine load hits both alike
    growth   output glyphs / input characters for each line (uharfbuzz)
    packed   1, 10, 100, 400 copies of a grid division in one line (<= 10,000 characters) on 2.6.4,
             14.2.1 and 15.2.0 (the hbshape drivers): correct / no result / WRONG per line (D38's 2.x
             output cap of 32 x length makes long packed lines blank, never wrong)
    limit    1..80 copies of each LIMIT_UNITS line on 2.6.4, 14.2.1 and 15.2.0: the first count that is
             not correct per unit (D38's 2.x cap of max(32 x length, 8192) glyphs), and any WRONG.
    packed and limit shape every line in its own driver process (a fresh buffer, see shape_fresh).
    ops      ops each HarfBuzz version charges for the line with an unlimited budget (the rt4probe
             binaries of test_abort_engines; GLYPHCALC_ABORT_PROBES_DIR), and the share of that
             version's default budget max(FACTOR x length, MIN); plus the worst share over --random
             random divisions (|A| 1..20, |B| 1..4)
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
import test_abort_safety  # noqa: E402
import test_hb_versions  # noqa: E402
import testlib  # noqa: E402

DEFAULT_REPEAT = 41
DEFAULT_REPORT = os.path.join(ARTIFACT_DIR, "results", "measure_div_v2.json")
ALL_SECTIONS = ("time", "growth", "ops", "packed", "limit")
# Packed-line limit (RT6-B B5): every count of copies 1..LIMIT_MAX_COPIES of each unit on one line.
LIMIT_UNITS = ("1/97= ", "1/10= ", "1000/37= ", "12345678901234567890/77= ")
LIMIT_MAX_COPIES = 80
PACKED_UNITS = ("1/97= ", "1000/37= ", "12345678901234567890/77= ", "12345678901234567890/7777= ")
PACKED_REPETITIONS = (1, 10, 100, 400)
PACKED_MAX_CHARS = 10000
PACKED_VERSIONS = ("2.6.4", "14.2.1", "15.2.0")
DISPLAY_SUFFIX = ".display.json"
TTF_SUFFIX = ".ttf"
FONT_SEPARATOR = "="
SPACE = " "
RANDOM_SEED = 2027
DEFAULT_RANDOM = 200
RANDOM_MAX_DIVISOR = 4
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
        parser.add_argument("--font", action="append", required=True,
                            help="LABEL=TTF; repeat (main first, then the --div-digits builds)")
        parser.add_argument("--random", type=int, default=DEFAULT_RANDOM)
        parser.add_argument("--repeat", type=int, default=DEFAULT_REPEAT)
        parser.add_argument("--sections", default=",".join(ALL_SECTIONS))
        parser.add_argument("--report", default=DEFAULT_REPORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def measured_lines():
    """Return [(label, text)]: the lines of the brief (1000/37=, the widest case) and controls."""
    try:
        return [
            ("1+1=", "1+1="),
            ("1/1=", "1/1="),
            ("17/5=", "17/5="),
            ("22/7=", "22/7="),
            ("1/10=", "1/10="),
            ("1000/37=", "1000/37="),
            ("84/12=", "84/12="),
            ("1/97= (cut)", "1/97="),
            ("1/12=", "1/12="),
            ("1/256= (|B| = 3)", "1/256="),
            ("1/7777= (|B| = 4, cut)", "1/7777="),
            ("20 digits / 1 digit", "12345678901234567890/7="),
            ("20 digits / 2 digits", "12345678901234567890/77="),
            ("20 digits / 3 digits", "12345678901234567890/777="),
            ("20 digits / 4 digits", "12345678901234567890/7777="),
            ("20 nines / 4 nines", "99999999999999999999/9999="),
            ("10 x 1000/37= in one line", SPACE.join(["1000/37="] * 10)),
            ("10 x 1/97= in one line", SPACE.join(["1/97="] * 10)),
            ("16x16 multiply (control)", "1234567890123456\u00d79876543210987654="),
        ]
    except Exception as error:
        raise RuntimeError(f"measured_lines failed: {error}") from error


def random_lines(count):
    """Return [(label, text)] of ``count`` random divisions (|A| 1..20, |B| 1..RANDOM_MAX_DIVISOR).

    Args:
        count: number of lines.
    """
    try:
        random_source = testlib.make_random_source(RANDOM_SEED)
        lines = []
        for index in range(count):
            left = testlib.random_number_text(random_source, random_source.randint(1, 20))
            right = testlib.random_number_text(random_source, random_source.randint(1, RANDOM_MAX_DIVISOR))
            lines.append((f"random {index}", f"{left}/{right}="))
        return lines
    except Exception as error:
        raise RuntimeError(f"random_lines failed: {error}") from error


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


def measure_ops(font_paths, lines, random_count=0):
    """Return {version: {label: {font: {ops, share_percent}}}} from the rt4probe binaries, with a
    "worst random" entry per font (the largest share over ``random_count`` random divisions).

    Args:
        font_paths: {font label: TTF path}.
        lines: [(label, text)].
        random_count: random divisions for the worst share.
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
            all_lines = lines + random_lines(random_count)
            per_font = {name: test_abort_engines.run_probe(probe, path, [(text, test_abort_engines.UNLIMITED)
                                                                        for _label, text in all_lines])
                        for name, path in font_paths.items()}
            results[version] = {}
            worst = {name: {"share_percent": -1.0} for name in font_paths}
            for line_index, (label, text) in enumerate(all_lines):
                budget = max(factor * len(text), minimum)
                for name, rows in per_font.items():
                    share = round(100.0 * rows[line_index][1] / budget, 3)
                    if share > worst[name]["share_percent"]:
                        worst[name] = {"share_percent": share, "line": text, "ops": rows[line_index][1]}
            results[version]["worst (all lines)"] = worst
            for line_index, (label, text) in enumerate(lines):
                budget = max(factor * len(text), minimum)
                results[version][label] = {name: {"ok": rows[line_index][0], "ops": rows[line_index][1],
                                                  "share_percent": round(100.0 * rows[line_index][1] / budget, 3)}
                                           for name, rows in per_font.items()}
            print(f"[ops] {version}: worst " + "; ".join(
                f"{name} {worst[name]['share_percent']}% ({worst[name].get('line', '')[:30]})" for name in font_paths))
        return results
    except Exception as error:
        raise RuntimeError(f"measure_ops failed: {error}") from error


def shape_fresh(version, font_path, text, scratch_dir):
    """Shape one line in its own driver process (a fresh HarfBuzz buffer); return (ok flag, names, clusters).

    Args:
        version: HarfBuzz version to run.
        font_path: font TTF.
        text: the line.
        scratch_dir: directory for the driver case file.
    """
    try:
        _reported, shaped, _stderr = test_hb_versions.run_driver(version, font_path, [text], scratch_dir)
        return shaped[0]
    except Exception as error:
        raise RuntimeError(f"shape_fresh({version}) failed: {error}") from error


def measure_packed(font_paths, scratch_dir):
    """Return {font: {version: {line label: outcome}}} for packed grid-division lines.

    Args:
        font_paths: {font label: TTF path}; each needs its display map next to it.
        scratch_dir: directory for the driver case files.
    """
    try:
        os.makedirs(scratch_dir, exist_ok=True)
        lines = []
        for unit in PACKED_UNITS:
            for repetitions in PACKED_REPETITIONS:
                if repetitions * len(unit) <= PACKED_MAX_CHARS:
                    lines.append((f"{repetitions} x {unit.strip()}", SPACE + unit * repetitions))
        results = {}
        for name, path in font_paths.items():
            display_path = path[:-len(TTF_SUFFIX)] + DISPLAY_SUFFIX
            widths, display_map = testlib.load_display_map(display_path)
            oracle = testlib.build_oracle_pattern(widths)
            results[name] = {}
            for version in PACKED_VERSIONS:
                # One driver process per line: the driver reuses one buffer for all its lines, and HarfBuzz 2.x
                # checks max_len only when the buffer has to grow, so a line shaped after a longer one can pass
                # the cap that the same line hits in a fresh buffer (RT6-B B5). A fresh buffer is the bound.
                shaped = [shape_fresh(version, path, text, scratch_dir) for _label, text in lines]
                outcomes = {}
                for (label, text), (_ok, names, clusters) in zip(lines, shaped):
                    decoded = test_abort_safety.visible_text(testlib.decode_glyphs(names, clusters, text, display_map),
                                                             False)
                    outcomes[label] = test_abort_safety.classify(decoded, text, oracle)
                results[name][version] = outcomes
                print(f"[packed] {name} {version}: " + ", ".join(f"{label} {outcome}"
                                                                for label, outcome in outcomes.items()
                                                                if outcome != test_abort_safety.OUTCOME_CORRECT))
        return results
    except Exception as error:
        raise RuntimeError(f"measure_packed failed: {error}") from error


def measure_limit(font_paths, scratch_dir):
    """Return {font: {version: {unit: {"first_not_correct": copies or None, "outcomes": {outcome: n}}}}}.

    Args:
        font_paths: {font label: TTF path}; each needs its display map next to it.
        scratch_dir: directory for the driver case files.
    """
    try:
        os.makedirs(scratch_dir, exist_ok=True)
        results = {}
        for name, path in font_paths.items():
            display_path = path[:-len(TTF_SUFFIX)] + DISPLAY_SUFFIX
            widths, display_map = testlib.load_display_map(display_path)
            oracle = testlib.build_oracle_pattern(widths)
            results[name] = {}
            for version in PACKED_VERSIONS:
                results[name][version] = {}
                for unit in LIMIT_UNITS:
                    lines = [SPACE + unit * copies for copies in range(1, LIMIT_MAX_COPIES + 1)]
                    shaped = [shape_fresh(version, path, line, scratch_dir) for line in lines]
                    counts, first_bad = {}, None
                    for copies, (text, (_ok, names, clusters)) in enumerate(zip(lines, shaped), start=1):
                        decoded = test_abort_safety.visible_text(
                            testlib.decode_glyphs(names, clusters, text, display_map), False)
                        outcome = test_abort_safety.classify(decoded, text, oracle)
                        counts[outcome] = counts.get(outcome, 0) + 1
                        if outcome != test_abort_safety.OUTCOME_CORRECT and first_bad is None:
                            first_bad = copies
                    results[name][version][unit.strip()] = {"first_not_correct": first_bad, "outcomes": counts}
                    print(f"[limit] {name} {version} {unit.strip()}: first not correct {first_bad}, {counts}", flush=True)
        return results
    except Exception as error:
        raise RuntimeError(f"measure_limit failed: {error}") from error


def main(argv=None):
    """Run the requested sections and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        sections = arguments.sections.split(",")
        font_paths = dict(entry.split(FONT_SEPARATOR, 1) for entry in arguments.font)
        lines = measured_lines()
        first_font = next(iter(font_paths.values()))
        report = {"fonts": font_paths, "lines": {label: text[:120] for label, text in lines},
                  "harfbuzz": testlib.HarfBuzzShaper(first_font).uharfbuzz.version_string(),
                  "repeat": arguments.repeat, "load_average": os.getloadavg()}
        if "time" in sections or "growth" in sections:
            report["time_and_growth"] = measure_time_and_growth(font_paths, lines, arguments.repeat)
        if "ops" in sections:
            report["ops"] = measure_ops(font_paths, lines, arguments.random)
        if "packed" in sections:
            report["packed"] = measure_packed(font_paths, os.path.join(test_abort_engines.WORK_DIR, "packed"))
        if "limit" in sections:
            report["limit"] = measure_limit(font_paths, os.path.join(test_abort_engines.WORK_DIR, "limit"))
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
