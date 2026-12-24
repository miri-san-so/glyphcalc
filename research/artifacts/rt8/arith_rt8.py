#!/usr/bin/env python3
"""RT8 focus 1: three-digit divisors at the edges, checked against an expectation computed here with
fractions.Fraction and an own long division (remainder cycle detection), NOT with testlib.Oracle.

Display option (c) (research/v3-div-v2.md, D58), as this script models it:
  - B = 0 (any number of zeros up to K digits): `E`;
  - exact quotient: the integer;
  - one-digit B (D55): the exact decimal, the repetend digits each followed by U+0305;
  - 2..K-digit B (leading zeros count as digits): the exact decimal with the bar when pre-period + period <= 8,
    else the integer part, '.', the first 8 fraction digits truncated and U+2026;
  - ss02: `q` or `qrR`;
  - A of more than 20 digits or B of more than K digits: nothing.

Every line is shaped with uharfbuzz on the K = 3 candidate (Regular, Strict, LCD; plain and ss02) and the seen
text compared with the expectation; the testlib Oracle's rendering is recorded too, so a disagreement between the
Oracle and this script shows up as its own count.

Usage: python3 research/artifacts/rt8/arith_rt8.py [--random N] [--jobs 2] [--out arith]
"""

import argparse
import concurrent.futures
import json
import os
import random
import sys
import time
from fractions import Fraction

import rt8lib
from rt8lib import constants, testlib

SLASH = "/"
DIVIDE = "\u00f7"
EQUAL = "="
OVERLINE = "\u0305"
ELLIPSIS = "\u2026"
ERROR_TEXT = "E"
REMAINDER_TEXT = "r"
FRACTION_DIGITS = 8
MAX_A = 20
MAX_B = 3
EXAMPLES = 40
SS02 = {"ss02": True}


