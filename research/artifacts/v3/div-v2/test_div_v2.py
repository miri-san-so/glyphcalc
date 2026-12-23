#!/usr/bin/env python3
"""Correctness of the v3 multi-digit division prototype on the v2.1 engine (research/v3-div-v2.md).

Usage:
    python3 research/artifacts/v3/div-v2/test_div_v2.py --font F.ttf --display F.display.json
                                                        [--style Regular|Strict] [--cases 3000]
                                                        [--seed S] [--suites random,lengths,...]
                                                        [--report PATH]

The font is built with `glyphcalc/src/build_font.py --div-digits K --output-dir DIR`; its display map
names K, and testlib.Oracle (A of 1..N digits, B of 1..K digits; a one-digit B shows the v2.1 exact
decimal, a longer B display option (c): the exact decimal when the expansion ends or repeats within 8
fraction digits, else 8 digits truncated and the cut marker `…`; ss02: the remainder form) decides what
every line must show. uharfbuzz (HarfBuzz 15).

Property check (independent of the Oracle's number theory): every single-division line `A/B=` with
|B| = 2..K that is not under ss02 also has its shown result checked by exact rational arithmetic and a
long-division simulation: a result with the marker shows the true first 8 digits truncated and the
expansion has neither ended nor repeated within 8 digits; a result without the marker equals A/B
exactly (Fraction of the shown digits, the barred suffix read as the repetend), its bar is over the
shortest repetend after the shortest pre-period, and it never shows the marker when the expansion
ends or repeats within 8 digits.

Suites:
    random       A / B, |A| in 1..N and |B| in 1..K (biased to nines, zeros, powers of ten)
    lengths      every (|A|, |B|) pair, three random cases each
    edges        B = 0 in every length, leading zeros, A < B, A = 0, all nines, powers of ten
    overflow     |B| = K+1, K+2 and |A| = N+1: no result
    multi        2..4 expressions per line, divisions mixed with + - x
    every-b      every B of 2..K digits up to 9999 values (all of them for K <= 4) behind a random
                 20-digit A, and behind A = B-1, B and B+1 (remainder B-1, 0, 1)
    exhaustive   every A of 1..3 digits with every B of 1..2 digits as typed (leading zeros included;
                 both division signs for |A| <= 2)
    context      divisions with guards around them (written answers, prose equality, signs, spaces)
    ss02         the multi-digit lines of the suites above with ss02 on (the remainder form)
A line passes when hb_shape_full succeeds, the decoded text, results marked, equals the oracle, and
(single grid divisions) the property check holds.
"""

import argparse
import fractions
import json
import os
import re
import sys
import time

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR))))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

DEFAULT_SEED = 20261224
DEFAULT_CASES = 3000
LENGTH_PAIR_REPEATS = 3
MULTI_LINES = 300
MAX_FAILURES_SHOWN = 6
EVERY_B_LIMIT = 9999
SEPARATOR = " "
DIV_CHARS = testlib.DIV_OPERATORS
ALL_SUITES = ("random", "lengths", "edges", "overflow", "multi", "every-b", "exhaustive", "context", "ss02")
REMAINDER_FEATURES = {constants.REMAINDER_FORM_FEATURE_TAG: True}
SINGLE_DIVISION = re.compile(r"^ ?([0-9]+)([/\u00f7])([0-9]+)=$")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", required=True)
        parser.add_argument("--display", required=True)
        parser.add_argument("--style", default=constants.STYLE_REGULAR,
                            choices=(constants.STYLE_REGULAR, constants.STYLE_STRICT))
        parser.add_argument("--cases", type=int, default=DEFAULT_CASES)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--suites", default=",".join(ALL_SUITES))
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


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
        return f"{prefix}{number_text(random_source, left_length)}{operator_char}" \
               f"{number_text(random_source, right_length)}="
    except Exception as error:
        raise RuntimeError(f"divide_line failed: {error}") from error


