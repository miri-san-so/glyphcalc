#!/usr/bin/env python3
"""Measure the tiered + / - rods against the baseline font on six HarfBuzz versions.

Usage:
    python3 research/artifacts/v3/tiers/measure_tiers.py [--fonts baseline,10,20,40] [--random 300]
                                                         [--sections time,ops,growth,packed,sanitizer,versions]
                                                         [--report PATH]

Needs the ops-instrumented shapers hbops-<version> (tiers_constants.HBOPS_BIN_DIR, built by
research/artifacts/v2-mul/hbops/build_hbops.sh) and the sanitizer-patched hbshape-<version>
drivers (tiers_constants.SANITIZER_BIN_DIR, glyphcalc/tests/hb_versions/build_harfbuzz.sh).

Sections (per font; every number lands in the JSON report):
    time       median microseconds per line: uharfbuzz in process, and hbops 14.2.1 / 15.2.0
               (HBOPS_REPEAT), for 12+30=, 20+20 / 21+21 / 40+40 / 100+100 / 169+169 digits and a
               line of 50 sums
    ops        ops of each line shaped alone with an unlimited budget (HBOPS_UNLIMITED), per
               version, as ops per character and as a share of the version's per-character budget
               factor (2.6.4: 64, nested calls only; 3.4-11: 1024; 12-15.1: 4096; 15.2: 65536); the
               worst + / - line over named corners and a random sample, and the worst line overall
    growth     output glyphs / input characters (HarfBuzz 15.2): 1+1=, 1-1=, worst short line,
               a 21-digit operand, 169-digit operands, and the worst over the sample
    packed     "1+1= " x n with the NORMAL budget on 2.6.4, 3.4.0, 15.2.0: copies showing the result
    sanitizer  GSUB sanitizer use on 2.6.4, 3.4.0, 8.0.0 (glyphcalc/tests/test_hb_versions.measure_budget)
    versions   the same 200 lines on all six versions (normal budget) decode to the oracle
"""

import argparse
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tiers_constants  # noqa: E402
import constants  # noqa: E402
import testlib  # noqa: E402
import test_tiers  # noqa: E402

sys.path.insert(0, os.path.join(tiers_constants.GLYPHCALC_TESTS_DIR, "hb_versions"))
import hb_constants  # noqa: E402
import test_hb_versions  # noqa: E402

