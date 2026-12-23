"""Shared helpers for the GlyphCalc tests: Python oracle, shaped-output decoding, generators.

The oracle states the input policy independently of the GSUB program:

    an expression is  A op B =  where A is the maximal run of ASCII digits before op and
      op in + - \u2212 : A and B have 1..W digits (W = 169 since v2, decision D36)
      op in * \u00d7 : A and B have 1..N digits (N = 20, the multiplication grid, decision D43)
      op in / \u00f7 : A has 1..N digits and B is exactly one digit
    right guard: '=' is not followed by a digit (ASCII or full-width), by '=', or by any number of
      space-like characters and then a digit; nor (D42), directly or across spaces, by a sign or
      point (+ - \u2212 .) and then a digit (`3-5=-2`, `7-9= -2`, `2+2=.5` are written answers)
    left boundary (character just before A):
      a space-like character preceded (through any number of spaces, D40) by a digit -> invalid (`1 000+1=`)
      loose:  start of text, a space-like character, or a character the font does not cover
              (a browser shapes it in a fallback font, i.e. a new run) -> valid; any other
              covered character (letters, punctuation, digits, '=', operators) -> invalid
      strict: only a space-like character or '=' -> valid; start of text -> invalid

Anything that is not such an expression must render exactly as typed.
"""

import json
import os
import random
import re
import subprocess
import sys
import unicodedata

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(TESTS_DIR), "src"))

import constants  # noqa: E402

DIGITS = constants.DIGIT_CHARS
ADD_SUB_OPERATORS = constants.OPERATOR_CHARS[constants.OPERATOR_ADD] + constants.OPERATOR_CHARS[constants.OPERATOR_SUB]
MUL_OPERATORS = constants.OPERATOR_CHARS[constants.OPERATOR_MUL]
DIV_OPERATORS = constants.OPERATOR_CHARS[constants.OPERATOR_DIV]
SUBTRACTION_CHARS = constants.OPERATOR_CHARS[constants.OPERATOR_SUB]
ALL_OPERATOR_CHARS = ADD_SUB_OPERATORS + MUL_OPERATORS + DIV_OPERATORS
DIGIT_ANY_CHARS = DIGITS + constants.FULLWIDTH_DIGIT_CHARS
RESULT_OPEN = "\u27e6"    # marks the start of a run of visible result glyphs in decoded text
RESULT_CLOSE = "\u27e7"
CANDIDATE_PATTERN = re.compile(rf"(?<![0-9])([0-9]+)([{re.escape(ALL_OPERATOR_CHARS)}])([0-9]+)=")
COVERED_CODEPOINTS = frozenset(constants.CMAP_ENTRIES)


class OperandWidths(int):
    """N, the operand width of x and /, as an int that also carries W (``.addsub``), the operand
    width of + and - (v2, decision D36). Every test passes it where v1 passed N, so the helpers
    below can size + / - operands by W and x / / operands by N."""

    def __new__(cls, max_digits, addsub_digits=None):
        """Create the value.

        Args:
            max_digits: N.
            addsub_digits: W (None: same as N, the v1 meaning).
        """
        try:
            value = int.__new__(cls, max_digits)
            value.addsub = int(max_digits) if addsub_digits is None else int(addsub_digits)
            return value
        except Exception as error:
            raise RuntimeError(f"OperandWidths({max_digits}, {addsub_digits}) failed: {error}") from error


def addsub_width(max_digits):
    """Return W (operand width of + and -) for an N that may be a plain int or OperandWidths.

    Args:
        max_digits: int or OperandWidths.
    """
    try:
        return getattr(max_digits, "addsub", int(max_digits))
    except Exception as error:
        raise RuntimeError(f"addsub_width failed: {error}") from error


def default_widths():
    """Return the widths of the shipped fonts (N = 20, W = 169)."""
    try:
        return OperandWidths(constants.DEFAULT_MAX_DIGITS, constants.DEFAULT_ADDSUB_DIGITS)
    except Exception as error:
        raise RuntimeError(f"default_widths failed: {error}") from error


def operand_width(max_digits, operator_char):
    """Return the operand width of one operator character: W for + and -, N for x and /.

    Args:
        max_digits: int or OperandWidths.
        operator_char: the operator character.
    """
    try:
        return addsub_width(max_digits) if operator_char in ADD_SUB_OPERATORS else int(max_digits)
    except Exception as error:
        raise RuntimeError(f"operand_width failed: {error}") from error


