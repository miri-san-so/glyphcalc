"""Randomized differential test: GSUB N-digit by N-digit multiplier (via hb-shape) versus Python.

Usage: python3.12 test_mulnn.py <max_digits> <valid_cases> [seed]
"""

import random
import re
import subprocess
import sys

from build_mulnn import build_font
from test_addmul import random_number_text, random_length, random_noise_line, shape_lines

DIGITS = "0123456789"


def build_oracle_pattern(max_digits):
    """Return the compiled regex that defines which substrings are valid expressions."""
    try:
        return re.compile(
            r"(?<![0-9.\-+*/=])([0-9]{1,%d})\*([0-9]{1,%d})=(?![0-9])" % (max_digits, max_digits)
        )
    except Exception as error:
        raise RuntimeError("oracle pattern failed") from error


def render_match(match):
    """Return the expected rendering of one matched expression."""
    try:
        return match.group(0) + str(int(match.group(1)) * int(match.group(2)))
    except Exception as error:
        raise RuntimeError("match rendering failed") from error


def random_expression(random_source, max_digits):
    """Return a random well-formed ``A*B=`` string."""
    try:
        first = random_number_text(random_source, random_length(random_source, max_digits))
        second = random_number_text(random_source, random_length(random_source, max_digits))
        return f"{first}*{second}="
    except Exception as error:
        raise RuntimeError("random expression failed") from error


def edge_case_lines(max_digits):
    """Return hand-written malformed / boundary inputs."""
    try:
        longest = "9" * max_digits
        too_long = "9" * (max_digits + 1)
        return [
            "1*2=", "0*0=", "5*0=", "0*5=", "9*9=", "10*10=", "1*2=3", "1*2=3*4=", "1*2= 3*4=", "x12*3=",
            "-1*2=", "1.5*2=", "*2=", "1*=", "1*2", "1**2=", "1*2*3=", "1+2=", "2+3*4=", "2*3+4=", "1=2*3=",
            "1*2==", "=1*2=", "1 *2=", "1* 2=", "1*2 =", "7*8= 6*7= 1*1=", "x1*1=x2*2=x",
            f"{longest}*{longest}=", f"{longest}*1=", f"1*{longest}=", f"{too_long}*1=", f"1*{too_long}=",
            f"{too_long}*{too_long}=", f"{longest}*{longest}= {longest}*9= 1*1=", f"0{longest}*{longest}=",
            "1" + "0" * (max_digits - 1) + "*" + "1" + "0" * (max_digits - 1) + "=",
        ]
    except Exception as error:
        raise RuntimeError("edge cases failed") from error


def report_group(label, lines, shaped, display_text, pattern, max_digits):
    """Compare one group of lines against the oracle; print its pass rate and first failures."""
    try:
        failures = []
        for line, glyph_names in zip(lines, shaped):
            actual = "".join(display_text.get(name, "<" + name + ">") for name in glyph_names)
            expected = pattern.sub(render_match, line)
            if actual != expected:
                failures.append((line, expected, actual))
        passed = len(lines) - len(failures)
        print(f"N={max_digits} {label}: {passed}/{len(lines)} passed ({100.0 * passed / len(lines):.2f}%)")
        for line, expected, actual in failures[:5]:
            print(f"  FAIL {line!r}\n    expected {expected!r}\n    actual   {actual!r}")
        return len(failures)
    except Exception as error:
        raise RuntimeError("report failed") from error


def main():
    """Run the differential test for valid, edge, mixed and noise lines."""
    try:
        max_digits = int(sys.argv[1])
        valid_case_count = int(sys.argv[2])
        seed = int(sys.argv[3]) if len(sys.argv) > 3 else 12345
        random_source = random.Random(seed)
        font_path = f"mulnn{max_digits}.ttf"
        display_text = build_font(max_digits, font_path)
        pattern = build_oracle_pattern(max_digits)
        groups = [
            ("valid", [random_expression(random_source, max_digits) for _ in range(valid_case_count)]),
            ("edge", edge_case_lines(max_digits)),
            ("mixed", [
                random_expression(random_source, max_digits) + random_source.choice([" ", "x", " ", "."])
                + random_expression(random_source, max_digits) for _ in range(valid_case_count // 4)
            ]),
            ("noise", [random_noise_line(random_source) for _ in range(valid_case_count)]),
        ]
        all_lines = [line for _, lines in groups for line in lines]
        shaped_all = shape_lines(font_path, all_lines, f"cases_mulnn{max_digits}.txt")
        offset = 0
        total_failures = 0
        for label, lines in groups:
            total_failures += report_group(label, lines, shaped_all[offset:offset + len(lines)],
                                           display_text, pattern, max_digits)
            offset += len(lines)
        print(f"N={max_digits} total failures: {total_failures}")
    except Exception as error:
        raise RuntimeError("test run failed") from error


if __name__ == "__main__":
    main()
