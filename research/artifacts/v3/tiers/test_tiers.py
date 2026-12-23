#!/usr/bin/env python3
"""Targeted HarfBuzz (uharfbuzz) suite for the tiered + / - rods, against the Python oracle.

Usage:
    python3 research/artifacts/v3/tiers/test_tiers.py [--fonts baseline,10,20,40,20-Strict] [--seed S]
                                                      [--per-pair 8] [--multi 300] [--report PATH]

Suites per font (W1 read from the font's display map; W2 = 169):
    pairs    every (|A|, |B|) with lengths in {1, W1-1, W1, W1+1, W1+2, 100, 168, 169, 170}, for + and -:
             random operands, carry / borrow chains through columns W1 and W1+1 (all nines, powers
             of ten), operands without carries, A < B (negative results)
    zeros    operands with leading zeros whose typed length crosses W1 (long tier, short value)
    multi    lines of 2..5 expressions mixing short and long sums / differences, x and /
Every line must decode to the oracle's rendering and no shaping may abort.
"""

import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import tiers_constants  # noqa: E402
import constants  # noqa: E402
import testlib  # noqa: E402
import test_harfbuzz  # noqa: E402

DEFAULT_SEED = 3101
DEFAULT_PER_PAIR_RANDOM = 3
DEFAULT_MULTI = 300
DEFAULT_FONTS = "baseline,10,20,40,20-Strict"
FONT_STYLE_SEPARATOR = "-"
LONG_LENGTHS = (100, 168, 169, 170)
MAX_SHOWN = 5
MULTI_SHORT_OPERATORS = ("*", "\u00d7", "/", "\u00f7")
REPORT_PATH = os.path.join(tiers_constants.RESULTS_DIR, "test_tiers.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--fonts", default=DEFAULT_FONTS,
                            help="comma-separated: 'baseline' or W1 values, optionally '-Strict'")
        parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
        parser.add_argument("--per-pair", type=int, default=DEFAULT_PER_PAIR_RANDOM, help="random cases per pair")
        parser.add_argument("--multi", type=int, default=DEFAULT_MULTI)
        parser.add_argument("--report", default=REPORT_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def font_entry(label):
    """Return (font path, display path, style name) of a font label ('baseline', '20', '20-Strict').

    Args:
        label: font label.
    """
    try:
        if label == tiers_constants.BASELINE_LABEL:
            return tiers_constants.BASELINE_FONT, tiers_constants.BASELINE_DISPLAY, constants.STYLE_REGULAR
        tier1_text, _separator, style = label.partition(FONT_STYLE_SEPARATOR)
        style = style or constants.STYLE_REGULAR
        base = os.path.join(tiers_constants.BUILD_DIR,
                            tiers_constants.FONT_BASENAME_TEMPLATE.format(tier1=int(tier1_text), style=style))
        return base + tiers_constants.TTF_SUFFIX, base + tiers_constants.DISPLAY_SUFFIX, style
    except Exception as error:
        raise RuntimeError(f"font_entry({label}) failed: {error}") from error


def tier1_of(display_path):
    """Return W1 of a font from its display map (None for the baseline font, which has no tiers).

    Args:
        display_path: path of the .display.json.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            return json.load(display_file).get("tier1_digits")
    except Exception as error:
        raise RuntimeError(f"tier1_of({display_path}) failed: {error}") from error


def test_lengths(tier1_digits):
    """Return the sorted operand lengths of the pair suite for W1.

    Args:
        tier1_digits: W1.
    """
    try:
        candidates = {1, tier1_digits - 1, tier1_digits, tier1_digits + 1, tier1_digits + 2, *LONG_LENGTHS}
        return sorted(length for length in candidates if length >= 1)
    except Exception as error:
        raise RuntimeError(f"test_lengths({tier1_digits}) failed: {error}") from error


def digits_text(random_source, length, low=0, high=9, leading_low=1):
    """Return a random number of ``length`` digits drawn from [low, high], leading digit >= leading_low.

    Args:
        random_source: random.Random.
        length: digit count.
        low: smallest digit.
        high: largest digit.
        leading_low: smallest leading digit.
    """
    try:
        leading = str(random_source.randint(max(leading_low, low, 1 if length > 1 else 0), high))
        return leading + "".join(str(random_source.randint(low, high)) for _ in range(length - 1))
    except Exception as error:
        raise RuntimeError(f"digits_text({length}) failed: {error}") from error


def pair_operands(random_source, length_a, length_b, operator_char, per_pair):
    """Return the (A, B) operand texts of one (|A|, |B|) pair and operator.

    Args:
        random_source: random.Random.
        length_a: |A|.
        length_b: |B|.
        operator_char: '+' or '-'.
        per_pair: random cases.
    """
    try:
        operands = [(digits_text(random_source, length_a), digits_text(random_source, length_b))
                    for _ in range(per_pair)]
        nines_a, nines_b = "9" * length_a, "9" * length_b
        power_a, power_b = "1" + "0" * (length_a - 1), "1" + "0" * (length_b - 1)
        if operator_char == tiers_constants.CHAR_PLUS:
            # Carry chains through every column (so through W1 -> W1+1), and no carries at all.
            operands += [(nines_a, digits_text(random_source, length_b)), (digits_text(random_source, length_a), nines_b),
                         (nines_a, nines_b),
                         (digits_text(random_source, length_a, 0, 4), digits_text(random_source, length_b, 0, 4))]
        else:
            # Borrow chains (10..0 - b, a - 99..9), no borrows, and negative results (A < B).
            operands += [(power_a, digits_text(random_source, length_b)), (digits_text(random_source, length_a), nines_b),
                         (power_a, nines_b),
                         (digits_text(random_source, length_a, 5, 9), digits_text(random_source, length_b, 0, 4))]
            if length_a == length_b:
                first, second = sorted((digits_text(random_source, length_a), digits_text(random_source, length_b)))
                operands.append((first, second))
                operands.append((power_a, nines_b))
        return operands
    except Exception as error:
        raise RuntimeError(f"pair_operands({length_a}, {length_b}) failed: {error}") from error


def pair_lines(random_source, tier1_digits, per_pair, prefix):
    """Return the pair suite: every (|A|, |B|) over test_lengths(W1), + and -.

    Args:
        random_source: random.Random.
        tier1_digits: W1.
        per_pair: random cases per pair.
        prefix: strict sentinel or nothing.
    """
    try:
        lines = []
        lengths = test_lengths(tier1_digits)
        for length_a in lengths:
            for length_b in lengths:
                for operator_char in (tiers_constants.CHAR_PLUS, tiers_constants.CHAR_MINUS):
                    for left, right in pair_operands(random_source, length_a, length_b, operator_char, per_pair):
                        lines.append(f"{prefix}{left}{operator_char}{right}{tiers_constants.CHAR_EQUAL}")
        return lines
    except Exception as error:
        raise RuntimeError(f"pair_lines failed: {error}") from error


def zero_lines(random_source, tier1_digits, prefix):
    """Return operands with leading zeros whose typed length crosses W1 (long tier, short value).

    Args:
        random_source: random.Random.
        tier1_digits: W1.
        prefix: strict sentinel or nothing.
    """
    try:
        lines = []
        for zero_count in (tier1_digits - 1, tier1_digits, tier1_digits + 1, 150, 168, 169):
            for operator_char in (tiers_constants.CHAR_PLUS, tiers_constants.CHAR_MINUS):
                for value_length in (1, 3):
                    padded = "0" * max(zero_count - value_length + 1, 0) + digits_text(random_source, value_length)
                    short = digits_text(random_source, random_source.randint(1, 4))
                    lines.append(f"{prefix}{padded}{operator_char}{short}=")
                    lines.append(f"{prefix}{short}{operator_char}{padded}=")
            lines.append(f"{prefix}{'0' * zero_count}+{'0' * zero_count}=")
            lines.append(f"{prefix}{'0' * zero_count}-{'0' * zero_count}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"zero_lines failed: {error}") from error


def random_addsub(random_source, tier1_digits, long_operand):
    """Return one random + / - expression body; with ``long_operand`` an operand is W1+1..170 digits.

    Args:
        random_source: random.Random.
        tier1_digits: W1.
        long_operand: True for a long-tier expression.
    """
    try:
        operator_char = random_source.choice((tiers_constants.CHAR_PLUS, tiers_constants.CHAR_MINUS, "\u2212"))
        if long_operand:
            lengths = [random_source.randint(tier1_digits + 1, 170), random_source.randint(1, 170)]
            random_source.shuffle(lengths)
        else:
            lengths = [random_source.randint(1, tier1_digits), random_source.randint(1, tier1_digits)]
        left, right = (digits_text(random_source, length) for length in lengths)
        return f"{left}{operator_char}{right}="
    except Exception as error:
        raise RuntimeError(f"random_addsub failed: {error}") from error


def multi_lines(random_source, tier1_digits, count, prefix):
    """Return lines of 2..5 expressions mixing short and long sums / differences, x and /.

    Args:
        random_source: random.Random.
        tier1_digits: W1.
        count: number of lines.
        prefix: strict sentinel or nothing.
    """
    try:
        lines = []
        for _ in range(count):
            parts = []
            for _part in range(random_source.randint(2, 5)):
                kind = random_source.random()
                if kind < 0.45:
                    parts.append(random_addsub(random_source, tier1_digits, False))
                elif kind < 0.85:
                    parts.append(random_addsub(random_source, tier1_digits, True))
                else:
                    operator_char = random_source.choice(MULTI_SHORT_OPERATORS)
                    divisor_like = operator_char in ("/", "\u00f7")
                    right = str(random_source.randint(0, 9)) if divisor_like else digits_text(random_source, random_source.randint(1, 4))
                    parts.append(f"{digits_text(random_source, random_source.randint(1, 8))}{operator_char}{right}=")
            separator = random_source.choice((" ", "  ", " x "))
            lines.append(prefix + separator.join(parts))
        return lines
    except Exception as error:
        raise RuntimeError(f"multi_lines failed: {error}") from error


def run_lines(shaper, display_map, oracle, lines):
    """Shape and check lines; return (passed, aborts, failure examples).

    Args:
        shaper: testlib.HarfBuzzShaper.
        display_map: display map.
        oracle: testlib oracle.
        lines: input texts.
    """
    try:
        passed, aborts, failures = 0, 0, []
        for text in lines:
            names, clusters, succeeded = shaper.shape_full(text)
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = oracle.render(text, mark_results=True)
            if not succeeded:
                aborts += 1
            if succeeded and actual == expected:
                passed += 1
            elif len(failures) < MAX_SHOWN:
                failures.append({"input": text, "expected": expected, "actual": actual, "aborted": not succeeded})
        return passed, aborts, failures
    except Exception as error:
        raise RuntimeError(f"run_lines failed: {error}") from error


def check_font(label, arguments):
    """Run every suite on one font; return its report.

    Args:
        label: font label.
        arguments: parsed arguments.
    """
    try:
        font_path, display_path, style = font_entry(label)
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[style]
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        widths, display_map = testlib.load_display_map(display_path)
        oracle = testlib.build_oracle_pattern(widths, boundary_mode)
        shaper = testlib.HarfBuzzShaper(font_path)
        # The baseline has no tiers: test it with the W1 = 20 line set as a control.
        tier1_digits = tier1_of(display_path) or tiers_constants.DEFAULT_TIER1_DIGITS
        random_source = testlib.make_random_source(arguments.seed + tier1_digits)
        suites = {
            "pairs": pair_lines(random_source, tier1_digits, arguments.per_pair, prefix),
            "zeros": zero_lines(random_source, tier1_digits, prefix),
            "multi": multi_lines(random_source, tier1_digits, arguments.multi, prefix),
        }
        report = {"font": os.path.relpath(font_path, tiers_constants.PROTOTYPE_DIR), "style": style,
                  "tier1_digits": tier1_of(display_path), "lengths": test_lengths(tier1_digits), "suites": {}}
        started = time.perf_counter()
        for suite_name, lines in suites.items():
            passed, aborts, failures = run_lines(shaper, display_map, oracle, lines)
            report["suites"][suite_name] = {"cases": len(lines), "passed": passed, "aborts": aborts, "failures": failures}
            print(f"[{label}] {suite_name:6s} {passed}/{len(lines)} aborts {aborts}")
            for failure in failures:
                print(f"    FAIL {failure['input'][:70]!r}\n       expected {failure['expected'][:90]!r}\n"
                      f"       actual   {failure['actual'][:90]!r}")
        report["cases"] = sum(suite["cases"] for suite in report["suites"].values())
        report["passed"] = sum(suite["passed"] for suite in report["suites"].values())
        report["aborts"] = sum(suite["aborts"] for suite in report["suites"].values())
        report["seconds"] = round(time.perf_counter() - started, 1)
        print(f"[{label}] TOTAL {report['passed']}/{report['cases']} aborts {report['aborts']} ({report['seconds']} s)")
        return report
    except Exception as error:
        raise RuntimeError(f"check_font({label}) failed: {error}") from error


def main(argv=None):
    """Command-line entry point.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        report = {"seed": arguments.seed, "per_pair_random": arguments.per_pair, "fonts": {}}
        for label in arguments.fonts.split(","):
            report["fonts"][label] = check_font(label, arguments)
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        failed = any(entry["passed"] != entry["cases"] or entry["aborts"] for entry in report["fonts"].values())
        return 1 if failed else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
