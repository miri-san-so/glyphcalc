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
    Up to v3.4 glyphs are only ever inserted, never deleted, so the final glyph count is the peak. The v4
    serial division (D68) deletes its machine at the end, so the peak is also read from HarfBuzz (the
    largest buffer at any lookup boundary; both engines run the same lookups) and the larger count is used.
For a `=?` font (v3 item 2.8, D57: the default since v3.0) the over-limit lines
of test_harfbuzz are added, and every line is also decoded with the `=?` glyphs marked and compared with the
Oracle's marked rendering (test_harfbuzz.qmark_problem).
Exits with status 1 on any failure.
"""

import argparse
import json
import os
import subprocess
import sys
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uharfbuzz  # noqa: E402

import rt1_cases  # noqa: E402
import rt4_cases  # noqa: E402
import rt5_cases  # noqa: E402
import rt6_cases  # noqa: E402
import testlib  # noqa: E402
from testlib import constants  # noqa: E402
import test_harfbuzz  # noqa: E402

GROWTH_RATIO_LIMIT = 64
CORETEXT_GROWTH_CAP = 128
MINIMAL_INPUTS = ("1+1=", "1-2=", "1\u22122=", "1*2=", "1\u00d72=", "9/3=", "7/3=", "9\u00f73=", "1/0=", "0+0=")
# v3.0 division grid (D58 draft; builds with K >= 2 only): the shortest grid division is its worst growth (1/10=, about
# 60x against the 64x target), then a repeating, a cut and the widest division.
GRID_MINIMAL_INPUTS = ("1/10=", "1000/37=", "1/97=", "12345678901234567890/77=")
# v4 serial division (D68): the shortest line of each divisor style (2..3 digits above, 4 and 20 digits here).
SERIAL_MINIMAL_INPUTS = ("1/1000=", "1/1234=", "1/10000000000000000000=")
LOOKUP_START_MESSAGE = "start lookup"
LOOKUP_END_MESSAGE = "end lookup"

SWIFT_SOURCE = os.path.join(constants.TESTS_DIR, "coretext", "ctbatch.swift")
SWIFT_BINARY = os.path.join(constants.BUILD_DIR, "ctbatch")
GLYPH_IDS_ENVIRONMENT = "GLYPHCALC_GLYPH_IDS"
# Per process: concurrent runs (run_all.sh --parallel, other checkouts) must not share it.
SCRATCH_TEXT_NAME = "ct_cases.txt"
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
        scratch_text_file = os.path.join(testlib.scratch_dir(constants.SCRATCH_LABEL_CORETEXT), SCRATCH_TEXT_NAME)
        with open(scratch_text_file, "w", encoding="utf-8") as text_file:
            text_file.write("\n".join(lines) + "\n")
        id_names = constants.load_glyph_id_names(font_path)
        # A font with an ID map (shared or no post names, v3-size B) is read by glyph ID: ctbatch prints gid<N>.
        child_environment = dict(os.environ, **({GLYPH_IDS_ENVIRONMENT: "1"} if id_names is not None else {}))
        completed = subprocess.run([ensure_binary(), font_path, scratch_text_file],
                                   capture_output=True, text=True, check=True, env=child_environment)
        results = []
        for output_line in completed.stdout.strip("\n").split("\n"):
            names, clusters = [], []
            for item in output_line.strip()[1:-1].split("|"):
                glyph_name, _, cluster_text = item.rpartition("=")
                names.append(constants.resolve_glyph_name(glyph_name, id_names))
                clusters.append(int(cluster_text))
            results.append((names, clusters))
        if len(results) != len(lines):
            raise RuntimeError(f"ctbatch returned {len(results)} lines for {len(lines)} inputs")
        return results
    except Exception as error:
        raise RuntimeError(f"shape_with_coretext failed: {error}") from error


def minimal_inputs(max_digits):
    """Return the shortest inputs per operator whose growth is measured: MINIMAL_INPUTS, plus GRID_MINIMAL_INPUTS
    when the build has the division grid (K >= 2 in ``max_digits.divisor``).

    Args:
        max_digits: OperandWidths of the build.
    """
    try:
        has_grid = getattr(max_digits, "divisor", 1) >= constants.KDIV_MIN_DIVISOR_DIGITS
        serial = getattr(max_digits, "div_path", None) == constants.DIV_PATH_SERIAL
        return MINIMAL_INPUTS + (GRID_MINIMAL_INPUTS if has_grid else ()) + (SERIAL_MINIMAL_INPUTS if serial else ())
    except Exception as error:
        raise RuntimeError(f"minimal_inputs failed: {error}") from error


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
        lines = [prefix + text for text in minimal_inputs(max_digits)]
        lines += testlib.grid_interaction_lines(max_digits, prefix)
        for operator_chars in ("+", testlib.SUBTRACTION_CHARS, testlib.MUL_OPERATORS, testlib.DIV_OPERATORS):
            lines += [prefix + testlib.random_expression(random_source, max_digits, operator_chars)
                      for _ in range(count)]
        lines += test_harfbuzz.max_length_lines(max_digits, prefix)
        lines += test_harfbuzz.edge_case_lines(max_digits)
        lines += [case[0] for case in rt1_cases.RT1_CASES]
        lines += [case[0] for case in rt4_cases.RT4_CASES + rt5_cases.RT5_CASES + rt6_cases.RT6_CASES
                  if coretext_comparable(case[0])]
        # v2 syntax (D-SYNTAX): + - chains with decimals and signs, and what may follow their '='.
        lines += [prefix + line for line in test_harfbuzz.chain_edge_lines(max_digits)]
        lines += test_harfbuzz.chain_lines(random_source, max_digits, count, prefix)
        lines += test_harfbuzz.answer_guard_lines(random_source, max_digits, count // 2, prefix)
        lines += test_harfbuzz.multi_expression_lines(random_source, max_digits, count // 2, prefix)
        lines += test_harfbuzz.text_context_lines(random_source, max_digits, count // 2)
        lines += test_harfbuzz.noise_lines(random_source, count)
        return [line for line in lines if "\t" not in line]
    except Exception as error:
        raise RuntimeError(f"build_lines failed: {error}") from error


def harfbuzz_peak(font, text):
    """Return the largest glyph count of a line's buffer at any lookup boundary, shaped with uharfbuzz.

    Args:
        font: uharfbuzz.Font.
        text: input line.
    """
    try:
        buffer = uharfbuzz.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        peak = [len(text)]

        def record_length(message):
            """Record the buffer length at every lookup start and end."""
            if message.startswith(LOOKUP_START_MESSAGE) or message.startswith(LOOKUP_END_MESSAGE):
                peak[0] = max(peak[0], len(buffer.glyph_infos))
            return True

        buffer.set_message_func(record_length)
        uharfbuzz.shape(font, buffer, {})
        return max(peak[0], len(buffer.glyph_infos))
    except Exception as error:
        raise RuntimeError(f"harfbuzz_peak({text!r}) failed: {error}") from error


def growth_ratios(lines, coretext_results, oracle, prefix, max_digits=None, font_path=None):
    """Return per-operator worst output/input glyph ratios measured on CoreText's output.

    Args:
        lines: input lines.
        coretext_results: (names, clusters) per line.
        oracle: testlib.Oracle.
        prefix: strict sentinel or nothing.
        max_digits: OperandWidths of the build (the grid's minimal inputs count when it has the grid), or None.
        font_path: the TTF (its HarfBuzz peak counts too), or None for CoreText's final count only.
    """
    try:
        ratios = {}
        minimal_lines = {prefix + text for text in minimal_inputs(max_digits)}
        hb_font = None
        if font_path is not None:
            with open(font_path, "rb") as font_file:
                hb_font = uharfbuzz.Font(uharfbuzz.Face(font_file.read()))
        for text, (names, _clusters) in zip(lines, coretext_results):
            if text not in minimal_lines or not oracle.expressions(text):
                continue
            operator_char = next(character for character in text if character in testlib.ALL_OPERATOR_CHARS)
            glyph_count = max(len(names), harfbuzz_peak(hb_font, text)) if hb_font is not None else len(names)
            ratio = glyph_count / len(text)
            if ratio > ratios.get(operator_char, (0, ""))[0]:
                ratios[operator_char] = (round(ratio, 2), text, glyph_count)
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
        has_qmark = testlib.has_qmark(display_map)
        qmark_counts = test_harfbuzz.new_qmark_counts()
        if has_qmark:
            lines += [line for line in test_harfbuzz.over_limit_lines(max_digits) if "\t" not in line]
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
            elif test_harfbuzz.qmark_problem(names, clusters, text, display_map, pattern, qmark_counts):
                oracle_failures.append({"input": text, "expected": pattern.render(text, True, True),
                                        "actual": testlib.decode_glyphs(names, clusters, text, display_map, True, True)})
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
        ratios = growth_ratios(lines, coretext_results, pattern, prefix, max_digits, arguments.font)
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
        if has_qmark:
            report["qmark"] = qmark_counts
            print(f"[CoreText qmark] `=?` checks: {qmark_counts}")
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
