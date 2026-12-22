"""Test harness for the fixed-frame calculator font.

Compares the shaped output of the font against a reference model of the input
syntax, over (1) random valid a+b / a-b expressions (leading zeros, max width,
negative results), (2) a fixed list of invalid inputs that must stay untouched,
and (3) random fuzz strings over the font's alphabet.

Shaping back ends:
    uharfbuzz  (in-process, bundled HarfBuzz)    -- default, used for bulk tests
    hb-shape   (CLI, Homebrew HarfBuzz 14.2.1)   -- --backend hb-shape
    coretext   (hb-shape --shaper=coretext)      -- --backend coretext

Usage:
    python3.12 test_font.py --width 16 --count 3000 [--backend uharfbuzz|hb-shape|coretext]
"""

import argparse
import json
import os
import random
import subprocess
import sys
import tempfile
import time

import constants as const

BACKEND_UHARFBUZZ = "uharfbuzz"
BACKEND_HB_SHAPE = "hb-shape"
BACKEND_CORETEXT = "coretext"
RESULT_OPEN = "["
RESULT_CLOSE = "]"
FUZZ_ALPHABET = "0123456789+-=. x"
BUFFER_UNSUCCESSFUL = "<buffer-unsuccessful>"


def glyph_text_map():
    """Return glyph name -> rendered text for every glyph that may appear in final output."""
    try:
        mapping = {digit_name: str(value) for value, digit_name in enumerate(const.DIGIT_NAMES)}
        mapping.update({
            const.GLYPH_PLUS: const.CHAR_PLUS,
            const.GLYPH_HYPHEN: const.CHAR_MINUS,
            const.GLYPH_EQUAL: const.CHAR_EQUAL,
            const.GLYPH_PERIOD: const.CHAR_PERIOD,
            const.GLYPH_COMMA: const.CHAR_COMMA,
            const.GLYPH_SPACE: const.CHAR_SPACE,
            const.NOTDEF: "x",
        })
        return mapping
    except Exception as error:
        raise RuntimeError(f"glyph_text_map failed: {error}") from error


GLYPH_TEXT = glyph_text_map()


def render_glyphs(glyph_rows):
    """Turn shaped (glyph name, advance) rows into a string; result runs are wrapped in [ ].

    Result glyphs map to their digit (res.d), "-" (res.minus) or "" (res.blank). The
    function also asserts that res.blank has zero advance and every visible glyph has
    the monospace advance.
    """
    try:
        pieces = []
        inside_result = False
        for glyph_name, advance in glyph_rows:
            is_result = glyph_name.startswith("res.")
            if is_result and not inside_result:
                pieces.append(RESULT_OPEN)
                inside_result = True
            if not is_result and inside_result:
                pieces.append(RESULT_CLOSE)
                inside_result = False
            if glyph_name in (const.RESULT_BLANK, const.RESULT_BLANK_NEGATIVE):
                if advance != const.ZERO_WIDTH:
                    pieces.append("<blank-advance>")
                continue
            if advance != const.ADVANCE_WIDTH:
                pieces.append(f"<advance:{glyph_name}:{advance}>")
            if glyph_name == const.RESULT_MINUS:
                pieces.append(const.CHAR_MINUS)
            elif is_result:
                pieces.append(glyph_name.split(".")[1])
            else:
                pieces.append(GLYPH_TEXT.get(glyph_name, f"{const.TEXT_FOR_GLYPH_UNKNOWN}{glyph_name}"))
        if inside_result:
            pieces.append(RESULT_CLOSE)
        return "".join(pieces)
    except Exception as error:
        raise RuntimeError(f"render_glyphs failed: {error}") from error


def digit_run_left(text, end_index):
    """Return the start index of the maximal digit run ending just before `end_index`."""
    try:
        start_index = end_index
        while start_index > 0 and text[start_index - 1].isdigit():
            start_index -= 1
        return start_index
    except Exception as error:
        raise RuntimeError(f"digit_run_left failed: {error}") from error


