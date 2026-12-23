#!/usr/bin/env python3
"""Differential test of a GlyphCalc font against Python arithmetic, shaped with HarfBuzz.

Usage:
    python3 tests/test_harfbuzz.py [--style Regular|Strict|LCD] [--cases-per-operator K] [--seed S]
                                   [--exhaustive] [--report PATH]

Shapes every case in-process with uharfbuzz (HarfBuzz 15, hb_shape_full so that budget aborts
are detected and counted) and a sample with the hb-shape CLI (HarfBuzz 14.2.1), decodes the
glyphs to text (visible result glyphs are marked) and compares with the oracle in testlib.py.

Suites:
    add sub mul div   random expressions (all operator characters)
    lengths           every operand-length pair (|A|,|B|) in 1..N per operator, several cases each;
                      / with |B| >= 2 must stay untouched (x computes every pair, D43)
    maxlen            maximum-length operands for every operator (abort count must be 0)
    edge              hand-written boundary and malformed inputs (research/06, research/07)
    rt1               red-team RT1 regressions with hand-written expectations (rt1_cases.py)
    rt4               red-team RT4-A misread regressions with hand-written expectations (rt4_cases.py)
    rt5               red-team RT5 v2-syntax misread regressions with hand-written expectations (rt5_cases.py)
    rt6               red-team RT6 A2 / B2: keycap U+20E3 and VS16 in or before an operand (rt6_cases.py)
    rt7               red-team RT7 F1: HarfBuzz's hidden default-ignorables (FVS, TAG) in an expression (rt7_cases.py)
    sign-context      RT5 (D54): random left / right contexts around short (often signed) chains, vs the oracle
    strict-splits     (Strict only) runs that start inside A must show no result
    chain chain-short random + - chains (D-SYNTAX): decimals of 1..F digits, a leading sign, 2..M operands,
                      over-long chains and fractions, consecutive ASCII hyphens (hyphen guard)
    chain-edge        widths W and F, carries through the point, zero results, malformed decimals
    answer-guard      chains followed by an answer, a sign or point, or another expression
    multi text noise  several expressions per line, expressions in text, random noise
    exhaustive        (--exhaustive) every operand pair of 1-2 digits for all seven operator
                      characters, every 3-digit A with a 1-digit B for x * / and the divide sign,
                      and every 3-digit A with a 2-digit B for * (the multiplication grid, D43)
    exhaustive-chain  (--exhaustive) every small [sign] a op b and a op b op c over decimal operands
    div-decimal       exact decimal division (D55): every A in 0..999 (as typed, no padding) by every
                      digit with / and the divide sign, every (divisor, remainder) ending of a 20-digit
                      dividend, the 20-digit dividends A = d...d, and several divisions per line
    ss02 remainder    (D55) every division line of the suites above with ss02 on must decode as the v2
                      remainder form (`17/5=3r2`) and keep no division point, barred digit or hidden
                      remainder ligature; with ss01 + ss02 as well (the remainder digit as a bead rod); and
                      a sample of every other line must be unchanged by ss02
    qmark             (v3 item 2.8, D57, only for a font whose display map lists `=?` glyphs) every line
                      checked above is decoded a second time with the `=?` glyphs marked and must equal the
                      Oracle's rendering with every recognised '=' without a result marked: `=?` exactly on
                      the over-limit expressions, never on a valid expression or on text that is not one
Exits with status 1 if anything fails or any shaping call aborts.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt1_cases  # noqa: E402
import rt4_cases  # noqa: E402
import rt5_cases  # noqa: E402
import rt6_cases  # noqa: E402
import rt7_cases  # noqa: E402
import testlib  # noqa: E402
import testpool  # noqa: E402
from testlib import constants  # noqa: E402

import glyph_inventory as inventory  # noqa: E402

CLI_SAMPLE_SIZE = 2500
SCRATCH_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder"
MAX_FAILURES_SHOWN = 8
CASES_PER_LENGTH_PAIR = 3
OVERFLOW_SEED = 36
BEAD_SAMPLE_SIZE = 3000
BEAD_FEATURE = "ss01"
BEAD_PREFIX = "bead"
REMAINDER_FEATURE = constants.REMAINDER_FORM_FEATURE_TAG
REMAINDER_SAMPLE_SIZE = 3000
# (features, beads) of the ss02 remainder-form checks (D55): ss02 alone, then ss02 with ss01.
REMAINDER_VARIANTS = (({REMAINDER_FEATURE: True}, False), ({REMAINDER_FEATURE: True, BEAD_FEATURE: True}, True))
VISIBLE_RESULT_PREFIX = "res"
OVERFLOW_RANDOM_LINES = 120
STYLE_BOUNDARY = {
    constants.STYLE_REGULAR: constants.BOUNDARY_LOOSE,
    constants.STYLE_STRICT: constants.BOUNDARY_STRICT,
    constants.STYLE_LCD: constants.BOUNDARY_LOOSE,
}
ARABIC_SCRIPT = "Arab"
ARABIC_LANGUAGE = "ar"
LEFT_TO_RIGHT = "LTR"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--style", choices=list(STYLE_BOUNDARY), default=constants.STYLE_REGULAR)
        parser.add_argument("--font", default=None, help="override the TTF path of the style")
        parser.add_argument("--display", default=None, help="override the display-map path of the style")
        parser.add_argument("--cases-per-operator", type=int, default=3000)
        parser.add_argument("--seed", type=int, default=20261223)
        parser.add_argument("--exhaustive", action="store_true", help="add the exhaustive short-operand suite")
        parser.add_argument("--report", default=None)
        parser.add_argument("--sample-every", type=int, default=1,
                            help="keep every K-th line of the exhaustive suites (run_all.sh --quick; NOT a release check)")
        testpool.add_jobs_argument(parser)
        arguments = parser.parse_args(argv)
        paths = constants.font_paths(arguments.style)
        arguments.font = arguments.font or paths["ttf"]
        arguments.display = arguments.display or paths["display_map"]
        arguments.report = arguments.report or os.path.join(
            constants.REPORTS_DIR, f"harfbuzz-{arguments.style}.json")
        return arguments
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def sentinel_prefix(boundary_mode):
    """Return the text put before generated expressions so that both fonts accept them.

    Args:
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        return constants.CHAR_EQUAL if boundary_mode == constants.BOUNDARY_STRICT else ""
    except Exception as error:
        raise RuntimeError(f"sentinel_prefix failed: {error}") from error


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
            "\u00d75=", "5\u00d7=", "12\u00d734=", "12\u00f734=", "512*512=", "512\u00d7512=", "1\u00d7512=",
            f"{ones}+{ones}=", f"{ones}-{longest}=", f"{longest}-{ones}=", f"{power}-{longest}=",
            f"{longest}-{power}=", f"{power}*0=", f"{power}/9=",
            "1.0+1=", "1+1.0=", "1,000+1=", "a1+1=", "r1+1=", "E1+1=", "1+1=r", "1+1=E",
            "1+1=\u00a0", "\u00a01+1=", "1+1=,", "1+1=.", "1+1=+", "1+1=-", "1+1==2",
            "(1+1=)", "[2*3=]", "$5+5=", "#9-10=", "@1/1=", "%7\u00d78=",
            # spaces around the guard limit K and other separators
            # (space runs of any length, D40: 1, 8, 9, 20, 100 of every space kind; see space_run_lines)
            " 1+1=", "  1+1=", "= 1+1=", "=1+1=", "==1+1=", "x =1+1=", "\u20ac12+3=", "\u00e912+3=",
            "\u4f60\u597d 12+3=", "12+3=\u4f60", "1+1=\u2007", "\u2007" + "5\u00d75=",
        ] + space_run_lines() + addsub_width_lines(max_digits) + over_limit_lines(max_digits)
    except Exception as error:
        raise RuntimeError(f"edge_case_lines failed: {error}") from error


def space_run_lines():
    """Return space-guard cases: runs of 1, 8, 9, 20 and 100 spaces of every space kind (space,
    NBSP, narrow NBSP, thin, figure) between a digit and an A, and between '=' and a digit, plus
    runs before a valid expression ("1+1= 2+2=" style) and mixed-kind runs (decision D40).
    """
    try:
        lines = []
        kinds = [" ", "\u00a0", "\u202f", "\u2009", "\u2007"]
        for kind in kinds:
            for count in (1, 8, 9, 20, 100):
                run = kind * count
                lines += ["9" + run + "8+1=", "2+2=" + run + "5", "1+1=" + run + "2+2=", run + "3+4=",
                          "x" + run + "3+4=", "7" + run + "3*4=", "2+2=" + run + "5-1=" + run + "9",
                          "1" + run + "000+2="]
        lines += ["1" + " " * 9 + "000+2=", "1" + "\u00a0" * 9 + "000+2=", "2+2=" + " \u00a0\u202f" * 5 + "5",
                  "1" + " \u00a0" * 20 + "000+2=", "1+1=" + " " * 30 + "2+2=" + " " * 30 + "5"]
        return lines
    except Exception as error:
        raise RuntimeError(f"space_run_lines failed: {error}") from error


