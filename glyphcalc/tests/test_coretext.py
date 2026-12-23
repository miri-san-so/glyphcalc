#!/usr/bin/env python3
"""Run GlyphCalc cases through Apple CoreText and compare with the oracle and with HarfBuzz.

Usage: python3 tests/test_coretext.py [--style Regular|Strict] [--cases-per-operator K] [--seed S]

Compiles tests/coretext/ctbatch.swift (once, into build/), shapes every line in one CoreText
process, decodes the glyphs to text and checks:
  * the decoded text equals the Python oracle (and the hand-written RT1 expectations);
  * the glyph-name sequence equals HarfBuzz's for lines that contain only GlyphCalc characters;
  * the CoreText growth cap (decision D29): CoreText skips every later lookup once the glyph
    count exceeds about 128 x the input length. The worst case is the SHORTEST valid input of
    each operator (`1+1=`, `1-2=`, `1*2=`, `9/3=`, ...); its output/input glyph ratio is
    computed from CoreText's own output and must stay below GROWTH_RATIO_LIMIT (64, half the cap).
    Glyphs are only ever inserted, never deleted, so the final glyph count is the peak.
Exits with status 1 on any failure.
"""

import argparse
import json
import os
import subprocess
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt1_cases  # noqa: E402
import rt4_cases  # noqa: E402
import rt5_cases  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402
import test_harfbuzz  # noqa: E402
import test_abort_safety  # noqa: E402

GROWTH_RATIO_LIMIT = 64
CORETEXT_GROWTH_CAP = 128
MINIMAL_INPUTS = ("1+1=", "1-2=", "1\u22122=", "1*2=", "1\u00d72=", "9/3=", "7/3=", "9\u00f73=", "1/0=", "0+0=")

SWIFT_SOURCE = os.path.join(constants.TESTS_DIR, "coretext", "ctbatch.swift")
SWIFT_BINARY = os.path.join(constants.BUILD_DIR, "ctbatch")
# One case file per process, so parallel runs (Regular, Strict, prototype fonts) never share it.
SCRATCH_TEXT_FILE = f"/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder/ct_cases-{os.getpid()}.txt"
MAX_FAILURES_SHOWN = 8
BMP_LIMIT = 0xFFFF
BIDI_RIGHT_TO_LEFT = ("R", "AL", "AN")


def coretext_comparable(text):
    """Return True if an RT4 line means the same on CoreText as in the HarfBuzz harness.

    Left out: default-ignorables (CoreText drops their glyphs, and after a digit it treats ZWJ /
    VS16 as an emoji sequence and falls back: Strict is safe there, Regular's left boundary is
    the documented run-split limit), characters above the BMP (ctbatch reports UTF-16 clusters),
    and right-to-left characters (CoreText applies the bidi algorithm and splits the line into
    runs, like a browser).

    Args:
        text: input line.
    """
    try:
        return not any(testlib.is_default_ignorable(character) or ord(character) > BMP_LIMIT
                       or unicodedata.bidirectional(character) in BIDI_RIGHT_TO_LEFT
                       or character in testlib.RIGHT_TO_LEFT_SCRIPT_DIGITS
                       for character in text)
    except Exception as error:
        raise RuntimeError(f"coretext_comparable failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--style", choices=list(test_harfbuzz.STYLE_BOUNDARY), default=constants.STYLE_REGULAR)
        parser.add_argument("--font", default=None)
        parser.add_argument("--display", default=None)
        parser.add_argument("--cases-per-operator", type=int, default=250)
        parser.add_argument("--seed", type=int, default=777)
        parser.add_argument("--report", default=None)
        arguments = parser.parse_args(argv)
        paths = constants.font_paths(arguments.style)
        arguments.font = arguments.font or paths["ttf"]
        arguments.display = arguments.display or paths["display_map"]
        arguments.report = arguments.report or os.path.join(constants.REPORTS_DIR, f"coretext-{arguments.style}.json")
        return arguments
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
                names.append(constants.internal_glyph_name(glyph_name))
                clusters.append(int(cluster_text))
            results.append((names, clusters))
        if len(results) != len(lines):
            raise RuntimeError(f"ctbatch returned {len(results)} lines for {len(lines)} inputs")
        return results
    except Exception as error:
        raise RuntimeError(f"shape_with_coretext failed: {error}") from error


