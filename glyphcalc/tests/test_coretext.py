#!/usr/bin/env python3
"""Run GlyphCalc cases through Apple CoreText and compare with the oracle and with HarfBuzz.

Usage: python3 tests/test_coretext.py [--font PATH] [--cases-per-operator K] [--seed S] [--report PATH]

Compiles tests/coretext/ctbatch.swift (once, into build/), shapes every line in one CoreText
process, decodes the glyphs to text and checks:
  * the decoded text equals the Python oracle;
  * the glyph-name sequence equals HarfBuzz's for lines that contain only GlyphCalc characters.
Exits with status 1 on any failure.
"""

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402
import test_harfbuzz  # noqa: E402

SWIFT_SOURCE = os.path.join(constants.TESTS_DIR, "coretext", "ctbatch.swift")
SWIFT_BINARY = os.path.join(constants.BUILD_DIR, "ctbatch")
SCRATCH_TEXT_FILE = "/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder/ct_cases.txt"
MAX_FAILURES_SHOWN = 8


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", default=constants.TTF_PATH)
        parser.add_argument("--display", default=constants.DISPLAY_MAP_PATH)
        parser.add_argument("--cases-per-operator", type=int, default=250)
        parser.add_argument("--seed", type=int, default=777)
        parser.add_argument("--report", default=os.path.join(constants.REPORTS_DIR, "coretext.json"))
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def ensure_binary():
    """Compile the Swift CoreText batch shaper if it is missing or older than its source."""
    try:
        if os.path.exists(SWIFT_BINARY) and os.path.getmtime(SWIFT_BINARY) >= os.path.getmtime(SWIFT_SOURCE):
            return SWIFT_BINARY
        os.makedirs(os.path.dirname(SWIFT_BINARY), exist_ok=True)
        subprocess.run([constants.SWIFT_COMPILER, "-O", SWIFT_SOURCE, "-o", SWIFT_BINARY], check=True)
        return SWIFT_BINARY
    except Exception as error:
        raise RuntimeError(f"ensure_binary failed: {error}") from error


def shape_with_coretext(font_path, lines):
    """Shape all lines in one ctbatch process; return (names, clusters) per line.

    Args:
        font_path: path of the TTF.
        lines: list of input lines.
    """
    try:
        os.makedirs(os.path.dirname(SCRATCH_TEXT_FILE), exist_ok=True)
        with open(SCRATCH_TEXT_FILE, "w", encoding="utf-8") as text_file:
            text_file.write("\n".join(lines) + "\n")
        completed = subprocess.run([ensure_binary(), font_path, SCRATCH_TEXT_FILE],
                                   capture_output=True, text=True, check=True)
        results = []
        for output_line in completed.stdout.strip("\n").split("\n"):
            names, clusters = [], []
            for item in output_line.strip()[1:-1].split("|"):
                glyph_name, _, cluster_text = item.rpartition("=")
                names.append(glyph_name)
                clusters.append(int(cluster_text))
            results.append((names, clusters))
        if len(results) != len(lines):
            raise RuntimeError(f"ctbatch returned {len(results)} lines for {len(lines)} inputs")
        return results
    except Exception as error:
        raise RuntimeError(f"shape_with_coretext failed: {error}") from error


def build_lines(max_digits, count, seed):
    """Return the CoreText case list: random per operator, edge, multi-expression and text lines.

    Args:
        max_digits: N.
        count: random cases per operator.
        seed: random seed.
    """
    try:
        random_source = testlib.make_random_source(seed)
        lines = []
        for operator_chars in ("+", testlib.SUBTRACTION_CHARS, testlib.MUL_OPERATORS, testlib.DIV_OPERATORS):
            lines += [testlib.random_expression(random_source, max_digits, operator_chars) for _ in range(count)]
        lines += test_harfbuzz.edge_case_lines(max_digits)
        lines += test_harfbuzz.multi_expression_lines(random_source, max_digits, count // 2)
        lines += test_harfbuzz.text_context_lines(random_source, max_digits, count // 2)
        lines += test_harfbuzz.noise_lines(random_source, count)
        return [line for line in lines if "\t" not in line]
    except Exception as error:
        raise RuntimeError(f"build_lines failed: {error}") from error


def main(argv=None):
    """Run the CoreText comparison and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        max_digits, display_map = testlib.load_display_map(arguments.display)
        pattern = testlib.build_oracle_pattern(max_digits)
        lines = build_lines(max_digits, arguments.cases_per_operator, arguments.seed)
        coretext_results = shape_with_coretext(arguments.font, lines)
        harfbuzz_shaper = testlib.HarfBuzzShaper(arguments.font)
        font_characters = set(chr(codepoint) for codepoint in constants.CMAP_ENTRIES)
        oracle_failures = []
        identical_count = 0
        comparable_count = 0
        engine_mismatches = []
        for text, (names, clusters) in zip(lines, coretext_results):
            actual = testlib.decode_glyphs(names, clusters, text, display_map)
            expected = testlib.expected_rendering(text, pattern)
            if actual != expected:
                oracle_failures.append({"input": text, "expected": expected, "actual": actual})
            if set(text) <= font_characters:
                comparable_count += 1
                harfbuzz_names, _ = harfbuzz_shaper.shape(text)
                if harfbuzz_names == names:
                    identical_count += 1
                else:
                    engine_mismatches.append(text)
        report = {
            "font": arguments.font, "cases": len(lines), "passed": len(lines) - len(oracle_failures),
            "oracle_failures": oracle_failures[:50],
            "glyph_streams_compared_with_harfbuzz": comparable_count,
            "glyph_streams_identical": identical_count, "engine_mismatches": engine_mismatches[:50],
        }
        print(f"[CoreText] oracle {report['passed']}/{len(lines)}; glyph streams identical to HarfBuzz "
              f"{identical_count}/{comparable_count}")
        for failure in oracle_failures[:MAX_FAILURES_SHOWN]:
            print(f"    FAIL {failure['input']!r}\n      expected {failure['expected']!r}\n      actual   {failure['actual']!r}")
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return 0 if not oracle_failures and identical_count == comparable_count else 1
    except Exception as error:
        raise RuntimeError(f"test_coretext main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
