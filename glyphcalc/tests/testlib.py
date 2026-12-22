"""Shared helpers for the GlyphCalc tests: Python oracle, shaped-output decoding, generators.

The oracle states the input policy in one regular expression:

    an expression is  A op B =  where
      op in + - \u2212 : A and B have 1..N digits
      op in * \u00d7 / \u00f7 : A has 1..N digits and B is exactly one digit
    it must not be preceded by a digit . , = or an operator character,
    and '=' must not be followed by a digit.

Anything that is not such an expression must render exactly as typed.
"""

import json
import os
import random
import re
import subprocess
import sys

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(TESTS_DIR), "src"))

import constants  # noqa: E402

DIGITS = constants.DIGIT_CHARS
ADD_SUB_OPERATORS = constants.OPERATOR_CHARS[constants.OPERATOR_ADD] + constants.OPERATOR_CHARS[constants.OPERATOR_SUB]
MUL_OPERATORS = constants.OPERATOR_CHARS[constants.OPERATOR_MUL]
DIV_OPERATORS = constants.OPERATOR_CHARS[constants.OPERATOR_DIV]
SUBTRACTION_CHARS = constants.OPERATOR_CHARS[constants.OPERATOR_SUB]


def build_oracle_pattern(max_digits):
    """Return the compiled regex that defines a valid expression for N = max_digits.

    Args:
        max_digits: maximum digits per operand.
    """
    try:
        bad_before = re.escape(constants.BAD_PREDECESSOR_CHARS)
        add_sub = re.escape(ADD_SUB_OPERATORS)
        mul_div = re.escape(MUL_OPERATORS + DIV_OPERATORS)
        return re.compile(
            rf"(?<![{bad_before}])"
            rf"(?:([0-9]{{1,{max_digits}}})([{add_sub}])([0-9]{{1,{max_digits}}})"
            rf"|([0-9]{{1,{max_digits}}})([{mul_div}])([0-9]))"
            rf"=(?![0-9])"
        )
    except Exception as error:
        raise RuntimeError(f"build_oracle_pattern failed: {error}") from error


def compute_result(left_text, operator_char, right_text):
    """Return the result text the calculator should insert after '='.

    Args:
        left_text: digits of A.
        operator_char: the operator character as typed.
        right_text: digits of B.
    """
    try:
        left_value, right_value = int(left_text), int(right_text)
        if operator_char == constants.CHAR_PLUS:
            return str(left_value + right_value)
        if operator_char in SUBTRACTION_CHARS:
            return str(left_value - right_value)
        if operator_char in MUL_OPERATORS:
            return str(left_value * right_value)
        if operator_char in DIV_OPERATORS:
            if right_value == 0:
                return constants.DISPLAY_ERROR
            quotient, remainder = divmod(left_value, right_value)
            return str(quotient) + (f"{constants.DISPLAY_REMAINDER}{remainder}" if remainder else "")
        raise ValueError(f"unknown operator {operator_char!r}")
    except Exception as error:
        raise RuntimeError(f"compute_result failed: {error}") from error


def render_match(match):
    """Return the expected rendering of one regex match (expression + inserted result).

    Args:
        match: re.Match from the oracle pattern.
    """
    try:
        if match.group(1) is not None:
            result = compute_result(match.group(1), match.group(2), match.group(3))
        else:
            result = compute_result(match.group(4), match.group(5), match.group(6))
        return match.group(0) + result
    except Exception as error:
        raise RuntimeError(f"render_match failed: {error}") from error


def expected_rendering(text, pattern):
    """Return what a correct GlyphCalc font must display for one line of text.

    Args:
        text: input line.
        pattern: compiled oracle pattern.
    """
    try:
        return pattern.sub(render_match, text)
    except Exception as error:
        raise RuntimeError(f"expected_rendering failed on {text!r}: {error}") from error


