#!/usr/bin/env python3
"""Measure the cost per expression of the v2 multiplication prototype on six HarfBuzz versions.

Usage:
    python3 research/artifacts/v2-mul/measure_mul.py [--widths 2,4,8,12,16] [--random 200] [--seed S]
                                                     [--abacus-dir DIR] [--report PATH]

Needs the ops-instrumented shapers (hbops/build_hbops.sh -> hbops/bin/hbops-<version>) and, for the
sanitizer columns, glyphcalc/tests/hb_versions/build/bin/hbshape-<version> of the main checkout
(default: this checkout; pass --sanitizer-bin-dir if the binaries were built elsewhere).

Per width N (prototype font build/GlyphCalcMul-N{N}-Regular.ttf):
    font         glyphs, lookups, subtables, GSUB bytes, WOFF2 bytes
    growth       output glyphs / input characters (CoreText cap 128x, target 64x, D29): the worst
                 of the corner lines and of a random sample
    ops          max_ops consumed by ONE expression shaped alone (HBOPS_UNLIMITED: true cost), per
                 version, as ops per input character and as a share of that version's per-character
                 budget factor (2.6.4: 64; 3.4-11: 1024; 12-15.1: 4096; 15.2: 65536)
    packed       K copies of the worst-cost expression in one run with the NORMAL budget: every copy
                 must show its result (2.6.4 is the binding version: nested calls only, 64 x length)
    time         median microseconds per expression (HBOPS_REPEAT) on 14.2.1 and 15.2.0
    sanitizer    GSUB sanitizer use per version (RT2 patch), percent of the budget; subtables
Optionally (--abacus-dir) the same ops / growth columns for the D30 abacus grid (prototype-abacus,
fea_multiply.py, rows of 2W cells, forward passes), built by build_multiply.py --width N.
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mul_constants  # noqa: E402
import constants  # noqa: E402

sys.path.insert(0, mul_constants.GLYPHCALC_TESTS_DIR)
import testlib  # noqa: E402
import test_mul  # noqa: E402

DEFAULT_SEED = 7
DEFAULT_RANDOM = 200
REPORT_PATH = os.path.join(mul_constants.RESULTS_DIR, "measure_mul.json")
SANITIZER_BIN_DIR = os.path.join(mul_constants.REPO_DIR, "glyphcalc", "tests", "hb_versions", "build", "bin")
SANITIZER_PREFIX = "hbshape-"
SANITIZER_PROBE = "1\u00d72="
BUDGET_FACTORS = {"2.6.4": 64, "3.4.0": 1024, "8.0.0": 1024, "11.0.0": 1024, "14.2.1": 4096, "15.2.0": 65536}
PACKED_REPETITIONS = (1, 10, 100, 400)
PACKED_SEPARATOR = " "
TIMING_REPEAT = 21
TIMING_VERSIONS = ("14.2.1", "15.2.0")
VERSION_LINE_PREFIX = "VERSION\t"
FIELD_SEPARATOR = "\t"
GLYPH_SEPARATOR = "|"
CLUSTER_SEPARATOR = "="
ABACUS_FONT_TEMPLATE = "AbacusMul-W{width}.ttf"
ABACUS_OPERATOR = "*"
SAN_FIELDS = ("bytes", "budget", "used", "subtables")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--widths", default=",".join(str(width) for width in mul_constants.SWEEP_WIDTHS))
        parser.add_argument("--random", type=int, default=DEFAULT_RANDOM)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--abacus-dir", default=None)
        parser.add_argument("--sanitizer-bin-dir", default=SANITIZER_BIN_DIR)
        parser.add_argument("--report", default=REPORT_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def run_hbops(version, font_path, lines, environment=None):
    """Shape lines with hbops-<version>; return one dict per line (status, ops, budget, glyphs, us,
    names, clusters).

    Args:
        version: HarfBuzz version string.
        font_path: TTF path.
        lines: input texts.
        environment: extra environment variables.
    """
    try:
        binary = os.path.join(mul_constants.HBOPS_BIN_DIR, mul_constants.HBOPS_PREFIX + version)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as case_file:
            for text in lines:
                case_file.write(" ".join(f"{ord(character):x}" for character in text) + "\n")
            case_path = case_file.name
        process_environment = dict(os.environ)
        process_environment.update(environment or {})
        completed = subprocess.run([binary, font_path, case_path], capture_output=True, text=True,
                                   env=process_environment, check=True)
        os.unlink(case_path)
        rows = []
        for output_line in completed.stdout.splitlines():
            if output_line.startswith(VERSION_LINE_PREFIX):
                continue
            status, ops_used, budget, glyph_count, microseconds, glyph_text = output_line.split(FIELD_SEPARATOR, 5)
            names, clusters = [], []
            for item in glyph_text.split(GLYPH_SEPARATOR) if glyph_text else []:
                name, cluster = item.rsplit(CLUSTER_SEPARATOR, 1)
                names.append(name)
                clusters.append(int(cluster))
            rows.append({"status": int(status), "ops": int(ops_used), "budget": int(budget),
                         "glyphs": int(glyph_count), "us": float(microseconds), "names": names, "clusters": clusters})
        if len(rows) != len(lines):
            raise RuntimeError(f"{len(rows)} outputs for {len(lines)} lines")
        return rows
    except Exception as error:
        raise RuntimeError(f"run_hbops({version}, {os.path.basename(font_path)}) failed: {error}") from error


def corner_lines(width, operator_char=constants.CHAR_MULTIPLY):
    """Return the named corner expressions of width N (the cost extremes).

    Args:
        width: N.
        operator_char: operator character to use.
    """
    try:
        nines = "9" * width
        return {
            "1x1": f"1{operator_char}1=",
            "1xN": f"1{operator_char}{nines}=",
            "Nx1": f"{nines}{operator_char}1=",
            "NxN": f"{nines}{operator_char}{nines}=",
            "12x34": f"12{operator_char}34=",
        }
    except Exception as error:
        raise RuntimeError(f"corner_lines({width}) failed: {error}") from error


def random_sample(width, count, seed, operator_char=None):
    """Return ``count`` random multiplications with 1..N-digit operands.

    Args:
        width: N.
        count: number of lines.
        seed: random seed.
        operator_char: force this operator character (None: test_mul's random choice).
    """
    try:
        random_source = testlib.make_random_source(seed + width)
        lines = test_mul.random_lines(random_source, width, count, "")
        if operator_char is not None:
            lines = [line.replace(constants.CHAR_MULTIPLY, operator_char) for line in lines]
        return lines
    except Exception as error:
        raise RuntimeError(f"random_sample({width}) failed: {error}") from error


def ops_table(font_path, width, sample, operator_char=constants.CHAR_MULTIPLY):
    """Return per version: ops of every corner line, and the worst ops/char over corners + sample.

    Args:
        font_path: TTF path.
        width: N.
        sample: random lines.
        operator_char: operator character for the corner lines.
    """
    try:
        corners = corner_lines(width, operator_char)
        lines = list(corners.values()) + sample
        table = {}
        for version in mul_constants.HB_VERSIONS:
            rows = run_hbops(version, font_path, lines, {mul_constants.ENV_UNLIMITED: "1"})
            per_char = [row["ops"] / len(text) for row, text in zip(rows, lines)]
            worst_index = max(range(len(lines)), key=lambda index: per_char[index])
            factor = BUDGET_FACTORS[version]
            table[version] = {
                "corners": {name: {"ops": row["ops"], "per_char": round(row["ops"] / len(text), 1),
                                   "share_percent": round(100.0 * row["ops"] / (factor * len(text)), 1)}
                            for (name, text), row in zip(corners.items(), rows)},
                "worst_per_char": round(per_char[worst_index], 1),
                "worst_share_percent": round(100.0 * per_char[worst_index] / factor, 1),
                "worst_line": lines[worst_index],
                "max_glyphs": max(row["glyphs"] for row in rows),
            }
        return table
    except Exception as error:
        raise RuntimeError(f"ops_table({width}) failed: {error}") from error


def growth_table(font_path, width, sample, operator_char=constants.CHAR_MULTIPLY):
    """Return output glyphs / input characters for the corners and the worst over the sample.

    Args:
        font_path: TTF path.
        width: N.
        sample: random lines.
        operator_char: operator character for the corner lines.
    """
    try:
        corners = corner_lines(width, operator_char)
        lines = list(corners.values()) + sample
        rows = run_hbops("14.2.1", font_path, lines, {mul_constants.ENV_UNLIMITED: "1"})
        ratios = [row["glyphs"] / len(text) for row, text in zip(rows, lines)]
        return {
            "corners": {name: round(ratio, 2) for name, ratio in zip(corners, ratios)},
            "worst": round(max(ratios), 2),
            "worst_line": lines[max(range(len(lines)), key=lambda index: ratios[index])],
        }
    except Exception as error:
        raise RuntimeError(f"growth_table({width}) failed: {error}") from error


def decode_rows(rows, lines, display_map):
    """Return the decoded texts (results marked) of hbops output rows.

    Args:
        rows: run_hbops output.
        lines: the input texts.
        display_map: from testlib.load_display_map.
    """
    try:
        return [testlib.decode_glyphs(row["names"], row["clusters"], text, display_map, mark_results=True)
                for row, text in zip(rows, lines)]
    except Exception as error:
        raise RuntimeError(f"decode_rows failed: {error}") from error


def correctness_by_version(font_path, width, sample, display_map, oracle):
    """Return per version the number of corner + sample lines that decode to the oracle's rendering.

    Args:
        font_path: TTF path.
        width: N.
        sample: random lines.
        display_map: from testlib.load_display_map.
        oracle: test_mul.MulOracle.
    """
    try:
        lines = list(corner_lines(width).values()) + sample
        expected = [oracle.render(text, mark_results=True) for text in lines]
        result = {}
        for version in mul_constants.HB_VERSIONS:
            rows = run_hbops(version, font_path, lines)
            decoded = decode_rows(rows, lines, display_map)
            correct = sum(1 for actual, wanted, row in zip(decoded, expected, rows)
                          if actual == wanted and row["status"] == 1)
            result[version] = f"{correct}/{len(lines)}"
        return result
    except Exception as error:
        raise RuntimeError(f"correctness_by_version({width}) failed: {error}") from error


def packed_table(font_path, unit, display_map, oracle):
    """Shape K copies of ``unit`` in one run with the NORMAL budget; return per version and K the
    number of copies that show their correct result, and the status flag.

    Args:
        font_path: TTF path.
        unit: one expression (the worst ops/char one).
        display_map: from testlib.load_display_map.
        oracle: test_mul.MulOracle.
    """
    try:
        lines = [PACKED_SEPARATOR.join([unit] * repetitions) for repetitions in PACKED_REPETITIONS]
        expected_result = oracle.render(unit, mark_results=True)[len(unit):]
        table = {}
        for version in mul_constants.HB_VERSIONS:
            rows = run_hbops(version, font_path, lines)
            decoded = decode_rows(rows, lines, display_map)
            table[version] = {}
            for repetitions, text, row in zip(PACKED_REPETITIONS, decoded, rows):
                shown = text.count(expected_result)
                table[version][str(repetitions)] = {"correct_copies": shown, "status": row["status"],
                                                    "ops_share_percent": round(100.0 * row["ops"] / row["budget"], 1)}
        return table
    except Exception as error:
        raise RuntimeError(f"packed_table failed: {error}") from error


def timing_table(font_path, width):
    """Return the median microseconds per corner expression on the timing versions.

    Args:
        font_path: TTF path.
        width: N.
    """
    try:
        corners = corner_lines(width)
        table = {}
        for version in TIMING_VERSIONS:
            rows = run_hbops(version, font_path, list(corners.values()), {mul_constants.ENV_REPEAT: str(TIMING_REPEAT)})
            table[version] = {name: round(row["us"], 1) for name, row in zip(corners, rows)}
        return table
    except Exception as error:
        raise RuntimeError(f"timing_table({width}) failed: {error}") from error


def sanitizer_table(font_path, bin_dir):
    """Return per version the GSUB sanitizer use (percent of its budget) and subtables.

    Args:
        font_path: TTF path.
        bin_dir: directory of the sanitizer-patched hbshape-<version> drivers.
    """
    try:
        table = {}
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as case_file:
            case_file.write(" ".join(f"{ord(character):x}" for character in SANITIZER_PROBE) + "\n")
            case_path = case_file.name
        for version in mul_constants.HB_VERSIONS:
            binary = os.path.join(bin_dir, SANITIZER_PREFIX + version)
            if not os.path.exists(binary):
                table[version] = None
                continue
            values = {}
            for mode, extra in (("normal", {}), ("unlimited", {"HB_SAN_UNLIMITED": "1"})):
                environment = dict(os.environ, HB_SAN_REPORT="1", **extra)
                completed = subprocess.run([binary, font_path, case_path], capture_output=True, text=True,
                                           env=environment, check=True)
                for stderr_line in completed.stderr.splitlines():
                    if stderr_line.startswith("SAN ") and "GSUB" in stderr_line:
                        tail = stderr_line.rsplit("]", 1)[-1]
                        values[mode] = {key: int(value) for key, value in
                                        (item.split("=") for item in tail.split() if "=" in item)}
                        break
            normal, unlimited = values.get("normal"), values.get("unlimited")
            table[version] = {
                "gsub_bytes": unlimited["bytes"], "budget": normal["budget"], "used": unlimited["used"],
                "percent": round(100.0 * unlimited["used"] / normal["budget"], 2),
                "subtables": unlimited["subtables"], "sane_normal": normal["sane"],
            }
        os.unlink(case_path)
        return table
    except Exception as error:
        raise RuntimeError(f"sanitizer_table({os.path.basename(font_path)}) failed: {error}") from error


def measure_width(width, arguments):
    """Measure one prototype width; return its report dict.

    Args:
        width: N.
        arguments: parsed arguments.
    """
    try:
        font_path = test_mul.font_path(width, constants.STYLE_REGULAR)
        with open(font_path.replace(".ttf", ".stats.json"), encoding="utf-8") as stats_file:
            stats = json.load(stats_file)
        widths, display_map = testlib.load_display_map(font_path.replace(".ttf", ".display.json"))
        oracle = test_mul.MulOracle(widths, constants.BOUNDARY_LOOSE)
        sample = random_sample(width, arguments.random, arguments.seed)
        ops = ops_table(font_path, width, sample)
        worst_unit = ops["2.6.4"]["worst_line"]
        report = {
            "font": {key: stats[key] for key in ("glyph_count", "lookup_count_total", "subtable_count",
                                                 "gsub_bytes", "woff2_bytes")},
            "growth": growth_table(font_path, width, sample),
            "ops": ops,
            "correct_by_version": correctness_by_version(font_path, width, sample, display_map, oracle),
            "packed_unit": worst_unit,
            "packed": packed_table(font_path, worst_unit, display_map, oracle),
            "time_us": timing_table(font_path, width),
            "sanitizer": sanitizer_table(font_path, arguments.sanitizer_bin_dir),
        }
        if arguments.abacus_dir:
            abacus_path = os.path.join(arguments.abacus_dir, ABACUS_FONT_TEMPLATE.format(width=width))
            abacus_sample = random_sample(width, arguments.random, arguments.seed, ABACUS_OPERATOR)
            report["abacus_d30"] = {
                "ops": ops_table(abacus_path, width, abacus_sample, ABACUS_OPERATOR),
                "growth": growth_table(abacus_path, width, abacus_sample, ABACUS_OPERATOR),
                "time_us": {version: {name: round(row["us"], 1) for name, row in zip(
                    corner_lines(width, ABACUS_OPERATOR),
                    run_hbops(version, abacus_path, list(corner_lines(width, ABACUS_OPERATOR).values()),
                              {mul_constants.ENV_REPEAT: str(TIMING_REPEAT)}))} for version in TIMING_VERSIONS},
                "ttf_bytes": os.path.getsize(abacus_path),
            }
        return report
    except Exception as error:
        raise RuntimeError(f"measure_width({width}) failed: {error}") from error


def print_summary(width, report):
    """Print the headline numbers of one width.

    Args:
        width: N.
        report: measure_width output.
    """
    try:
        font = report["font"]
        print(f"N={width}: glyphs {font['glyph_count']}, lookups {font['lookup_count_total']}, "
              f"subtables {font['subtable_count']}, GSUB {font['gsub_bytes']} B, WOFF2 {font['woff2_bytes']} B; "
              f"growth worst {report['growth']['worst']}x ({report['growth']['corners']})")
        for version, row in report["ops"].items():
            corners = {name: value["ops"] for name, value in row["corners"].items()}
            print(f"   {version:7s} worst {row['worst_per_char']:8.1f} ops/char = {row['worst_share_percent']:5.1f}% "
                  f"of factor; corners {corners}; correct {report['correct_by_version'][version]}")
        packed = {version: {repetitions: f"{cell['correct_copies']}/{repetitions} s{cell['status']} "
                            f"{cell['ops_share_percent']}%" for repetitions, cell in row.items()}
                  for version, row in report["packed"].items()}
        print(f"   packed {report['packed_unit']!r}: {packed}")
        print(f"   time us {report['time_us']}")
        print(f"   sanitizer {json.dumps(report['sanitizer'])}")
        if "abacus_d30" in report:
            abacus = report["abacus_d30"]
            print(f"   D30 abacus grid: growth worst {abacus['growth']['worst']}x; "
                  + "; ".join(f"{version} {row['worst_per_char']} ops/char ({row['worst_share_percent']}%)"
                              for version, row in abacus["ops"].items())
                  + f"; time {abacus['time_us']}")
    except Exception as error:
        raise RuntimeError(f"print_summary({width}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        report = {"seed": arguments.seed, "random": arguments.random, "widths": {}}
        for width_text in arguments.widths.split(","):
            width = int(width_text)
            report["widths"][width_text] = measure_width(width, arguments)
            print_summary(width, report["widths"][width_text])
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
