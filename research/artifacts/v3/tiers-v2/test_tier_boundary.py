#!/usr/bin/env python3
"""Tier-boundary suite for the tiered + / - rods on the v2 engine (research/v3-tiers-v2.md).

Usage:
    python3 research/artifacts/v3/tiers-v2/test_tier_boundary.py --font F.ttf --display F.display.json
                                                                 [--random 2000] [--seed 7] [--report PATH]

Every line is shaped with uharfbuzz and decoded with the display map; it must equal the Python oracle
(glyphcalc/tests/testlib.py). Cases:
    pairs      every (|A|, |B|) with lengths in BOUNDARY_LENGTHS (around W1, and up to W + 1) for
               + - and U+2212, with random digits and with all-nines / power-of-ten operands
               (carries and borrows across column W1+1)
    chains     3 and 4 operands, one long operand (W1 + 1 or W digits) in every position, the
               others short; mixed operators; a signed first operand; decimals
    packed     several expressions on one line, short and long mixed
    random     random chains whose integer parts straddle W1 (lengths 1 .. W)
The report counts passes per group and lists the first failures.
"""

import argparse
import json
import os
import sys

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR))))
TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
sys.path.insert(0, TESTS_DIR)

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

DEFAULT_RANDOM = 2000
DEFAULT_SEED = 7
DEFAULT_REPORT = os.path.join(ARTIFACT_DIR, "results", "tier_boundary.json")
FAILURES_KEPT = 20
OPERATORS = ("+", "-", "\u2212")
CHAIN_OPERATORS = ("+", "\u2212")
GROUP_PAIRS = "pairs"
GROUP_CHAINS = "chains"
GROUP_PACKED = "packed"
GROUP_RANDOM = "random"
SPACE = " "
EQUAL = "="
SIGN = "-"


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", required=True)
        parser.add_argument("--display", required=True)
        parser.add_argument("--random", type=int, default=DEFAULT_RANDOM)
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--report", default=DEFAULT_REPORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def boundary_lengths(tier1_digits, addsub_digits):
    """Return the operand lengths that sit on both sides of the tier boundary and of W.

    Args:
        tier1_digits: W1.
        addsub_digits: W.
    """
    try:
        lengths = {1, 2, tier1_digits - 1, tier1_digits, tier1_digits + 1, tier1_digits + 2,
                   2 * tier1_digits, addsub_digits - 1, addsub_digits, addsub_digits + 1}
        return sorted(length for length in lengths if length >= 1)
    except Exception as error:
        raise RuntimeError(f"boundary_lengths failed: {error}") from error


def operand_forms(random_source, length):
    """Return operands of one length: random digits, all nines, a power of ten and 10^k - 1 + 1 style.

    Args:
        random_source: random.Random.
        length: number of digits.
    """
    try:
        forms = [testlib.random_number_text(random_source, length), "9" * length]
        if length > 1:
            forms.append("1" + "0" * (length - 1))
        return forms
    except Exception as error:
        raise RuntimeError(f"operand_forms failed: {error}") from error


def signed_prefix():
    """Return the text before a signed chain in Regular (D54: a space licenses the sign)."""
    try:
        return SPACE
    except Exception as error:
        raise RuntimeError(f"signed_prefix failed: {error}") from error


def pair_lines(random_source, lengths):
    """Return every (|A|, |B|) pair line over the boundary lengths and the three operators.

    Args:
        random_source: random.Random.
        lengths: operand lengths.
    """
    try:
        lines = []
        for left_length in lengths:
            for right_length in lengths:
                left_forms = operand_forms(random_source, left_length)
                right_forms = operand_forms(random_source, right_length)
                for operator in OPERATORS:
                    for left_text, right_text in zip(left_forms, right_forms):
                        lines.append(f"{left_text}{operator}{right_text}{EQUAL}")
        return lines
    except Exception as error:
        raise RuntimeError(f"pair_lines failed: {error}") from error


def chain_lines(random_source, tier1_digits, addsub_digits):
    """Return chains of 3 and 4 operands with one long operand in every position.

    Args:
        random_source: random.Random.
        tier1_digits: W1.
        addsub_digits: W.
    """
    try:
        lines = []
        for operand_count in (3, 4):
            for long_position in range(operand_count):
                for long_length in (tier1_digits + 1, addsub_digits):
                    for fraction in ("", ".5", ".99999999"):
                        operands = [testlib.random_number_text(random_source, random_source.randint(1, tier1_digits))
                                    for _index in range(operand_count)]
                        operands[long_position] = "9" * long_length + fraction
                        operators = [random_source.choice(CHAIN_OPERATORS) for _index in range(operand_count - 1)]
                        body = operands[0] + "".join(op_char + operand for op_char, operand
                                                     in zip(operators, operands[1:])) + EQUAL
                        lines.append(body)
                        lines.append(signed_prefix() + SIGN + body)
        return lines
    except Exception as error:
        raise RuntimeError(f"chain_lines failed: {error}") from error


