"""Randomized differential test: GSUB add / multiply-by-digit font (via hb-shape) versus Python.

Usage: python3.12 test_addmul.py <max_digits> <valid_cases_per_operator> [seed]
"""

import random
import re
import subprocess
import sys

from build_addmul import build_font

HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"
DIGITS = "0123456789"


def build_oracle_pattern(max_digits):
    """Return the compiled regex that defines which substrings are valid expressions."""
    try:
        return re.compile(
            r"(?<![0-9.\-+*/=])(?:([0-9]{1,%d})\+([0-9]{1,%d})|([0-9]{1,%d})\*([0-9]))=(?![0-9])"
            % (max_digits, max_digits, max_digits)
        )
    except Exception as error:
        raise RuntimeError("oracle pattern failed") from error


def render_match(match):
    """Return the expected rendering of one matched expression."""
    try:
        if match.group(1) is not None:
            result = int(match.group(1)) + int(match.group(2))
        else:
            result = int(match.group(3)) * int(match.group(4))
        return match.group(0) + str(result)
    except Exception as error:
        raise RuntimeError("match rendering failed") from error


def expected_rendering(line, pattern):
    """Return the text a correct calculator font should display for one input line."""
    try:
        return pattern.sub(render_match, line)
    except Exception as error:
        raise RuntimeError(f"oracle failed on {line!r}") from error


def random_number_text(random_source, length):
    """Return a random digit string; sometimes all nines, all zeros or zero-led."""
    try:
        style = random_source.random()
        if style < 0.12:
            return "9" * length
        if style < 0.18:
            return "0" * length
        if style < 0.3:
            return "0" + "".join(random_source.choice(DIGITS) for _ in range(length - 1))
        return "".join(random_source.choice(DIGITS) for _ in range(length))
    except Exception as error:
        raise RuntimeError("random number failed") from error


def random_length(random_source, max_digits):
    """Return a random operand length, biased toward 1 and max_digits."""
    try:
        style = random_source.random()
        if style < 0.15:
            return max_digits
        if style < 0.25:
            return 1
        return random_source.randint(1, max_digits)
    except Exception as error:
        raise RuntimeError("random length failed") from error


def random_add_expression(random_source, max_digits):
    """Return a random well-formed ``A+B=`` string."""
    try:
        first = random_number_text(random_source, random_length(random_source, max_digits))
        second = random_number_text(random_source, random_length(random_source, max_digits))
        if random_source.random() < 0.1:
            first, second = "9" * len(first), "1".rjust(len(second), "0")
        return f"{first}+{second}="
    except Exception as error:
        raise RuntimeError("random add failed") from error


def random_mul_expression(random_source, max_digits):
    """Return a random well-formed ``A*d=`` string."""
    try:
        first = random_number_text(random_source, random_length(random_source, max_digits))
        return f"{first}*{random_source.choice(DIGITS)}="
    except Exception as error:
        raise RuntimeError("random mul failed") from error


def random_noise_line(random_source):
    """Return a random string over the calculator alphabet (mostly malformed input)."""
    try:
        alphabet = "0123456789++**==.- x"
        noise = "".join(random_source.choice(alphabet) for _ in range(random_source.randint(1, 24)))
        return noise.strip() or "x"
    except Exception as error:
        raise RuntimeError("noise generation failed") from error


def edge_case_lines(max_digits):
    """Return hand-written malformed / boundary inputs."""
    try:
        longest = "9" * max_digits
        too_long = "9" * (max_digits + 1)
        return [
            "1+2=", "1+2=3", "1+2=3+4=", "1+2= 3+4=", "x12+3=", "x12*3=", "1+2=x", "-1+2=", "1.5+2=",
            "+2=", "1+=", "1+2", "1++2=", "1+2+3=", "2*3+4=", "1+2*3=", "1*2*3=", "5*3=5*3=",
            "1*23=", "12*=", "*3=", "1*3", "0+0=", "0*0=", "5*0=", "0*9=", "99+1=", "1+99=",
            f"{longest}+1=", f"1+{longest}=", f"{longest}+{longest}=", f"{too_long}+1=", f"1+{too_long}=",
            f"{too_long}+{too_long}=", f"{longest}*9=", f"{too_long}*9=", f"{longest}*1=", f"{longest}+{longest}= {longest}*9= 1+1=",
            "1+2=\n".strip(), "1+1= 2*2= 3+3= 4*4=", "x1+1=x2*2=x", f"0{longest}+1=", f"{longest}+0{longest}=",
            "1/2+3=", "1=2+3=", "1+2==", "=1+2=", "1 +2=", "1+ 2=", "1+2 =",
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


def report_group(label, lines, shaped, display_text, pattern, max_digits):
    """Compare one group of lines against the oracle; print its pass rate and first failures."""
    try:
        failures = []
        for line, glyph_names in zip(lines, shaped):
            actual = "".join(display_text.get(name, "<" + name + ">") for name in glyph_names)
            expected = expected_rendering(line, pattern)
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
    """Run the differential test for add, multiply, edge cases and noise."""
    try:
        max_digits = int(sys.argv[1])
        valid_case_count = int(sys.argv[2])
        seed = int(sys.argv[3]) if len(sys.argv) > 3 else 12345
        random_source = random.Random(seed)
        font_path = f"addmul{max_digits}.ttf"
        display_text = build_font(max_digits, font_path)
        pattern = build_oracle_pattern(max_digits)
        groups = [
            ("add", [random_add_expression(random_source, max_digits) for _ in range(valid_case_count)]),
            ("mul", [random_mul_expression(random_source, max_digits) for _ in range(valid_case_count)]),
            ("edge", edge_case_lines(max_digits)),
            ("mixed", [
                random_source.choice([random_add_expression, random_mul_expression])(random_source, max_digits)
                + random_source.choice([" ", "x", " ", "."]) 
                + random_source.choice([random_add_expression, random_mul_expression])(random_source, max_digits)
                for _ in range(valid_case_count // 2)
            ]),
            ("noise", [random_noise_line(random_source) for _ in range(valid_case_count)]),
        ]
        all_lines = [line for _, lines in groups for line in lines]
        shaped_all = shape_lines(font_path, all_lines, f"cases_addmul{max_digits}.txt")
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
