"""Randomized differential test: GSUB single-digit divider (via hb-shape) versus Python arithmetic.

Usage: python3.12 test_divider.py <max_digits> <valid_case_count> [seed]
Builds the font for <max_digits>, shapes every test line with one hb-shape process
(--text-file shapes each line independently), renders glyph names to text and compares.
"""

import random
import re
import subprocess
import sys

from build_divider import build_font

HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"


def expected_rendering(line, max_digits):
    """Return the text a correct calculator font should display for one input line.

    Policy: an expression is ``A/d=`` with 1 <= len(A) <= max_digits, not preceded by a digit,
    '.', '-', '/' or '=', and not followed by a digit. Everything else stays untouched.
    """
    try:
        expression_pattern = re.compile(
            r"(?<![0-9.\-/=])([0-9]{1,%d})/([0-9])=(?![0-9])" % max_digits
        )
        return expression_pattern.sub(render_match, line)
    except Exception as error:
        raise RuntimeError(f"oracle failed on {line!r}") from error


def render_match(match):
    """Return the expected rendering of one matched ``A/d=`` expression."""
    try:
        dividend_text, divisor_text = match.group(1), match.group(2)
        divisor = int(divisor_text)
        if divisor == 0:
            return match.group(0) + "E"
        quotient, remainder = divmod(int(dividend_text), divisor)
        suffix = f"r{remainder}" if remainder else ""
        return f"{match.group(0)}{quotient}{suffix}"
    except Exception as error:
        raise RuntimeError("match rendering failed") from error


def random_valid_expression(random_source, max_digits):
    """Return a random well-formed ``A/d=`` string (d may be 0 to exercise the error path)."""
    try:
        dividend_length = random_source.randint(1, max_digits)
        dividend_text = "".join(random_source.choice("0123456789") for _ in range(dividend_length))
        divisor_digit = random_source.choice("0123456789123456789")
        return f"{dividend_text}/{divisor_digit}="
    except Exception as error:
        raise RuntimeError("random expression failed") from error


def random_noise_line(random_source):
    """Return a random string over the calculator alphabet (mostly malformed input)."""
    try:
        alphabet = "0123456789//==.- x"
        line_length = random_source.randint(1, 24)
        noise = "".join(random_source.choice(alphabet) for _ in range(line_length))
        return noise.strip() or "x"
    except Exception as error:
        raise RuntimeError("noise generation failed") from error


def edge_case_lines(max_digits):
    """Return hand-written malformed / boundary inputs."""
    try:
        longest = "9" * max_digits
        too_long = "9" * (max_digits + 1)
        return [
            "12/34=", "8/2=4", "1.5/2=", "/3=", "7/=", "7/3", "x7/3=", "7/3=x", "-7/3=",
            f"{longest}/7=", f"{too_long}/7=", "0/5=", "0000/3=", "3/7=", "9/1=",
            "8/2= 9/4=", "8/2=9/3=", f"{longest}/9= {too_long}/9= 1/1=",
        ]
    except Exception as error:
        raise RuntimeError("edge cases failed") from error


def shape_lines(font_path, lines, scratch_path):
    """Shape every line with a single hb-shape invocation; return glyph-name lists per line."""
    try:
        with open(scratch_path, "w", encoding="utf-8") as text_file:
            text_file.write("\n".join(lines) + "\n")
        completed = subprocess.run(
            [HB_SHAPE_BINARY, "--no-positions", "--no-clusters", f"--text-file={scratch_path}", font_path],
            capture_output=True, text=True, check=True,
        )
        output_lines = completed.stdout.strip("\n").split("\n")
        return [output_line.strip()[1:-1].split("|") for output_line in output_lines]
    except Exception as error:
        raise RuntimeError("hb-shape failed") from error


def main():
    """Run the differential test and print the pass rate plus the first few failures."""
    try:
        max_digits = int(sys.argv[1])
        valid_case_count = int(sys.argv[2])
        seed = int(sys.argv[3]) if len(sys.argv) > 3 else 12345
        random_source = random.Random(seed)
        font_path = f"div{max_digits}.ttf"
        display_text = build_font(max_digits, font_path)
        lines = [random_valid_expression(random_source, max_digits) for _ in range(valid_case_count)]
        lines += edge_case_lines(max_digits)
        lines += [random_noise_line(random_source) for _ in range(valid_case_count)]
        shaped = shape_lines(font_path, lines, f"cases{max_digits}.txt")
        failures = []
        for line, glyph_names in zip(lines, shaped):
            actual = "".join(display_text.get(name, "<" + name + ">") for name in glyph_names)
            expected = expected_rendering(line, max_digits)
            if actual != expected:
                failures.append((line, expected, actual))
        passed = len(lines) - len(failures)
        print(f"N={max_digits}: {passed}/{len(lines)} passed ({100.0 * passed / len(lines):.2f}%)")
        for line, expected, actual in failures[:5]:
            print(f"  FAIL {line!r}\n    expected {expected!r}\n    actual   {actual!r}")
    except Exception as error:
        raise RuntimeError("test run failed") from error


if __name__ == "__main__":
    main()