def load_display_map(display_path=constants.DISPLAY_MAP_PATH):
    """Return (max_digits, glyph name -> displayed text) written by the font builder.

    Args:
        display_path: path of the .display.json file.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            payload = json.load(display_file)
        return payload["max_digits"], payload["display"]
    except Exception as error:
        raise RuntimeError(f"load_display_map({display_path}) failed: {error}") from error


def decode_glyphs(glyph_names, clusters, text, display_map):
    """Turn shaped glyph names back into the text a reader would see.

    Characters missing from the font (.notdef) are shown as their source character, which is
    what a browser does with font fallback.

    Args:
        glyph_names: shaped glyph names.
        clusters: cluster value (character index) per glyph.
        text: the input line.
        display_map: glyph name -> displayed text.
    """
    try:
        pieces = []
        for glyph_name, cluster in zip(glyph_names, clusters):
            if glyph_name == constants.NOTDEF:
                pieces.append(text[cluster])
            else:
                pieces.append(display_map.get(glyph_name, f"<{glyph_name}>"))
        return "".join(pieces)
    except Exception as error:
        raise RuntimeError(f"decode_glyphs failed: {error}") from error


class HarfBuzzShaper:
    """In-process HarfBuzz shaper (uharfbuzz) for one font file."""

    def __init__(self, font_path):
        """Load the font.

        Args:
            font_path: path of the TTF.
        """
        try:
            import uharfbuzz

            self.uharfbuzz = uharfbuzz
            with open(font_path, "rb") as font_file:
                font_bytes = font_file.read()
            self.face = uharfbuzz.Face(font_bytes)
            self.font = uharfbuzz.Font(self.face)
            self.glyph_names = [self.font.glyph_to_string(glyph_id) for glyph_id in range(self.face.glyph_count)]
        except Exception as error:
            raise RuntimeError(f"HarfBuzzShaper({font_path}) failed: {error}") from error

    def shape(self, text, features=None):
        """Return (glyph names, clusters) for one line.

        Args:
            text: input line.
            features: optional dict of feature tag -> bool.
        """
        try:
            buffer = self.uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            self.uharfbuzz.shape(self.font, buffer, features or {})
            names = [self.glyph_names[info.codepoint] for info in buffer.glyph_infos]
            clusters = [info.cluster for info in buffer.glyph_infos]
            return names, clusters
        except Exception as error:
            raise RuntimeError(f"shape({text!r}) failed: {error}") from error


def shape_with_cli(font_path, lines, scratch_path):
    """Shape many lines with one hb-shape CLI process; return (names, clusters) per line.

    Args:
        font_path: path of the TTF.
        lines: list of input lines (no newlines inside).
        scratch_path: temporary text file path.
    """
    try:
        with open(scratch_path, "w", encoding="utf-8") as text_file:
            text_file.write("\n".join(lines) + "\n")
        completed = subprocess.run(
            [constants.HB_SHAPE_BINARY, "--no-positions", f"--text-file={scratch_path}", font_path],
            capture_output=True, text=True, check=True,
        )
        results = []
        for output_line in completed.stdout.strip("\n").split("\n"):
            names, clusters = [], []
            for item in output_line.strip()[1:-1].split("|"):
                glyph_name, _, cluster_text = item.rpartition("=")
                names.append(glyph_name)
                clusters.append(int(cluster_text))
            results.append((names, clusters))
        return results
    except Exception as error:
        raise RuntimeError(f"shape_with_cli failed: {error}") from error


def random_number_text(random_source, length):
    """Return a random digit string; sometimes all nines, all zeros or zero-led.

    Args:
        random_source: random.Random.
        length: number of digits.
    """
    try:
        style = random_source.random()
        if style < 0.10:
            return "9" * length
        if style < 0.15:
            return "0" * length
        if style < 0.25 and length > 1:
            return "0" + "".join(random_source.choice(DIGITS) for _ in range(length - 1))
        if style < 0.30:
            return "1" + "0" * (length - 1)
        return "".join(random_source.choice(DIGITS) for _ in range(length))
    except Exception as error:
        raise RuntimeError(f"random_number_text failed: {error}") from error


def random_length(random_source, max_digits):
    """Return a random operand length biased toward 1 and max_digits.

    Args:
        random_source: random.Random.
        max_digits: N.
    """
    try:
        style = random_source.random()
        if style < 0.2:
            return max_digits
        if style < 0.3:
            return 1
        return random_source.randint(1, max_digits)
    except Exception as error:
        raise RuntimeError(f"random_length failed: {error}") from error


def random_expression(random_source, max_digits, operator_chars):
    """Return a random well-formed expression for one of the given operator characters.

    Args:
        random_source: random.Random.
        max_digits: N.
        operator_chars: string of allowed operator characters.
    """
    try:
        operator_char = random_source.choice(operator_chars)
        left = random_number_text(random_source, random_length(random_source, max_digits))
        if operator_char in MUL_OPERATORS + DIV_OPERATORS:
            right = random_source.choice(DIGITS)
        else:
            right = random_number_text(random_source, random_length(random_source, max_digits))
            if random_source.random() < 0.15:
                right = left if random_source.random() < 0.5 else left[:-1] + random_source.choice(DIGITS)
        return f"{left}{operator_char}{right}="
    except Exception as error:
        raise RuntimeError(f"random_expression failed: {error}") from error


def make_random_source(seed):
    """Return a seeded random.Random.

    Args:
        seed: integer seed.
    """
    try:
        return random.Random(seed)
    except Exception as error:
        raise RuntimeError(f"make_random_source failed: {error}") from error