def long_division(numerator, denominator):
    """Return (digits, pre-period length, period length) of the fraction part of numerator/denominator,
    by remainder cycle detection (independent of the number theory the Oracle uses).

    Args:
        numerator: remainder, 0 < numerator < denominator.
        denominator: divisor > 0.
    """
    try:
        seen_at, digits, remainder = {}, [], numerator
        while remainder and remainder not in seen_at:
            seen_at[remainder] = len(digits)
            remainder *= 10
            digits.append(remainder // denominator)
            remainder %= denominator
        if not remainder:
            return digits, len(digits), 0
        start = seen_at[remainder]
        return digits, start, len(digits) - start
    except Exception as error:
        raise RuntimeError(f"long_division({numerator}, {denominator}) failed: {error}") from error


def expected_result(left_text, right_text, ss02=False):
    """Return the result text a correct font shows after '=' ('' for no result).

    Args:
        left_text: digits of A as typed.
        right_text: digits of B as typed.
        ss02: remainder form.
    """
    try:
        if not 1 <= len(left_text) <= MAX_A or not 1 <= len(right_text) <= MAX_B:
            return ""
        left_value, right_value = int(left_text), int(right_text)
        if right_value == 0:
            return ERROR_TEXT
        value = Fraction(left_value, right_value)
        quotient = value.numerator // value.denominator
        remainder_value = left_value - quotient * right_value
        if ss02:
            return f"{quotient}{REMAINDER_TEXT}{remainder_value}" if remainder_value else str(quotient)
        if value.denominator == 1:
            return str(quotient)
        fraction = value - quotient
        digits, pre_period, period = long_division(fraction.numerator, fraction.denominator)
        if len(right_text) == 1 or pre_period + period <= FRACTION_DIGITS:
            fixed = "".join(str(digit) for digit in digits[:pre_period])
            barred = "".join(str(digit) + OVERLINE for digit in digits[pre_period:pre_period + period])
            return f"{quotient}.{fixed}{barred}"
        first = []
        remainder = fraction.numerator
        for _index in range(FRACTION_DIGITS):
            remainder *= 10
            first.append(str(remainder // fraction.denominator))
            remainder %= fraction.denominator
        return f"{quotient}.{''.join(first)}{ELLIPSIS}"
    except Exception as error:
        raise RuntimeError(f"expected_result({left_text}, {right_text}) failed: {error}") from error


def expected_line(prefix, left_text, operator, right_text, ss02=False):
    """Return (input line, expected rendering with result brackets).

    Args:
        prefix: style start marker.
        left_text: A.
        operator: '/' or U+00F7.
        right_text: B.
        ss02: remainder form.
    """
    try:
        text = f"{prefix}{left_text}{operator}{right_text}{EQUAL}"
        result = expected_result(left_text, right_text, ss02)
        rendering = text + (f"{testlib.RESULT_OPEN}{result}{testlib.RESULT_CLOSE}" if result else "")
        return text, rendering
    except Exception as error:
        raise RuntimeError(f"expected_line failed: {error}") from error


def near_limit_pairs():
    """Return (A, B) with 3-digit B whose expansion has pre-period + period of 7, 8, 9 and 10, a few per
    value (the boundary between the barred and the cut display), plus period 6 and pre-period 3 extremes.
    """
    try:
        buckets = {}
        for right_value in range(100, 1000):
            for numerator in (1, 2, 3, right_value - 1, right_value // 2 + 1, right_value // 3 + 1):
                if not 0 < numerator < right_value:
                    continue
                _digits, pre_period, period = long_division(numerator, right_value)
                total = pre_period + period
                if total in (7, 8, 9, 10) or (pre_period >= 3 and period >= 5):
                    key = (total, pre_period)
                    if len(buckets.setdefault(key, [])) < 6:
                        buckets[key].append((str(numerator), str(right_value)))
        return [pair for pairs in buckets.values() for pair in pairs]
    except Exception as error:
        raise RuntimeError(f"near_limit_pairs failed: {error}") from error


def edge_pairs(random_source, random_count):
    """Return the (A, B, label) cases of the edge corpus.

    Args:
        random_source: random.Random.
        random_count: random 1..20 digit A over random 3-digit B.
    """
    try:
        cases = []
        for right_value in range(100, 1000):
            right_text = str(right_value)
            cases.append(("1", right_text, "every B, A=1"))
            cases.append((str(right_value - 1), right_text, "every B, A=B-1"))
            cases.append((str(right_value * 7 + right_value // 2), right_text, "every B, A=7.5B"))
        for right_text in ("100", "999", "101", "125", "128", "256", "500", "625", "999", "998", "997", "111", "143",
                           "777", "007", "070", "700", "001", "010", "099", "009", "000", "00", "0", "01", "05"):
            for left_text in ("0", "1", "5", "9", "10", "99", "100", "999", "1000", "12345", "00000", "007",
                              "1" * 20, "9" * 20, "0" * 20, "0" * 19 + "1", "1" + "0" * 19, "12345678901234567890",
                              "9" * 19, "9" * 21, "1" * 21):
                cases.append((left_text, right_text, "grid edges"))
        for right_text in ("0007", "0000", "1000", "0100", "9999", "1234", "00007"):
            for left_text in ("5", "1", "12345678901234567890"):
                cases.append((left_text, right_text, "B of 4+ digits (nothing)"))
        for length in range(1, MAX_A + 2):
            for _repeat in range(12):
                left_text = str(random_source.randint(10 ** (length - 1) if length > 1 else 0, 10 ** length - 1))
                right_text = str(random_source.randint(100, 999))
                cases.append((left_text, right_text, f"|A|={length}"))
                cases.append((left_text, str(random_source.randint(1, 99)).zfill(3), f"|A|={length} B with 0s"))
        for left_text, right_text in near_limit_pairs():
            cases.append((left_text, right_text, "near the 8-digit limit"))
            cases.append((str(int(left_text) + 1000 * int(right_text)), right_text, "near the 8-digit limit, q>0"))
        for left_text in ("1", "12", "123", "1234"):
            for right_text in ("123", "999", "500", "250", "300"):
                cases.append((left_text, right_text, "B longer or equal A"))
        for _index in range(random_count):
            left_text = str(random_source.randint(0, 10 ** random_source.randint(1, MAX_A) - 1))
            right_text = str(random_source.randint(0, 999)).zfill(random_source.choice((1, 2, 3, 3, 3)))
            cases.append((left_text, right_text, "random"))
        return cases
    except Exception as error:
        raise RuntimeError(f"edge_pairs failed: {error}") from error


def run_chunk(task):
    """Worker: shape one chunk of cases for one style; return the tally.

    Args:
        task: {"style", "cases"}.
    """
    try:
        font = rt8lib.Font(rt8lib.RELEASE_K3, task["style"])
        prefix = rt8lib.style_prefix(task["style"])
        tally = {"shapes": 0, "match": 0, "mismatch": 0, "oracle_disagrees_with_script": 0, "aborted": 0,
                 "examples": [], "oracle_examples": [], "by_label": {}}
        for left_text, right_text, label in task["cases"]:
            for operator in (SLASH, DIVIDE):
                for ss02 in (False, True):
                    text, wanted = expected_line(prefix, left_text, operator, right_text, ss02)
                    seen, aborted = font.shape(text, SS02 if ss02 else None)
                    oracle = font.expected(text, ss02)
                    tally["shapes"] += 1
                    tally["aborted"] += int(aborted)
                    row = tally["by_label"].setdefault(label, [0, 0])
                    row[0] += 1
                    if seen == wanted:
                        tally["match"] += 1
                    else:
                        tally["mismatch"] += 1
                        row[1] += 1
                        if len(tally["examples"]) < EXAMPLES:
                            tally["examples"].append({"input": text, "ss02": ss02, "seen": seen, "wanted": wanted,
                                                      "oracle": oracle})
                    if oracle != wanted:
                        tally["oracle_disagrees_with_script"] += 1
                        if len(tally["oracle_examples"]) < EXAMPLES:
                            tally["oracle_examples"].append({"input": text, "ss02": ss02, "oracle": oracle,
                                                             "wanted": wanted})
        return task["style"], tally
    except Exception as error:
        raise RuntimeError(f"run_chunk({task['style']}) failed: {error}") from error


def main(argv=None):
    """Run the arithmetic edge check and write results/<out>.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--random", type=int, default=3000)
        parser.add_argument("--jobs", type=int, default=2)
        parser.add_argument("--seed", type=int, default=8031)
        parser.add_argument("--out", default="arith")
        arguments = parser.parse_args(argv)
        started = time.time()
        cases = edge_pairs(random.Random(arguments.seed), arguments.random)
        tasks = [{"style": style, "cases": cases[part::4]}
                 for style in rt8lib.STYLES + (rt8lib.STYLE_LCD,) for part in range(4)]
        totals = {}
        with concurrent.futures.ProcessPoolExecutor(max_workers=arguments.jobs) as pool:
            for style, tally in pool.map(run_chunk, tasks):
                total = totals.setdefault(style, {"shapes": 0, "match": 0, "mismatch": 0,
                                                  "oracle_disagrees_with_script": 0, "aborted": 0, "examples": [],
                                                  "oracle_examples": [], "by_label": {}})
                for key in ("shapes", "match", "mismatch", "oracle_disagrees_with_script", "aborted"):
                    total[key] += tally[key]
                total["examples"] += tally["examples"][:max(EXAMPLES - len(total["examples"]), 0)]
                total["oracle_examples"] += tally["oracle_examples"][:max(EXAMPLES - len(total["oracle_examples"]), 0)]
                for label, (count, bad) in tally["by_label"].items():
                    row = total["by_label"].setdefault(label, [0, 0])
                    row[0] += count
                    row[1] += bad
        report = {"seconds": round(time.time() - started, 1), "cases": len(cases), "seed": arguments.seed,
                  "styles": totals}
        rt8lib.ensure_dir(rt8lib.RESULTS)
        with open(os.path.join(rt8lib.RESULTS, f"{arguments.out}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        for style, total in totals.items():
            print(style, {key: total[key] for key in ("shapes", "match", "mismatch",
                                                      "oracle_disagrees_with_script", "aborted")})
            for example in total["examples"][:8]:
                print("  ", example)
            for example in total["oracle_examples"][:4]:
                print("  oracle:", example)
        print("seconds", report["seconds"])
        return 0
    except Exception as error:
        print(f"arith_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
