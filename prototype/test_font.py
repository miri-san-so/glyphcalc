#!/usr/bin/env python3
"""Shape test strings with HarfBuzz and assert the rendered text of GlyphCalc fonts.

The shaped glyph sequence is turned back into "what a reader sees" with the display map
emitted by build_font.py (glyphs without a mapping, i.e. .notdef, show the source char of
their cluster). The expected rendering comes from an independent Python oracle.

Usage:
    python3 test_font.py [--max-digits N] [--random-count 2000] [--seed 1] [--hb-shape-sample 300]
"""

import argparse
import json
import os
import random
import re
import subprocess
import sys
import time

import uharfbuzz

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import constants  # noqa: E402

FILLER_WORDS = ("total", "x", "sum:", "abc", "(", ")", "ok", "result")


class ShapingHarness:
    """Wraps a compiled GlyphCalc font for shaping with uharfbuzz and hb-shape."""

    def __init__(self, max_digits, build_dir=constants.BUILD_DIR):
        """Load the font and its display map.

        Args:
            max_digits: N of the font to load.
            build_dir: directory containing the build outputs.
        """
        try:
            self.max_digits = max_digits
            self.font_path = os.path.join(build_dir, constants.FONT_FILE_TEMPLATE.format(max_digits=max_digits))
            display_path = os.path.join(build_dir, constants.DISPLAY_MAP_TEMPLATE.format(max_digits=max_digits))
            with open(display_path, encoding="utf-8") as display_file:
                self.display_map = json.load(display_file)["display"]
            blob = uharfbuzz.Blob.from_file_path(self.font_path)
            self.face = uharfbuzz.Face(blob)
            self.font = uharfbuzz.Font(self.face)
            glyph_total = self.face.glyph_count
            self.glyph_names = [self.font.glyph_to_string(glyph_id) for glyph_id in range(glyph_total)]
        except Exception as error:
            raise RuntimeError(f"ShapingHarness init failed: {error}") from error

    def shape_names(self, text):
        """Shape text with uharfbuzz; return list of (glyph name, cluster index).

        Args:
            text: input string.
        """
        try:
            buffer = uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            uharfbuzz.shape(self.font, buffer, {})
            return [(self.glyph_names[info.codepoint], info.cluster) for info in buffer.glyph_infos]
        except Exception as error:
            raise RuntimeError(f"shape_names({text!r}) failed: {error}") from error

    def shape_names_cli(self, text):
        """Shape text with the hb-shape binary; return list of (glyph name, cluster index).

        Args:
            text: input string.
        """
        try:
            completed = subprocess.run(
                [constants.HB_SHAPE_BINARY, "--no-positions", f"--text={text}", self.font_path],
                capture_output=True, text=True, check=True)
            body = completed.stdout.strip().strip("[]")
            pairs = []
            for item in body.split("|"):
                glyph_name, cluster_text = item.rsplit("=", 1)
                pairs.append((glyph_name, int(cluster_text)))
            return pairs
        except Exception as error:
            raise RuntimeError(f"shape_names_cli({text!r}) failed: {error}") from error

    def render(self, text, shaped):
        """Return the text a reader sees for a shaped glyph sequence.

        Args:
            text: the source string (for .notdef clusters).
            shaped: list of (glyph name, cluster index).
        """
        try:
            pieces = []
            for glyph_name, cluster in shaped:
                if glyph_name == constants.NOTDEF:
                    pieces.append(text[cluster])
                else:
                    pieces.append(self.display_map[glyph_name])
            return "".join(pieces)
        except Exception as error:
            raise RuntimeError(f"render failed: {error}") from error


def build_oracle_pattern():
    """Return the compiled regex that recognises a computable expression (design B)."""
    try:
        bad = re.escape(constants.BAD_PREDECESSOR_CHARS)
        operators = re.escape(constants.CHAR_PLUS + constants.CHAR_MINUS + constants.CHAR_MINUS_SIGN)
        return re.compile(rf"(?<![0-9{bad}])([0-9]+)([{operators}])([0-9]+)=(?![0-9])")
    except Exception as error:
        raise RuntimeError(f"build_oracle_pattern failed: {error}") from error


ORACLE_PATTERN = build_oracle_pattern()