def reference_render(text, frame_width):
    """Return the expected rendering of `text` under the font's syntax (reference model).

    An expression is `A op B =` where A and B are maximal digit runs of 1..W digits,
    op is + or -, "=" is not followed by a digit, and A starts the text or follows a
    space. The result is appended after "=" in brackets.
    """
    try:
        insertions = {}
        for equal_index, char in enumerate(text):
            if char != const.CHAR_EQUAL:
                continue
            if equal_index + 1 < len(text) and text[equal_index + 1].isdigit():
                continue
            b_start = digit_run_left(text, equal_index)
            b_length = equal_index - b_start
            if not 1 <= b_length <= frame_width or b_start == 0:
                continue
            operator_char = text[b_start - 1]
            if operator_char not in (const.CHAR_PLUS, const.CHAR_MINUS):
                continue
            a_end = b_start - 1
            a_start = digit_run_left(text, a_end)
            a_length = a_end - a_start
            if not 1 <= a_length <= frame_width:
                continue
            if a_start > 0 and text[a_start - 1] != const.CHAR_SPACE:
                continue
            a_value = int(text[a_start:a_end])
            b_value = int(text[b_start:equal_index])
            result = a_value + b_value if operator_char == const.CHAR_PLUS else a_value - b_value
            insertions[equal_index] = f"{RESULT_OPEN}{result}{RESULT_CLOSE}"
        return "".join(char + insertions.get(index, "") for index, char in enumerate(text))
    except Exception as error:
        raise RuntimeError(f"reference_render({text!r}) failed: {error}") from error


class UharfbuzzShaper:
    """In-process shaper using uharfbuzz."""

    def __init__(self, font_path):
        """Load the font file."""
        try:
            import uharfbuzz

            self.uharfbuzz = uharfbuzz
            with open(font_path, "rb") as font_file:
                font_data = font_file.read()
            self.face = uharfbuzz.Face(font_data)
            self.font = uharfbuzz.Font(self.face)
        except Exception as error:
            raise RuntimeError(f"UharfbuzzShaper({font_path}) failed: {error}") from error

    def shape_many(self, texts, features=None):
        """Shape each text; return a list of [(glyph name, advance)] rows."""
        try:
            all_rows = []
            for text in texts:
                buffer = self.uharfbuzz.Buffer()
                buffer.add_str(text)
                buffer.guess_segment_properties()
                try:
                    self.uharfbuzz.shape(self.font, buffer, features or {})
                except MemoryError:
                    # HarfBuzz marked the buffer unsuccessful (max_ops / max_len budget exhausted).
                    all_rows.append([(BUFFER_UNSUCCESSFUL, 0)])
                    continue
                rows = [
                    (self.font.glyph_to_string(info.codepoint), position.x_advance)
                    for info, position in zip(buffer.glyph_infos, buffer.glyph_positions)
                ]
                all_rows.append(rows)
            return all_rows
        except Exception as error:
            raise RuntimeError(f"UharfbuzzShaper.shape_many failed: {error}") from error


class CommandLineShaper:
    """Shaper that runs hb-shape over a text file (one line per test)."""

    def __init__(self, font_path, shaper_name=None):
        """Remember the font and the optional --shaper value (e.g. coretext)."""
        try:
            self.font_path = font_path
            self.shaper_name = shaper_name
        except Exception as error:
            raise RuntimeError(f"CommandLineShaper failed: {error}") from error

    def shape_many(self, texts, features=None):
        """Shape each text with one hb-shape process; return [(glyph name, advance)] rows."""
        try:
            with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as text_file:
                text_file.write("\n".join(texts) + "\n")
                text_path = text_file.name
            command = [const.HB_SHAPE_BINARY, self.font_path, f"--text-file={text_path}",
                       "--no-clusters", "--output-format=json"]
            if self.shaper_name:
                command.append(f"--shaper={self.shaper_name}")
            if features:
                command.append("--features=" + ",".join(f"{tag}={value}" for tag, value in features.items()))
            completed = subprocess.run(command, capture_output=True, text=True, check=True)
            os.unlink(text_path)
            output_lines = [line for line in completed.stdout.splitlines() if line.strip()]
            if len(output_lines) != len(texts):
                raise RuntimeError(f"expected {len(texts)} output lines, got {len(output_lines)}")
            return [[(row["g"], row["ax"]) for row in json.loads(line)] for line in output_lines]
        except Exception as error:
            raise RuntimeError(f"CommandLineShaper.shape_many failed: {error}") from error


