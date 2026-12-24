#!/usr/bin/env python3
"""GlyphCalc across six HarfBuzz versions: GSUB sanitizer budget and shaping correctness.

Usage:
    python3 tests/test_hb_versions.py [FONT.ttf ...] [--versions 2.6.4,3.4.0,...] [--cases K] [--seed S]
                                      [--report PATH]

Default fonts: fonts/GlyphCalc-Regular.ttf and fonts/GlyphCalc-Strict.ttf. The display map of each font
is build/<font basename>.display.json.

Prerequisite (once, about a minute, needs network and clang++ or g++):
    tests/hb_versions/build_harfbuzz.sh

That script downloads HarfBuzz 2.6.4, 3.4.0, 8.0.0, 11.0.0, 14.2.1 and 15.2.0, patches the GSUB sanitizer to
report its budget use (RT2's patch), and builds tests/hb_versions/build/bin/hbshape-<version>. A version that is
not built is reported as SKIPPED (loudly) and does not fail the run.

For every built version and every font:
    budget        used / budget of the GSUB sanitizer on that version's own formula (>= 2.8: 64 x table bytes,
                  shared subtables charged per reference; <= 2.7: 8 x table bytes, one op per check), measured
                  with an unlimited budget so that a dropped table still reports its true cost. Asserted
                  below 25 percent on every version (the worst version is reported). The subtable counter
                  (cap 16384, versions that have one) is held to the same limit.
    correctness   a few thousand lines (random sums for every operator, maximum-length operands, operand-length
                  corners, edge cases, RT1 regressions with hand-written expectations, multi-expression lines,
                  space-guard fuzz, text context, noise), shaped as Latin/default script, decoded like
                  test_harfbuzz.py and compared with the testlib oracle. A shaping abort (hb_shape_full false)
                  is a failure.
    packed        lines made of K repetitions of short units ("1+1= ", "7-9= ", "6x7= ", "12+30= 7-9= ", 40-digit and
                  maximum-length sums, text mixed with sums, "1x1= ", "512*512= ", the v2 syntax units
                  "1.5+2.25= ", "-3+5= ", "1-2+3-4= " and a 4-operand decimal chain (D-SYNTAX); K = 1 ... 400; plus the
                  multiplication grid's 12-15.1 ops peak unit and the full N x N grid, K <= 47, D43). Every line must be fully correct on
                  EVERY version (on 2.6.4 the nested-lookup op budget is 64 x input length, so this guards the
                  per-sum cost). Independently each line is classified correct / no_result / partial / WRONG
                  (test_abort_safety.classify); any WRONG on any version fails hard. Counts go in the report.
                  Exception (D38 platform limit): on HarfBuzz 2.x a line whose output exceeds the 2.x buffer
                  cap max(32 x length, 8192) glyphs may be fully blank (fail-closed); it is reported under
                  blank_over_hb2_buffer_cap. One-digit + - units grow about 39x, so ~43 or more of them
                  per line can hit the cap.
    arabic        a separate check: the same expressions as an LTR run with script=Arab, lang=ar (what a browser
                  hands the font after Arabic text), plus hb_constants.ARABIC_REVERSED_LINES (expressions typed
                  backwards, e.g. ` =99+21 `). KNOWN DIFFERENCE (RT2, D41): HarfBuzz <= 2.7 reverses
                  Arabic-script LTR runs, so the forward expressions do not match and nothing computes, while
                  the backwards-typed lines reach the font in forward order. Regular computes those: on <= 2.7
                  a WRONG outcome is tolerated on those lines only (at most len(ARABIC_REVERSED_LINES)); any
                  WRONG on another line fails. Strict never computes in these runs (D41), 0 WRONG on every
                  line. On >= 2.8 any mismatch fails (the rlig-only invariant, decision D25).

The JSON report goes to tests/reports/hb-versions.json. Exit status 1 if any check fails.
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import time

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS_DIR)
sys.path.insert(0, os.path.join(TESTS_DIR, "hb_versions"))

import rt1_cases  # noqa: E402
import rt4_cases  # noqa: E402
import rt5_cases  # noqa: E402
import test_abort_safety  # noqa: E402
import test_harfbuzz  # noqa: E402
import testlib  # noqa: E402
import testpool  # noqa: E402
from testlib import constants  # noqa: E402

import hb_constants  # noqa: E402  (tests/hb_versions/hb_constants.py)

sys.setrecursionlimit(hb_constants.PACKED_RECURSION_LIMIT)  # classify() recurses once per expression

DEFAULT_STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT)
DEFAULT_CASES = 500
DEFAULT_SEED = 20261223
ARABIC_SAMPLE_PER_OPERATOR = 12
SAN_VALUE_PATTERN = re.compile(r"(\w+)=(-?\d+)")
STYLE_BOUNDARY = {
    constants.STYLE_REGULAR: constants.BOUNDARY_LOOSE,
    constants.STYLE_STRICT: constants.BOUNDARY_STRICT,
    constants.STYLE_LCD: constants.BOUNDARY_LOOSE,
}
MAX_FAILURES_KEPT = 25
MAX_FAILURES_SHOWN = 4
BUILD_HINT = "run tests/hb_versions/build_harfbuzz.sh"



class NoResultOracle:
    """Oracle stand-in for Strict in right-to-left-script runs (D41): the text is left as typed."""

    def render(self, text, mark_results=False):
        """Return the text unchanged (no result anywhere).

        Args:
            text: input line.
            mark_results: ignored (there is no result to mark).
        """
        try:
            return text
        except Exception as error:
            raise RuntimeError(f"NoResultOracle.render failed: {error}") from error


NO_RESULT_ORACLE = NoResultOracle()

def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("fonts", nargs="*", help="font TTF paths (default: GlyphCalc-Regular and -Strict)")
        parser.add_argument("--versions", default=",".join(hb_constants.HB_VERSIONS))
        parser.add_argument("--cases", type=int, default=DEFAULT_CASES, help="random cases per operator family")
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--report", default=os.path.join(constants.REPORTS_DIR, hb_constants.REPORT_NAME))
        testpool.add_jobs_argument(parser)
        arguments = parser.parse_args(argv)
        if not arguments.fonts:
            arguments.fonts = [constants.font_paths(style)["ttf"] for style in DEFAULT_STYLES]
        arguments.versions = [version for version in arguments.versions.split(",") if version]
        return arguments
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def style_of_font(font_path):
    """Return the style name (Regular, Strict, LCD) from a font file name; Regular when unknown.

    Args:
        font_path: path of the TTF.
    """
    try:
        stem = os.path.splitext(os.path.basename(font_path))[0]
        for style in STYLE_BOUNDARY:
            if stem == constants.font_basename(style):
                return style
        return constants.STYLE_STRICT if "strict" in stem.lower() else constants.STYLE_REGULAR
    except Exception as error:
        raise RuntimeError(f"style_of_font({font_path}) failed: {error}") from error


def display_map_path(font_path):
    """Return the display-map path that belongs to a font (build/<basename>.display.json).

    A display map next to the font (a build with --output-dir, e.g. a v3 prototype) wins.

    Args:
        font_path: path of the TTF.
    """
    try:
        basename = os.path.splitext(os.path.basename(font_path))[0]
        sibling = os.path.join(os.path.dirname(os.path.abspath(font_path)), basename + ".display.json")
        if os.path.exists(sibling):
            return sibling
        return os.path.join(constants.BUILD_DIR, basename + ".display.json")
    except Exception as error:
        raise RuntimeError(f"display_map_path({font_path}) failed: {error}") from error


def binary_path(version):
    """Return the path of the built driver of one HarfBuzz version.

    Args:
        version: version string such as 14.2.1.
    """
    try:
        return os.path.join(hb_constants.BIN_DIR, hb_constants.BINARY_PREFIX + version)
    except Exception as error:
        raise RuntimeError(f"binary_path({version}) failed: {error}") from error


def parse_version(version):
    """Return (major, minor) of a version string.

    Args:
        version: string such as 2.6.4.
    """
    try:
        parts = version.split(".")
        return int(parts[0]), int(parts[1])
    except Exception as error:
        raise RuntimeError(f"parse_version({version}) failed: {error}") from error


def uses_old_budget(version):
    """Return True for HarfBuzz <= 2.7 (8x byte budget, one op per check, no subtable cap).

    Args:
        version: version string.
    """
    try:
        return parse_version(version) <= hb_constants.OLD_BUDGET_LAST_VERSION
    except Exception as error:
        raise RuntimeError(f"uses_old_budget({version}) failed: {error}") from error


def budget_formula(version):
    """Return the human-readable sanitizer budget formula of a version.

    Args:
        version: version string.
    """
    try:
        if uses_old_budget(version):
            return f"max({hb_constants.OLD_BUDGET_FACTOR} x bytes, {hb_constants.MIN_BUDGET}); 1 op per check"
        return (f"clamp({hb_constants.NEW_BUDGET_FACTOR} x bytes, {hb_constants.MIN_BUDGET}, "
                f"{hb_constants.MAX_BUDGET}); ops = bytes checked")
    except Exception as error:
        raise RuntimeError(f"budget_formula({version}) failed: {error}") from error


def write_cases_file(path, lines):
    """Write cases as space-separated hexadecimal code points, one case per line.

    Args:
        path: output path.
        lines: list of texts.
    """
    try:
        with open(path, "w", encoding="ascii") as cases_file:
            for text in lines:
                cases_file.write(hb_constants.HEX_JOIN.join(f"{ord(character):x}" for character in text) + "\n")
    except Exception as error:
        raise RuntimeError(f"write_cases_file failed: {error}") from error


DRIVER_FONTS = {}


def driver_font(font_path, scratch_dir):
    """Return (path the driver shapes, glyph-ID map or None): a v3.1 font with shared post names is shaped from a
    nameless copy (testlib.nameless_font_copy), so the driver prints glyph IDs; one copy per font and process.

    Args:
        font_path: font TTF.
        scratch_dir: scratch directory.
    """
    try:
        key = os.path.abspath(font_path)
        if key not in DRIVER_FONTS:
            target = os.path.join(scratch_dir, f"nameless-{os.getpid()}-{os.path.basename(font_path)}")
            DRIVER_FONTS[key] = testlib.nameless_font_copy(font_path, target)
        return DRIVER_FONTS[key]
    except Exception as error:
        raise RuntimeError(f"driver_font({font_path}) failed: {error}") from error


def run_driver(version, font_path, lines, scratch_dir, script=None, language=None, environment=None):
    """Shape lines with one version's driver; return (reported version, [(ok flag, names, clusters)], stderr).

    Args:
        version: HarfBuzz version to run.
        font_path: font TTF.
        lines: texts to shape.
        scratch_dir: directory for the cases file.
        script: optional ISO 15924 tag (forces LTR).
        language: optional language tag.
        environment: extra environment variables.
    """
    try:
        cases_path = os.path.join(scratch_dir, f"cases-{version}-{os.getpid()}.txt")
        write_cases_file(cases_path, lines)
        shaped_font, id_names = driver_font(font_path, scratch_dir)
        command = [binary_path(version), shaped_font, cases_path]
        if script:
            command.append(script)
            if language:
                command.append(language)
        completed = subprocess.run(command, capture_output=True, text=True, check=False,
                                   env=dict(os.environ, **(environment or {})), encoding="utf-8")
        if completed.returncode != 0:
            raise RuntimeError(f"driver exited {completed.returncode}: {completed.stderr[-300:]}")
        output_lines = completed.stdout.split("\n")
        if not output_lines[0].startswith(hb_constants.VERSION_PREFIX):
            raise RuntimeError(f"no version line in driver output: {output_lines[0][:80]!r}")
        reported = output_lines[0][len(hb_constants.VERSION_PREFIX):]
        shaped = []
        for output_line in output_lines[1:1 + len(lines)]:
            status, _, glyph_text = output_line.partition("\t")
            names, clusters = [], []
            for item in glyph_text.split(hb_constants.GLYPH_SEPARATOR) if glyph_text else []:
                glyph_name, _, cluster_text = item.rpartition(hb_constants.CLUSTER_SEPARATOR)
                names.append(constants.resolve_glyph_name(glyph_name, id_names))
                clusters.append(int(cluster_text))
            shaped.append((status == hb_constants.STATUS_OK, names, clusters))
        if len(shaped) != len(lines):
            raise RuntimeError(f"driver returned {len(shaped)} results for {len(lines)} cases")
        return reported, shaped, completed.stderr
    except Exception as error:
        raise RuntimeError(f"run_driver({version}, {os.path.basename(font_path)}) failed: {error}") from error


def parse_sanitizer_line(stderr_text):
    """Return the dict of the first GSUB sanitizer report line (bytes, budget, used, subtables, sane).

    Args:
        stderr_text: driver stderr with HB_SAN_REPORT=1.
    """
    try:
        for stderr_line in stderr_text.splitlines():
            if stderr_line.startswith(hb_constants.SAN_PREFIX) and hb_constants.SAN_GSUB_MARKER in stderr_line:
                tail = stderr_line.rsplit("]", 1)[-1]
                return {key: int(value) for key, value in SAN_VALUE_PATTERN.findall(tail)}
        return None
    except Exception as error:
        raise RuntimeError(f"parse_sanitizer_line failed: {error}") from error


def measure_budget(version, font_path, scratch_dir):
    """Measure the GSUB sanitizer budget use of one font on one version.

    Two runs: the normal one gives the budget and the pass/fail flag; the unlimited one gives the
    true cost even when the table would have been dropped.

    Args:
        version: HarfBuzz version.
        font_path: font TTF.
        scratch_dir: scratch directory.
    """
    try:
        probe = [hb_constants.SAN_PROBE_TEXT]
        _, _, normal_stderr = run_driver(version, font_path, probe, scratch_dir,
                                         environment={hb_constants.ENV_SAN_REPORT: "1"})
        _, _, unlimited_stderr = run_driver(version, font_path, probe, scratch_dir,
                                            environment={hb_constants.ENV_SAN_REPORT: "1",
                                                         hb_constants.ENV_SAN_UNLIMITED: "1"})
        normal = parse_sanitizer_line(normal_stderr)
        unlimited = parse_sanitizer_line(unlimited_stderr)
        if normal is None or unlimited is None:
            return {"error": "no GSUB sanitizer report (is the font missing a GSUB table?)", "percent": None}
        budget = normal["budget"]
        percent = 100.0 * unlimited["used"] / budget
        subtables = unlimited.get("subtables", -1)
        subtable_percent = None
        if subtables >= 0 and not uses_old_budget(version):
            subtable_percent = 100.0 * subtables / constants.HB_SANITIZE_MAX_SUBTABLES
        return {"gsub_bytes": normal["bytes"], "budget": budget, "used": unlimited["used"],
                "percent": round(percent, 3), "subtables": subtables,
                "subtable_percent": None if subtable_percent is None else round(subtable_percent, 3),
                "gsub_accepted": bool(normal["sane"]), "formula": budget_formula(version)}
    except Exception as error:
        raise RuntimeError(f"measure_budget({version}) failed: {error}") from error


def length_corner_lines(random_source, max_digits, prefix):
    """Return expressions for operand-length corners (1, 2, 3, half, N-1, N) and every operator character.

    Args:
        random_source: random.Random.
        max_digits: N.
        prefix: strict sentinel or nothing.
    """
    try:
        lengths = sorted({1, 2, 3, max(1, max_digits // 2), max(1, max_digits - 1), max_digits})
        lines = []
        for operator_char in testlib.ALL_OPERATOR_CHARS:
            for left_length in lengths:
                # x takes B of 1..N digits (the grid, D43); / takes one digit (1..K in the v3 prototype).
                div_digits = getattr(max_digits, "divisor", 1)
                right_lengths = sorted({1, min(2, div_digits), div_digits}) \
                    if operator_char in testlib.DIV_OPERATORS else lengths
                for right_length in right_lengths:
                    for left_text, right_text in (
                            ("9" * left_length, "9" * right_length),
                            (testlib.random_number_text(random_source, left_length),
                             testlib.random_number_text(random_source, right_length))):
                        lines.append(f"{prefix}{left_text}{operator_char}{right_text}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"length_corner_lines failed: {error}") from error


def build_suites(cases, seed, max_digits, boundary_mode):
    """Return the ordered list of (suite name, lines, hand-written expectation list or None).

    Args:
        cases: random cases per operator family.
        seed: random seed.
        max_digits: N read from the font's display map.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        random_source = testlib.make_random_source(seed)
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)

        def random_suite(operator_chars):
            """Return ``cases`` random expressions over the given operator characters."""
            try:
                return [prefix + testlib.random_expression(random_source, max_digits, operator_chars)
                        for _ in range(cases)]
            except Exception as inner_error:
                raise RuntimeError(f"random_suite failed: {inner_error}") from inner_error

        mode = rt1_cases.STRICT if boundary_mode == constants.BOUNDARY_STRICT else rt1_cases.LOOSE
        rt1_lines = [case[0] for case in rt1_cases.RT1_CASES]
        rt1_expected = [rt1_cases.expected_line(case, mode) for case in rt1_cases.RT1_CASES]
        rt4_lines, rt4_expected = rt4_cases.rt4_lines_and_expected(mode)
        rt5_lines, rt5_expected = rt5_cases.rt5_lines_and_expected(mode)
        suites = [
            ("add", random_suite("+"), None),
            ("sub", random_suite(testlib.SUBTRACTION_CHARS), None),
            ("mul", random_suite(testlib.MUL_OPERATORS), None),
            ("div", random_suite(testlib.DIV_OPERATORS), None),
            ("length-corners", length_corner_lines(random_source, max_digits, prefix), None),
            ("maxlen", test_harfbuzz.max_length_lines(max_digits, prefix), None),
            ("edge", test_harfbuzz.edge_case_lines(max_digits), None),
            ("rt1", rt1_lines, rt1_expected),
            ("rt4", rt4_lines, rt4_expected),
            ("rt5", rt5_lines, rt5_expected),
        ]
        if boundary_mode == constants.BOUNDARY_STRICT:
            split_lines = rt1_cases.strict_split_lines()
            suites.append(("strict-splits", split_lines, list(split_lines)))
        suites += [
            ("multi", test_harfbuzz.multi_expression_lines(random_source, max_digits, max(1, cases // 3), prefix), None),
            ("guard", test_harfbuzz.space_guard_lines(random_source, max_digits, cases, prefix), None),
            ("text", test_harfbuzz.text_context_lines(random_source, max_digits, max(1, cases // 3)), None),
            ("noise", test_harfbuzz.noise_lines(random_source, cases), None),
        ]
        return suites
    except Exception as error:
        raise RuntimeError(f"build_suites failed: {error}") from error


def arabic_lines(seed, max_digits, boundary_mode):
    """Return expressions as they reach the font after Arabic text: a space, the expression, optionally a space.

    Args:
        seed: random seed.
        max_digits: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT (unused for the leading space, which is valid in both).
    """
    try:
        random_source = testlib.make_random_source(seed + 7)
        lines = []
        for operator_char in testlib.ALL_OPERATOR_CHARS:
            for _ in range(ARABIC_SAMPLE_PER_OPERATOR):
                expression = testlib.random_expression(random_source, max_digits, operator_char)
                lines.append(" " + expression)
                lines.append(" " + expression + " ")
        lines += [" 129+871=", " 12\u00d79=", " 17/5=", " 3-5=", " 100-1="]
        return lines
    except Exception as error:
        raise RuntimeError(f"arabic_lines failed: {error}") from error


def packed_lines(random_source, max_digits):
    """Return the packed-line family: K repetitions of short units, long sums and mixed text/sum units.

    Every line starts with a space, which is a valid start in both Regular and Strict. Lines are capped at
    PACKED_MAX_CHARS characters, so units with long operands get fewer repetitions.

    Args:
        random_source: random.Random.
        max_digits: N read from the font's display map.
    """
    try:
        long_digits = min(hb_constants.PACKED_LONG_DIGITS, max_digits)
        units = list(hb_constants.PACKED_UNITS) + list(hb_constants.PACKED_MIXED_UNITS)
        for operator_char in ("+", "-"):
            for digits in (long_digits, max_digits):
                left_text = testlib.random_number_text(random_source, digits)
                right_text = testlib.random_number_text(random_source, digits)
                units.append(f"{left_text}{operator_char}{right_text}= ")
        lines = []
        for unit in units:
            for repetitions in hb_constants.PACKED_REPETITIONS:
                if repetitions * len(unit) > hb_constants.PACKED_MAX_CHARS and repetitions > 1:
                    continue
                lines.append(" " + unit * repetitions)
        # Multiplication grid units (D43): the 12-15.1 ops peak and the full N x N grid.
        peak_digits = max(1, min(max_digits, hb_constants.PACKED_GRID_PEAK_GLYPHS // (max_digits + 1)))
        grid_units = [f"9\u00d7{testlib.random_number_text(random_source, peak_digits)}= ",
                      f"{'9' * max_digits}\u00d7{'9' * max_digits}= "]
        for unit in grid_units:
            for repetitions in hb_constants.PACKED_REPETITIONS:
                if repetitions <= hb_constants.PACKED_GRID_MAX_REPETITIONS:
                    lines.append(" " + unit * repetitions)
        return lines
    except Exception as error:
        raise RuntimeError(f"packed_lines failed: {error}") from error


def trim_failure(failure):
    """Return a copy of a failure dict with long strings cut (packed lines can be tens of thousands of characters).

    Args:
        failure: dict from check_lines.
    """
    try:
        limit = hb_constants.PACKED_TRIM_CHARS
        return {key: (value[:limit] if isinstance(value, str) else value) for key, value in failure.items()}
    except Exception as error:
        raise RuntimeError(f"trim_failure failed: {error}") from error


def split_buffer_cap_blanks(version, font_path, failures, outcome_by_text):
    """Return (real failures, fully blank lines over the HarfBuzz 2.x output cap).

    On HarfBuzz 2.x a line whose output (measured with HarfBuzz 15) exceeds max(32 x input length, 8192)
    glyphs overflows the buffer; the whole line then shows no result (fail-closed, D38). Such a line is
    reported separately; on every other version, and for any partial or WRONG line, nothing is excused.

    Args:
        version: HarfBuzz version of the run.
        font_path: font TTF.
        failures: failure dicts from check_lines.
        outcome_by_text: input line -> test_abort_safety outcome.
    """
    try:
        if parse_version(version) > hb_constants.HB2_BUFFER_LAST_VERSION or not failures:
            return failures, []
        shaper = testlib.HarfBuzzShaper(font_path)
        real, over_cap = [], []
        for failure in failures:
            text = failure["input"]
            cap = max(hb_constants.HB2_MAX_LEN_FACTOR * len(text), hb_constants.HB2_MAX_LEN_MIN)
            blank = outcome_by_text.get(text) == test_abort_safety.OUTCOME_NO_RESULT
            if blank and len(shaper.shape(text)[0]) > cap:
                over_cap.append(dict(failure, output_glyphs_hb15=len(shaper.shape(text)[0]), hb2_cap=cap))
            else:
                real.append(failure)
        return real, over_cap
    except Exception as error:
        raise RuntimeError(f"split_buffer_cap_blanks({version}) failed: {error}") from error


def run_packed_suite(version, font_path, scratch_dir, random_source, max_digits, display_map, oracle):
    """Shape the packed family; return (suite dict for entry['suites'], outcome dict, problems list).

    Args:
        version: HarfBuzz version.
        font_path: font TTF.
        scratch_dir: scratch directory.
        random_source: random.Random.
        max_digits: N.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle.
    """
    try:
        lines = packed_lines(random_source, max_digits)
        _, shaped, _ = run_driver(version, font_path, lines, scratch_dir)
        failures, aborts = check_lines(shaped, lines, None, display_map, oracle)
        outcomes = dict.fromkeys(test_abort_safety.OUTCOMES, 0)
        wrong_examples = []
        outcome_by_text = {}
        for index, text in enumerate(lines):
            _, names, clusters = shaped[index]
            decoded = test_abort_safety.visible_text(
                testlib.decode_glyphs(names, clusters, text, display_map), False)
            outcome = test_abort_safety.classify(decoded, text, oracle)
            outcomes[outcome] += 1
            outcome_by_text[text] = outcome
            if outcome == test_abort_safety.OUTCOME_WRONG and len(wrong_examples) < MAX_FAILURES_KEPT:
                wrong_examples.append({"input": text[:hb_constants.PACKED_TRIM_CHARS],
                                       "actual": decoded[:hb_constants.PACKED_TRIM_CHARS]})
        failures, over_cap = split_buffer_cap_blanks(version, font_path, failures, outcome_by_text)
        suite = {"cases": len(lines), "passed": len(lines) - len(failures) - len(over_cap), "aborts": aborts,
                 "failures": [trim_failure(failure) for failure in failures[:MAX_FAILURES_KEPT]],
                 "blank_over_hb2_buffer_cap": [trim_failure(failure) for failure in over_cap[:MAX_FAILURES_KEPT]],
                 "blank_over_hb2_buffer_cap_count": len(over_cap),
                 "outcomes": outcomes, "wrong_examples": wrong_examples}
        problems = []
        if failures:
            problems.append(f"{len(failures)} of {len(lines)} packed lines not fully correct "
                            f"(outcomes {outcomes})")
        if outcomes[test_abort_safety.OUTCOME_WRONG]:
            problems.append(f"{outcomes[test_abort_safety.OUTCOME_WRONG]} packed lines show a WRONG result "
                            "(fail-closed violated)")
        return suite, outcomes, problems
    except Exception as error:
        raise RuntimeError(f"run_packed_suite({version}) failed: {error}") from error


def check_lines(shaped, lines, expected_lines, display_map, oracle):
    """Compare shaped output with the oracle (and hand-written expectations); return (failures, aborts).

    Args:
        shaped: [(ok flag, names, clusters)] per line.
        lines: the input lines.
        expected_lines: hand-written renderings or None.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle.
    """
    try:
        failures = []
        aborts = 0
        for index, text in enumerate(lines):
            succeeded, names, clusters = shaped[index]
            if not succeeded:
                aborts += 1
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            problem = None
            if not succeeded:
                problem = "hb_shape_full aborted"
            elif actual != expected:
                problem = "differs from oracle"
            elif expected_lines is not None and test_harfbuzz.strip_marks(actual) != expected_lines[index]:
                problem = "differs from hand-written expectation"
            if problem:
                failures.append({"input": text, "problem": problem, "expected": expected, "actual": actual})
        return failures, aborts
    except Exception as error:
        raise RuntimeError(f"check_lines failed: {error}") from error


def arabic_note(known_difference, strict_font, reversed_count):
    """Return the report note of the Arabic-script check: exactly what is required and what is tolerated.

    Args:
        known_difference: True on HarfBuzz <= 2.7 (Arabic-script LTR runs reversed, RT2).
        strict_font: True for the Strict font.
        reversed_count: len(hb_constants.ARABIC_REVERSED_LINES).
    """
    try:
        if not known_difference:
            return "must be 0 mismatches and 0 WRONG on >= 2.8 (rlig-only invariant, D25)"
        if strict_font:
            return ("KNOWN DIFFERENCE (RT2): HarfBuzz <= 2.7 reverses Arabic-script LTR runs. Strict computes in no "
                    "right-to-left-script run (D41): 0 WRONG and no result required on every line, the "
                    f"{reversed_count} backwards-typed lines included")
        return ("KNOWN DIFFERENCE (RT2): HarfBuzz <= 2.7 reverses Arabic-script LTR runs, so the forward expressions "
                f"show no result; the {reversed_count} backwards-typed lines (ARABIC_REVERSED_LINES) reach the font "
                f"in forward order and compute (D41's documented exception): up to {reversed_count} WRONG tolerated, "
                "on those lines only (reversed_wrong_known_limit); a WRONG on any other line fails")
    except Exception as error:
        raise RuntimeError(f"arabic_note failed: {error}") from error


def test_one(version, font_path, arguments, scratch_dir):
    """Run the budget, correctness and Arabic checks of one font on one built version.

    Args:
        version: HarfBuzz version.
        font_path: font TTF.
        arguments: parsed arguments.
        scratch_dir: scratch directory.
    """
    try:
        style = style_of_font(font_path)
        boundary_mode = STYLE_BOUNDARY[style]
        max_digits, display_map = testlib.load_display_map(display_map_path(font_path))
        oracle = testlib.build_oracle_pattern(max_digits, boundary_mode)
        entry = {"version": version, "font": font_path, "style": style, "max_digits": max_digits,
                 "status": hb_constants.RESULT_PASS, "problems": []}
        started = time.perf_counter()

        entry["budget"] = measure_budget(version, font_path, scratch_dir)
        percent = entry["budget"].get("percent")
        if percent is None:
            entry["problems"].append(entry["budget"]["error"])
        else:
            if percent >= hb_constants.BUDGET_LIMIT_PERCENT:
                entry["problems"].append(f"sanitizer budget {percent:.1f}% >= {hb_constants.BUDGET_LIMIT_PERCENT}%")
            subtable_percent = entry["budget"].get("subtable_percent")
            if subtable_percent is not None and subtable_percent >= hb_constants.BUDGET_LIMIT_PERCENT:
                entry["problems"].append(f"subtable counter {subtable_percent:.1f}% of the cap")
            if not entry["budget"]["gsub_accepted"]:
                entry["problems"].append("GSUB sanitizer rejected the table (it would be dropped)")

        suites = build_suites(arguments.cases, arguments.seed, max_digits, boundary_mode)
        entry["suites"] = {}
        total_cases = total_failures = total_aborts = 0
        reported_version = version
        for suite_name, lines, expected_lines in suites:
            reported_version, shaped, _ = run_driver(version, font_path, lines, scratch_dir)
            failures, aborts = check_lines(shaped, lines, expected_lines, display_map, oracle)
            entry["suites"][suite_name] = {"cases": len(lines), "passed": len(lines) - len(failures),
                                           "aborts": aborts, "failures": failures[:MAX_FAILURES_KEPT]}
            total_cases += len(lines)
            total_failures += len(failures)
            total_aborts += aborts
        entry["reported_harfbuzz_version"] = reported_version
        if not reported_version.startswith(version):
            entry["problems"].append(f"driver reports HarfBuzz {reported_version}, expected {version}")
        entry["correctness"] = {"cases": total_cases, "passed": total_cases - total_failures,
                                "failures": total_failures, "aborts": total_aborts}
        if total_failures:
            entry["problems"].append(f"{total_failures} of {total_cases} lines differ from the oracle")

        packed_suite, packed_outcomes, packed_problems = run_packed_suite(
            version, font_path, scratch_dir, testlib.make_random_source(arguments.seed + 11), max_digits,
            display_map, oracle)
        entry["suites"][hb_constants.PACKED_SUITE] = packed_suite
        entry["packed"] = {"cases": packed_suite["cases"], "passed": packed_suite["passed"],
                           "aborts": packed_suite["aborts"], "outcomes": packed_outcomes,
                           "blank_over_hb2_buffer_cap": packed_suite["blank_over_hb2_buffer_cap_count"]}
        entry["problems"] += packed_problems

        arabic = arabic_lines(arguments.seed, max_digits, boundary_mode)
        reversed_count = len(hb_constants.ARABIC_REVERSED_LINES)
        arabic += list(hb_constants.ARABIC_REVERSED_LINES)
        _, shaped, _ = run_driver(version, font_path, arabic, scratch_dir, script=hb_constants.ARABIC_SCRIPT,
                                  language=hb_constants.ARABIC_LANGUAGE)
        strict_font = boundary_mode == testlib.constants.BOUNDARY_STRICT
        # Strict never computes in right-to-left-script runs (D41): the expectation is the typed text.
        arabic_expected = list(arabic) if strict_font else None
        arabic_failures, arabic_aborts = check_lines(shaped, arabic, arabic_expected, display_map,
                                                     NO_RESULT_ORACLE if strict_font else oracle)
        known_difference = uses_old_budget(version)
        # Safety holds on EVERY version (residual from RT2 closed, D41): HarfBuzz <= 2.7 hands the font
        # an Arabic-script LTR run reversed, so expressions do not match and nothing computes, but no
        # expression may ever show digits that are not its result.
        arabic_outcomes = dict.fromkeys(test_abort_safety.OUTCOMES, 0)
        reversed_wrong = 0
        for index, text in enumerate(arabic):
            _, names, clusters = shaped[index]
            decoded = test_abort_safety.visible_text(
                testlib.decode_glyphs(names, clusters, text, display_map), False)
            outcome = test_abort_safety.classify(decoded, text, oracle)
            arabic_outcomes[outcome] += 1
            if outcome == test_abort_safety.OUTCOME_WRONG and index >= len(arabic) - reversed_count:
                reversed_wrong += 1
        # The one documented exception (D41): Regular on HarfBuzz <= 2.7 computes backwards-typed
        # expressions in right-to-left-script runs. Everything else must show no WRONG result.
        tolerated = reversed_wrong if (known_difference and not strict_font) else 0
        if arabic_outcomes[test_abort_safety.OUTCOME_WRONG] - tolerated:
            entry["problems"].append(f"{arabic_outcomes[test_abort_safety.OUTCOME_WRONG] - tolerated} "
                                     "Arabic-script LTR lines show a WRONG result")
        if strict_font and (arabic_failures or arabic_aborts):
            entry["problems"].append(f"Strict computed in {len(arabic_failures)} Arabic-script runs (D41: must not)")
        entry["arabic_ltr"] = {"cases": len(arabic), "mismatches": len(arabic_failures), "aborts": arabic_aborts,
                               "outcomes": arabic_outcomes, "reversed_lines": reversed_count,
                               "reversed_wrong_known_limit": tolerated,
                               "expected_difference": known_difference,
                               "note": arabic_note(known_difference, strict_font, reversed_count),
                               "examples": arabic_failures[:3]}
        if not known_difference and not strict_font and (arabic_failures or arabic_aborts):
            entry["problems"].append(f"{len(arabic_failures)} Arabic-script LTR mismatches on a version "
                                     "that must handle them")
        entry["seconds"] = round(time.perf_counter() - started, 2)
        if entry["problems"]:
            entry["status"] = hb_constants.RESULT_FAIL
        return entry
    except Exception as error:
        return {"version": version, "font": font_path, "status": hb_constants.RESULT_FAIL,
                "problems": [f"test error: {error}"]}


def summary_line(entry):
    """Return the one-line console summary of one version/font entry.

    Args:
        entry: result dict of test_one.
    """
    try:
        label = f"[hb {entry['version']:>7s} {os.path.basename(entry['font'])}]"
        if entry["status"] == hb_constants.RESULT_SKIPPED:
            return f"{label} SKIPPED: {entry['reason']}"
        budget = entry.get("budget") or {}
        percent = budget.get("percent")
        budget_text = "budget n/a" if percent is None else (
            f"budget {percent:5.2f}% ({budget['used']}/{budget['budget']} ops, GSUB {budget['gsub_bytes']} B)")
        correctness = entry.get("correctness")
        correct_text = "" if correctness is None else (
            f"  correct {correctness['passed']}/{correctness['cases']} aborts {correctness['aborts']}")
        packed = entry.get("packed")
        packed_text = "" if packed is None else (
            f"  packed {packed['passed']}/{packed['cases']}"
            + (f" (+{packed['blank_over_hb2_buffer_cap']} blank over the 2.x buffer cap)"
               if packed.get("blank_over_hb2_buffer_cap") else "") + " " + "/".join(
                f"{name}={count}" for name, count in packed["outcomes"].items()))
        correct_text += packed_text
        arabic = entry.get("arabic_ltr")
        arabic_text = "" if arabic is None else (
            f"  arabic-ltr mismatches {arabic['mismatches']}/{arabic['cases']}"
            f"{' (known difference <= 2.7)' if arabic['expected_difference'] else ''}")
        detail = "" if not entry["problems"] else "  <- " + "; ".join(entry["problems"])
        return f"{label} {budget_text}{correct_text}{arabic_text}  {entry['status']}{detail}"
    except Exception as error:
        raise RuntimeError(f"summary_line failed: {error}") from error


def _test_one_task(task):
    """Run test_one in a worker (one font on one HarfBuzz version).

    Args:
        task: (version, font path, parsed arguments, scratch directory).
    """
    try:
        version, font_path, arguments, scratch_dir = task
        return test_one(version, font_path, arguments, scratch_dir)
    except Exception as error:
        raise RuntimeError(f"_test_one_task failed: {error}") from error


def run_entries_sharded(arguments, built_versions, scratch_dir, jobs):
    """Return {(font path, version): test_one entry} for every built version and font, run by ``jobs`` workers.

    Every entry is independent (its own driver processes; case files are named by version and pid), so
    the entries are exactly those of the sequential loop, which then prints and reports them in order.

    Args:
        arguments: parsed arguments.
        built_versions: versions whose driver binary exists.
        scratch_dir: scratch directory.
        jobs: worker count.
    """
    try:
        tasks = [(version, font_path, arguments, scratch_dir) for font_path in arguments.fonts
                 for version in arguments.versions if version in built_versions]
        entries = testpool.map_ordered(_test_one_task, tasks, jobs)
        return {(font_path, version): entry for (version, font_path, _arguments, _scratch), entry in zip(tasks, entries)}
    except Exception as error:
        raise RuntimeError(f"run_entries_sharded failed: {error}") from error


def main(argv=None):
    """Run the matrix, write the JSON report, print a summary; return the process exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        started = time.perf_counter()
        entries = []
        built_versions = [version for version in arguments.versions if os.access(binary_path(version), os.X_OK)]
        for version in arguments.versions:
            if version not in built_versions:
                print(f"!!!!!! HarfBuzz {version} NOT BUILT - SKIPPED ({BUILD_HINT}) !!!!!!")
        with tempfile.TemporaryDirectory(prefix="hb-versions-") as scratch_dir:
            jobs = testpool.resolve_jobs(arguments.jobs)
            precomputed = run_entries_sharded(arguments, built_versions, scratch_dir, jobs) if jobs > 1 else {}
            for font_path in arguments.fonts:
                for version in arguments.versions:
                    if version not in built_versions:
                        entry = {"version": version, "font": font_path, "status": hb_constants.RESULT_SKIPPED,
                                 "reason": f"binary {binary_path(version)} missing; {BUILD_HINT}", "problems": []}
                    else:
                        entry = precomputed[(font_path, version)] if precomputed \
                            else test_one(version, font_path, arguments, scratch_dir)
                    entries.append(entry)
                    print(summary_line(entry), flush=True)
                    for suite_name, suite in (entry.get("suites") or {}).items():
                        for failure in suite["failures"][:MAX_FAILURES_SHOWN]:
                            print(f"    FAIL {suite_name} ({failure['problem']}) {failure['input'][:70]!r}\n"
                                  f"      expected {failure['expected'][:90]!r}\n"
                                  f"      actual   {failure['actual'][:90]!r}")
        ran = [entry for entry in entries if entry["status"] != hb_constants.RESULT_SKIPPED]
        failed = [entry for entry in ran if entry["status"] == hb_constants.RESULT_FAIL]
        skipped = [entry for entry in entries if entry["status"] == hb_constants.RESULT_SKIPPED]
        worst = {}
        for entry in ran:
            percent = (entry.get("budget") or {}).get("percent")
            if percent is not None and percent > worst.get(entry["font"], (-1, ""))[0]:
                worst[entry["font"]] = (percent, entry["version"])
        for font_path, (percent, version) in worst.items():
            print(f"worst sanitizer budget for {os.path.basename(font_path)}: {percent:.2f}% on HarfBuzz {version} "
                  f"(limit {hb_constants.BUDGET_LIMIT_PERCENT}%)")
        if not ran:
            verdict = f"{hb_constants.RESULT_SKIPPED} (no HarfBuzz version is built; {BUILD_HINT})"
        elif failed:
            verdict = hb_constants.RESULT_FAIL
        else:
            verdict = hb_constants.RESULT_PASS
        report = {"fonts": arguments.fonts, "versions_requested": arguments.versions,
                  "versions_built": built_versions, "seed": arguments.seed, "cases_per_family": arguments.cases,
                  "limit_percent": hb_constants.BUDGET_LIMIT_PERCENT,
                  "worst_budget": {font_path: {"percent": percent, "version": version}
                                   for font_path, (percent, version) in worst.items()},
                  "entries": entries, "verdict": verdict,
                  "seconds": round(time.perf_counter() - started, 2)}
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"hb-versions: {len(ran) - len(failed)}/{len(ran)} version-font runs passed, "
              f"{len(skipped)} SKIPPED, {report['seconds']} s -> {arguments.report}")
        print(verdict)
        return 1 if failed else 0
    except Exception as error:
        print(f"{hb_constants.RESULT_FAIL}: test_hb_versions error: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