def oracle(text, max_digits):
    """Return the expected rendering of text: every valid expression gets its result.

    Args:
        text: source string.
        max_digits: N (operands longer than N are left untouched).
    """
    try:
        def substitute(match):
            """Return the replacement for one recognised expression."""
            try:
                left_operand, operator, right_operand = match.group(1), match.group(2), match.group(3)
                if len(left_operand) > max_digits or len(right_operand) > max_digits:
                    return match.group(0)
                if operator == constants.CHAR_PLUS:
                    value = int(left_operand) + int(right_operand)
                else:
                    value = int(left_operand) - int(right_operand)
                return match.group(0) + str(value)
            except Exception as error:
                raise RuntimeError(f"substitute failed: {error}") from error

        return ORACLE_PATTERN.sub(substitute, text)
    except Exception as error:
        raise RuntimeError(f"oracle({text!r}) failed: {error}") from error


def random_operand(generator, max_digits, leading_zero_rate=0.1):
    """Return a random decimal operand string of random length 1..max_digits.

    Args:
        generator: random.Random instance.
        max_digits: N.
        leading_zero_rate: probability of allowing a leading zero.
    """
    try:
        length = generator.choice([1, max_digits, generator.randint(1, max_digits)])
        digits = [generator.choice(constants.DIGIT_CHARS) for _position in range(length)]
        if length > 1 and generator.random() > leading_zero_rate and digits[0] == "0":
            digits[0] = generator.choice(constants.DIGIT_CHARS[1:])
        if generator.random() < 0.05:
            digits = ["0"] * length
        if generator.random() < 0.05:
            digits = ["9"] * length
        return "".join(digits)
    except Exception as error:
        raise RuntimeError(f"random_operand failed: {error}") from error


def random_expression(generator, max_digits, operator=None):
    """Return a random valid expression 'A<op>B='.

    Args:
        generator: random.Random instance.
        max_digits: N.
        operator: '+' or '-' or None for random.
    """
    try:
        chosen = operator or generator.choice([constants.CHAR_PLUS, constants.CHAR_MINUS])
        return random_operand(generator, max_digits) + chosen + random_operand(generator, max_digits) + constants.CHAR_EQUAL
    except Exception as error:
        raise RuntimeError(f"random_expression failed: {error}") from error


def invalid_cases(generator, max_digits):
    """Return strings that must be left untouched (or only partially computed per oracle).

    Args:
        generator: random.Random instance.
        max_digits: N.
    """
    try:
        too_long = "".join(generator.choice(constants.DIGIT_CHARS[1:]) for _position in range(max_digits + 1))
        way_too_long = "7" * (max_digits + 5)
        cases = [
            "1+2=3", "-5+3=", "1.5+2=", "1+2+3=", "1,5+2=", "+5=", "5+=", "=", "12=", "1+2==",
            "1-2=34", "3=4+5=", "1+2=0", "\u22125+3=",
            too_long + "+1=", "1+" + too_long + "=", too_long + "-" + too_long + "=",
            way_too_long + "+" + way_too_long + "=",
            "9" * max_digits + "+" + "9" * max_digits + "=",
            "0" * max_digits + "-" + "9" * max_digits + "=",
            "1" + "0" * (max_digits - 1) + "-1=",
        ]
        return cases
    except Exception as error:
        raise RuntimeError(f"invalid_cases failed: {error}") from error


def multi_expression_line(generator, max_digits):
    """Return a line with 2-4 expressions separated by spaces and filler text.

    Args:
        generator: random.Random instance.
        max_digits: N.
    """
    try:
        parts = []
        for _expression_index in range(generator.randint(2, 4)):
            if generator.random() < 0.4:
                parts.append(generator.choice(FILLER_WORDS))
            parts.append(random_expression(generator, max_digits))
        if generator.random() < 0.5:
            parts.append(generator.choice(FILLER_WORDS))
        return constants.CHAR_SPACE.join(parts)
    except Exception as error:
        raise RuntimeError(f"multi_expression_line failed: {error}") from error


def run_suite(harness, cases, use_cli=False, failure_limit=10):
    """Shape every case and compare with the oracle; return (passed, total, failures).

    Args:
        harness: ShapingHarness.
        cases: list of input strings.
        use_cli: shape with the hb-shape binary instead of uharfbuzz.
        failure_limit: how many failures to keep for the report.
    """
    try:
        passed = 0
        failures = []
        for text in cases:
            shaped = harness.shape_names_cli(text) if use_cli else harness.shape_names(text)
            rendered = harness.render(text, shaped)
            # U+2212 shares the hyphen glyph, so a reader sees '-' for both.
            expected = oracle(text, harness.max_digits).replace(constants.CHAR_MINUS_SIGN, constants.CHAR_MINUS)
            if rendered == expected:
                passed += 1
            elif len(failures) < failure_limit:
                failures.append({"input": text, "expected": expected, "rendered": rendered})
        return passed, len(cases), failures
    except Exception as error:
        raise RuntimeError(f"run_suite failed: {error}") from error