def is_covered(character, decomposes=True):
    """Return True if the font shapes this character itself (directly or after NFD decomposition).

    HarfBuzz decomposes an uncovered precomposed character (e.g. U+00E9) when the font covers
    every part of its canonical decomposition, so such characters stay in the run. CoreText does
    not: it shapes them with a fallback font, which starts a new run.

    Args:
        character: one character.
        decomposes: True for HarfBuzz-like engines, False for CoreText.
    """
    try:
        if ord(character) in COVERED_CODEPOINTS:
            return True
        if not decomposes:
            return False
        decomposed = unicodedata.normalize("NFD", character)
        return decomposed != character and all(ord(part) in COVERED_CODEPOINTS for part in decomposed)
    except Exception as error:
        raise RuntimeError(f"is_covered({character!r}) failed: {error}") from error


class Oracle:
    """Reference implementation of the input policy for one N and one boundary mode."""

    def __init__(self, max_digits, boundary_mode=constants.BOUNDARY_LOOSE, decomposes=True):
        """Store the policy parameters.

        Args:
            max_digits: N, maximum digits per operand of x and / (an OperandWidths also gives W).
            boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
            decomposes: whether the engine decomposes uncovered precomposed characters (HarfBuzz
                does, CoreText does not); see is_covered.
        """
        try:
            self.max_digits = int(max_digits)
            self.addsub_digits = addsub_width(max_digits)
            self.boundary_mode = boundary_mode
            self.decomposes = decomposes
        except Exception as error:
            raise RuntimeError(f"Oracle init failed: {error}") from error

    def left_boundary_ok(self, text, start):
        """Return True if the character before operand A (at ``start``) allows an expression.

        Args:
            text: the whole line.
            start: index of the first digit of A.
        """
        try:
            strict = self.boundary_mode == constants.BOUNDARY_STRICT
            if start == 0:
                return not strict
            previous = text[start - 1]
            if previous in constants.SPACE_LIKE_CHARS:
                space_count = 0
                while start - 1 - space_count >= 0 and text[start - 1 - space_count] in constants.SPACE_LIKE_CHARS:
                    space_count += 1
                before_spaces = start - 1 - space_count
                if before_spaces >= 0 \
                        and text[before_spaces] in DIGIT_ANY_CHARS:
                    return False
                return True
            if previous == constants.CHAR_EQUAL:
                return strict
            if strict:
                return False
            return not is_covered(previous, self.decomposes)
        except Exception as error:
            raise RuntimeError(f"left_boundary_ok failed: {error}") from error

    def signed_number_at(self, text, index):
        """Return True if a sign or point followed by a digit starts at ``index`` (D42).

        Args:
            text: the whole line.
            index: position to look at.
        """
        try:
            return (index + 1 < len(text) and text[index] in constants.SIGN_POINT_CHARS
                    and text[index + 1] in DIGIT_ANY_CHARS)
        except Exception as error:
            raise RuntimeError(f"signed_number_at failed: {error}") from error

    def right_guard_ok(self, text, end):
        """Return True if what follows '=' (index ``end`` is just after it) allows a result.

        Args:
            text: the whole line.
            end: index right after the '='.
        """
        try:
            if end >= len(text):
                return True
            following = text[end]
            if following in DIGIT_ANY_CHARS or following == constants.CHAR_EQUAL:
                return False
            if self.signed_number_at(text, end):
                return False
            if following in constants.SPACE_LIKE_CHARS:
                space_count = 0
                while end + space_count < len(text) and text[end + space_count] in constants.SPACE_LIKE_CHARS:
                    space_count += 1
                after_spaces = end + space_count
                if self.signed_number_at(text, after_spaces):
                    return False
                if after_spaces < len(text) \
                        and text[after_spaces] in DIGIT_ANY_CHARS \
                        and not self.starts_expression(text, after_spaces):
                    return False
            return True
        except Exception as error:
            raise RuntimeError(f"right_guard_ok failed: {error}") from error

    def starts_expression(self, text, start):
        """Return True if a valid expression's operand A starts at ``start`` (after spaces).

        Mirrors the font: TAG gives A tags only to the digits of a well-formed ``A op B =``
        whose own '=' is not guarded (checked recursively to the right). For x and / A must fit
        (A carries position tags up to N), and for / B must be one digit; for + and - any length
        counts, and so does B of x (v2 tags carry no position, decisions D36 / D43: a too-long
        expression after the spaces still releases the guard, although it shows no result
        itself). The left boundary is a space here, which is valid in both modes.

        Args:
            text: the whole line.
            start: index of the digit right after the spaces.
        """
        try:
            match = CANDIDATE_PATTERN.match(text, start)
            if match is None:
                return False
            if match.group(2) in MUL_OPERATORS:
                if len(match.group(1)) > self.max_digits:
                    return False
            elif match.group(2) not in ADD_SUB_OPERATORS \
                    and not self.operands_ok(match.group(1), match.group(2), match.group(3)):
                return False
            return self.right_guard_ok(text, match.end())
        except Exception as error:
            raise RuntimeError(f"starts_expression failed: {error}") from error

    def operands_ok(self, left_text, operator_char, right_text):
        """Return True if the operand lengths are allowed for this operator.

        Args:
            left_text: digits of A.
            operator_char: the operator character.
            right_text: digits of B.
        """
        try:
            if operator_char in MUL_OPERATORS:
                # The soroban grid (D43): A and B each 1..N digits.
                return 1 <= len(left_text) <= self.max_digits and 1 <= len(right_text) <= self.max_digits
            if operator_char in DIV_OPERATORS:
                return 1 <= len(left_text) <= self.max_digits and len(right_text) == 1
            return 1 <= len(left_text) <= self.addsub_digits and 1 <= len(right_text) <= self.addsub_digits
        except Exception as error:
            raise RuntimeError(f"operands_ok failed: {error}") from error

    def expressions(self, text):
        """Return a list of (end index after '=', result text) for every valid expression.

        Args:
            text: input line.
        """
        try:
            found = []
            for match in CANDIDATE_PATTERN.finditer(text):
                left_text, operator_char, right_text = match.group(1), match.group(2), match.group(3)
                if not self.operands_ok(left_text, operator_char, right_text):
                    continue
                if not self.left_boundary_ok(text, match.start()):
                    continue
                if not self.right_guard_ok(text, match.end()):
                    continue
                found.append((match.end(), compute_result(left_text, operator_char, right_text)))
            return found
        except Exception as error:
            raise RuntimeError(f"expressions({text!r}) failed: {error}") from error

    def render(self, text, mark_results=False):
        """Return what a correct GlyphCalc font must display for one line of text.

        Args:
            text: input line.
            mark_results: wrap each inserted result in RESULT_OPEN / RESULT_CLOSE.
        """
        try:
            pieces = []
            cursor = 0
            for end, result in self.expressions(text):
                pieces.append(text[cursor:end])
                pieces.append(f"{RESULT_OPEN}{result}{RESULT_CLOSE}" if mark_results else result)
                cursor = end
            pieces.append(text[cursor:])
            return "".join(pieces)
        except Exception as error:
            raise RuntimeError(f"render({text!r}) failed: {error}") from error