DEFAULT_FONTS = "baseline,10,20,40"
DEFAULT_RANDOM = 300
DEFAULT_SEED = 77
ALL_SECTIONS = ("time", "ops", "growth", "packed", "sanitizer", "versions")
REPORT_PATH = os.path.join(tiers_constants.RESULTS_DIR, "measure_tiers.json")
UHARFBUZZ_REPEAT = 21
CROSS_VERSION_LINES = 200
PACKED_TIMING_COUNT = 50
SHORT_SUM = "12+30="
SPACE = " "


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--fonts", default=DEFAULT_FONTS)
        parser.add_argument("--random", type=int, default=DEFAULT_RANDOM)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--sections", default=",".join(ALL_SECTIONS))
        parser.add_argument("--report", default=REPORT_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def run_hbops(version, font_path, lines, environment=None):
    """Shape lines with hbops-<version>; return one dict per line (status, ops, budget, glyphs, us,
    names, clusters). Same protocol as research/artifacts/v2-mul/measure_mul.run_hbops.

    Args:
        version: HarfBuzz version string.
        font_path: TTF path.
        lines: input texts.
        environment: extra environment variables.
    """
    try:
        binary = os.path.join(tiers_constants.HBOPS_BIN_DIR, tiers_constants.HBOPS_PREFIX + version)
        os.makedirs(tiers_constants.SCRATCH_DIR, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8",
                                         dir=tiers_constants.SCRATCH_DIR) as case_file:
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
            if output_line.startswith(tiers_constants.VERSION_LINE_PREFIX):
                continue
            status, ops_used, budget, glyph_count, microseconds, glyph_text = output_line.split(
                tiers_constants.FIELD_SEPARATOR, 5)
            names, clusters = [], []
            for item in glyph_text.split(tiers_constants.GLYPH_SEPARATOR) if glyph_text else []:
                name, cluster = item.rsplit(tiers_constants.CLUSTER_SEPARATOR, 1)
                names.append(name)
                clusters.append(int(cluster))
            rows.append({"status": int(status), "ops": int(ops_used), "budget": int(budget),
                         "glyphs": int(glyph_count), "us": float(microseconds), "names": names, "clusters": clusters})
        if len(rows) != len(lines):
            raise RuntimeError(f"{len(rows)} outputs for {len(lines)} lines")
        return rows
    except Exception as error:
        raise RuntimeError(f"run_hbops({version}, {os.path.basename(font_path)}) failed: {error}") from error


def number_pair(length, digit_a="7", digit_b="8"):
    """Return the body ``A+B=`` of two ``length``-digit operands (digits 7 and 8: carries throughout).

    Args:
        length: digits per operand.
        digit_a: repeated digit of A.
        digit_b: repeated digit of B.
    """
    try:
        return f"{digit_a * length}+{digit_b * length}="
    except Exception as error:
        raise RuntimeError(f"number_pair({length}) failed: {error}") from error


def timing_lines():
    """Return the named lines of the time section."""
    try:
        lines = {"12+30=": SHORT_SUM}
        for length in (20, 21, 40, 100, 169):
            lines[f"{length}+{length}"] = number_pair(length)
        lines["50 sums"] = SPACE.join([SHORT_SUM] * PACKED_TIMING_COUNT)
        return lines
    except Exception as error:
        raise RuntimeError(f"timing_lines failed: {error}") from error


def corner_lines():
    """Return the named + / - corner lines of the ops and growth sections (tier boundaries of every W1)."""
    try:
        lines = {"1+1=": "1+1=", "1-1=": "1-1=", "9+9=": "9+9=", "7-9=": "7-9=", "1-9=": "1-9=",
                 "1+1=x": "1+1=x", "12+30=": SHORT_SUM}
        for tier1_digits in tiers_constants.SWEEP_TIER1_DIGITS:
            for length in (tier1_digits - 1, tier1_digits, tier1_digits + 1, tier1_digits + 2):
                lines[f"9x{length}+1"] = "9" * length + "+1="
                lines[f"1-9x{length}"] = "1-" + "9" * length + "="
                lines[f"10^{length - 1}-1"] = "1" + "0" * (length - 1) + "-1="
        lines["21digit+1"] = "1" * 21 + "+1="
        lines["169+169"] = number_pair(169, "9", "9")
        lines["1-9x169"] = "1-" + "9" * 169 + "="
        lines["170+1 (overflow)"] = "9" * 170 + "+1="
        return lines
    except Exception as error:
        raise RuntimeError(f"corner_lines failed: {error}") from error


def other_operator_lines():
    """Return named x and / lines (unchanged by the tiers; reported for the overall worst)."""
    try:
        return {"17/5=": "17/5=", "1*1=": "1\u00d71=", "512*512=": "512*512=", "9x11 digits": "9\u00d7" + "9" * 11 + "="}
    except Exception as error:
        raise RuntimeError(f"other_operator_lines failed: {error}") from error


def random_addsub_lines(count, seed):
    """Return ``count`` random + / - lines with operand lengths spread over 1..170.

    Args:
        count: number of lines.
        seed: random seed.
    """
    try:
        random_source = testlib.make_random_source(seed)
        lines = []
        for _ in range(count):
            lengths = [random_source.choice((random_source.randint(1, 45), random_source.randint(1, 170)))
                       for _operand in range(2)]
            operator_char = random_source.choice((tiers_constants.CHAR_PLUS, tiers_constants.CHAR_MINUS))
            left, right = (test_tiers.digits_text(random_source, length) for length in lengths)
            lines.append(f"{left}{operator_char}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"random_addsub_lines failed: {error}") from error


def uharfbuzz_median(shaper, text, repeat=UHARFBUZZ_REPEAT):
    """Return the median microseconds of shaping ``text`` in process (uharfbuzz).

    Args:
        shaper: testlib.HarfBuzzShaper.
        text: input line.
        repeat: number of timed runs (after one warm-up).
    """
    try:
        shaper.shape_full(text)
        samples = []
        for _ in range(repeat):
            started = time.perf_counter()
            shaper.shape_full(text)
            samples.append((time.perf_counter() - started) * 1e6)
        return round(statistics.median(samples), 1)
    except Exception as error:
        raise RuntimeError(f"uharfbuzz_median failed: {error}") from error


def time_section(font_path):
    """Return the time section of one font.

    Args:
        font_path: TTF path.
    """
    try:
        lines = timing_lines()
        shaper = testlib.HarfBuzzShaper(font_path)
        table = {"uharfbuzz " + shaper.uharfbuzz.version_string(): {name: uharfbuzz_median(shaper, text)
                                                                     for name, text in lines.items()}}
        for version in tiers_constants.TIMING_VERSIONS:
            rows = run_hbops(version, font_path, list(lines.values()),
                             {tiers_constants.ENV_REPEAT: str(tiers_constants.TIMING_REPEAT)})
            table[f"hbops {version}"] = {name: round(row["us"], 1) for name, row in zip(lines, rows)}
        return table
    except Exception as error:
        raise RuntimeError(f"time_section({os.path.basename(font_path)}) failed: {error}") from error


def ops_section(font_path, sample):
    """Return the ops section of one font: named lines and the worst per version.

    Args:
        font_path: TTF path.
        sample: random + / - lines.
    """
    try:
        corners = corner_lines()
        others = other_operator_lines()
        named = dict(corners)
        named.update(timing_lines())
        named.update(others)
        lines = list(named.values()) + sample
        addsub_count = len(lines) - len(others)
        addsub_indices = [index for index, name in enumerate(named) if name not in others]
        addsub_indices += list(range(len(named), len(lines)))
        table = {}
        for version in tiers_constants.HB_VERSIONS:
            rows = run_hbops(version, font_path, lines, {tiers_constants.ENV_UNLIMITED: "1"})
            factor = tiers_constants.BUDGET_FACTORS[version]
            shares = [100.0 * row["ops"] / (factor * len(text)) for row, text in zip(rows, lines)]
            worst_addsub = max(addsub_indices, key=lambda index: shares[index])
            worst_all = max(range(len(lines)), key=lambda index: shares[index])
            table[version] = {
                "named": {name: {"ops": row["ops"], "per_char": round(row["ops"] / len(text), 1),
                                 "share_percent": round(share, 2)}
                          for (name, text), row, share in zip(named.items(), rows, shares)},
                "worst_addsub_share_percent": round(shares[worst_addsub], 2),
                "worst_addsub_line": lines[worst_addsub][:60],
                "worst_addsub_ops": rows[worst_addsub]["ops"],
                "worst_all_share_percent": round(shares[worst_all], 2),
                "worst_all_line": lines[worst_all][:60],
                "addsub_lines": addsub_count,
            }
        return table
    except Exception as error:
        raise RuntimeError(f"ops_section({os.path.basename(font_path)}) failed: {error}") from error


def growth_section(font_path, sample):
    """Return output glyphs / input characters (HarfBuzz 15.2, unlimited budget).

    Args:
        font_path: TTF path.
        sample: random + / - lines.
    """
    try:
        named = {"1+1=": "1+1=", "1-1=": "1-1=", "1+1= (packed unit)": tiers_constants.PACKED_UNIT,
                 "21-digit operand": "1" * 21 + "+1=", "21+21": number_pair(21),
                 "169+169": number_pair(169, "9", "9"), "1-9x169": "1-" + "9" * 169 + "="}
        corners = corner_lines()
        lines = list(named.values()) + list(corners.values()) + sample
        rows = run_hbops(tiers_constants.GROWTH_VERSION, font_path, lines, {tiers_constants.ENV_UNLIMITED: "1"})
        ratios = [row["glyphs"] / len(text) for row, text in zip(rows, lines)]
        worst_index = max(range(len(lines)), key=lambda index: ratios[index])
        return {"named": {name: round(ratio, 2) for name, ratio in zip(named, ratios)},
                "worst": round(ratios[worst_index], 2), "worst_line": lines[worst_index][:60],
                "target": tiers_constants.CORETEXT_GROWTH_TARGET, "coretext_cap": tiers_constants.CORETEXT_GROWTH_CAP,
                "hb2_buffer_cap": tiers_constants.HB2_BUFFER_FACTOR}
    except Exception as error:
        raise RuntimeError(f"growth_section({os.path.basename(font_path)}) failed: {error}") from error


def packed_section(font_path, display_map, oracle):
    """Return, per version and n, how many of n packed ``1+1= `` copies show their result.

    Args:
        font_path: TTF path.
        display_map: display map.
        oracle: testlib oracle.
    """
    try:
        unit = tiers_constants.PACKED_UNIT
        lines = [unit * count for count in tiers_constants.PACKED_COUNTS]
        bare = unit.strip()
        expected_result = oracle.render(bare, mark_results=True)[len(bare):]
        table = {}
        for version in tiers_constants.PACKED_VERSIONS:
            rows = run_hbops(version, font_path, lines)
            table[version] = {}
            for count, text, row in zip(tiers_constants.PACKED_COUNTS, lines, rows):
                decoded = testlib.decode_glyphs(row["names"], row["clusters"], text, display_map, mark_results=True)
                table[version][str(count)] = {
                    "correct_copies": decoded.count(expected_result), "line_correct": decoded == oracle.render(text, mark_results=True),
                    "status": row["status"], "glyphs": row["glyphs"], "growth": round(row["glyphs"] / len(text), 2),
                    "ops_share_percent": round(100.0 * row["ops"] / row["budget"], 1)}
        return table
    except Exception as error:
        raise RuntimeError(f"packed_section({os.path.basename(font_path)}) failed: {error}") from error


def sanitizer_section(font_path):
    """Return the GSUB sanitizer use per version (test_hb_versions.measure_budget).

    Args:
        font_path: TTF path.
    """
    try:
        hb_constants.BIN_DIR = tiers_constants.SANITIZER_BIN_DIR
        os.makedirs(tiers_constants.SCRATCH_DIR, exist_ok=True)
        return {version: test_hb_versions.measure_budget(version, font_path, tiers_constants.SCRATCH_DIR)
                for version in tiers_constants.SANITIZER_VERSIONS}
    except Exception as error:
        raise RuntimeError(f"sanitizer_section({os.path.basename(font_path)}) failed: {error}") from error


def cross_version_lines(seed):
    """Return the 200 lines of the versions section (the same for every font).

    Args:
        seed: random seed.
    """
    try:
        random_source = testlib.make_random_source(seed + 1)
        lines = []
        for tier1_digits in tiers_constants.SWEEP_TIER1_DIGITS:
            for length in (tier1_digits - 1, tier1_digits, tier1_digits + 1, tier1_digits + 2):
                lines += ["9" * length + "+1=", "1-" + "9" * length + "=", "1" + "0" * (length - 1) + "-1="]
        lines += ["9" * 169 + "+" + "9" * 169 + "=", "1-" + "9" * 169 + "=", "9" * 170 + "+1="]
        lines += test_tiers.multi_lines(random_source, tiers_constants.DEFAULT_TIER1_DIGITS, 50, "")
        lines += random_addsub_lines(CROSS_VERSION_LINES, seed + 2)
        lines += list(other_operator_lines().values())
        return lines[:CROSS_VERSION_LINES]
    except Exception as error:
        raise RuntimeError(f"cross_version_lines failed: {error}") from error


def versions_section(font_path, display_map, oracle, lines):
    """Return per version how many of the lines decode to the oracle (normal budget, status ok).

    Args:
        font_path: TTF path.
        display_map: display map.
        oracle: testlib oracle.
        lines: input texts.
    """
    try:
        expected = [oracle.render(text, mark_results=True) for text in lines]
        table = {}
        for version in tiers_constants.HB_VERSIONS:
            rows = run_hbops(version, font_path, lines)
            failures = []
            correct = 0
            for text, wanted, row in zip(lines, expected, rows):
                actual = testlib.decode_glyphs(row["names"], row["clusters"], text, display_map, mark_results=True)
                if actual == wanted and row["status"] == 1:
                    correct += 1
                elif len(failures) < 3:
                    failures.append({"input": text[:80], "expected": wanted[:120], "actual": actual[:120],
                                     "status": row["status"]})
            table[version] = {"correct": correct, "cases": len(lines), "failures": failures}
        return table
    except Exception as error:
        raise RuntimeError(f"versions_section({os.path.basename(font_path)}) failed: {error}") from error


def font_stats(font_path, display_path):
    """Return the size statistics of a font (glyphs, lookups, subtables, GSUB, WOFF2).

    Args:
        font_path: TTF path.
        display_path: display-map path (the stats file sits next to it).
    """
    try:
        stats_path = display_path.replace(tiers_constants.DISPLAY_SUFFIX, tiers_constants.STATS_SUFFIX)
        with open(stats_path, encoding="utf-8") as stats_file:
            stats = json.load(stats_file)
        woff2_path = font_path.replace(tiers_constants.TTF_SUFFIX, ".woff2")
        return {"glyph_count": stats["glyph_count"], "lookup_count_total": stats["lookup_count_total"],
                "subtable_count": stats["subtable_count"], "gsub_bytes": stats["gsub_bytes"],
                "woff2_bytes": os.path.getsize(woff2_path) if os.path.exists(woff2_path) else stats.get("woff2_bytes")}
    except Exception as error:
        raise RuntimeError(f"font_stats({os.path.basename(font_path)}) failed: {error}") from error


def measure_font(label, arguments, sections, sample):
    """Measure one font; return its report.

    Args:
        label: font label (test_tiers.font_entry).
        arguments: parsed arguments.
        sections: section names to run.
        sample: random + / - lines.
    """
    try:
        font_path, display_path, style = test_tiers.font_entry(label)
        widths, display_map = testlib.load_display_map(display_path)
        oracle = testlib.build_oracle_pattern(widths, constants.BOUNDARY_LOOSE)
        report = {"font": os.path.relpath(font_path, tiers_constants.PROTOTYPE_DIR), "style": style,
                  "stats": font_stats(font_path, display_path)}
        if "time" in sections:
            report["time_us"] = time_section(font_path)
        if "ops" in sections:
            report["ops"] = ops_section(font_path, sample)
        if "growth" in sections:
            report["growth"] = growth_section(font_path, sample)
        if "packed" in sections:
            report["packed"] = packed_section(font_path, display_map, oracle)
        if "sanitizer" in sections:
            report["sanitizer"] = sanitizer_section(font_path)
        if "versions" in sections:
            report["versions"] = versions_section(font_path, display_map, oracle, cross_version_lines(arguments.seed))
        return report
    except Exception as error:
        raise RuntimeError(f"measure_font({label}) failed: {error}") from error


def print_summary(label, report):
    """Print the headline numbers of one font.

    Args:
        label: font label.
        report: measure_font output.
    """
    try:
        print(f"== {label}: {report['stats']}")
        for key in ("time_us", "growth", "sanitizer"):
            if key in report:
                print(f"   {key}: {json.dumps(report[key])[:600]}")
        if "ops" in report:
            for version, row in report["ops"].items():
                print(f"   ops {version:7s} worst +/- {row['worst_addsub_share_percent']:6.2f}% ({row['worst_addsub_line'][:30]!r}) "
                      f"worst all {row['worst_all_share_percent']:6.2f}% ({row['worst_all_line'][:30]!r})")
        if "packed" in report:
            for version, row in report["packed"].items():
                print(f"   packed {version}: " + " ".join(f"{count}:{cell['correct_copies']}" for count, cell in row.items()))
        if "versions" in report:
            print("   versions: " + " ".join(f"{version} {cell['correct']}/{cell['cases']}"
                                         for version, cell in report["versions"].items()))
    except Exception as error:
        raise RuntimeError(f"print_summary({label}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        sections = arguments.sections.split(",")
        sample = random_addsub_lines(arguments.random, arguments.seed)
        report = {"seed": arguments.seed, "random": arguments.random, "sections": sections, "fonts": {}}
        if os.path.exists(arguments.report):
            with open(arguments.report, encoding="utf-8") as report_file:
                report = json.load(report_file)
        for label in arguments.fonts.split(","):
            entry = report["fonts"].setdefault(label, {})
            entry.update(measure_font(label, arguments, sections, sample))
            print_summary(label, entry)
            os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump(report, report_file, indent=1, ensure_ascii=False)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