def random_lines(random_source, max_digits, div_digits, count, prefix):
    """Return ``count`` random divisions; 80% have a multi-digit B.

    Args:
        random_source: random.Random.
        max_digits: N.
        div_digits: K.
        count: number of lines.
        prefix: sentinel prefix.
    """
    try:
        lines = []
        for _index in range(count):
            right_length = 1 if random_source.random() < 0.2 else random_source.randint(2, div_digits)
            lines.append(divide_line(random_source, testlib.random_length(random_source, max_digits), right_length,
                                     prefix))
        return lines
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
        nines_a = "9" * max_digits
        power_a = "1" + "0" * (max_digits - 1)
        for right_length in range(1, div_digits + 1):
            zero = "0" * right_length
            nines = "9" * right_length
            lines += [f"5/{zero}=", f"{nines_a}/{zero}=", f"0/{nines}=", f"{nines}/{nines}=",
                      f"{nines_a}/{nines}=", f"{nines_a}/{'0' * (right_length - 1)}1=",
                      f"1/{nines}=", f"{power_a}/{nines}=", f"{nines[:-1]}8/{nines}=", f"{'0' * max_digits}/{nines}=",
                      f"{power_a}/{'1' + '0' * (right_length - 1)}=", f"{nines_a}\u00f7{'1' + '0' * (right_length - 1)}=",
                      f"{power_a}/{'1' * right_length}="]
        lines += ["1000/37=", "1234/12=", "99/7=", "007/03=", "12/12=", "1000000/10=", "10/10=", "100/07=",
                  "1001/1000=", "1/10=", "9/10=", "10/11=", "1000/999=", "1000/001=", "37/1000=",
                  "123456789/12=", "1000/37= 22/7=", "17/5= 1000/37= 17/50="]
        return [prefix + line for line in lines]
    except Exception as error:
        raise RuntimeError(f"edge_lines failed: {error}") from error


def overflow_lines(random_source, max_digits, div_digits, prefix):
    """Return lines with a too-long B (K+1, K+2 digits) or A (N+1): no result.

    Args:
        random_source: random.Random.
        max_digits: N.
        div_digits: K.
        prefix: sentinel prefix.
    """
    try:
        lines = []
        for _index in range(20):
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
        for _index in range(count):
            pieces = []
            for _piece in range(random_source.randint(2, 4)):
                if random_source.random() < 0.6:
                    pieces.append(divide_line(random_source, random_source.randint(1, max_digits),
                                              random_source.randint(1, div_digits), prefix))
                else:
                    pieces.append(prefix + testlib.random_expression(random_source, max_digits,
                                                                     random_source.choice(("+", "-", "*"))))
            lines.append(SEPARATOR.join(pieces))
        return lines
    except Exception as error:
        raise RuntimeError(f"multi_lines failed: {error}") from error