def build_lines(max_digits, count, seed, prefix):
    """Return the CoreText case list: minimal inputs, random per operator, maximum length, edge,
    RT1 and RT4 regressions, + - chains (D-SYNTAX), multi-expression, text and noise lines.

    Args:
        max_digits: N.
        count: random cases per operator.
        seed: random seed.
        prefix: strict sentinel or nothing.
    """
    try:
        random_source = testlib.make_random_source(seed)
        lines = [prefix + text for text in MINIMAL_INPUTS]
        for operator_chars in ("+", testlib.SUBTRACTION_CHARS, testlib.MUL_OPERATORS, testlib.DIV_OPERATORS):
            lines += [prefix + testlib.random_expression(random_source, max_digits, operator_chars)
                      for _ in range(count)]
        lines += test_harfbuzz.max_length_lines(max_digits, prefix)
        lines += test_harfbuzz.edge_case_lines(max_digits)
        lines += [case[0] for case in rt1_cases.RT1_CASES]
        lines += [case[0] for case in rt4_cases.RT4_CASES + rt5_cases.RT5_CASES if coretext_comparable(case[0])]
        # v2 syntax (D-SYNTAX): + - chains with decimals and signs, and what may follow their '='.
        lines += [prefix + line for line in test_harfbuzz.chain_edge_lines(max_digits)]
        lines += test_harfbuzz.chain_lines(random_source, max_digits, count, prefix)
        lines += test_harfbuzz.answer_guard_lines(random_source, max_digits, count // 2, prefix)
        lines += test_harfbuzz.multi_expression_lines(random_source, max_digits, count // 2, prefix)
        lines += test_harfbuzz.text_context_lines(random_source, max_digits, count // 2)
        lines += test_harfbuzz.noise_lines(random_source, count)
        lines += grid_division_lines(random_source, max_digits, count, prefix)
        return [line for line in lines if "\t" not in line]
    except Exception as error:
        raise RuntimeError(f"build_lines failed: {error}") from error


def grid_division_lines(random_source, max_digits, count, prefix):
    """Return the v3 multi-digit division lines (research/v3-div-v2.md) when the display map names
    K >= 2: test_abort_safety's grid lines, one-character-short growth lines and ``count`` random
    divisions with B of 2..K digits. Empty for main's fonts.

    Args:
        random_source: random.Random.
        max_digits: OperandWidths (K is ``.divisor``).
        count: random divisions.
        prefix: strict sentinel or nothing.
    """
    try:
        div_digits = getattr(max_digits, "divisor", 1)
        if div_digits < constants.KDIV_MIN_DIVISOR_DIGITS:
            return []
        lines = test_abort_safety.grid_division_lines(max_digits, prefix)
        lines += [prefix + text for text in grid_growth_inputs(int(max_digits), div_digits)]
        for _index in range(count):
            left = testlib.random_number_text(random_source, testlib.random_length(random_source, int(max_digits)))
            right = testlib.random_number_text(random_source, random_source.randint(2, div_digits))
            lines.append(f"{prefix}{left}{random_source.choice(testlib.DIV_OPERATORS)}{right}=")
        return lines
    except Exception as error:
        raise RuntimeError(f"grid_division_lines failed: {error}") from error


def grid_growth_inputs(max_digits, div_digits):
    """Return the division lines whose growth the v3 grid prototype must report: the shortest (one
    digit by two digits) and the widest (N digits by K digits). Empty for main's fonts.

    Args:
        max_digits: N.
        div_digits: K (1 for main's fonts).
    """
    try:
        if div_digits < constants.KDIV_MIN_DIVISOR_DIGITS:
            return []
        return ["1/10=", "9/99=", f"{'9' * int(max_digits)}/{'7' * div_digits}=",
                f"{'9' * int(max_digits)}/{'7' * constants.KDIV_MIN_DIVISOR_DIGITS}="]
    except Exception as error:
        raise RuntimeError(f"grid_growth_inputs failed: {error}") from error


def growth_ratios(lines, coretext_results, oracle, prefix):
    """Return per-operator worst output/input glyph ratios measured on CoreText's output.

    Args:
        lines: input lines.
        coretext_results: (names, clusters) per line.
        oracle: testlib.Oracle.
        prefix: strict sentinel or nothing.
    """
    try:
        ratios = {}
        minimal_lines = {prefix + text for text in MINIMAL_INPUTS + tuple(grid_growth_inputs(oracle.max_digits, oracle.div_digits))}
        for text, (names, _clusters) in zip(lines, coretext_results):
            if text not in minimal_lines or not oracle.expressions(text):
                continue
            operator_char = next(character for character in text if character in testlib.ALL_OPERATOR_CHARS)
            ratio = len(names) / len(text)
            if ratio > ratios.get(operator_char, (0, ""))[0]:
                ratios[operator_char] = (round(ratio, 2), text, len(names))
        return {operator_char: {"ratio": ratio, "input": text, "output_glyphs": glyph_count}
                for operator_char, (ratio, text, glyph_count) in ratios.items()}
    except Exception as error:
        raise RuntimeError(f"growth_ratios failed: {error}") from error


def main(argv=None):
    """Run the CoreText comparison and write the report; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        boundary_mode = test_harfbuzz.STYLE_BOUNDARY[arguments.style]
        prefix = test_harfbuzz.sentinel_prefix(boundary_mode)
        max_digits, display_map = testlib.load_display_map(arguments.display)
        pattern = testlib.build_oracle_pattern(max_digits, boundary_mode, decomposes=False)
        mode = rt1_cases.STRICT if boundary_mode == constants.BOUNDARY_STRICT else rt1_cases.LOOSE
        hand_written = {case[0]: rt1_cases.expected_line(case, mode)
                        for case in rt1_cases.RT1_CASES + rt4_cases.RT4_CASES + rt5_cases.RT5_CASES}
        lines = build_lines(max_digits, arguments.cases_per_operator, arguments.seed, prefix)
        coretext_results = shape_with_coretext(arguments.font, lines)
        harfbuzz_shaper = testlib.HarfBuzzShaper(arguments.font)
        font_characters = set(chr(codepoint) for codepoint in constants.CMAP_ENTRIES)
        oracle_failures = []
        identical_count = 0
        comparable_count = 0
        engine_mismatches = []
        for text, (names, clusters) in zip(lines, coretext_results):
            actual = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True)
            expected = testlib.expected_rendering(text, pattern, mark_results=True)
            plain_actual = actual.replace(testlib.RESULT_OPEN, "").replace(testlib.RESULT_CLOSE, "")
            if actual != expected or (text in hand_written and plain_actual != hand_written[text]):
                oracle_failures.append({"input": text, "expected": expected, "actual": actual})
            # CoreText draws a lone combining mark with another glyph than HarfBuzz (the expression
            # stays untouched in both); such lines are checked against the oracle only.
            has_combining_mark = any(unicodedata.combining(character) for character in text)
            if set(text) <= font_characters and not has_combining_mark:
                comparable_count += 1
                harfbuzz_names, _ = harfbuzz_shaper.shape(text)
                if harfbuzz_names == names:
                    identical_count += 1
                else:
                    engine_mismatches.append({"input": text, "coretext": names, "harfbuzz": harfbuzz_names})
        ratios = growth_ratios(lines, coretext_results, pattern, prefix)
        worst_ratio = max(entry["ratio"] for entry in ratios.values())
        report = {
            "font": arguments.font, "style": arguments.style, "cases": len(lines),
            "passed": len(lines) - len(oracle_failures),
            "growth_ratio_per_operator": ratios, "growth_ratio_worst": worst_ratio,
            "growth_ratio_limit": GROWTH_RATIO_LIMIT, "coretext_growth_cap": CORETEXT_GROWTH_CAP,
            "oracle_failures": oracle_failures[:50],
            "glyph_streams_compared_with_harfbuzz": comparable_count,
            "glyph_streams_identical": identical_count, "engine_mismatches": engine_mismatches[:50],
        }
        print(f"[CoreText {arguments.style}] oracle {report['passed']}/{len(lines)}; glyph streams identical to "
              f"HarfBuzz {identical_count}/{comparable_count}; worst growth ratio {worst_ratio}x "
              f"(limit {GROWTH_RATIO_LIMIT}x, cap {CORETEXT_GROWTH_CAP}x)")
        for operator_char, entry in sorted(ratios.items()):
            print(f"    growth {operator_char!r}: {entry['input']!r} -> {entry['output_glyphs']} glyphs = {entry['ratio']}x")
        for failure in oracle_failures[:MAX_FAILURES_SHOWN]:
            print(f"    FAIL {failure['input']!r}\n      expected {failure['expected']!r}\n      actual   {failure['actual']!r}")
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        growth_ok = worst_ratio < GROWTH_RATIO_LIMIT and len(ratios) == len(testlib.ALL_OPERATOR_CHARS) - 0
        if not growth_ok:
            print(f"    GROWTH CHECK FAILED: {ratios}")
        return 0 if not oracle_failures and identical_count == comparable_count and growth_ok else 1
    except Exception as error:
        raise RuntimeError(f"test_coretext main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