def addsub_width_lines(max_digits):
    """Return + and - cases at and around the v2 width W (decision D36): the top rod, carries and
    borrows through every column, results of W+1 digits, and zero-led and negative cases.

    Args:
        max_digits: N (an OperandWidths also gives W).
    """
    try:
        width = testlib.addsub_width(max_digits)
        nines = "9" * width
        power = "1" + "0" * (width - 1)
        zero_led = "0" * (width - 1) + "1"
        lines = []
        for operator in ("+", "-", "\u2212"):
            lines += [f"{nines}{operator}{nines}=", f"{nines}{operator}1=", f"1{operator}{nines}=",
                      f"{power}{operator}1=", f"1{operator}{power}=", f"{zero_led}{operator}{zero_led}=",
                      f"{nines[:-1]}{operator}{nines}=", f"{nines}{operator}{nines[:-1]}=",
                      f"{power}{operator}{nines}=", f"{zero_led}{operator}{nines}=", f"0{operator}{nines}=",
                      f"{nines}+{nines}= 1{operator}2= {power}{operator}{power}="]
        return lines
    except Exception as error:
        raise RuntimeError(f"addsub_width_lines failed: {error}") from error


def over_limit_lines(max_digits):
    """Return operands one or two digits over the limit, with every leading digit, every operator.

    Each must show no result: x and / revert the expression when A is too long (the N+1st-digit
    overflow tags of every value are exercised); + and - mark it dead from the top rod (D36), A or
    B too long; x marks it dead from the grid's top rod when B is too long (D43).

    Args:
        max_digits: N (an OperandWidths also gives W).
    """
    try:
        lines = []
        for leading_digit in "0123456789":
            for extra_digits in (1, 2):
                for operator in ("+", "-", "\u2212", "*", "\u00d7", "/", "\u00f7"):
                    width = testlib.operand_width(max_digits, operator)
                    too_long = leading_digit + "7" * (width + extra_digits - 1)
                    lines.append(f"{too_long}{operator}3=")
                for operator in ("+", "-", "\u2212"):
                    too_long = leading_digit + "7" * (testlib.addsub_width(max_digits) + extra_digits - 1)
                    lines.append(f"3{operator}{too_long}=")
                # x with B too long (D43): the grid's top rod reads a cell, the expression is dead.
                for operator in ("*", "\u00d7"):
                    too_long = leading_digit + "7" * (int(max_digits) + extra_digits - 1)
                    lines.append(f"3{operator}{too_long}=")
                    lines.append(f"{'9' * int(max_digits)}{operator}{too_long}=")
        # + / - overflow with random digits on both sides (D36): every rod state must turn dead.
        random_source = testlib.make_random_source(OVERFLOW_SEED)
        width = testlib.addsub_width(max_digits)
        for _ in range(OVERFLOW_RANDOM_LINES):
            long_side = testlib.random_number_text(random_source, width + random_source.randint(1, 3))
            short_side = testlib.random_number_text(random_source, random_source.randint(1, width))
            operator = random_source.choice(("+", "-", "\u2212"))
            pair = (long_side, short_side) if random_source.random() < 0.5 else (short_side, long_side)
            # A leading space is a valid start in both fonts, so Strict exercises overflow too.
            lines.append(f" {pair[0]}{operator}{pair[1]}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"over_limit_lines failed: {error}") from error


GUARD_FUZZ_SEPARATORS = (" ", "  ", "\u00a0", "", "= ", " " * 9)
GUARD_FUZZ_TOKENS = ("1", "2", "9", "0", "12", "999", "+", "-", "*", "/", "\u00d7", "=", " ", "  ",
                     "\u00a0", "x", ".", "1 000", "\uff12", "= ")


def space_guard_lines(random_source, max_digits, count, prefix):
    """Return lines that stress the '=' + spaces guard: expressions (valid, over-long, malformed)
    and noise joined by spaces, no-break spaces, '= ' and over-long space runs.

    Args:
        random_source: random.Random.
        max_digits: N.
        count: number of lines.
        prefix: strict sentinel or nothing.
    """
    try:
        longest = "7" * max_digits
        too_long = "7" * (max_digits + 1)
        width = testlib.addsub_width(max_digits)
        operands = ("1", "12", "999", "0", longest, too_long, "7" * width, "7" * (width + 1))
        operators = ("+", "-", "\u2212", "*", "\u00d7", "/", "\u00f7")
        lines = []
        for _ in range(count):
            parts = []
            for _ in range(random_source.randint(2, 6)):
                if random_source.random() < 0.5:
                    parts.append(f"{random_source.choice(operands)}{random_source.choice(operators)}"
                                 f"{random_source.choice(operands)}=")
                else:
                    parts.append("".join(random_source.choice(GUARD_FUZZ_TOKENS)
                                         for _ in range(random_source.randint(1, 3))))
                parts.append(random_source.choice(GUARD_FUZZ_SEPARATORS))
            lines.append(prefix + "".join(parts))
        return lines
    except Exception as error:
        raise RuntimeError(f"space_guard_lines failed: {error}") from error


def multi_expression_lines(random_source, max_digits, count, prefix):
    """Return lines with 2-4 expressions separated by spaces, '=' or other text.

    Args:
        random_source: random.Random.
        max_digits: N.
        count: number of lines.
        prefix: text put before the first expression (strict sentinel or nothing).
    """
    try:
        all_operators = testlib.ALL_OPERATOR_CHARS
        separators = [" ", " ", "x ", "\u00a0", "; ", " and ", "  ", "\t", " =", "="]
        lines = []
        for _ in range(count):
            expressions = [testlib.random_expression(random_source, max_digits, all_operators)
                           for _ in range(random_source.randint(2, 4))]
            line = prefix + expressions[0]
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
        prefixes = ["total ", "The answer to ", "(", "price: $", "x", "Q: ", "\u00a0", "r", "E", "",
                    "=", "x = ", "\u20ac", "sum=", "3 "]
        suffixes = [" ok", " is it?", ")", " dollars", "!", " \u2014 done", "", "?", "abc", " 5", "5"]
        lines = []
        for _ in range(count):
            expression = testlib.random_expression(random_source, max_digits, testlib.ALL_OPERATOR_CHARS)
            lines.append(random_source.choice(prefixes) + expression + random_source.choice(suffixes))
        return lines
    except Exception as error:
        raise RuntimeError(f"text_context_lines failed: {error}") from error


# RT5 (D54): what may stand before a signed chain's space run, and what may follow '=' (sign-context suite).
SIGN_CONTEXT_LEFT = ("a", "x", "X", "ab", "Balance", "Total", "abcdefgh", "abcdefghi", "2ab", "2abcdefghi", "a+bc",
                     "(x)", ")", "]", "}", "!", "|", "%", "'", '"', "\u201d", "5", "12", "3.", "e.g.", ",", ";", ":", "?",
                     "=", "x=", "2+2 =", "2+2=", "1+1=", "\u00bd", "\u03c0", "\u0445", "\u0416\u0416", "\u03b1\u03b2",
                     "\u216b", "\u221e", "\uff09", "\uff0c", "\uff0e", "\u3002", "\u5b57", "caf\u00e9", "a\u200b", "$",
                     "\u20ac", "(", "[", "-", "\u2212", "\u2013", "*", "/", "x\u00b2", "5\u00b0", "", "\u00a0")
SIGN_CONTEXT_SPACES = ("", " ", "  ", "\u00a0", " \u00a0 ", "\t")
SIGN_CONTEXT_RIGHT = ("", " ", "5", "(-2)", "(\u22122)", "[-3]", "$-3+5=", "\u20ac-3", "\u2013.5", "\uff0d.5", "-\uff0e5",
                      "\uff0e5", " \uff0e5", " -2", " 2+2=", " -3+5=", "(2)", ".5", "x-1", " = 5+1=", "\u00bd", " \u00bd",
                      "\u216b")
SIGN_CONTEXT_SIGNS = ("", "", "-", "\u2212", "+")
SIGN_CONTEXT_OPERATORS = ("+", "-", "\u2212", "*", "\u00d7", "/")


def sign_context_lines(random_source, count):
    """Return RT5 context lines (D54): a random left context, spaces, a short chain (often signed),
    and a random right context, so that the signed-chain boundary (RT5-A1), the covered inert glyphs
    (RT5-A2), the look-alike separators (RT5-A3), the written-answer guard (RT5-A4) and the prose
    equality (RT5-A5) are checked against the oracle in every combination.

    Args:
        random_source: random.Random.
        count: number of lines.
    """
    try:
        def short_number():
            """Return 1..4 digits, sometimes with 1..3 fraction digits."""
            try:
                integer = "".join(random_source.choice(constants.DIGIT_CHARS) for _ in range(random_source.randint(1, 4)))
                if random_source.random() < 0.3:
                    integer += constants.CHAR_PERIOD + "".join(random_source.choice(constants.DIGIT_CHARS)
                                                               for _ in range(random_source.randint(1, 3)))
                return integer
            except Exception as inner_error:
                raise RuntimeError(f"short_number failed: {inner_error}") from inner_error

        lines = []
        for _ in range(count):
            operators = [random_source.choice(SIGN_CONTEXT_OPERATORS) for _ in range(random_source.randint(1, 4))]
            chain = random_source.choice(SIGN_CONTEXT_SIGNS) + short_number() + "".join(
                operator + short_number() for operator in operators) + constants.CHAR_EQUAL
            line = (random_source.choice(SIGN_CONTEXT_LEFT) + random_source.choice(SIGN_CONTEXT_SPACES)
                    + random_source.choice(("", constants.CHAR_SPACE)) + chain + random_source.choice(SIGN_CONTEXT_RIGHT))
            if random_source.random() < 0.3:
                line = random_source.choice(SIGN_CONTEXT_LEFT) + random_source.choice(SIGN_CONTEXT_SPACES) + line
            if random_source.random() < 0.5:
                line = constants.CHAR_SPACE + line
            lines.append(line)
        return lines
    except Exception as error:
        raise RuntimeError(f"sign_context_lines failed: {error}") from error


def noise_lines(random_source, count):
    """Return random strings over the calculator alphabet plus letters and spaces.

    Args:
        random_source: random.Random.
        count: number of lines.
    """
    try:
        alphabet = ("0123456789" * 3 + "+-\u2212*\u00d7/\u00f7" + "====" + ".,  rEx" + "\u00a0\u202f"
                    + "ae:_'" + constants.FULLWIDTH_DIGIT_CHARS[:3] + "\u20ac")
        lines = []
        for _ in range(count):
            lines.append("".join(random_source.choice(alphabet) for _ in range(random_source.randint(1, 30))))
        return lines
    except Exception as error:
        raise RuntimeError(f"noise_lines failed: {error}") from error


def addsub_test_lengths(max_digits):
    """Return the operand lengths whose every pair (|A|, |B|) is tested for + and -: 1..N, a few
    middle lengths and the last three up to W (v2: W = 169 makes all W^2 pairs too slow, and the
    rods depend on |A| and |B| only through 'shorter than k or not', D36).

    Args:
        max_digits: N (an OperandWidths also gives W).
    """
    try:
        width = testlib.addsub_width(max_digits)
        lengths = set(range(1, min(int(max_digits), width) + 1))
        lengths.update(length for length in (width // 4, width // 2, width - 2, width - 1, width) if length >= 1)
        return sorted(lengths)
    except Exception as error:
        raise RuntimeError(f"addsub_test_lengths failed: {error}") from error


def length_pair_lines(random_source, max_digits, prefix):
    """Return cases for every operand-length pair (|A|, |B|) and every operator: + and - over
    addsub_test_lengths (both minus characters), x and / over 1..N.

    For + and - and (D43) x every pair is valid. For / only |B| = 1 computes; |B| >= 2 is
    included too and must stay untouched.

    Args:
        random_source: random.Random.
        max_digits: N.
        prefix: text put before each expression (strict sentinel or nothing).
    """
    try:
        lines = []
        for operator_char in testlib.ALL_OPERATOR_CHARS:
            if operator_char in testlib.ADD_SUB_OPERATORS:
                lengths = addsub_test_lengths(max_digits)
            else:
                lengths = range(1, int(max_digits) + 1)
            for left_length in lengths:
                for right_length in lengths:
                    extremes = [("9" * left_length, "9" * right_length),
                                ("1" + "0" * (left_length - 1), "9" * right_length)]
                    picks = extremes + [
                        (testlib.random_number_text(random_source, left_length),
                         testlib.random_number_text(random_source, right_length))
                        for _ in range(CASES_PER_LENGTH_PAIR - 2)]
                    for left_text, right_text in picks:
                        lines.append(f"{prefix}{left_text}{operator_char}{right_text}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"length_pair_lines failed: {error}") from error


def max_length_lines(max_digits, prefix):
    """Return maximum-length cases for every operator character (abort-count probe).

    Args:
        max_digits: N.
        prefix: text put before each expression.
    """
    try:
        longest = "9" * max_digits
        power = "1" + "0" * (max_digits - 1)
        longest_addsub = "9" * testlib.addsub_width(max_digits)
        power_addsub = "1" + "0" * (testlib.addsub_width(max_digits) - 1)
        lines = []
        for operator_char in testlib.ADD_SUB_OPERATORS:
            lines += [f"{prefix}{longest_addsub}{operator_char}{longest_addsub}=",
                      f"{prefix}{power_addsub}{operator_char}{longest_addsub}=",
                      f"{prefix}{longest_addsub}{operator_char}1=", f"{prefix}1{operator_char}{longest_addsub}="]
        for operator_char in testlib.MUL_OPERATORS + testlib.DIV_OPERATORS:
            for digit in "0179":
                lines += [f"{prefix}{longest}{operator_char}{digit}=", f"{prefix}{power}{operator_char}{digit}="]
        # The full N x N multiplication grid (D43): every row and column in use, the 2N-digit
        # product, the q = N row stack with a one-digit A, and a line of several full grids.
        for operator_char in testlib.MUL_OPERATORS:
            lines += [f"{prefix}{longest}{operator_char}{longest}=", f"{prefix}{power}{operator_char}{longest}=",
                      f"{prefix}{longest}{operator_char}{power}=", f"{prefix}1{operator_char}{longest}=",
                      f"{prefix}9{operator_char}{longest}=", f"{prefix}{power}{operator_char}{power}=",
                      f"{prefix}512{operator_char}512="]
        lines.append(" ".join(f"{prefix}{longest}\u00d7{longest}=" for _ in range(4)))
        # Many maximum-length expressions on one line (the budget grows with the line length).
        lines.append(" ".join(f"{prefix}{longest_addsub}+{longest_addsub}=" for _ in range(8)))
        return lines
    except Exception as error:
        raise RuntimeError(f"max_length_lines failed: {error}") from error


def exhaustive_lines(prefix):
    """Return every operand pair of 1-2 digit strings for all seven operator characters, plus
    every 3-digit A with a 1-digit B for the four multiplication and division characters, plus
    every 3-digit A with a 2-digit B for '*' (three grid rows of carries, decision D43).

    Args:
        prefix: text put before each expression.
    """
    try:
        short_operands = [str(value) for value in range(10)] + [f"{value:02d}" for value in range(100)]
        lines = []
        for operator_char in testlib.ALL_OPERATOR_CHARS:
            for left in short_operands:
                for right in short_operands:
                    lines.append(f"{prefix}{left}{operator_char}{right}=")
        for operator_char in testlib.MUL_OPERATORS + testlib.DIV_OPERATORS:
            for left_value in range(1000):
                for digit in testlib.DIGITS:
                    lines.append(f"{prefix}{left_value:03d}{operator_char}{digit}=")
        for left_value in range(1000):
            for right_value in range(100):
                lines.append(f"{prefix}{left_value:03d}*{right_value:02d}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"exhaustive_lines failed: {error}") from error


def signed_chain_prefix(prefix, expression, random_source=None):
    """Return the text to put before a chain: the Strict sentinel, or in Regular a space before a
    signed chain (RT5-B1, D54: a leading sign at the run start starts no chain), for every signed
    chain, or for a random half of them when a random source is given (the rest test the run start).

    Args:
        prefix: strict sentinel or nothing.
        expression: the chain text.
        random_source: random.Random or None.
    """
    try:
        if prefix or not expression.startswith(tuple(constants.LEADING_SIGN_CHARS)):
            return prefix
        if random_source is not None and random_source.random() < 0.5:
            return prefix
        return constants.CHAR_SPACE
    except Exception as error:
        raise RuntimeError(f"signed_chain_prefix failed: {error}") from error


def chain_lines(random_source, widths, count, prefix, integer_cap=None):
    """Return random + - chains (D-SYNTAX): decimals, a leading sign, 2..M operands, invalid ones.

    Args:
        random_source: random.Random.
        widths: OperandWidths.
        count: number of lines.
        prefix: strict sentinel or nothing.
        integer_cap: optional cap on integer digits per operand.
    """
    try:
        expressions = [testlib.random_chain_expression(random_source, widths, integer_cap) for _ in range(count)]
        return [signed_chain_prefix(prefix, expression) + expression for expression in expressions]
    except Exception as error:
        raise RuntimeError(f"chain_lines failed: {error}") from error


def answer_guard_lines(random_source, widths, count, prefix):
    """Return chains followed by something after '=': the author's signed or decimal answer
    (guarded, D42 / D-SYNTAX), another (signed, decimal) chain or a multiplicative expression after
    spaces (computes), or a sign / point that does not start a number (computes).

    Args:
        random_source: random.Random.
        widths: OperandWidths.
        count: number of lines.
        prefix: strict sentinel or nothing.
    """
    try:
        followers = ["-2", "\u22122", "+2", ".5", "-.5", "+.5", " -2", "  .5", "\u00a0-3", " -", " .", "-",
                     ".", "+", " -x", " .x", "-=", " -3=", " .5+1=", "=-1"]
        lines = []
        for _ in range(count):
            first = testlib.random_chain_expression(random_source, widths, integer_cap=6)
            style = random_source.random()
            if style < 0.4:
                follower = random_source.choice(followers)
            elif style < 0.8:
                follower = random_source.choice([" ", "  ", "\u00a0", " = "]) + \
                    testlib.random_chain_expression(random_source, widths, integer_cap=6)
            else:
                follower = " " + testlib.random_expression(random_source, 4, testlib.MUL_OPERATORS
                                                           + testlib.DIV_OPERATORS)
            lines.append(signed_chain_prefix(prefix, first) + first + follower)
        return lines
    except Exception as error:
        raise RuntimeError(f"answer_guard_lines failed: {error}") from error


def chain_edge_lines(widths):
    """Return fixed + - chain edge cases: widths W and F, carries across the point, M operands,
    sign handling, zero results, the hyphen guard.

    Args:
        widths: OperandWidths.
    """
    try:
        integer_width = testlib.addsub_width(widths)
        fraction_digits = getattr(widths, "fraction", constants.DEFAULT_FRACTION_DIGITS)
        nines = "9" * integer_width
        fraction_nines = "9" * fraction_digits
        tiny = "0." + "0" * (fraction_digits - 1) + "1"
        minus = constants.CHAR_MINUS
        return [
            f"{nines}.{fraction_nines}+{tiny}=", f"-{nines}.{fraction_nines}-{tiny}=",
            f"{nines}+{nines}+{nines}+{nines}=", f"-{nines}{minus}{nines}{minus}{nines}{minus}{nines}=",
            f"{nines}9+1=", f"1+{nines}9=", f"1.{fraction_nines}9+1=", f"1+1.{fraction_nines}9=",
            f"{tiny}-{tiny}=", f"{tiny}{minus}1=", f"0.{fraction_nines}+{tiny}=", f"1-{tiny}=",
            f"-{tiny}+{tiny}=", "0-0=", "-0-0=", "-0.0+0=", "0.00-0=", "1.10+0.90=", "5.5-5.50=",
            "1+2+3+4=", "1+2+3+4+5=", "-1-1-1-1=", f"-1{minus}1{minus}1{minus}1=", "9+9+9+9=", "-9.9-9.9-9.9-9.9=",
            "1-1-1=", f"1-1{minus}1=", f"1{minus}1-1=", "1-1+1-1=", "1+1-1-1=", "2024-12-23=", "555-123-4567=",
            "1.5.5+1=", "1+1.5.5=", "1..5+1=", "1.+1=", "1+.5=", "1+1.=", "-.5+1=", "1+-1=", "1--1=",
            "-1+1=-0", "1.5+1=2.5", "1.5+1= 2.5", "1.5+1= -2.5+1=", "1.5+1=-2.5+1=", "1.5+1= .5+1=",
            "- 1+1=", "-\u00a01+1=", "a-1+1=", "\u00e9-1+1=", " -1+1=", "=-1+1=", "x=-1+1=", "1 -1+1=",
            "-1.5\u00d72=", "1.5\u00d72=", "2\u00d71.5=", "1.5/3=", "3/1.5=", "-3/1=", "-3\u00d71=",
        ]
    except Exception as error:
        raise RuntimeError(f"chain_edge_lines failed: {error}") from error


def exhaustive_chain_lines(prefix):
    """Return small + - chains exhaustively: every [sign] a op b over 11 numbers (integers,
    decimals of 1..3 digits, zero), every [sign] a op b op c over 7 numbers, and every operator
    triple of a 4-operand chain.

    Args:
        prefix: text put before each expression.
    """
    try:
        signs = ("",) + tuple(constants.LEADING_SIGN_CHARS)
        pair_numbers = ("0", "1", "5", "9", "10", "99", "0.5", "1.25", "9.99", "0.001", "12.3")
        triple_numbers = ("0", "1", "9", "10", "0.5", "1.25", "0.001")
        lines = []
        for sign in signs:
            for left in pair_numbers:
                for operator_char in testlib.ADD_SUB_OPERATORS:
                    for right in pair_numbers:
                        lines.append(f"{signed_chain_prefix(prefix, sign)}{sign}{left}{operator_char}{right}=")
        for sign in signs:
            for first in triple_numbers:
                for first_operator in testlib.ADD_SUB_OPERATORS:
                    for second in triple_numbers:
                        for second_operator in testlib.ADD_SUB_OPERATORS:
                            for third in triple_numbers:
                                lines.append(f"{signed_chain_prefix(prefix, sign)}{sign}{first}{first_operator}{second}"
                                             f"{second_operator}{third}=")
        operands = ("7", "0.25", "30", "1.5")
        for sign in signs:
            for first_operator in testlib.ADD_SUB_OPERATORS:
                for second_operator in testlib.ADD_SUB_OPERATORS:
                    for third_operator in testlib.ADD_SUB_OPERATORS:
                        lines.append(f"{signed_chain_prefix(prefix, sign)}{sign}{operands[0]}{first_operator}"
                                     f"{operands[1]}{second_operator}"
                                     f"{operands[2]}{third_operator}{operands[3]}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"exhaustive_chain_lines failed: {error}") from error


def division_decimal_lines(max_digits, prefix):
    """Return the exact-decimal division suite (D55): every A in 0..999 as typed by every digit for both
    division signs, every (divisor, remainder, last quotient digit) ending behind an N-digit dividend, the
    N-digit dividends d...d, and lines with several divisions.

    Args:
        max_digits: N.
        prefix: text put before each expression.
    """
    try:
        lines = []
        for operator_char in testlib.DIV_OPERATORS:
            for left_value in range(1000):
                for digit in testlib.DIGITS:
                    lines.append(f"{prefix}{left_value}{operator_char}{digit}=")
        head = "9" * (max_digits - 2)
        for divisor in range(1, constants.RADIX):
            for tail in range(100):
                lines.append(f"{prefix}{head}{tail:02d}/{divisor}=")
            lines.append(f"{prefix}{str(divisor) * max_digits}\u00f7{divisor}=")
            lines.append(f"{prefix}{'1' + '0' * (max_digits - 1)}/{divisor}=")
        lines.append(" ".join(f"{prefix}{numerator}/{denominator}=" for numerator, denominator in
                              ((22, 7), (1, 7), (10, 3), (1, 6), (7, 8), (17, 5), (15, 5), (7, 0))))
        lines.append(f"{prefix}1/7= {prefix}129+871= {prefix}1/3= {prefix}12\u00d79= {prefix}5/6=")
        return lines
    except Exception as error:
        raise RuntimeError(f"division_decimal_lines failed: {error}") from error


def build_suites(arguments, max_digits, boundary_mode):
    """Return the ordered list of (suite name, lines, expected-or-None per line).

    Args:
        arguments: parsed arguments.
        max_digits: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        random_source = testlib.make_random_source(arguments.seed)
        count = arguments.cases_per_operator
        prefix = sentinel_prefix(boundary_mode)

        def random_suite(operator_chars):
            """Return ``count`` random expressions over the given operator characters."""
            try:
                return [prefix + testlib.random_expression(random_source, max_digits, operator_chars)
                        for _ in range(count)]
            except Exception as inner_error:
                raise RuntimeError(f"random_suite failed: {inner_error}") from inner_error

        mode = rt1_cases.STRICT if boundary_mode == constants.BOUNDARY_STRICT else rt1_cases.LOOSE
        rt1_lines = [case[0] for case in rt1_cases.RT1_CASES]
        rt1_expected = [rt1_cases.expected_line(case, mode) for case in rt1_cases.RT1_CASES]
        rt4_lines, rt4_expected = rt4_cases.rt4_lines_and_expected(mode)
        rt5_lines, rt5_expected = rt5_cases.rt5_lines_and_expected(mode)
        rt6_lines, rt6_expected = rt6_cases.rt6_lines_and_expected(mode)
        rt7_lines, rt7_expected = rt7_cases.rt7_lines_and_expected(mode)
        suites = [
            ("add", random_suite("+"), None),
            ("sub", random_suite(testlib.SUBTRACTION_CHARS), None),
            ("mul", random_suite(testlib.MUL_OPERATORS), None),
            ("div", random_suite(testlib.DIV_OPERATORS), None),
            ("lengths", length_pair_lines(random_source, max_digits, prefix), None),
            ("maxlen", max_length_lines(max_digits, prefix), None),
            ("edge", edge_case_lines(max_digits), None),
            ("rt1", rt1_lines, rt1_expected),
            ("rt4", rt4_lines, rt4_expected),
            ("rt5", rt5_lines, rt5_expected),
            ("rt6", rt6_lines, rt6_expected),
            ("rt7", rt7_lines, rt7_expected),
        ]
        if boundary_mode == constants.BOUNDARY_STRICT:
            split_lines = rt1_cases.strict_split_lines()
            suites.append(("strict-splits", split_lines, list(split_lines)))
        suites += [
            # + - chains (D-SYNTAX): decimals, signs, 2..M operands, the hyphen guard, the answer guard.
            ("chain", chain_lines(random_source, max_digits, count, prefix), None),
            ("chain-short", chain_lines(random_source, max_digits, count, prefix, integer_cap=6), None),
            ("chain-edge", [prefix + line for line in chain_edge_lines(max_digits)]
             + [signed_chain_prefix(prefix, line) + line for line in chain_edge_lines(max_digits)
                if signed_chain_prefix(prefix, line) != prefix], None),
            ("answer-guard", answer_guard_lines(random_source, max_digits, count, prefix), None),
            ("multi", multi_expression_lines(random_source, max_digits, count // 3, prefix), None),
            ("guard", space_guard_lines(random_source, max_digits, count * 3, prefix), None),
            ("text", text_context_lines(random_source, max_digits, count // 3), None),
            ("sign-context", sign_context_lines(random_source, count), None),
            ("noise", noise_lines(random_source, count), None),
            ("div-decimal", division_decimal_lines(max_digits, prefix), None),
            # v3.0: the division grid next to the long tier, `=?` and a typed U+2026 (empty without the grid).
            ("grid-merge", testlib.grid_interaction_lines(max_digits, prefix), None),
        ]
        if arguments.exhaustive:
            sample_every = max(1, getattr(arguments, "sample_every", 1))
            suites.append(("exhaustive", exhaustive_lines(prefix)[::sample_every], None))
            suites.append(("exhaustive-chain", exhaustive_chain_lines(prefix)[::sample_every], None))
        return suites
    except Exception as error:
        raise RuntimeError(f"build_suites failed: {error}") from error


QMARK_COUNT_KEYS = ("lines", "marks_expected", "marks_seen", "marks_next_to_result", "mismatches")


def new_qmark_counts():
    """Return zeroed counters of the `=?` checks (v3 item 2.8)."""
    try:
        return dict.fromkeys(QMARK_COUNT_KEYS, 0)
    except Exception as error:
        raise RuntimeError(f"new_qmark_counts failed: {error}") from error


def add_qmark_counts(total, part):
    """Add the `=?` counters of one chunk (a sharded run's worker) into ``total`` in place.

    Args:
        total: dict from new_qmark_counts.
        part: dict from new_qmark_counts.
    """
    try:
        for key in QMARK_COUNT_KEYS:
            total[key] += part.get(key, 0)
    except Exception as error:
        raise RuntimeError(f"add_qmark_counts failed: {error}") from error


def qmark_problem(names, clusters, text, display_map, oracle, counts):
    """Check the `=?` signal of one shaping (v3 item 2.8); return None or a problem string.

    The line is decoded with the `=?` glyphs marked and compared with the Oracle's rendering with every
    recognised '=' without a result marked. A font without `=?` glyphs is not checked (returns None).

    Args:
        names: shaped glyph names.
        clusters: clusters.
        text: input line.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle for this shaping (decimal or remainder form).
        counts: dict from new_qmark_counts, updated in place.
    """
    try:
        if not testlib.has_qmark(display_map):
            return None
        expected = oracle.render(text, mark_results=True, mark_qmark=True)
        actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True, mark_qmark=True)
        counts["lines"] += 1
        counts["marks_expected"] += expected.count(constants.QMARK_SENTINEL)
        counts["marks_seen"] += actual.count(constants.QMARK_SENTINEL)
        counts["marks_next_to_result"] += actual.count(constants.QMARK_SENTINEL + testlib.RESULT_OPEN)
        if actual != expected:
            counts["mismatches"] += 1
            return f"`=?` signal differs from the marked oracle: expected {expected!r}, shown {actual!r}"
        return None
    except Exception as error:
        raise RuntimeError(f"qmark_problem({text!r}) failed: {error}") from error


def strip_marks(text):
    """Remove the result markers from a decoded or expected line.

    Args:
        text: decoded text with RESULT_OPEN / RESULT_CLOSE markers.
    """
    try:
        return text.replace(testlib.RESULT_OPEN, "").replace(testlib.RESULT_CLOSE, "")
    except Exception as error:
        raise RuntimeError(f"strip_marks failed: {error}") from error


def run_bead_checks(shaper, display_map, oracle, lines, qmark_counts=None):
    """Check the ss01 soroban display (D39) on a sample of lines; return (cases, failures).

    With ss01 on, every line must still decode to the oracle's rendering (bead rods display as
    their digit) and no 7-segment result digit may remain; with ss01 off no bead rod may appear.

    Args:
        shaper: HarfBuzzShaper.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle.
        lines: input lines to check.
        qmark_counts: counters of the `=?` checks of a qmark font (v3 item 2.8), or None.
    """
    try:
        failures = []
        qmark_counts = new_qmark_counts() if qmark_counts is None else qmark_counts
        visible_digits = {f"{VISIBLE_RESULT_PREFIX}{value}" for value in range(testlib.constants.RADIX)}
        for text in lines:
            expected = oracle.render(text, mark_results=True)
            names, clusters, succeeded = shaper.shape_full(text, {BEAD_FEATURE: True})
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            problem = None
            if not succeeded:
                problem = "aborted with ss01"
            elif actual != expected:
                problem = "ss01 differs from oracle"
            elif visible_digits.intersection(names):
                problem = "ss01 left a 7-segment result digit"
            elif qmark_problem(names, clusters, text, display_map, oracle, qmark_counts):
                problem = "ss01: " + qmark_problem(names, clusters, text, display_map, oracle, new_qmark_counts())
            else:
                plain_names, _plain_clusters, _plain_ok = shaper.shape_full(text)
                if any(name.startswith(BEAD_PREFIX) for name in plain_names):
                    problem = "bead rod without ss01"
            if problem:
                failures.append({"input": text, "problem": problem, "expected": expected, "actual": actual})
        return len(lines), failures
    except Exception as error:
        raise RuntimeError(f"run_bead_checks failed: {error}") from error


def is_division_line(text):
    """Return True if a line holds a division operator (a candidate for the ss02 remainder form).

    Args:
        text: input line.
    """
    try:
        return any(operator_char in text for operator_char in testlib.DIV_OPERATORS)
    except Exception as error:
        raise RuntimeError(f"is_division_line failed: {error}") from error


def run_remainder_form_checks(shaper, display_map, oracle, division_lines, other_lines, variants=None,
                              qmark_counts=None):
    """Check the ss02 remainder form (D55); return (cases, failures).

    With ss02 on (alone and with ss01), every division line must decode to the remainder-form oracle
    (`17/5=3r2`) and keep no division point, barred digit or hidden remainder ligature (REMFORM_JOIN and
    REMFORM_SPLIT ran to the end); with ss01 too, no 7-segment result digit may remain. Every other line
    must be unchanged by ss02 (it touches division results only).

    Args:
        shaper: HarfBuzzShaper.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle of the font (decimal division form).
        division_lines: lines holding a division.
        other_lines: a sample of the other lines.
        variants: (features, beads) pairs to check the division lines with (default REMAINDER_VARIANTS).
        qmark_counts: counters of the `=?` checks of a qmark font (v3 item 2.8), or None.
    """
    try:
        variants = REMAINDER_VARIANTS if variants is None else variants
        qmark_counts = new_qmark_counts() if qmark_counts is None else qmark_counts
        remainder_oracle = testlib.build_oracle_pattern(
            testlib.OperandWidths(oracle.max_digits, oracle.addsub_digits, oracle.fraction_digits,
                                  oracle.chain_operands, div_digits=oracle.div_digits), oracle.boundary_mode,
            division_form=constants.DIVISION_FORM_REMAINDER)
        leftover_glyphs = ({inventory.division_point_glyph(inventory.VISIBLE_PREFIX, remainder)
                            for remainder in inventory.DIVISION_REMAINDERS}
                           | {inventory.barred_glyph(inventory.VISIBLE_PREFIX, value) for value in inventory.REPETEND_DIGITS}
                           | {inventory.remainder_form_glyph(remainder) for remainder in inventory.DIVISION_REMAINDERS})
        visible_digits = {f"{VISIBLE_RESULT_PREFIX}{value}" for value in range(constants.RADIX)}
        failures = []
        cases = 0
        for features, beads in variants:
            for text in division_lines:
                cases += 1
                expected = remainder_oracle.render(text, mark_results=True)
                names, clusters, succeeded = shaper.shape_full(text, features)
                actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
                problem = None
                if not succeeded:
                    problem = f"aborted with {sorted(features)}"
                elif actual != expected:
                    problem = f"{sorted(features)} differs from the remainder-form oracle"
                elif leftover_glyphs.intersection(names):
                    problem = f"{sorted(features)} left a division point, fraction or two-cell glyph"
                elif beads and visible_digits.intersection(names):
                    problem = "ss01 + ss02 left a 7-segment result digit"
                elif qmark_problem(names, clusters, text, display_map, remainder_oracle, qmark_counts):
                    problem = f"{sorted(features)}: `=?` signal differs from the marked remainder-form oracle"
                if problem:
                    failures.append({"input": text, "problem": problem, "expected": expected, "actual": actual})
        for text in other_lines:
            cases += 1
            expected = oracle.render(text, mark_results=True)
            names, clusters, succeeded = shaper.shape_full(text, {REMAINDER_FEATURE: True})
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            if not succeeded or actual != expected:
                failures.append({"input": text, "problem": "ss02 changed a line without a division",
                                 "expected": expected, "actual": actual})
        return cases, failures
    except Exception as error:
        raise RuntimeError(f"run_remainder_form_checks failed: {error}") from error


def run_suite(shaper, display_map, oracle, lines, expected_lines, qmark_counts=None):
    """Shape and check one suite; return (failures, abort count, oracle disagreements).

    A line passes when the decoded text (results marked) equals the oracle's rendering, and, for
    suites with hand-written expectations, also equals that expectation.

    Args:
        shaper: HarfBuzzShaper.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle.
        lines: input lines.
        expected_lines: None, or the hand-written expected rendering (unmarked) per line.
        qmark_counts: counters of the `=?` checks of a qmark font (v3 item 2.8), or None.
    """
    try:
        failures = []
        abort_count = 0
        qmark_counts = new_qmark_counts() if qmark_counts is None else qmark_counts
        for index, text in enumerate(lines):
            names, clusters, succeeded = shaper.shape_full(text)
            if not succeeded:
                abort_count += 1
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            problem = None
            if not succeeded:
                problem = "hb_shape_full aborted"
            elif actual != expected:
                problem = "differs from oracle"
            elif expected_lines is not None and strip_marks(actual) != expected_lines[index]:
                problem = "differs from hand-written expectation"
            else:
                problem = qmark_problem(names, clusters, text, display_map, oracle, qmark_counts)
            if problem:
                failures.append({"input": text, "problem": problem, "expected": expected,
                                 "hand_written": None if expected_lines is None else expected_lines[index],
                                 "actual": actual})
        return failures, abort_count
    except Exception as error:
        raise RuntimeError(f"run_suite failed: {error}") from error


def run_feature_variants(shaper, display_map, oracle, prefix):
    """Check rlig-only registration: calt/rclt off changes nothing, rlig off disables the
    calculator, and an Arabic script context prints the result once (decision D25).

    Args:
        shaper: HarfBuzzShaper.
        display_map: from testlib.load_display_map.
        oracle: testlib.Oracle.
        prefix: strict sentinel or nothing.
    """
    try:
        samples = [prefix + text for text in ("129+871=", "3-5=", "12\u00d79=", "17/5=")]
        failures = []
        checked = 0
        for label, features in (("calt off", {"calt": False}), ("calt+rclt off", {"calt": False, "rclt": False})):
            for text in samples:
                names, clusters = shaper.shape(text, features)
                actual = testlib.decode_glyphs(names, clusters, text, display_map)
                checked += 1
                if actual != oracle.render(text):
                    failures.append({"variant": label, "input": text, "actual": actual})
        for text in samples:
            names, clusters = shaper.shape(text, {"rlig": False})
            checked += 1
            if testlib.decode_glyphs(names, clusters, text, display_map) != text:
                failures.append({"variant": "rlig off must leave text untouched", "input": text})
        # Arabic context (D25: with calt+rclt+rlig the Arabic shaper printed the result twice).
        # After Arabic text, a browser puts the Arabic word in its own RTL bidi run and shapes the
        # LTR expression run (with the space that follows the word) as script=Arab, lang=ar:
        # those are the runs checked here. (A single LTR run with Arabic or Latin letters and
        # script=Arab is shaped in native RTL order by HarfBuzz; browsers never produce it.)
        arabic_cases = []
        for text in samples:
            arabic_cases.append(("script=Arab", text, None))
            arabic_cases.append(("script=Arab, lang=ar", text, ARABIC_LANGUAGE))
            arabic_cases.append(("after Arabic text: ' '+expression, script=Arab, lang=ar", " " + text,
                                 ARABIC_LANGUAGE))
            arabic_cases.append(("between Arabic words: ' '+expression+' ', script=Arab, lang=ar",
                                 " " + text + " ", ARABIC_LANGUAGE))
        for label, text, language in arabic_cases:
            buffer = shaper.uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.script = ARABIC_SCRIPT
            buffer.direction = LEFT_TO_RIGHT
            if language:
                buffer.language = language
            shaper.uharfbuzz.shape(shaper.font, buffer, {})
            names = [shaper.glyph_names[info.codepoint] for info in buffer.glyph_infos]
            clusters = [info.cluster for info in buffer.glyph_infos]
            checked += 1
            actual = testlib.decode_glyphs(names, clusters, text, display_map)
            # Strict has no features for right-to-left scripts (D41): no result there, on purpose.
            strict = oracle.boundary_mode == constants.BOUNDARY_STRICT
            expected = text if strict else oracle.render(text)
            if actual != expected:
                failures.append({"variant": f"{label} ({'no result in Strict' if strict else 'result must appear once'})",
                                 "input": text, "actual": actual})
        # Structural check (D25): the GSUB registers its lookups under rlig and nothing else. With the
        # sealed pipeline a duplicate registration no longer prints twice in HarfBuzz 15, so the
        # runtime checks above alone would not catch a regression to calt+rclt+rlig.
        # D39 and RT4-C refine it: the display features of constants.DISPLAY_FEATURES (ss01 BEADS,
        # smcp/pcap CAPS_LOWER, c2sc/c2pc CAPS_UPPER) may exist, each holding only display lookups,
        # and rlig must hold none of them.
        gsub_table = testlib.open_font(shaper.font_path)["GSUB"].table
        lookups_by_tag = {}
        for record in gsub_table.FeatureList.FeatureRecord:
            lookups_by_tag.setdefault(record.FeatureTag, set()).update(record.Feature.LookupListIndex)
        expected_tags = sorted(list(constants.FEATURE_TAGS) + list(constants.DISPLAY_FEATURE_TAGS))
        checked += 1
        if sorted(lookups_by_tag) != expected_tags:
            failures.append({"variant": f"GSUB features must be exactly {expected_tags}", "input": "",
                             "actual": sorted(lookups_by_tag)})
        else:
            rlig_indexes = lookups_by_tag[constants.FEATURE_TAGS[0]]
            display_indexes = set().union(*(lookups_by_tag[tag] for tag in constants.DISPLAY_FEATURE_TAGS))
            # The v3 prototype (display map K >= 2) adds KDIV_FORM under ss02 (research/v3-div-v2.md).
            grid_digits = oracle.div_digits if oracle.div_digits > 1 else None
            display_count = len(constants.display_lookups(grid_digits))
            checked += 1
            if len(display_indexes) != display_count or display_indexes & rlig_indexes:
                failures.append({"variant": "display features must hold only the display lookups, none of them in rlig",
                                 "input": "", "actual": sorted(display_indexes)})
        return {"cases": checked, "failures": failures}
    except Exception as error:
        raise RuntimeError(f"run_feature_variants failed: {error}") from error


def measure_timing(shaper, max_digits, prefix):
    """Return the median shaping time (microseconds) of a maximum-length expression per operator.

    Args:
        shaper: HarfBuzzShaper.
        max_digits: N.
        prefix: strict sentinel or nothing.
    """
    try:
        longest = "9" * max_digits
        samples = {
            "add": f"{longest}+{longest}=", "sub": f"1-{longest}=", "mul": f"{longest}*9=", "div": f"{longest}/7=",
            "div_17_5": "17/5=", "div_22_7": "22/7=",
            "mul_grid": f"{longest}*{longest}=", "mul_512": "512*512=",
            "short_add": "12+30=",
        }
        timings = {}
        for label, text in samples.items():
            durations = []
            for _ in range(200):
                started = time.perf_counter()
                shaper.shape(prefix + text)
                durations.append(time.perf_counter() - started)
            durations.sort()
            timings[label] = round(durations[len(durations) // 2] * 1e6, 1)
        return timings
    except Exception as error:
        raise RuntimeError(f"measure_timing failed: {error}") from error


# Per-worker state of the sharded run (filled by _init_suite_worker in each spawned worker).
_SUITE_WORKER = {}


def _init_suite_worker(font_path, display_path, boundary_mode):
    """Open this worker's own shaper, display map and oracle (testpool initializer).

    Args:
        font_path: TTF path.
        display_path: display-map path.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        max_digits, display_map = testlib.load_display_map(display_path)
        _SUITE_WORKER["display_map"] = display_map
        _SUITE_WORKER["oracle"] = testlib.build_oracle_pattern(max_digits, boundary_mode)
        _SUITE_WORKER["shaper"] = testlib.HarfBuzzShaper(font_path)
    except Exception as error:
        raise RuntimeError(f"_init_suite_worker failed: {error}") from error


def _run_suite_chunk(task):
    """Run run_suite on one contiguous chunk of one suite; return (suite index, failures, abort count,
    the chunk's `=?` counters).

    Args:
        task: (suite index, lines, expected lines or None).
    """
    try:
        suite_index, lines, expected_lines = task
        qmark_counts = new_qmark_counts()
        failures, abort_count = run_suite(_SUITE_WORKER["shaper"], _SUITE_WORKER["display_map"],
                                          _SUITE_WORKER["oracle"], lines, expected_lines, qmark_counts)
        return suite_index, failures, abort_count, qmark_counts
    except Exception as error:
        raise RuntimeError(f"_run_suite_chunk failed: {error}") from error


def run_suites_sharded(arguments, suites, jobs, shaper, display_map, oracle, qmark_counts=None):
    """Return [(failures, abort count)] per suite, the suites cut into chunks run by ``jobs`` workers.

    Chunks are contiguous and merged in order, so every failure list is exactly the sequential one.
    With one job every suite runs through run_suite in this process, as before.

    Args:
        arguments: parsed arguments (font, display, style).
        suites: list of (suite name, lines, expected lines or None) from build_suites.
        jobs: worker count.
        shaper: this process's HarfBuzzShaper (one job only).
        display_map: this process's display map (one job only).
        oracle: this process's oracle (one job only).
        qmark_counts: `=?` counters (v3 item 2.8) updated in place with every chunk's, or None.
    """
    try:
        qmark_counts = new_qmark_counts() if qmark_counts is None else qmark_counts
        if jobs <= 1:
            return [run_suite(shaper, display_map, oracle, lines, expected_lines, qmark_counts)
                    for _name, lines, expected_lines in suites]
        total_lines = sum(len(lines) for _name, lines, _expected in suites)
        chunk_size = max(1, -(-total_lines // (jobs * testpool.CHUNKS_PER_WORKER)))
        tasks = []
        for suite_index, (_name, lines, expected_lines) in enumerate(suites):
            for start in range(0, max(1, len(lines)), chunk_size):
                stop = start + chunk_size
                tasks.append((suite_index, lines[start:stop],
                              None if expected_lines is None else expected_lines[start:stop]))
        failures_per_suite = [[] for _suite in suites]
        aborts_per_suite = [0 for _suite in suites]
        chunk_results = testpool.map_ordered(_run_suite_chunk, tasks, jobs, _init_suite_worker,
                                             (arguments.font, arguments.display, STYLE_BOUNDARY[arguments.style]))
        for suite_index, failures, abort_count, chunk_qmark_counts in chunk_results:
            failures_per_suite[suite_index].extend(failures)
            aborts_per_suite[suite_index] += abort_count
            add_qmark_counts(qmark_counts, chunk_qmark_counts)
        return list(zip(failures_per_suite, aborts_per_suite))
    except Exception as error:
        raise RuntimeError(f"run_suites_sharded failed: {error}") from error


def _run_bead_chunk(lines):
    """Run run_bead_checks on one contiguous chunk of lines in a worker; return (cases, failures, the chunk's
    `=?` counters).

    Args:
        lines: input lines.
    """
    try:
        qmark_counts = new_qmark_counts()
        cases, failures = run_bead_checks(_SUITE_WORKER["shaper"], _SUITE_WORKER["display_map"],
                                          _SUITE_WORKER["oracle"], lines, qmark_counts)
        return cases, failures, qmark_counts
    except Exception as error:
        raise RuntimeError(f"_run_bead_chunk failed: {error}") from error


def run_bead_checks_sharded(arguments, lines, jobs, shaper, display_map, oracle, qmark_counts=None):
    """Return run_bead_checks(lines) computed by ``jobs`` workers on contiguous chunks, merged in order.

    Args:
        arguments: parsed arguments (font, display, style).
        lines: input lines.
        jobs: worker count.
        shaper: this process's HarfBuzzShaper (one job only).
        display_map: this process's display map (one job only).
        oracle: this process's oracle (one job only).
        qmark_counts: `=?` counters (v3 item 2.8) updated in place with every chunk's, or None.
    """
    try:
        qmark_counts = new_qmark_counts() if qmark_counts is None else qmark_counts
        if jobs <= 1:
            return run_bead_checks(shaper, display_map, oracle, lines, qmark_counts)
        chunk_results = testpool.map_ordered(_run_bead_chunk, testpool.split_chunks(lines, jobs), jobs,
                                             _init_suite_worker,
                                             (arguments.font, arguments.display, STYLE_BOUNDARY[arguments.style]))
        failures = [failure for _cases, chunk_failures, _counts in chunk_results for failure in chunk_failures]
        for _cases, _failures, chunk_qmark_counts in chunk_results:
            add_qmark_counts(qmark_counts, chunk_qmark_counts)
        return sum(cases for cases, _failures, _counts in chunk_results), failures
    except Exception as error:
        raise RuntimeError(f"run_bead_checks_sharded failed: {error}") from error


def _run_remainder_chunk(task):
    """Run run_remainder_form_checks on one chunk in a worker; return (cases, failures, the chunk's `=?`
    counters).

    Args:
        task: (variants, division lines, other lines).
    """
    try:
        variants, division_lines, other_lines = task
        qmark_counts = new_qmark_counts()
        cases, failures = run_remainder_form_checks(_SUITE_WORKER["shaper"], _SUITE_WORKER["display_map"],
                                                    _SUITE_WORKER["oracle"], division_lines, other_lines, variants,
                                                    qmark_counts)
        return cases, failures, qmark_counts
    except Exception as error:
        raise RuntimeError(f"_run_remainder_chunk failed: {error}") from error


def run_remainder_form_checks_sharded(arguments, division_lines, other_lines, jobs, shaper, display_map, oracle,
                                      qmark_counts=None):
    """Return run_remainder_form_checks(division_lines, other_lines) computed by ``jobs`` workers, merged in order.

    One run of chunks per variant over the division lines, then chunks of the other lines, so the failures
    come back in the sequential order (variant by variant, then the other lines).

    Args:
        arguments: parsed arguments (font, display, style).
        division_lines: lines holding a division.
        other_lines: a sample of the other lines.
        jobs: worker count.
        shaper: this process's HarfBuzzShaper (one job only).
        display_map: this process's display map (one job only).
        oracle: this process's oracle (one job only).
        qmark_counts: `=?` counters (v3 item 2.8) updated in place with every chunk's, or None.
    """
    try:
        qmark_counts = new_qmark_counts() if qmark_counts is None else qmark_counts
        if jobs <= 1:
            return run_remainder_form_checks(shaper, display_map, oracle, division_lines, other_lines,
                                             qmark_counts=qmark_counts)
        tasks = [((variant,), chunk, []) for variant in REMAINDER_VARIANTS
                 for chunk in testpool.split_chunks(division_lines, jobs)]
        tasks += [((), [], chunk) for chunk in testpool.split_chunks(other_lines, jobs)]
        chunk_results = testpool.map_ordered(_run_remainder_chunk, tasks, jobs, _init_suite_worker,
                                             (arguments.font, arguments.display, STYLE_BOUNDARY[arguments.style]))
        failures = [failure for _cases, chunk_failures, _counts in chunk_results for failure in chunk_failures]
        for _cases, _failures, chunk_qmark_counts in chunk_results:
            add_qmark_counts(qmark_counts, chunk_qmark_counts)
        return sum(cases for cases, _failures, _counts in chunk_results), failures
    except Exception as error:
        raise RuntimeError(f"run_remainder_form_checks_sharded failed: {error}") from error


def print_failures(failures):
    """Print the first few failures of a suite.

    Args:
        failures: list of failure dicts.
    """
    try:
        for failure in failures[:MAX_FAILURES_SHOWN]:
            print(f"    FAIL ({failure.get('problem', '')}) {failure['input']!r}\n"
                  f"      expected {failure.get('expected')!r}\n      actual   {failure.get('actual')!r}")
    except Exception as error:
        raise RuntimeError(f"print_failures failed: {error}") from error


def main(argv=None):
    """Run every suite and write the JSON report; return the process exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        boundary_mode = STYLE_BOUNDARY[arguments.style]
        max_digits, display_map = testlib.load_display_map(arguments.display)
        oracle = testlib.build_oracle_pattern(max_digits, boundary_mode)
        shaper = testlib.HarfBuzzShaper(arguments.font)
        prefix = sentinel_prefix(boundary_mode)
        suites = build_suites(arguments, max_digits, boundary_mode)
        report = {"font": arguments.font, "style": arguments.style, "boundary": boundary_mode,
                  "max_digits": max_digits, "seed": arguments.seed,
                  "harfbuzz_in_process": shaper.uharfbuzz.version_string(), "suites": {}}
        total_cases = 0
        total_failures = 0
        total_aborts = 0
        qmark_counts = new_qmark_counts()
        started = time.perf_counter()
        label = f"[{arguments.style} hb {report['harfbuzz_in_process']}]"
        if getattr(arguments, "sample_every", 1) > 1:
            report["exhaustive_sample_every"] = arguments.sample_every
            print(f"QUICK MODE: every {arguments.sample_every}th exhaustive line only - NOT a release check")
        suite_results = run_suites_sharded(arguments, suites, testpool.resolve_jobs(arguments.jobs), shaper,
                                           display_map, oracle, qmark_counts)
        for (suite_name, lines, expected_lines), (failures, abort_count) in zip(suites, suite_results):
            report["suites"][suite_name] = {"cases": len(lines), "passed": len(lines) - len(failures),
                                            "aborts": abort_count, "failures": failures[:50]}
            total_cases += len(lines)
            total_failures += len(failures)
            total_aborts += abort_count
            print(f"{label} {suite_name:13s} {len(lines) - len(failures):7d}/{len(lines):<7d} aborts {abort_count}")
            print_failures(failures)
        report["seconds_in_process"] = round(time.perf_counter() - started, 2)

        # Cross-check a sample with the hb-shape CLI (a different HarfBuzz version).
        sample_source = testlib.make_random_source(arguments.seed + 1)
        all_lines = [text for _, lines, _ in suites for text in lines if "\n" not in text and "\t" not in text]
        cli_lines = sample_source.sample(all_lines, min(CLI_SAMPLE_SIZE, len(all_lines)))
        os.makedirs(SCRATCH_DIR, exist_ok=True)
        # Per process (D-FAST): concurrent runs (run_all.sh --parallel, other checkouts) must not share it.
        scratch_file = os.path.join(SCRATCH_DIR, f"hb_cli_cases_{arguments.style}-{os.getpid()}.txt")
        cli_results = testlib.shape_with_cli(arguments.font, cli_lines, scratch_file)
        if os.path.exists(scratch_file):
            os.remove(scratch_file)
        cli_failures = []
        for text, (names, clusters) in zip(cli_lines, cli_results):
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            if actual != expected:
                cli_failures.append({"input": text, "expected": expected, "actual": actual})
            elif qmark_problem(names, clusters, text, display_map, oracle, qmark_counts):
                cli_failures.append({"input": text, "expected": oracle.render(text, True, True),
                                     "actual": testlib.decode_glyphs(names, clusters, text, display_map, True, True)})
        report["hb_shape_cli"] = {"cases": len(cli_lines), "passed": len(cli_lines) - len(cli_failures),
                                  "failures": cli_failures[:50]}
        print(f"[hb-shape CLI] sample      {len(cli_lines) - len(cli_failures):7d}/{len(cli_lines):<7d}")
        print_failures(cli_failures)
        total_failures += len(cli_failures)

        variants = run_feature_variants(shaper, display_map, oracle, prefix)
        report["feature_variants"] = variants
        total_failures += len(variants["failures"])
        print(f"[features] rlig-only checks {variants['cases'] - len(variants['failures'])}/{variants['cases']}")
        for failure in variants["failures"]:
            print(f"    FAIL {failure}")
        bead_source = testlib.make_random_source(arguments.seed + 2)
        bead_lines = bead_source.sample(all_lines, min(BEAD_SAMPLE_SIZE, len(all_lines)))
        bead_cases, bead_failures = run_bead_checks_sharded(arguments, bead_lines, testpool.resolve_jobs(arguments.jobs),
                                                            shaper, display_map, oracle, qmark_counts)
        report["bead_display"] = {"cases": bead_cases, "passed": bead_cases - len(bead_failures),
                                  "failures": bead_failures[:50]}
        total_failures += len(bead_failures)
        print(f"[ss01 beads] sample        {bead_cases - len(bead_failures):7d}/{bead_cases:<7d}")
        print_failures(bead_failures)
        division_lines = [text for text in all_lines if is_division_line(text)]
        other_lines = [text for text in all_lines if not is_division_line(text)]
        remainder_source = testlib.make_random_source(arguments.seed + 3)
        other_sample = remainder_source.sample(other_lines, min(REMAINDER_SAMPLE_SIZE, len(other_lines)))
        remainder_cases, remainder_failures = run_remainder_form_checks_sharded(
            arguments, division_lines, other_sample, testpool.resolve_jobs(arguments.jobs), shaper, display_map, oracle,
            qmark_counts)
        report["remainder_form"] = {"cases": remainder_cases, "passed": remainder_cases - len(remainder_failures),
                                    "failures": remainder_failures[:50]}
        total_failures += len(remainder_failures)
        print(f"[ss02 remainder] all /      {remainder_cases - len(remainder_failures):7d}/{remainder_cases:<7d}")
        print_failures(remainder_failures)
        if testlib.has_qmark(display_map):
            report["qmark"] = qmark_counts
            print(f"[qmark] `=?` checks: {qmark_counts['lines']} lines, {qmark_counts['marks_seen']} marks seen, "
                  f"{qmark_counts['marks_expected']} expected, {qmark_counts['marks_next_to_result']} next to a "
                  f"result, {qmark_counts['mismatches']} mismatches")
        report["median_shaping_microseconds"] = measure_timing(shaper, max_digits, prefix)
        print(f"[timing] median microseconds per line: {report['median_shaping_microseconds']}")
        report["total_cases"] = total_cases + len(cli_lines) + variants["cases"] + bead_cases + remainder_cases
        report["total_failures"] = total_failures
        report["total_aborts"] = total_aborts
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"TOTAL {arguments.style}: {report['total_cases'] - total_failures}/{report['total_cases']} passed, "
              f"{total_aborts} aborts -> {arguments.report}")
        return 0 if total_failures == 0 and total_aborts == 0 else 1
    except Exception as error:
        raise RuntimeError(f"test_harfbuzz main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