def make_shaper(backend, font_path):
    """Return a shaper object for the named back end."""
    try:
        if backend == BACKEND_UHARFBUZZ:
            return UharfbuzzShaper(font_path)
        if backend == BACKEND_HB_SHAPE:
            return CommandLineShaper(font_path)
        if backend == BACKEND_CORETEXT:
            return CommandLineShaper(font_path, shaper_name="coretext")
        raise ValueError(f"unknown backend {backend}")
    except Exception as error:
        raise RuntimeError(f"make_shaper({backend}) failed: {error}") from error


def random_operand(generator, frame_width, force_length=None):
    """Return a random operand string of 1..W digits (sometimes with leading zeros)."""
    try:
        length = force_length or generator.choice([generator.randint(1, frame_width), frame_width])
        digits = [generator.choice(const.DIGIT_CHARS) for repetition_index in range(length)]
        if generator.random() < 0.15:
            zero_count = generator.randint(1, length)
            digits[:zero_count] = ["0"] * zero_count
        return "".join(digits)
    except Exception as error:
        raise RuntimeError(f"random_operand failed: {error}") from error


def valid_cases(generator, frame_width, count):
    """Return `count` random valid expressions (half +, half -), including edge cases."""
    try:
        nines = "9" * frame_width
        cases = [
            f"{nines}+{nines}=", f"{nines}+1=", f"1+{nines}=", f"0-{nines}=", f"{nines}-{nines}=",
            f"1-{nines}=", f"{'0' * frame_width}+{'0' * frame_width}=", "0+0=", "0-0=", "5-7=", "100-99=",
            f"1{'0' * (frame_width - 1)}-1=", f"1-1{'0' * (frame_width - 1)}=",
        ]
        while len(cases) < count:
            operator_char = const.CHAR_PLUS if len(cases) % 2 else const.CHAR_MINUS
            cases.append(f"{random_operand(generator, frame_width)}{operator_char}{random_operand(generator, frame_width)}=")
        return cases[:count]
    except Exception as error:
        raise RuntimeError(f"valid_cases failed: {error}") from error


def invalid_cases(frame_width):
    """Return inputs that must be left untouched."""
    try:
        too_long = "1" * (frame_width + 1)
        return [
            "1+2", "1+2=3", "+1=", "1+=", "1++2=", "1+2+3=", "1.5+2=", "1,5+2=", "1+2.5=",
            f"{too_long}+1=", f"1+{too_long}=", f"{too_long}-{too_long}=", "=", "1=", "-1+2=",
            "1 + 2 =", "x1+2=", "1+2=3+4=", "=1+2=", "12+34=5", "1-2=0", "+=", "-=", "1--2=",
            "1+-2=", "1x+2=", ".1+2=",
        ]
    except Exception as error:
        raise RuntimeError(f"invalid_cases failed: {error}") from error


def multi_expression_cases(generator, frame_width, count):
    """Return lines with several expressions separated by spaces."""
    try:
        cases = []
        for repetition_index in range(count):
            parts = []
            for repetition_index in range(generator.randint(2, 4)):
                operator_char = generator.choice([const.CHAR_PLUS, const.CHAR_MINUS])
                parts.append(f"{random_operand(generator, frame_width)}{operator_char}{random_operand(generator, frame_width)}=")
            cases.append(" ".join(parts))
        return cases
    except Exception as error:
        raise RuntimeError(f"multi_expression_cases failed: {error}") from error


