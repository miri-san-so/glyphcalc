#!/usr/bin/env python3
"""Differential test of GlyphCalc against Python arithmetic, shaped with HarfBuzz.

Usage:
    python3 tests/test_harfbuzz.py [--font PATH] [--display PATH] [--cases-per-operator K] [--seed S]
                                   [--exhaustive] [--report PATH]

Shapes every case in-process with uharfbuzz (HarfBuzz 15) and a sample with the hb-shape CLI
(HarfBuzz 14.2.1), decodes the glyphs to text and compares with the oracle in testlib.py.
Exits with status 1 if anything fails.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

CLI_SAMPLE_SIZE = 2500
SCRATCH_TEXT_FILE = "/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder/hb_cli_cases.txt"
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
        parser.add_argument("--cases-per-operator", type=int, default=3000)
        parser.add_argument("--seed", type=int, default=20261223)
        parser.add_argument("--exhaustive", action="store_true",
                            help="also run every operand pair of 1-2 digits (+,-) and 1-3 digits (x,/)")
        parser.add_argument("--report", default=os.path.join(constants.REPORTS_DIR, "harfbuzz.json"))
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def edge_case_lines(max_digits):
    """Return hand-written boundary and malformed inputs (research/06 section 8, research/07 section 3).

    Args:
        max_digits: N.
    """
    try:
        longest = "9" * max_digits
        too_long = "9" * (max_digits + 1)
        ones = "1" * max_digits
        power = "1" + "0" * (max_digits - 1)
        return [
            # research/07 edge list (adapted)
            "129+871=", "1+2=3", "-5+3=", "1.5+2=", "1+2+3=", "1,5+2=", "+5=", "5+=", "=", "12=", "1+2==",
            "1-2=34", "3=4+5=", "1+2=0", "\u22125+3=", "3-5=", "100-1=", "5-5=", "007+005=", "10-20=",
            f"{longest}+1=", f"1-{longest}=", f"{too_long}+1=", f"1+{too_long}=", f"{longest}+{longest}=",
            f"0{'0' * (max_digits - 1)}-{longest}=", f"{power}-1=", f"{too_long}-1=", f"1-{too_long}=",
            # research/06 edge list (adapted)
            "12/34=", "8/2=4", "1.5/2=", "/3=", "7/=", "7/3", "-7/3=", "0/5=", "0000/3=", "3/7=", "9/1=",
            f"{longest}/7=", f"{too_long}/7=", "8/2= 9/3=", "8/2=9/3=", "5/0=", "0/0=", f"{longest}/0=",
            "1*23=", "12*=", "*3=", "1*3", "0*0=", "5*0=", "0*9=", f"{longest}*9=", f"{too_long}*9=",
            f"{longest}*1=", "2*3+4=", "1+2*3=", "1*2*3=", "5*3=5*3=", "1/2+3=", "1=2+3=", "=1+2=",
            "1 +2=", "1+ 2=", "1+2 =", "x12+3=", "x12*3=", "1+2=x", "1+1= 2*2= 3+3= 4*4=", "x1+1=x2*2=x",
            f"0{longest}+1=", f"{longest}+0{longest}=",
            # signs, unicode operators, separators
            "7\u22129=", "6\u00d77=", "84\u00f74=", "85\u00f74=", "9\u00f70=", "1\u22121=", "0\u22120=",
            "2\u00d7\u00d73=", "8\u00f7\u00f72=", "1+-2=", "1--2=", "1-\u22122=", "5*-3=", "-5*3=",
            "\u00d75=", "5\u00d7=", "12\u00d734=", "12\u00f734=",
            f"{ones}+{ones}=", f"{ones}-{longest}=", f"{longest}-{ones}=", f"{power}-{longest}=",
            f"{longest}-{power}=", f"{power}*0=", f"{power}/9=",
            "1.0+1=", "1+1.0=", "1,000+1=", "a1+1=", "r1+1=", "E1+1=", "1+1=r", "1+1=E",
            "1+1=\u00a0", "\u00a01+1=", "1+1=,", "1+1=.", "1+1=+", "1+1=-", "1+1==2",
            "(1+1=)", "[2*3=]", "$5+5=", "#9-10=", "@1/1=", "%7\u00d78=",
        ]
    except Exception as error:
        raise RuntimeError(f"edge_case_lines failed: {error}") from error


def multi_expression_lines(random_source, max_digits, count):
    """Return lines with 2-4 expressions separated by a space, letter, NBSP or punctuation.

    Args:
        random_source: random.Random.
        max_digits: N.
        count: number of lines.
    """
    try:
        all_operators = testlib.ADD_SUB_OPERATORS + testlib.MUL_OPERATORS + testlib.DIV_OPERATORS
        separators = [" ", " ", "x", "\u00a0", ";", " and ", "  ", "\t"]
        lines = []
        for _ in range(count):
            expressions = [testlib.random_expression(random_source, max_digits, all_operators)
                           for _ in range(random_source.randint(2, 4))]
            line = expressions[0]
            for expression in expressions[1:]:
                line += random_source.choice(separators) + expression
            lines.append(line)
        return lines
    except Exception as error:
        raise RuntimeError(f"multi_expression_lines failed: {error}") from error


def text_context_lines(random_source, max_digits, count):
    """Return expressions surrounded by ordinary words.

    Args:
        random_source: random.Random.
        max_digits: N.
        count: number of lines.
    """
    try:
        all_operators = testlib.ADD_SUB_OPERATORS + testlib.MUL_OPERATORS + testlib.DIV_OPERATORS
        prefixes = ["total ", "The answer to ", "(", "price: $", "x", "Q: ", "\u00a0", "r", "E", ""]
        suffixes = [" ok", " is it?", ")", " dollars", "!", " \u2014 done", "", "?", "abc"]
        lines = []
        for _ in range(count):
            expression = testlib.random_expression(random_source, max_digits, all_operators)
            lines.append(random_source.choice(prefixes) + expression + random_source.choice(suffixes))
        return lines
    except Exception as error:
        raise RuntimeError(f"text_context_lines failed: {error}") from error


def noise_lines(random_source, count):
    """Return random strings over the calculator alphabet (mostly malformed input).

    Args:
        random_source: random.Random.
        count: number of lines.
    """
    try:
        alphabet = "0123456789" * 3 + "+-\u2212*\u00d7/\u00f7" + "====" + ".,  rEx"
        lines = []
        for _ in range(count):
            noise = "".join(random_source.choice(alphabet) for _ in range(random_source.randint(1, 30)))
            lines.append(noise)
        return lines
    except Exception as error:
        raise RuntimeError(f"noise_lines failed: {error}") from error


def exhaustive_lines():
    """Return every +/- pair of 1-2 digit operand strings and every x,/ case with 1-3 digit A."""
    try:
        short_operands = [str(value) for value in range(10)] + [f"{value:02d}" for value in range(100)]
        lines = []
        for operator_char in ("+", "-"):
            for left in short_operands:
                for right in short_operands:
                    lines.append(f"{left}{operator_char}{right}=")
        long_operands = short_operands + [f"{value:03d}" for value in range(1000)]
        for operator_char in ("*", "/"):
            for left in long_operands:
                for digit in testlib.DIGITS:
                    lines.append(f"{left}{operator_char}{digit}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"exhaustive_lines failed: {error}") from error


def build_suites(arguments, max_digits):
    """Return the ordered list of (suite name, lines).

    Args:
        arguments: parsed arguments.
        max_digits: N.
    """
    try:
        random_source = testlib.make_random_source(arguments.seed)
        count = arguments.cases_per_operator
        suites = [
            ("add", [testlib.random_expression(random_source, max_digits, "+") for _ in range(count)]),
            ("sub", [testlib.random_expression(random_source, max_digits, testlib.SUBTRACTION_CHARS)
                     for _ in range(count)]),
            ("mul", [testlib.random_expression(random_source, max_digits, testlib.MUL_OPERATORS)
                     for _ in range(count)]),
            ("div", [testlib.random_expression(random_source, max_digits, testlib.DIV_OPERATORS)
                     for _ in range(count)]),
            ("edge", edge_case_lines(max_digits)),
            ("multi", multi_expression_lines(random_source, max_digits, count // 3)),
            ("text", text_context_lines(random_source, max_digits, count // 3)),
            ("noise", noise_lines(random_source, count)),
        ]
        if arguments.exhaustive:
            suites.append(("exhaustive", exhaustive_lines()))
        return suites
    except Exception as error:
        raise RuntimeError(f"build_suites failed: {error}") from error


def run_feature_variants(shaper, display_map, pattern):
    """Check that the calculator survives turning off calt, or calt + rlig (lookups are in all three).

    Args:
        shaper: HarfBuzzShaper.
        display_map: glyph name -> displayed text.
        pattern: oracle pattern.
    """
    try:
        variants = {
            "calt off": {"calt": False},
            "calt+rlig off": {"calt": False, "rlig": False},
            "calt+rclt off": {"calt": False, "rclt": False},
        }
        failures = []
        for label, features in variants.items():
            for text in ("129+871=", "3-5=", "12\u00d79=", "17/5="):
                names, clusters = shaper.shape(text, features)
                actual = testlib.decode_glyphs(names, clusters, text, display_map)
                expected = testlib.expected_rendering(text, pattern)
                if actual != expected:
                    failures.append({"variant": label, "input": text, "expected": expected, "actual": actual})
        names, clusters = shaper.shape("129+871=", {"calt": False, "rlig": False, "rclt": False})
        all_off_untouched = testlib.decode_glyphs(names, clusters, "129+871=", display_map) == "129+871="
        return {"cases": 12, "failures": failures, "all_three_off_leaves_text_untouched": all_off_untouched}
    except Exception as error:
        raise RuntimeError(f"run_feature_variants failed: {error}") from error


def measure_timing(shaper, max_digits):
    """Return the median shaping time (microseconds) of a maximum-length expression per operator.

    Args:
        shaper: HarfBuzzShaper.
        max_digits: N.
    """
    try:
        longest = "9" * max_digits
        samples = {
            "add": f"{longest}+{longest}=", "sub": f"1-{longest}=", "mul": f"{longest}*9=", "div": f"{longest}/7=",
            "short_add": "12+30=",
        }
        timings = {}
        for label, text in samples.items():
            durations = []
            for _ in range(200):
                started = time.perf_counter()
                shaper.shape(text)
                durations.append(time.perf_counter() - started)
            durations.sort()
            timings[label] = round(durations[len(durations) // 2] * 1e6, 1)
        return timings
    except Exception as error:
        raise RuntimeError(f"measure_timing failed: {error}") from error


def main(argv=None):
    """Run every suite and write the JSON report; return the process exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        max_digits, display_map = testlib.load_display_map(arguments.display)
        pattern = testlib.build_oracle_pattern(max_digits)
        shaper = testlib.HarfBuzzShaper(arguments.font)
        suites = build_suites(arguments, max_digits)
        report = {"font": arguments.font, "max_digits": max_digits, "seed": arguments.seed,
                  "harfbuzz_in_process": shaper.uharfbuzz.version_string(), "suites": {}}
        total_cases = 0
        total_failures = 0
        started = time.perf_counter()
        for suite_name, lines in suites:
            failures = []
            for text in lines:
                names, clusters = shaper.shape(text)
                actual = testlib.decode_glyphs(names, clusters, text, display_map)
                expected = testlib.expected_rendering(text, pattern)
                if actual != expected:
                    failures.append({"input": text, "expected": expected, "actual": actual})
            report["suites"][suite_name] = {"cases": len(lines), "passed": len(lines) - len(failures),
                                            "failures": failures[:50]}
            total_cases += len(lines)
            total_failures += len(failures)
            print(f"[hb {report['harfbuzz_in_process']}] {suite_name:10s} {len(lines) - len(failures):6d}/{len(lines):<6d}")
            for failure in failures[:MAX_FAILURES_SHOWN]:
                print(f"    FAIL {failure['input']!r}\n      expected {failure['expected']!r}\n      actual   {failure['actual']!r}")
        report["seconds_in_process"] = round(time.perf_counter() - started, 2)

        # Cross-check a sample with the hb-shape CLI (a different HarfBuzz version).
        sample_source = testlib.make_random_source(arguments.seed + 1)
        all_lines = [text for _, lines in suites for text in lines if "\n" not in text and "\t" not in text]
        cli_lines = sample_source.sample(all_lines, min(CLI_SAMPLE_SIZE, len(all_lines)))
        os.makedirs(os.path.dirname(SCRATCH_TEXT_FILE), exist_ok=True)
        cli_results = testlib.shape_with_cli(arguments.font, cli_lines, SCRATCH_TEXT_FILE)
        cli_failures = []
        for text, (names, clusters) in zip(cli_lines, cli_results):
            actual = testlib.decode_glyphs(names, clusters, text, display_map)
            expected = testlib.expected_rendering(text, pattern)
            if actual != expected:
                cli_failures.append({"input": text, "expected": expected, "actual": actual})
        report["hb_shape_cli"] = {"cases": len(cli_lines), "passed": len(cli_lines) - len(cli_failures),
                                  "failures": cli_failures[:50]}
        print(f"[hb-shape CLI] sample   {len(cli_lines) - len(cli_failures):6d}/{len(cli_lines):<6d}")
        total_failures += len(cli_failures)

        report["feature_variants"] = run_feature_variants(shaper, display_map, pattern)
        total_failures += len(report["feature_variants"]["failures"])
        print(f"[features] variants {12 - len(report['feature_variants']['failures'])}/12, "
              f"all three off leaves text untouched: {report['feature_variants']['all_three_off_leaves_text_untouched']}")
        report["median_shaping_microseconds"] = measure_timing(shaper, max_digits)
        print(f"[timing] median microseconds per line: {report['median_shaping_microseconds']}")
        report["total_cases"] = total_cases + len(cli_lines) + 12
        report["total_failures"] = total_failures
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"TOTAL {report['total_cases'] - total_failures}/{report['total_cases']} passed -> {arguments.report}")
        return 0 if total_failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"test_harfbuzz main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