def every_b_lines(random_source, max_digits, div_digits, prefix):
    """Return every B of 2..K digits (up to EVERY_B_LIMIT values) behind a random N-digit A, and
    behind A = B-1, B, B+1.

    Args:
        random_source: random.Random.
        max_digits: N.
        div_digits: K.
        prefix: sentinel prefix.
    """
    try:
        lines = []
        top = min(10 ** div_digits - 1, EVERY_B_LIMIT)
        for divisor in range(10, top + 1):
            dividend_text = "".join(random_source.choice("0123456789") for _index in range(max_digits))
            lines.append(f"{prefix}{dividend_text}/{divisor}=")
            near = random_source.choice((divisor - 1, divisor, divisor + 1))
            lines.append(f"{prefix}{near}\u00f7{divisor}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"every_b_lines failed: {error}") from error


def exhaustive_lines(prefix):
    """Return every A of 1..3 digits with every B of 1..2 digits (as typed, leading zeros included).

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


def context_lines(random_source, prefix):
    """Return multi-digit divisions inside guard contexts (D42, D50, D54): the oracle decides.

    Args:
        random_source: random.Random.
        prefix: sentinel prefix.
    """
    try:
        cores = ["1000/37=", "84/12=", "12345/678=", "5/00=", "1/10="]
        lefts = ["", " ", "a", "ab ", "x", "1", "1 ", "-", " -", "=", "= ", "2+2= ", "(", "$", ".", "1.", "/",
                 "\u00f7", "12/", "Balance ", "\u2212", "5 = "]
        rights = ["", " ", "5", "27", " 27", "=", "r1", "-3", " -3", "(-2)", ".5", " .5", "$-3", "x", " 1+1=",
                  " 22/7=", "/2=", "\u00f7"]
        lines = []
        for core in cores:
            for left in lefts:
                for right in rights:
                    lines.append(f"{prefix}{left}{core}{right}")
        random_source.shuffle(lines)
        return lines
    except Exception as error:
        raise RuntimeError(f"context_lines failed: {error}") from error


def long_division(left_value, right_value, fraction_digits):
    """Simulate long division; return (fraction digits, remainders r_0..r_F, first event index or None,
    the earlier index it repeats or None for an end). Independent of testlib's number theory.

    Args:
        left_value: A.
        right_value: B >= 1.
        fraction_digits: F.
    """
    try:
        remainder = left_value % right_value
        remainders, digits, seen = [remainder], [], {remainder: 0}
        event, earlier = (0, None) if remainder == 0 else (None, None)
        for index in range(1, fraction_digits + 1):
            digits.append(constants.RADIX * remainder // right_value)
            remainder = constants.RADIX * remainder % right_value
            remainders.append(remainder)
            if event is None:
                if remainder == 0:
                    event = index
                elif remainder in seen:
                    event, earlier = index, seen[remainder]
            seen.setdefault(remainder, index)
        return digits, remainders, event, earlier
    except Exception as error:
        raise RuntimeError(f"long_division({left_value}, {right_value}) failed: {error}") from error


def check_display(left_value, right_value, shown):
    """Return None if a grid division's shown result is right by the properties of display option (c),
    else a description of the problem.

    Args:
        left_value: A.
        right_value: B >= 1 (0 must show E).
        shown: the decoded result text.
    """
    try:
        if right_value == 0:
            return None if shown == constants.DISPLAY_ERROR else "B = 0 must show E"
        fraction_digits = constants.KDIV_FRACTION_DIGITS
        digits, _remainders, event, earlier = long_division(left_value, right_value, fraction_digits)
        quotient = left_value // right_value
        if shown.endswith(constants.CHAR_ELLIPSIS):
            if event is not None:
                return "cut marker on a decimal that ends or repeats within F digits"
            expected = f"{quotient}{constants.CHAR_PERIOD}{''.join(map(str, digits))}{constants.CHAR_ELLIPSIS}"
            return None if shown == expected else f"cut digits are not the truncated expansion ({expected})"
        if constants.CHAR_ELLIPSIS in shown:
            return "cut marker inside a result"
        if event is None:
            return "no cut marker on a decimal that neither ends nor repeats within F digits"
        units = testlib.result_units(shown)
        has_point = constants.CHAR_PERIOD in units
        point_index = units.index(constants.CHAR_PERIOD) if has_point else len(units)
        integer_text, fraction_units = "".join(units[:point_index]), units[point_index + 1:]
        if integer_text != str(quotient):
            return "integer part wrong"
        if has_point and not fraction_units:
            return "point without fraction digits"
        barred = [unit.endswith(constants.CHAR_COMBINING_OVERLINE) for unit in fraction_units]
        plain_count = barred.index(True) if True in barred else len(barred)
        if not all(barred[plain_count:]):
            return "bar not over a suffix"
        pre_text = "".join(unit[0] for unit in fraction_units[:plain_count])
        repetend = "".join(unit[0] for unit in fraction_units[plain_count:])
        if repetend:
            numerator = int(pre_text + repetend) - int(pre_text or "0")
            denominator = 10 ** len(pre_text) * (10 ** len(repetend) - 1)
        else:
            numerator, denominator = int(pre_text or "0"), 10 ** len(pre_text)
        value = quotient + fractions.Fraction(numerator, denominator)
        if value != fractions.Fraction(left_value, right_value):
            return "shown decimal is not A/B"
        expected_pre = event if earlier is None else earlier
        expected_period = 0 if earlier is None else event - earlier
        if len(pre_text) != expected_pre or len(repetend) != expected_period:
            return "bar not over the shortest repetend after the shortest pre-period"
        return None
    except Exception as error:
        raise RuntimeError(f"check_display({left_value}, {right_value}, {shown!r}) failed: {error}") from error


def is_grid_division(text, div_digits):
    """Return True if the line is one division A/B= with |A| <= N and |B| = 2..K (property check).

    Args:
        text: input line.
        div_digits: K.
    """
    try:
        match = SINGLE_DIVISION.match(text)
        return bool(match) and constants.KDIV_MIN_DIVISOR_DIGITS <= len(match.group(3)) <= div_digits \
            and len(match.group(1)) <= constants.DEFAULT_MAX_DIGITS
    except Exception as error:
        raise RuntimeError(f"is_grid_division({text!r}) failed: {error}") from error


def property_problem(text, actual, div_digits):
    """Return None, or the property-check problem of a single grid division line.

    Args:
        text: input line.
        actual: decoded text, results marked.
        div_digits: K.
    """
    try:
        match = SINGLE_DIVISION.match(text)
        if not match or not constants.KDIV_MIN_DIVISOR_DIGITS <= len(match.group(3)) <= div_digits:
            return None
        if len(match.group(1)) > constants.DEFAULT_MAX_DIGITS:
            return None
        marked = actual[len(text):]
        if not (marked.startswith(testlib.RESULT_OPEN) and marked.endswith(testlib.RESULT_CLOSE)):
            return "no result shown"
        shown = marked[len(testlib.RESULT_OPEN):-len(testlib.RESULT_CLOSE)]
        return check_display(int(match.group(1)), int(match.group(3)), shown)
    except Exception as error:
        raise RuntimeError(f"property_problem({text!r}) failed: {error}") from error


def run_lines(shaper, display_map, oracle, lines, div_digits, features=None):
    """Shape and check lines; return (failures, aborts, property checks).

    Args:
        shaper: testlib.HarfBuzzShaper.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle.
        lines: input lines.
        div_digits: K.
        features: optional feature dict (ss02: no property check, the remainder form).
    """
    try:
        failures = []
        aborts = 0
        property_checks = 0
        for text in lines:
            names, clusters, succeeded = shaper.shape_full(text, features)
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            problem = None
            if not succeeded:
                aborts += 1
                problem = "aborted"
            elif actual != expected:
                problem = "differs from oracle"
            elif features is None and is_grid_division(text, div_digits):
                property_checks += 1
                problem = property_problem(text, actual, div_digits)
            if problem:
                failures.append({"input": text, "problem": problem, "expected": expected, "actual": actual})
        return failures, aborts, property_checks
    except Exception as error:
        raise RuntimeError(f"run_lines failed: {error}") from error


def is_multi_digit_division(text, div_digits):
    """Return True if the line holds a division whose B has 2..K digits (for the ss02 suite).

    Args:
        text: input line.
        div_digits: K.
    """
    try:
        for operator_char in DIV_CHARS:
            for piece in text.split(operator_char)[1:]:
                digits = len(piece) - len(piece.lstrip("0123456789"))
                if constants.KDIV_MIN_DIVISOR_DIGITS <= digits <= div_digits:
                    return True
        return False
    except Exception as error:
        raise RuntimeError(f"is_multi_digit_division failed: {error}") from error


def main(argv=None):
    """Command-line entry point; exit status 1 on any failure or abort.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        widths, display_map = testlib.load_display_map(arguments.display)
        div_digits = widths.divisor
        max_digits = int(widths)
        boundary_mode = constants.BOUNDARY_STRICT if arguments.style == constants.STYLE_STRICT \
            else constants.BOUNDARY_LOOSE
        oracle = testlib.Oracle(widths, boundary_mode)
        remainder_oracle = testlib.Oracle(widths, boundary_mode, division_form=constants.DIVISION_FORM_REMAINDER)
        shaper = testlib.HarfBuzzShaper(arguments.font)
        random_source = testlib.make_random_source(arguments.seed + div_digits)
        prefix = constants.CHAR_SPACE if boundary_mode == constants.BOUNDARY_STRICT else ""
        wanted = arguments.suites.split(",")
        builders = {
            "random": lambda: random_lines(random_source, max_digits, div_digits, arguments.cases, prefix),
            "lengths": lambda: length_pair_lines(random_source, max_digits, div_digits, prefix),
            "edges": lambda: edge_lines(max_digits, div_digits, prefix),
            "overflow": lambda: overflow_lines(random_source, max_digits, div_digits, prefix),
            "multi": lambda: multi_lines(random_source, max_digits, div_digits, MULTI_LINES, prefix),
            "every-b": lambda: every_b_lines(random_source, max_digits, div_digits, prefix),
            "exhaustive": lambda: exhaustive_lines(prefix),
            "context": lambda: context_lines(random_source, prefix),
        }
        summary = {}
        ss02_lines = []
        any_failed = False
        for name in [suite for suite in ALL_SUITES if suite in wanted]:
            if name == "ss02":
                lines, suite_oracle, features = ss02_lines, remainder_oracle, REMAINDER_FEATURES
            else:
                lines, suite_oracle, features = builders[name](), oracle, None
                ss02_lines += [text for text in lines if is_multi_digit_division(text, div_digits)][:2000]
            started = time.perf_counter()
            failures, aborts, property_checks = run_lines(shaper, display_map, suite_oracle, lines, div_digits,
                                                          features)
            any_failed = any_failed or bool(failures)
            summary[name] = {"cases": len(lines), "failures": len(failures), "aborts": aborts,
                             "property_checks": property_checks,
                             "seconds": round(time.perf_counter() - started, 2),
                             "examples": failures[:MAX_FAILURES_SHOWN]}
            print(f"K={div_digits} {arguments.style} {name:12s} {len(lines) - len(failures):7d}/{len(lines):7d} pass, "
                  f"aborts {aborts}, property checks {property_checks}", flush=True)
            for failure in failures[:MAX_FAILURES_SHOWN]:
                print(f"      {failure['problem']}: {failure['input'][:90]!r}\n"
                      f"        expected {failure['expected'][:120]!r}\n        actual   {failure['actual'][:120]!r}")
        if arguments.report:
            os.makedirs(os.path.dirname(os.path.abspath(arguments.report)), exist_ok=True)
            with open(arguments.report, "w", encoding="utf-8") as report_file:
                json.dump({"font": os.path.basename(arguments.font), "div_digits": div_digits,
                           "style": arguments.style, "seed": arguments.seed,
                           "harfbuzz": shaper.uharfbuzz.version_string(), "suites": summary},
                          report_file, indent=1, ensure_ascii=False)
        return 1 if any_failed else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