def packed_lines(tier1_digits):
    """Return lines with several expressions, short and long mixed.

    Args:
        tier1_digits: W1.
    """
    try:
        long_text = "9" * (tier1_digits + 1)
        short_text = "9" * tier1_digits
        return [
            f"1+1= {long_text}+1= 2-3= {short_text}+{short_text}=",
            f"{long_text}-{long_text}= 5\u22127= {long_text}+{long_text}+{long_text}+{long_text}=",
            SPACE.join(["12+30="] * 20 + [f"{long_text}+1="] + ["1.5+2.25="] * 20),
        ]
    except Exception as error:
        raise RuntimeError(f"packed_lines failed: {error}") from error


def random_lines(random_source, count, tier1_digits, addsub_digits):
    """Return random chains whose integer parts straddle W1.

    Args:
        random_source: random.Random.
        count: number of lines.
        tier1_digits: W1.
        addsub_digits: W.
    """
    try:
        lines = []
        for _index in range(count):
            operand_count = random_source.randint(2, constants.DEFAULT_CHAIN_OPERANDS)
            operands = []
            for _operand in range(operand_count):
                near = random_source.random() < 0.6
                length = (random_source.randint(max(1, tier1_digits - 2), tier1_digits + 3) if near
                          else random_source.randint(1, addsub_digits))
                text = testlib.random_number_text(random_source, length)
                if random_source.random() < 0.3:
                    fraction_length = random_source.randint(1, constants.DEFAULT_FRACTION_DIGITS)
                    text += "." + testlib.random_number_text(random_source, fraction_length)
                operands.append(text)
            operators = [random_source.choice(CHAIN_OPERATORS) for _operand in range(operand_count - 1)]
            body = operands[0] + "".join(op_char + operand for op_char, operand in zip(operators, operands[1:])) + EQUAL
            lines.append(signed_prefix() + SIGN + body if random_source.random() < 0.25 else body)
        return lines
    except Exception as error:
        raise RuntimeError(f"random_lines failed: {error}") from error


def run_group(shaper, display_map, oracle, lines):
    """Shape every line and compare it with the oracle; return (passed, failures).

    Args:
        shaper: testlib.HarfBuzzShaper.
        display_map: glyph name -> text.
        oracle: testlib.Oracle.
        lines: input lines.
    """
    try:
        passed, failures = 0, []
        for text in lines:
            names, clusters = shaper.shape(text)
            shown = testlib.decode_glyphs(names, clusters, text, display_map)
            expected = testlib.expected_rendering(text, oracle)
            if shown == expected:
                passed += 1
            elif len(failures) < FAILURES_KEPT:
                failures.append({"input": text[:200], "shown": shown[-200:], "expected": expected[-200:]})
        return passed, failures
    except Exception as error:
        raise RuntimeError(f"run_group failed: {error}") from error


def main(argv=None):
    """Run every group and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        widths, display_map = testlib.load_display_map(arguments.display)
        _top_level, tier1_digits = testlib.build_options(arguments.display)
        tier1_digits = tier1_digits or constants.PROTOTYPE_TIER1_DIGITS
        addsub_digits = widths.addsub
        oracle = testlib.build_oracle_pattern(widths, constants.BOUNDARY_LOOSE)
        shaper = testlib.HarfBuzzShaper(arguments.font)
        random_source = testlib.make_random_source(arguments.seed)
        groups = {
            GROUP_PAIRS: pair_lines(random_source, boundary_lengths(tier1_digits, addsub_digits)),
            GROUP_CHAINS: chain_lines(random_source, tier1_digits, addsub_digits),
            GROUP_PACKED: packed_lines(tier1_digits),
            GROUP_RANDOM: random_lines(random_source, arguments.random, tier1_digits, addsub_digits),
        }
        report = {"font": arguments.font, "tier1_digits": tier1_digits, "addsub_digits": addsub_digits,
                  "harfbuzz": shaper.uharfbuzz.version_string(), "groups": {}}
        total_passed, total_cases = 0, 0
        for name, lines in groups.items():
            passed, failures = run_group(shaper, display_map, oracle, lines)
            report["groups"][name] = {"passed": passed, "cases": len(lines), "failures": failures}
            total_passed += passed
            total_cases += len(lines)
            print(f"[tier-boundary] {name:8s} {passed}/{len(lines)}")
            for failure in failures[:3]:
                print(f"    {failure['input'][:70]!r} -> {failure['shown'][-60:]!r} expected {failure['expected'][-60:]!r}")
        report["passed"], report["cases"] = total_passed, total_cases
        os.makedirs(os.path.dirname(os.path.abspath(arguments.report)), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        print(f"TOTAL {total_passed}/{total_cases} -> {arguments.report}")
        return 0 if total_passed == total_cases else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
