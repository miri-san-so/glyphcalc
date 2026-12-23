#!/usr/bin/env python3
"""Correctness test of the v2 multiplication prototype fonts against the Python oracle.

Usage:
    python3 research/artifacts/v2-mul/test_mul.py [--widths 2,4,8,12,16] [--cases 2000] [--seed S]
                                                  [--exhaustive-width 2] [--regression] [--report PATH]

For every width N (font build/GlyphCalcMul-N{N}-Regular.ttf, built by build_mul_font.py):
    random       random A x B with 1..N digits each (biased to all-nines, zeros, 10..0, N digits)
    lengths      every (|A|, |B|) pair in 1..N x 1..N, three random cases each
    edges        all-nines squares, powers of ten, zero operands, leading zeros
    overflow     |B| = N+1 .. N+3 (top rod: no result), |A| = N+1 (A tag overflow: untouched)
    multi        several expressions on one line (x with + - / and with each other), separated
                 by spaces; strict and loose boundary contexts
    exhaustive   (N = --exhaustive-width only) every pair of 1..N-digit strings, both x glyphs
    regression   (--regression) glyphcalc/tests/test_harfbuzz.py's suites (+ - / guards RT1 text
                 noise ...) re-run against the prototype font, with the oracle's x rule updated
A case passes when hb_shape_full succeeds (no abort) and the decoded text, results marked,
equals the oracle's rendering. uharfbuzz's HarfBuzz is used (the HarfBuzz version matrix is
measure_mul.py's job).
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mul_constants  # noqa: E402
import constants  # noqa: E402

sys.path.insert(0, mul_constants.GLYPHCALC_TESTS_DIR)
import testlib  # noqa: E402

DEFAULT_SEED = 20261223
DEFAULT_CASES = 2000
LENGTH_PAIR_REPEATS = 3
OVERFLOW_EXTRA_DIGITS = (1, 2, 3)
MULTI_LINES = 200
MAX_FAILURES_SHOWN = 5
REPORT_PATH = os.path.join(mul_constants.RESULTS_DIR, "test_mul.json")
SEPARATOR = " "


class MulOracle(testlib.Oracle):
    """The shipping oracle with the v2 x rule: A and B each 1..N digits (research/v2-multiply.md).

    Guard rule (as for + and -, decision D36): a x expression after '= spaces' releases the guard
    when its A fits (A carries position tags), whatever the length of B: B is position-free and
    a too-long B is only caught by the grid's top rod (no result).
    """

    def operands_ok(self, left_text, operator_char, right_text):
        """Return True if the operand lengths are allowed for this operator.

        Args:
            left_text: digits of A.
            operator_char: the operator character.
            right_text: digits of B.
        """
        try:
            if operator_char in testlib.MUL_OPERATORS:
                return 1 <= len(left_text) <= self.max_digits and 1 <= len(right_text) <= self.max_digits
            return super().operands_ok(left_text, operator_char, right_text)
        except Exception as error:
            raise RuntimeError(f"MulOracle.operands_ok failed: {error}") from error

    def starts_expression(self, text, start):
        """Return True if a valid expression's operand A starts at ``start`` (after spaces).

        Args:
            text: the whole line.
            start: index of the digit right after the spaces.
        """
        try:
            match = testlib.CANDIDATE_PATTERN.match(text, start)
            if match is not None and match.group(2) in testlib.MUL_OPERATORS:
                return len(match.group(1)) <= self.max_digits and self.right_guard_ok(text, match.end())
            return super().starts_expression(text, start)
        except Exception as error:
            raise RuntimeError(f"MulOracle.starts_expression failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--widths", default=",".join(str(width) for width in mul_constants.SWEEP_WIDTHS))
        parser.add_argument("--cases", type=int, default=DEFAULT_CASES)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--exhaustive-width", type=int, default=2)
        parser.add_argument("--regression", action="store_true")
        parser.add_argument("--style", default=constants.STYLE_REGULAR)
        parser.add_argument("--report", default=REPORT_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def font_path(width, style):
    """Return the TTF path of the prototype font of width N.

    Args:
        width: N.
        style: style name (Regular / Strict).
    """
    try:
        return os.path.join(mul_constants.BUILD_DIR,
                            mul_constants.FONT_BASENAME_TEMPLATE.format(width=width, style=style) + ".ttf")
    except Exception as error:
        raise RuntimeError(f"font_path({width}) failed: {error}") from error


def times_expression(random_source, left_length, right_length):
    """Return one random ``A x B=`` with the given operand lengths.

    Args:
        random_source: random.Random.
        left_length: digits of A.
        right_length: digits of B.
    """
    try:
        operator_char = random_source.choice(mul_constants.MUL_CHARS)
        left = testlib.random_number_text(random_source, left_length)
        right = testlib.random_number_text(random_source, right_length)
        return f"{left}{operator_char}{right}="
    except Exception as error:
        raise RuntimeError(f"times_expression failed: {error}") from error


def random_lines(random_source, width, count, prefix):
    """Return ``count`` random multiplications with 1..N-digit operands.

    Args:
        random_source: random.Random.
        width: N.
        count: number of lines.
        prefix: sentinel prefix (strict fonts need one).
    """
    try:
        return [prefix + times_expression(random_source, testlib.random_length(random_source, width),
                                          testlib.random_length(random_source, width)) for _ in range(count)]
    except Exception as error:
        raise RuntimeError(f"random_lines failed: {error}") from error


def length_pair_lines(random_source, width, prefix):
    """Return LENGTH_PAIR_REPEATS random cases for every (|A|, |B|) in 1..N x 1..N.

    Args:
        random_source: random.Random.
        width: N.
        prefix: sentinel prefix.
    """
    try:
        return [prefix + times_expression(random_source, left_length, right_length)
                for left_length in range(1, width + 1) for right_length in range(1, width + 1)
                for _ in range(LENGTH_PAIR_REPEATS)]
    except Exception as error:
        raise RuntimeError(f"length_pair_lines failed: {error}") from error


def edge_lines(width, prefix):
    """Return hand-picked corner cases for width N.

    Args:
        width: N.
        prefix: sentinel prefix.
    """
    try:
        nines = "9" * width
        lines = [f"{nines}\u00d7{nines}=", f"1\u00d7{nines}=", f"{nines}\u00d71=", "0\u00d70=", "1*1=",
                 f"{'0' * width}\u00d7{nines}=", f"1{'0' * (width - 1)}*1{'0' * (width - 1)}=",
                 f"{nines}*0=", f"0{nines[1:]}\u00d7{nines}=", "12\u00d734=", "99\u00d799="]
        for left_length in range(1, width + 1):
            lines.append(f"{'9' * left_length}\u00d7{nines}=")
            lines.append(f"{nines}\u00d7{'9' * left_length}=")
        return [prefix + line for line in lines]
    except Exception as error:
        raise RuntimeError(f"edge_lines failed: {error}") from error


def overflow_lines(random_source, width, prefix):
    """Return lines whose B (or A) is longer than N: they must show no result.

    Args:
        random_source: random.Random.
        width: N.
        prefix: sentinel prefix.
    """
    try:
        lines = []
        for extra in OVERFLOW_EXTRA_DIGITS:
            for left_length in (1, width):
                lines.append(prefix + times_expression(random_source, left_length, width + extra))
                lines.append(prefix + times_expression(random_source, width + extra, left_length))
        lines.append(prefix + "1\u00d7" + "1" + "0" * width + "=")
        return lines
    except Exception as error:
        raise RuntimeError(f"overflow_lines failed: {error}") from error


def multi_lines(random_source, width, count, prefix):
    """Return lines with several expressions (x mixed with + - /), space separated.

    Args:
        random_source: random.Random.
        width: N.
        count: number of lines.
        prefix: sentinel prefix (also used inside the line, after each space, in strict mode).
    """
    try:
        lines = []
        for _ in range(count):
            pieces = []
            for _piece in range(random_source.randint(2, 5)):
                choice = random_source.random()
                if choice < 0.6:
                    pieces.append(times_expression(random_source, testlib.random_length(random_source, width),
                                                   testlib.random_length(random_source, width)))
                else:
                    pieces.append(testlib.random_expression(random_source, width, "+-/"))
            lines.append(prefix + SEPARATOR.join(pieces))
        return lines
    except Exception as error:
        raise RuntimeError(f"multi_lines failed: {error}") from error


def exhaustive_lines(width, prefix):
    """Return every pair of 1..N-digit operand strings with both x glyphs.

    Args:
        width: N (keep it at 2: 2 x 110^2 = 24,200 lines).
        prefix: sentinel prefix.
    """
    try:
        numbers = [str(value).zfill(length) for length in range(1, width + 1) for value in range(10 ** length)]
        return [f"{prefix}{left}{operator_char}{right}=" for operator_char in mul_constants.MUL_CHARS
                for left in numbers for right in numbers]
    except Exception as error:
        raise RuntimeError(f"exhaustive_lines failed: {error}") from error


def regression_suites(width, boundary_mode, seed, cases):
    """Return test_harfbuzz.py's suites (lines only; the MulOracle decides what is expected).

    Args:
        width: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        seed: random seed.
        cases: cases per operator.
    """
    try:
        import test_harfbuzz

        arguments = argparse.Namespace(seed=seed, cases_per_operator=cases, exhaustive=False)
        widths = testlib.OperandWidths(width, constants.DEFAULT_ADDSUB_DIGITS)
        return [(f"regression-{name}", lines, expected)
                for name, lines, expected in test_harfbuzz.build_suites(arguments, widths, boundary_mode)]
    except Exception as error:
        raise RuntimeError(f"regression_suites failed: {error}") from error


def run_lines(shaper, display_map, oracle, lines, expected_lines=None):
    """Shape and check lines; return (failures, aborts).

    Args:
        shaper: testlib.HarfBuzzShaper.
        display_map: from testlib.load_display_map.
        oracle: MulOracle.
        lines: input lines.
        expected_lines: None, or hand-written expectations (unmarked) per line.
    """
    try:
        failures = []
        aborts = 0
        for index, text in enumerate(lines):
            names, clusters, succeeded = shaper.shape_full(text)
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            problem = None
            if not succeeded:
                aborts += 1
                problem = "aborted"
            elif actual != expected:
                problem = "differs from oracle"
            elif expected_lines is not None and actual.replace(testlib.RESULT_OPEN, "").replace(
                    testlib.RESULT_CLOSE, "") != expected_lines[index]:
                problem = "differs from hand-written expectation"
            if problem:
                failures.append({"input": text, "problem": problem, "expected": expected, "actual": actual,
                                 "hand_written": None if expected_lines is None else expected_lines[index]})
        return failures, aborts
    except Exception as error:
        raise RuntimeError(f"run_lines failed: {error}") from error


def test_width(width, arguments):
    """Run every suite on the font of width N; return the per-suite summary.

    Args:
        width: N.
        arguments: parsed arguments.
    """
    try:
        path = font_path(width, arguments.style)
        widths, display_map = testlib.load_display_map(path.replace(".ttf", ".display.json"))
        boundary_mode = constants.BOUNDARY_STRICT if arguments.style == constants.STYLE_STRICT else constants.BOUNDARY_LOOSE
        oracle = MulOracle(widths, boundary_mode)
        shaper = testlib.HarfBuzzShaper(path)
        random_source = testlib.make_random_source(arguments.seed + width)
        prefix = constants.CHAR_SPACE if boundary_mode == constants.BOUNDARY_STRICT else ""
        suites = [
            ("random", random_lines(random_source, width, arguments.cases, prefix), None),
            ("lengths", length_pair_lines(random_source, width, prefix), None),
            ("edges", edge_lines(width, prefix), None),
            ("overflow", overflow_lines(random_source, width, prefix), None),
            ("multi", multi_lines(random_source, width, MULTI_LINES, prefix), None),
        ]
        if width == arguments.exhaustive_width:
            suites.append(("exhaustive", exhaustive_lines(width, prefix), None))
        if arguments.regression:
            suites += regression_suites(width, boundary_mode, arguments.seed, arguments.cases // 4)
        summary = {}
        for name, lines, expected_lines in suites:
            started = time.perf_counter()
            failures, aborts = run_lines(shaper, display_map, oracle, lines, expected_lines)
            summary[name] = {"cases": len(lines), "failures": len(failures), "aborts": aborts,
                             "seconds": round(time.perf_counter() - started, 2),
                             "examples": failures[:MAX_FAILURES_SHOWN]}
            print(f"N={width:2d} {name:24s} {len(lines) - len(failures):6d}/{len(lines):6d} pass, aborts {aborts}")
            for failure in failures[:MAX_FAILURES_SHOWN]:
                print(f"      {failure['problem']}: {failure['input'][:90]!r}\n"
                      f"        expected {failure['expected'][:120]!r}\n        actual   {failure['actual'][:120]!r}")
        return summary
    except Exception as error:
        raise RuntimeError(f"test_width({width}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        report = {"seed": arguments.seed, "style": arguments.style, "widths": {}}
        total_cases = total_failures = 0
        for width_text in arguments.widths.split(","):
            summary = test_width(int(width_text), arguments)
            report["widths"][width_text] = summary
            total_cases += sum(item["cases"] for item in summary.values())
            total_failures += sum(item["failures"] for item in summary.values())
        report["total_cases"] = total_cases
        report["total_failures"] = total_failures
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"TOTAL {total_cases - total_failures}/{total_cases} pass")
        return 0 if total_failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