def build_oracle_pattern(max_digits, boundary_mode=constants.BOUNDARY_LOOSE, decomposes=True):
    """Return the Oracle for N = max_digits (kept under its v1 name for the test scripts).

    Args:
        max_digits: maximum digits per operand.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        decomposes: False for CoreText (see is_covered).
    """
    try:
        return Oracle(max_digits, boundary_mode, decomposes)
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


def expected_rendering(text, oracle, mark_results=False):
    """Return what a correct GlyphCalc font must display for one line of text.

    Args:
        text: input line.
        oracle: Oracle instance.
        mark_results: wrap each inserted result in RESULT_OPEN / RESULT_CLOSE.
    """
    try:
        return oracle.render(text, mark_results)
    except Exception as error:
        raise RuntimeError(f"expected_rendering failed on {text!r}: {error}") from error


def load_display_map(display_path=constants.DISPLAY_MAP_PATH):
    """Return (widths, glyph name -> displayed text) written by the font builder.

    ``widths`` is an OperandWidths: N as an int, W as ``.addsub`` (v1 maps have no W: W = N).

    The map gains the key RESULT_GLYPHS_KEY (a set of visible result glyph names).

    Args:
        display_path: path of the .display.json file.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            payload = json.load(display_file)
        display_map = dict(payload["display"])
        display_map[RESULT_GLYPHS_KEY] = frozenset(payload.get("result_glyphs", ()))
        return OperandWidths(payload["max_digits"], payload.get("addsub_digits")), display_map
    except Exception as error:
        raise RuntimeError(f"load_display_map({display_path}) failed: {error}") from error


RESULT_GLYPHS_KEY = "__result_glyphs__"
SOURCE_CHARACTER_GLYPHS = frozenset((constants.NOTDEF, constants.GLYPH_SPACE) + constants.SPACE_STATE_GLYPHS)


def decode_glyphs(glyph_names, clusters, text, display_map, mark_results=False):
    """Turn shaped glyph names back into the text a reader would see.

    Characters missing from the font (.notdef) are shown as their source character, which is
    what a browser does with font fallback.

    Args:
        glyph_names: shaped glyph names.
        clusters: cluster value (character index) per glyph.
        text: the input line.
        display_map: glyph name -> displayed text (from load_display_map).
        mark_results: wrap each run of visible result glyphs in RESULT_OPEN / RESULT_CLOSE.
    """
    try:
        result_glyphs = display_map.get(RESULT_GLYPHS_KEY, frozenset())
        pieces = []
        marks_seen = {}
        inside_result = False
        for glyph_name, cluster in zip(glyph_names, clusters):
            is_result = glyph_name in result_glyphs
            if mark_results and is_result != inside_result:
                pieces.append(RESULT_OPEN if is_result else RESULT_CLOSE)
                inside_result = is_result
            if glyph_name in SOURCE_CHARACTER_GLYPHS:
                # .notdef (browser fallback) and glyphs shared by several code points (every
                # space-like character uses the space glyph) show the character that was typed.
                pieces.append(text[cluster])
            elif glyph_name == constants.GLYPH_COMBINING_MARK:
                source_character = text[cluster]
                if unicodedata.normalize("NFD", source_character) != source_character:
                    # HarfBuzz decomposed a precomposed character (e.g. U+00E9 -> e + U+0301).
                    if pieces:
                        pieces[-1] = source_character
                else:
                    # The k-th mark glyph of a cluster shows the k-th combining character after its base.
                    marks_seen[cluster] = marks_seen.get(cluster, 0) + 1
                    mark_index = cluster + marks_seen[cluster]
                    pieces.append(text[mark_index] if mark_index < len(text) else "")
            else:
                pieces.append(display_map.get(glyph_name, f"<{glyph_name}>"))
        if mark_results and inside_result:
            pieces.append(RESULT_CLOSE)
        return "".join(pieces)
    except Exception as error:
        raise RuntimeError(f"decode_glyphs failed: {error}") from error


HB_OT_SHAPER = "ot"


class ShapingAborted(RuntimeError):
    """HarfBuzz hb_shape_full() returned false (budget or nesting abort)."""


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
            self.font_path = font_path
            with open(font_path, "rb") as font_file:
                font_bytes = font_file.read()
            self.face = uharfbuzz.Face(font_bytes)
            self.font = uharfbuzz.Font(self.face)
            self.glyph_names = [constants.internal_glyph_name(self.font.glyph_to_string(glyph_id))
                                for glyph_id in range(self.face.glyph_count)]
        except Exception as error:
            raise RuntimeError(f"HarfBuzzShaper({font_path}) failed: {error}") from error

    def shape(self, text, features=None):
        """Return (glyph names, clusters) for one line; raise ShapingAborted on a budget abort.

        hb_shape_full() is used (shapers=["ot"]): uharfbuzz then raises when HarfBuzz reports
        failure (max_ops / max_len / nesting abort), which plain hb_shape() would hide.

        Args:
            text: input line.
            features: optional dict of feature tag -> bool.
        """
        try:
            names, clusters, succeeded = self.shape_full(text, features)
            if not succeeded:
                raise ShapingAborted(f"hb_shape_full reported failure for {text[:60]!r}")
            return names, clusters
        except ShapingAborted:
            raise
        except Exception as error:
            raise RuntimeError(f"shape({text[:60]!r}) failed: {error}") from error

    def shape_full(self, text, features=None, font=None):
        """Return (glyph names, clusters, success flag of hb_shape_full) for one line.

        Args:
            text: input line.
            features: optional dict of feature tag -> bool.
            font: optional other uharfbuzz.Font (same glyph order) to shape with.
        """
        try:
            buffer = self.uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            succeeded = True
            try:
                self.uharfbuzz.shape(font or self.font, buffer, features or {}, shapers=[HB_OT_SHAPER])
            except (MemoryError, RuntimeError):
                succeeded = False
            names = [self.glyph_names[info.codepoint] for info in buffer.glyph_infos]
            clusters = [info.cluster for info in buffer.glyph_infos]
            return names, clusters, succeeded
        except Exception as error:
            raise RuntimeError(f"shape_full({text[:60]!r}) failed: {error}") from error


def open_font(font_source, **options):
    """Return a fontTools TTFont whose glyph names are the internal (build) names.

    The shipped fonts carry PDF export names in their post table (`uni0031.aP1`, RT4-C C-1); every
    test compares glyph names with the generator's, so the export prefix is removed here, before
    any other table is decompiled with those names.

    Args:
        font_source: path or file object of a TTF / WOFF2.
        options: extra keyword arguments for TTFont.
    """
    try:
        from fontTools.ttLib import TTFont

        font = TTFont(font_source, **options)
        font.setGlyphOrder([constants.internal_glyph_name(name) for name in font.getGlyphOrder()])
        return font
    except Exception as error:
        raise RuntimeError(f"open_font({font_source!r}) failed: {error}") from error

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
                names.append(constants.internal_glyph_name(glyph_name))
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
        width = operand_width(max_digits, operator_char)
        left = random_number_text(random_source, random_length(random_source, width))
        if operator_char in MUL_OPERATORS:
            # The soroban grid (D43): B has 1..N digits like A.
            right = random_number_text(random_source, random_length(random_source, width))
        elif operator_char in DIV_OPERATORS:
            right = random_source.choice(DIGITS)
        else:
            right = random_number_text(random_source, random_length(random_source, width))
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