def exhaustive_cases(max_digits):
    """Return every 'A<op>B=' with operand strings of length 1..max_digits (small N only).

    Args:
        max_digits: N (keep <= 2; the case count grows as 100^N).
    """
    try:
        operands = []
        for length in range(1, max_digits + 1):
            operands.extend(str(number).zfill(length) for number in range(constants.RADIX ** length))
        return [left + operator + right + constants.CHAR_EQUAL
                for operator in (constants.CHAR_PLUS, constants.CHAR_MINUS)
                for left in operands for right in operands]
    except Exception as error:
        raise RuntimeError(f"exhaustive_cases failed: {error}") from error


def time_shaping(harness, expressions, repeats=3):
    """Return mean microseconds per shaping call (uharfbuzz) over the expressions.

    Args:
        harness: ShapingHarness.
        expressions: list of strings to shape.
        repeats: number of passes over the list (best pass is reported).
    """
    try:
        best = None
        for _repeat_index in range(repeats):
            started = time.perf_counter()
            for text in expressions:
                harness.shape_names(text)
            elapsed = (time.perf_counter() - started) / max(1, len(expressions))
            best = elapsed if best is None else min(best, elapsed)
        return round(best * 1e6, 1)
    except Exception as error:
        raise RuntimeError(f"time_shaping failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--max-digits", type=int, default=constants.DEFAULT_MAX_DIGITS)
        parser.add_argument("--random-count", type=int, default=2000, help="random expressions per operator")
        parser.add_argument("--multi-count", type=int, default=500, help="multi-expression lines")
        parser.add_argument("--hb-shape-sample", type=int, default=200, help="cases re-checked with hb-shape CLI")
        parser.add_argument("--seed", type=int, default=1)
        parser.add_argument("--exhaustive", action="store_true", help="all operand pairs (only for N <= 2)")
        parser.add_argument("--build-dir", default=constants.BUILD_DIR, help="directory with the built font")
        parser.add_argument("--json-out", default=None, help="write the report as JSON here")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Run every test suite and print a pass-rate report.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        generator = random.Random(arguments.seed)
        harness = ShapingHarness(arguments.max_digits, arguments.build_dir)
        max_digits = arguments.max_digits
        suites = {
            "addition_random": [random_expression(generator, max_digits, constants.CHAR_PLUS)
                                for _case_index in range(arguments.random_count)],
            "subtraction_random": [random_expression(generator, max_digits, constants.CHAR_MINUS)
                                   for _case_index in range(arguments.random_count)],
            "invalid_or_edge": invalid_cases(generator, max_digits),
            "multi_expression_lines": [multi_expression_line(generator, max_digits)
                                       for _case_index in range(arguments.multi_count)],
            "surrounded_by_text": [f"{generator.choice(FILLER_WORDS)} {random_expression(generator, max_digits)} "
                                   f"{generator.choice(FILLER_WORDS)}" for _case_index in range(200)],
        }
        if arguments.exhaustive:
            suites["exhaustive_all_operand_strings"] = exhaustive_cases(max_digits)
        report = {"max_digits": max_digits, "font": harness.font_path,
                  "harfbuzz_python": uharfbuzz.version_string(), "suites": {}}
        all_ok = True
        for suite_name, cases in suites.items():
            passed, total, failures = run_suite(harness, cases)
            all_ok = all_ok and passed == total
            report["suites"][suite_name] = {"passed": passed, "total": total, "failures": failures}
        sample = []
        for cases in suites.values():
            sample.extend(cases[: max(1, arguments.hb_shape_sample // len(suites))])
        passed, total, failures = run_suite(harness, sample, use_cli=True)
        all_ok = all_ok and passed == total
        report["suites"]["hb_shape_cli_crosscheck"] = {"passed": passed, "total": total, "failures": failures}
        max_length_cases = ["9" * max_digits + "+" + "1" * max_digits + "=",
                            "1" * max_digits + "-" + "9" * max_digits + "="] * 50
        report["microseconds_per_max_length_expression"] = time_shaping(harness, max_length_cases)
        report["microseconds_per_random_expression"] = time_shaping(harness, suites["addition_random"][:500])
        report["all_passed"] = all_ok
        print(json.dumps(report, indent=2, ensure_ascii=False))
        if arguments.json_out:
            with open(arguments.json_out, "w", encoding="utf-8") as report_file:
                json.dump(report, report_file, indent=2, ensure_ascii=False)
        return 0 if all_ok else 1
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