def fuzz_cases(generator, frame_width, count, include_unmapped=True):
    """Return random strings over the font alphabet (biased toward near-valid shapes).

    With include_unmapped=False the letter "x" (not in the font) is never generated;
    CoreText and browsers split runs at characters the font lacks (font fallback), so
    such characters behave like a start of text there instead of a blocker.
    """
    try:
        alphabet = FUZZ_ALPHABET if include_unmapped else FUZZ_ALPHABET.replace("x", "")
        prefixes = ["", " ", "-", "1", ".", "x", "= "] if include_unmapped else ["", " ", "-", "1", ".", "= "]
        cases = []
        for repetition_index in range(count):
            if generator.random() < 0.5:
                length = generator.randint(1, 3 * frame_width + 6)
                cases.append("".join(generator.choice(alphabet) for repetition_index in range(length)))
            else:
                left = random_operand(generator, frame_width + 1)
                right = random_operand(generator, frame_width + 1)
                prefix = generator.choice(prefixes)
                suffix = generator.choice(["", " ", "5", "=", " 1+1=", "."])
                operator_char = generator.choice("+-=.")
                cases.append(f"{prefix}{left}{operator_char}{right}={suffix}")
        return cases
    except Exception as error:
        raise RuntimeError(f"fuzz_cases failed: {error}") from error


def run_suite(font_path, frame_width, count, backend, seed, include_unmapped=True):
    """Run all test groups; return a summary dict with failures (first few per group)."""
    try:
        generator = random.Random(seed)
        shaper = make_shaper(backend, font_path)
        groups = {
            "valid": valid_cases(generator, frame_width, count),
            "invalid": [case for case in invalid_cases(frame_width) if include_unmapped or "x" not in case],
            "multi": multi_expression_cases(generator, frame_width, max(10, count // 10)),
            "fuzz": fuzz_cases(generator, frame_width, max(10, count // 2), include_unmapped),
        }
        summary = {"font": os.path.basename(font_path), "backend": backend, "frame_width": frame_width, "groups": {}}
        for group_name, texts in groups.items():
            started = time.perf_counter()
            shaped_rows = shaper.shape_many(texts)
            elapsed = time.perf_counter() - started
            failures = []
            for text, rows in zip(texts, shaped_rows):
                expected = reference_render(text, frame_width)
                actual = render_glyphs(rows)
                if expected != actual:
                    failures.append({"input": text, "expected": expected, "actual": actual})
            summary["groups"][group_name] = {
                "cases": len(texts),
                "passed": len(texts) - len(failures),
                "seconds": round(elapsed, 3),
                "microseconds_per_case": round(1e6 * elapsed / len(texts), 1),
                "first_failures": failures[:5],
            }
        return summary
    except Exception as error:
        raise RuntimeError(f"run_suite({font_path}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=const.DEFAULT_FRAME_WIDTH)
        parser.add_argument("--count", type=int, default=2000)
        parser.add_argument("--backend", default=BACKEND_UHARFBUZZ,
                            choices=[BACKEND_UHARFBUZZ, BACKEND_HB_SHAPE, BACKEND_CORETEXT])
        parser.add_argument("--font", default=None)
        parser.add_argument("--variant", default=const.DEFAULT_VARIANT, choices=const.VARIANTS)
        parser.add_argument("--seed", type=int, default=const.DEFAULT_RANDOM_SEED)
        parser.add_argument("--json-out", default=None)
        parser.add_argument("--no-unmapped", action="store_true",
                            help="never generate characters missing from the font (for CoreText/browsers)")
        arguments = parser.parse_args()
        font_path = arguments.font or os.path.join(const.BUILD_DIR, const.FONT_FILE_TEMPLATE.format(
            width=arguments.width, variant=arguments.variant))
        summary = run_suite(font_path, arguments.width, arguments.count, arguments.backend, arguments.seed,
                            include_unmapped=not arguments.no_unmapped)
        print(json.dumps(summary, indent=2))
        if arguments.json_out:
            with open(arguments.json_out, "w", encoding="utf-8") as json_file:
                json.dump(summary, json_file, indent=2)
        all_passed = all(group["passed"] == group["cases"] for group in summary["groups"].values())
        return 0 if all_passed else 1
    except Exception as error:
        print(f"test run failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
