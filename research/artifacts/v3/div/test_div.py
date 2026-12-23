#!/usr/bin/env python3
"""Correctness test of the v3 division prototype fonts against the Python oracle (uharfbuzz).

Usage:
    python3 research/artifacts/v3/div/test_div.py [--div-digits 2,4,8] [--cases 2000] [--seed S]
                                                  [--exhaustive] [--regression] [--style Regular|Strict]

For every K (font build/GlyphCalcDiv-K{K}-{style}.ttf):
    random       A / B with 1..N and 1..K digits (biased to nines, zeros, powers of ten)
    lengths      every (|A|, |B|) pair, three random cases each
    edges        B = 0 in every length, leading zeros, A < B, A = 0, all nines, powers of ten
    overflow     |B| = K+1 (untouched), |A| = N+1 (untouched)
    multi        several expressions per line, mixed with + - x
    exhaustive   (--exhaustive) every A of 1..3 digits with every B of 1..2 digits (both / glyphs
                 for 1..2-digit A, '/' for 3-digit A)
    regression   (--regression) glyphcalc/tests/test_harfbuzz.py's suites with the / rule updated
A case passes when hb_shape_full succeeds and the decoded text, results marked, equals the oracle.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import div_constants  # noqa: E402
import constants  # noqa: E402

sys.path.insert(0, div_constants.GLYPHCALC_TESTS_DIR)
import testlib  # noqa: E402

DEFAULT_SEED = 20261223
DEFAULT_CASES = 2000
LENGTH_PAIR_REPEATS = 3
MULTI_LINES = 200
MAX_FAILURES_SHOWN = 5
SEPARATOR = " "
DIV_CHARS = testlib.DIV_OPERATORS
REPORT_TEMPLATE = "test_div_K{divisor_digits}_{style}.json"


class DivOracle(testlib.Oracle):
    """The shipping oracle with the v3 / rule: A of 1..N digits, B of 1..K digits."""

    def __init__(self, max_digits, boundary_mode, div_digits, decomposes=True):
        """Store the policy parameters.

        Args:
            max_digits: OperandWidths (N, W).
            boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
            div_digits: K.
            decomposes: False for CoreText (see testlib.is_covered).
        """
        try:
            super().__init__(max_digits, boundary_mode, decomposes)
            self.div_digits = div_digits
        except Exception as error:
            raise RuntimeError(f"DivOracle init failed: {error}") from error

    def operands_ok(self, left_text, operator_char, right_text):
        """Return True if the operand lengths are allowed for this operator.

        Args:
            left_text: digits of A.
            operator_char: the operator character.
            right_text: digits of B.
        """
        try:
            if operator_char in DIV_CHARS:
                return 1 <= len(left_text) <= self.max_digits and 1 <= len(right_text) <= self.div_digits
            return super().operands_ok(left_text, operator_char, right_text)
        except Exception as error:
            raise RuntimeError(f"DivOracle.operands_ok failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--div-digits", default=",".join(str(value) for value in div_constants.SWEEP_DIV_DIGITS))
        parser.add_argument("--cases", type=int, default=DEFAULT_CASES)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--exhaustive", action="store_true")
        parser.add_argument("--regression", action="store_true")
        parser.add_argument("--style", default=constants.STYLE_REGULAR)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def font_path(div_digits, style):
    """Return the TTF path of the prototype font for K.

    Args:
        div_digits: K.
        style: Regular or Strict.
    """
    try:
        return os.path.join(div_constants.BUILD_DIR, div_constants.FONT_BASENAME_TEMPLATE.format(
            divisor_digits=div_digits, style=style) + ".ttf")
    except Exception as error:
        raise RuntimeError(f"font_path({div_digits}) failed: {error}") from error


def number_text(random_source, length):
    """Return a random digit string of ``length`` digits, biased towards edge patterns.

    Args:
        random_source: random.Random.
        length: digits.
    """
    try:
        pattern = random_source.random()
        if pattern < 0.1:
            return "9" * length
        if pattern < 0.15:
            return "1" + "0" * (length - 1)
        if pattern < 0.2:
            return "0" * length
        return testlib.random_number_text(random_source, length)
    except Exception as error:
        raise RuntimeError(f"number_text failed: {error}") from error


def divide_line(random_source, left_length, right_length, prefix):
    """Return one random ``A / B=`` line.

    Args:
        random_source: random.Random.
        left_length: digits of A.
        right_length: digits of B.
        prefix: sentinel prefix ('' or a space for Strict).
    """
    try:
        operator_char = random_source.choice(DIV_CHARS)
        left = number_text(random_source, left_length)
        right = number_text(random_source, right_length)
        return f"{prefix}{left}{operator_char}{right}="
    except Exception as error:
        raise RuntimeError(f"divide_line failed: {error}") from error


def random_lines(random_source, max_digits, div_digits, count, prefix):
    """Return ``count`` random divisions.

    Args:
        random_source: random.Random.
        max_digits: N.
        div_digits: K.
        count: number of lines.
        prefix: sentinel prefix.
    """
    try:
        return [divide_line(random_source, random_source.randint(1, max_digits), random_source.randint(1, div_digits),
                            prefix) for _ in range(count)]
    except Exception as error:
        raise RuntimeError(f"random_lines failed: {error}") from error


def length_pair_lines(random_source, max_digits, div_digits, prefix):
    """Return every (|A|, |B|) pair, LENGTH_PAIR_REPEATS random lines each.

    Args:
        random_source: random.Random.
        max_digits: N.
        div_digits: K.
        prefix: sentinel prefix.
    """
    try:
        return [divide_line(random_source, left_length, right_length, prefix)
                for left_length in range(1, max_digits + 1) for right_length in range(1, div_digits + 1)
                for _ in range(LENGTH_PAIR_REPEATS)]
    except Exception as error:
        raise RuntimeError(f"length_pair_lines failed: {error}") from error


def edge_lines(max_digits, div_digits, prefix):
    """Return hand-picked edge cases.

    Args:
        max_digits: N.
        div_digits: K.
        prefix: sentinel prefix.
    """
    try:
        lines = []
        for right_length in range(1, div_digits + 1):
            zero = "0" * right_length
            nines = "9" * right_length
            lines += [f"5/{zero}=", f"{'9' * max_digits}/{zero}=", f"0/{nines}=", f"{nines}/{nines}=",
                      f"{'9' * max_digits}/{nines}=", f"{'9' * max_digits}/{'0' * (right_length - 1)}1=",
                      f"1/{nines}=", f"{'1' + '0' * (max_digits - 1)}/{nines}=",
                      f"{nines[:-1]}8/{nines}=", f"{'0' * max_digits}/{nines}=",
                      f"{'1' + '0' * (max_digits - 1)}/{'1' + '0' * (right_length - 1)}="]
        lines += ["7/2=", "17/5=", "1000/37=", "1234/12=", "99/7=", "0/1=", "10/3=", "100/7=",
                  "007/03=", "12/12=", "1000000/1="]
        return [prefix + line for line in lines]
    except Exception as error:
        raise RuntimeError(f"edge_lines failed: {error}") from error


def overflow_lines(random_source, max_digits, div_digits, prefix):
    """Return lines with a too-long B (K+1, K+2 digits) or A (N+1): the oracle expects no result.

    Args:
        random_source: random.Random.
        max_digits: N.
        div_digits: K.
        prefix: sentinel prefix.
    """
    try:
        lines = []
        for _ in range(20):
            lines.append(divide_line(random_source, random_source.randint(1, max_digits), div_digits + 1, prefix))
            lines.append(divide_line(random_source, random_source.randint(1, max_digits), div_digits + 2, prefix))
            lines.append(divide_line(random_source, max_digits + 1, random_source.randint(1, div_digits), prefix))
        return lines
    except Exception as error:
        raise RuntimeError(f"overflow_lines failed: {error}") from error


def multi_lines(random_source, max_digits, div_digits, count, prefix):
    """Return lines of 2..4 expressions separated by spaces, mixing / with + - x.

    Args:
        random_source: random.Random.
        max_digits: N.
        div_digits: K.
        count: number of lines.
        prefix: sentinel prefix.
    """
    try:
        lines = []
        for _ in range(count):
            pieces = []
            for _piece in range(random_source.randint(2, 4)):
                if random_source.random() < 0.6:
                    pieces.append(divide_line(random_source, random_source.randint(1, max_digits),
                                              random_source.randint(1, div_digits), ""))
                else:
                    pieces.append(testlib.random_expression(random_source, max_digits, random_source.choice(
                        ("+", "-", "*"))))
            lines.append(prefix + SEPARATOR.join(pieces))
        return lines
    except Exception as error:
        raise RuntimeError(f"multi_lines failed: {error}") from error


def exhaustive_lines(prefix):
    """Return every A of 1..3 digits with every B of 1..2 digits (as strings, leading zeros included).

    Args:
        prefix: sentinel prefix.
    """
    try:
        lines = []
        short_numbers = [str(value) for value in range(10)] + [f"{value:02d}" for value in range(100)]
        long_numbers = [f"{value:03d}" for value in range(1000)]
        for left in short_numbers:
            for right in short_numbers:
                for operator_char in DIV_CHARS:
                    lines.append(f"{prefix}{left}{operator_char}{right}=")
        for left in long_numbers:
            for right in short_numbers:
                lines.append(f"{prefix}{left}/{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"exhaustive_lines failed: {error}") from error


def regression_suites(widths, boundary_mode, seed, cases):
    """Return test_harfbuzz.py's suites (lines only; the DivOracle decides what is expected).

    Args:
        widths: OperandWidths.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        seed: random seed.
        cases: cases per operator.
    """
    try:
        import test_harfbuzz

        arguments = argparse.Namespace(seed=seed, cases_per_operator=cases, exhaustive=False)
        suites = []
        for name, lines, expected in test_harfbuzz.build_suites(arguments, widths, boundary_mode):
            # Hand-written RT1 expectations encode the one-digit / rule; the oracle decides instead.
            suites.append((f"regression-{name}", lines, None))
        return suites
    except Exception as error:
        raise RuntimeError(f"regression_suites failed: {error}") from error


def run_lines(shaper, display_map, oracle, lines):
    """Shape and check lines; return (failures, aborts).

    Args:
        shaper: testlib.HarfBuzzShaper.
        display_map: from testlib.load_display_map.
        oracle: DivOracle.
        lines: input lines.
    """
    try:
        failures = []
        aborts = 0
        for text in lines:
            names, clusters, succeeded = shaper.shape_full(text)
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            problem = None
            if not succeeded:
                aborts += 1
                problem = "aborted"
            elif actual != expected:
                problem = "differs from oracle"
            if problem:
                failures.append({"input": text, "problem": problem, "expected": expected, "actual": actual})
        return failures, aborts
    except Exception as error:
        raise RuntimeError(f"run_lines failed: {error}") from error


def test_font(div_digits, arguments):
    """Run every suite on the font for K; return the per-suite summary.

    Args:
        div_digits: K.
        arguments: parsed arguments.
    """
    try:
        path = font_path(div_digits, arguments.style)
        widths, display_map = testlib.load_display_map(path.replace(".ttf", ".display.json"))
        boundary_mode = constants.BOUNDARY_STRICT if arguments.style == constants.STYLE_STRICT else constants.BOUNDARY_LOOSE
        oracle = DivOracle(widths, boundary_mode, div_digits)
        shaper = testlib.HarfBuzzShaper(path)
        random_source = testlib.make_random_source(arguments.seed + div_digits)
        prefix = constants.CHAR_SPACE if boundary_mode == constants.BOUNDARY_STRICT else ""
        max_digits = int(widths)
        suites = [
            ("random", random_lines(random_source, max_digits, div_digits, arguments.cases, prefix)),
            ("lengths", length_pair_lines(random_source, max_digits, div_digits, prefix)),
            ("edges", edge_lines(max_digits, div_digits, prefix)),
            ("overflow", overflow_lines(random_source, max_digits, div_digits, prefix)),
            ("multi", multi_lines(random_source, max_digits, div_digits, MULTI_LINES, prefix)),
        ]
        if arguments.exhaustive:
            suites.append(("exhaustive", exhaustive_lines(prefix)))
        if arguments.regression:
            suites += [(name, lines) for name, lines, _expected in
                       regression_suites(widths, boundary_mode, arguments.seed, arguments.cases // 4)]
        summary = {}
        for name, lines in suites:
            started = time.perf_counter()
            failures, aborts = run_lines(shaper, display_map, oracle, lines)
            summary[name] = {"cases": len(lines), "failures": len(failures), "aborts": aborts,
                             "seconds": round(time.perf_counter() - started, 2),
                             "examples": failures[:MAX_FAILURES_SHOWN]}
            print(f"K={div_digits} {name:28s} {len(lines) - len(failures):7d}/{len(lines):7d} pass, aborts {aborts}",
                  flush=True)
            for failure in failures[:MAX_FAILURES_SHOWN]:
                print(f"      {failure['problem']}: {failure['input'][:90]!r}\n"
                      f"        expected {failure['expected'][:120]!r}\n        actual   {failure['actual'][:120]!r}")
        return summary
    except Exception as error:
        raise RuntimeError(f"test_font(K={div_digits}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        os.makedirs(div_constants.RESULTS_DIR, exist_ok=True)
        any_failed = False
        for div_digits in [int(value) for value in arguments.div_digits.split(",")]:
            summary = test_font(div_digits, arguments)
            any_failed = any_failed or any(entry["failures"] or entry["aborts"] for entry in summary.values())
            report = os.path.join(div_constants.RESULTS_DIR, REPORT_TEMPLATE.format(
                divisor_digits=div_digits, style=arguments.style))
            with open(report, "w", encoding="utf-8") as report_file:
                json.dump({"div_digits": div_digits, "style": arguments.style, "seed": arguments.seed,
                           "suites": summary}, report_file, indent=1, ensure_ascii=False)
        return 1 if any_failed else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
