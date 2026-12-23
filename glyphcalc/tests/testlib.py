"""Shared helpers for the GlyphCalc tests: Python oracle, shaped-output decoding, generators.

The oracle states the input policy independently of the GSUB program:

    additive chain (+ - \u2212, decision D-SYNTAX), read right to left from its '=' like the font's TAG:
      chain  = [sign] number (addop number){1..M-1} '='      M = 4 operands
      number = digit{1..W} ('.' digit{1..F})?                W = 160 integer digits, F = 8
      addop  = '+' | '-' | U+2212        sign = '-' | U+2212 (leftmost operand only; no unary '+')
      An addop with an ASCII digit right before it is always an operator, so the chain is maximal;
      more than M operands, a fraction longer than F, or an integer part longer than W: no result.
      Hyphen guard: two consecutive operators that are both ASCII '-' give no result (`2024-12-23=`,
      `555-123-4567=`, `10-2-3=`); with U+2212 or a '+' in between it computes (`10\u22122\u22123=`).
      Result: the exact decimal sum, scale = the longest fraction (`1.50+2.5=4.00`), one zero before
      the point, never '-0' (`0.5-0.5=0.0`).
    multiplicative (v1 grammar):  A op B =  where A is the maximal run of ASCII digits before op
      op in * \u00d7 : A and B have 1..N digits (N = 20, the multiplication grid, decision D43)
      op in / \u00f7 : A has 1..N digits and B is exactly one digit
    right guard: '=' is not followed by a digit (ASCII or full-width), by '=', by [sign][point]digit
      (sign + - \u2212; `3-5=-2`, `2+2=.5`, `2+2=-.5`; D42, D-SYNTAX), nor across any number of space-like
      characters by such a number, unless that number is the leftmost element of an expression
      the font tags (a chain of at most M operands with fractions of at most F digits whose own
      '=' is not guarded, or a multiplicative expression whose A fits): `2+2= -3+5=` computes both
    left boundary (character just before A, or before the chain's sign):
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

    def __new__(cls, max_digits, addsub_digits=None, fraction_digits=constants.DEFAULT_FRACTION_DIGITS,
                chain_operands=constants.DEFAULT_CHAIN_OPERANDS):
        """Create the value.

        Args:
            max_digits: N.
            addsub_digits: W (None: same as N, the v1 meaning).
            fraction_digits: F, fraction digits of a + / - operand (D-SYNTAX; 0: no decimals).
            chain_operands: M, operands of a + / - chain (D-SYNTAX; 2: pairs only).
        """
        try:
            value = int.__new__(cls, max_digits)
            value.addsub = int(max_digits) if addsub_digits is None else int(addsub_digits)
            value.fraction = int(fraction_digits)
            value.chain = int(chain_operands)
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


class AdditiveChain:
    """One + - chain as the oracle parsed it."""

    def __init__(self, operands, operators, sign_char, start_index, end_index):
        """Store the parsed chain.

        Args:
            operands: list of (integer digits, fraction digits) tuples, left to right.
            operators: operator characters, left to right (len(operands) - 1 of them).
            sign_char: the leading sign character or None.
            start_index: index of the leftmost element (the sign, else the first digit).
            end_index: index right after the '='.
        """
        try:
            self.operands = operands
            self.operators = operators
            self.sign_char = sign_char
            self.start_index = start_index
            self.end_index = end_index
        except Exception as error:
            raise RuntimeError(f"AdditiveChain init failed: {error}") from error


class Oracle:
    """Reference implementation of the input policy for one set of widths and one boundary mode."""

    def __init__(self, max_digits, boundary_mode=constants.BOUNDARY_LOOSE, decomposes=True):
        """Store the policy parameters.

        Args:
            max_digits: N, maximum digits per operand of x and / (an OperandWidths also gives W, F
                and M).
            boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
            decomposes: whether the engine decomposes uncovered precomposed characters (HarfBuzz
                does, CoreText does not); see is_covered.
        """
        try:
            self.max_digits = int(max_digits)
            self.addsub_digits = addsub_width(max_digits)
            self.fraction_digits = getattr(max_digits, "fraction", constants.DEFAULT_FRACTION_DIGITS)
            self.chain_operands = getattr(max_digits, "chain", constants.DEFAULT_CHAIN_OPERANDS)
            self.boundary_mode = boundary_mode
            self.decomposes = decomposes
        except Exception as error:
            raise RuntimeError(f"Oracle init failed: {error}") from error

    def left_boundary_ok(self, text, start):
        """Return True if the character before the leftmost element (at ``start``) allows an expression.

        Args:
            text: the whole line.
            start: index of the first digit of A, or of a chain's sign.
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
        """Return True if [sign][point]digit starts at ``index`` (a written answer, D42 / D-SYNTAX).

        Args:
            text: the whole line.
            index: position to look at.
        """
        try:
            cursor = index
            if cursor < len(text) and text[cursor] in constants.GUARD_SIGN_CHARS:
                cursor += 1
            if cursor < len(text) and text[cursor] == constants.CHAR_PERIOD:
                cursor += 1
            return cursor > index and cursor < len(text) and text[cursor] in DIGIT_ANY_CHARS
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
                number_follows = after_spaces < len(text) and (
                    text[after_spaces] in DIGIT_ANY_CHARS or self.signed_number_at(text, after_spaces))
                if number_follows and not self.starts_expression(text, after_spaces):
                    return False
            return True
        except Exception as error:
            raise RuntimeError(f"right_guard_ok failed: {error}") from error

    def parse_number_left(self, text, end):
        """Return ((integer digits, fraction digits), start) of the number ending at ``end``, or None.

        Args:
            text: the whole line.
            end: index right after the number's last digit.
        """
        try:
            cursor = end
            while cursor > 0 and text[cursor - 1] in DIGITS:
                cursor -= 1
            if cursor == end:
                return None
            right_digits = text[cursor:end]
            if self.fraction_digits and cursor >= 2 and text[cursor - 1] == constants.CHAR_PERIOD \
                    and text[cursor - 2] in DIGITS:
                point_index = cursor - 1
                cursor = point_index
                while cursor > 0 and text[cursor - 1] in DIGITS:
                    cursor -= 1
                return (text[cursor:point_index], right_digits), cursor
            return (right_digits, ""), cursor
        except Exception as error:
            raise RuntimeError(f"parse_number_left failed: {error}") from error

    def parse_additive(self, text, equal_index):
        """Return the maximal additive chain ending at the '=' at ``equal_index``, or None.

        Args:
            text: the whole line.
            equal_index: index of the '='.
        """
        try:
            operands, operators = [], []
            end = equal_index
            while True:
                parsed = self.parse_number_left(text, end)
                if parsed is None:
                    return None
                operand, start = parsed
                operands.insert(0, operand)
                if start >= 2 and text[start - 1] in ADD_SUB_OPERATORS and text[start - 2] in DIGITS:
                    operators.insert(0, text[start - 1])
                    end = start - 1
                    continue
                break
            if len(operands) < 2:
                return None
            sign_char = None
            if start >= 1 and text[start - 1] in constants.LEADING_SIGN_CHARS:
                sign_char = text[start - 1]
                start -= 1
            return AdditiveChain(operands, operators, sign_char, start, equal_index + 1)
        except Exception as error:
            raise RuntimeError(f"parse_additive failed: {error}") from error

    def chain_is_taggable(self, chain):
        """Return True if the font's TAG pass tags this chain (operand count and fractions only).

        TAG knows nothing about integer widths and the hyphen guard (CONFIRM checks those), so a
        chain that is too wide still releases the '= spaces' guard (D36 policy).

        Args:
            chain: AdditiveChain.
        """
        try:
            if any(len(fraction_part) > self.fraction_digits for _integer, fraction_part in chain.operands):
                return False
            return len(chain.operands) <= self.chain_operands
        except Exception as error:
            raise RuntimeError(f"chain_is_taggable failed: {error}") from error

    def chain_is_valid(self, chain):
        """Return True if the chain computes (widths, operand count, hyphen guard).

        Args:
            chain: AdditiveChain.
        """
        try:
            if not self.chain_is_taggable(chain):
                return False
            if any(not 1 <= len(integer_part) <= self.addsub_digits for integer_part, _fraction in chain.operands):
                return False
            for left_operator, right_operator in zip(chain.operators, chain.operators[1:]):
                if left_operator == constants.CHAR_HYPHEN and right_operator == constants.CHAR_HYPHEN:
                    return False
            return True
        except Exception as error:
            raise RuntimeError(f"chain_is_valid failed: {error}") from error

    def multiplicative_at(self, text, equal_index):
        """Return (start, A, op, B) of an  A op B =  with x or / ending at ``equal_index``, or None.

        Args:
            text: the whole line.
            equal_index: index of the '='.
        """
        try:
            cursor = equal_index
            while cursor > 0 and text[cursor - 1] in DIGITS:
                cursor -= 1
            if cursor == equal_index or cursor < 2 or text[cursor - 1] not in MUL_OPERATORS + DIV_OPERATORS:
                return None
            operator_index = cursor - 1
            start = operator_index
            while start > 0 and text[start - 1] in DIGITS:
                start -= 1
            if start == operator_index:
                return None
            return start, text[start:operator_index], text[operator_index], text[cursor:equal_index]
        except Exception as error:
            raise RuntimeError(f"multiplicative_at failed: {error}") from error

    def starts_expression(self, text, start):
        """Return True if the font tags an expression whose leftmost element is at ``start``.

        Mirrors the font: TAG tags a chain of at most M operands with fractions of at most F
        digits (any integer width, and the hyphen guard is CONFIRM's: D36 policy), and a
        multiplicative expression whose A fits N (x: B of any length; /: B one digit); in both
        cases only when its own '=' is not guarded (checked recursively to the right). The left
        boundary is a space here, which is valid in both modes.

        Args:
            text: the whole line.
            start: index of the character right after the spaces.
        """
        try:
            equal_index = text.find(constants.CHAR_EQUAL, start + 1)
            if equal_index < 0:
                return False
            chain = self.parse_additive(text, equal_index)
            if chain is not None and chain.start_index == start:
                return self.chain_is_taggable(chain) and self.right_guard_ok(text, chain.end_index)
            multiplicative = self.multiplicative_at(text, equal_index)
            if multiplicative is None or multiplicative[0] != start:
                return False
            _start, left_text, operator_char, right_text = multiplicative
            if len(left_text) > self.max_digits:
                return False
            if operator_char in DIV_OPERATORS and len(right_text) != 1:
                return False
            return self.right_guard_ok(text, equal_index + 1)
        except Exception as error:
            raise RuntimeError(f"starts_expression failed: {error}") from error

    def operands_ok(self, left_text, operator_char, right_text):
        """Return True if the operand lengths of a two-operand integer expression are allowed.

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
            for equal_index, character in enumerate(text):
                if character != constants.CHAR_EQUAL:
                    continue
                multiplicative = self.multiplicative_at(text, equal_index)
                if multiplicative is not None:
                    start, left_text, operator_char, right_text = multiplicative
                    if self.operands_ok(left_text, operator_char, right_text) \
                            and self.left_boundary_ok(text, start) \
                            and self.right_guard_ok(text, equal_index + 1):
                        found.append((equal_index + 1, compute_result(left_text, operator_char, right_text)))
                    continue
                chain = self.parse_additive(text, equal_index)
                if chain is None or not self.chain_is_valid(chain):
                    continue
                if not self.left_boundary_ok(text, chain.start_index):
                    continue
                if not self.right_guard_ok(text, chain.end_index):
                    continue
                found.append((chain.end_index, chain_result(chain)))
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


def chain_result(chain):
    """Return the exact decimal result text of a + - chain (scale = the longest fraction, no -0).

    Args:
        chain: AdditiveChain.
    """
    try:
        scale = max(len(fraction_part) for _integer, fraction_part in chain.operands)
        signs = [-1 if chain.sign_char else 1] + [1 if operator == constants.CHAR_PLUS else -1
                                                   for operator in chain.operators]
        total = 0
        for sign, (integer_part, fraction_part) in zip(signs, chain.operands):
            total += sign * int(integer_part + fraction_part.ljust(scale, "0"))
        magnitude = str(abs(total)).rjust(scale + 1, "0")
        text = magnitude[:len(magnitude) - scale] + (constants.CHAR_PERIOD + magnitude[-scale:] if scale else "")
        return (constants.CHAR_HYPHEN if total < 0 else "") + text
    except Exception as error:
        raise RuntimeError(f"chain_result failed: {error}") from error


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
        # Display maps written before the v2 syntax (D-SYNTAX) have no F / M: pairs of integers only.
        widths = OperandWidths(payload["max_digits"], payload.get("addsub_digits"),
                               payload.get("fraction_digits", 0), payload.get("chain_operands", 2))
        return widths, display_map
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
            self.glyph_names = [self.font.glyph_to_string(glyph_id) for glyph_id in range(self.face.glyph_count)]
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


def random_decimal_text(random_source, integer_width, fraction_digits):
    """Return a random v2 number: 1..integer_width integer digits and, half the time, 1..F
    fraction digits (biased toward 1 and F, sometimes trailing zeros).

    Args:
        random_source: random.Random.
        integer_width: W (or a smaller cap for short numbers).
        fraction_digits: F (0: integers only).
    """
    try:
        integer_part = random_number_text(random_source, random_length(random_source, integer_width))
        if fraction_digits <= 0 or random_source.random() < 0.5:
            return integer_part
        fraction_part = random_number_text(random_source, random_length(random_source, fraction_digits))
        return f"{integer_part}{constants.CHAR_PERIOD}{fraction_part}"
    except Exception as error:
        raise RuntimeError(f"random_decimal_text failed: {error}") from error


def random_chain_expression(random_source, widths, integer_cap=None, allow_invalid=True):
    """Return a random + - chain (D-SYNTAX): optional leading sign, 2..M operands (sometimes M+1),
    decimal operands, operators from + - U+2212 (sometimes two ASCII hyphens in a row, which the
    hyphen guard must reject), sometimes a fraction of F+1 digits.

    Args:
        random_source: random.Random.
        widths: OperandWidths (N, W, F, M).
        integer_cap: optional cap on integer digits (keeps lines short); default W.
        allow_invalid: also produce over-long chains and fractions.
    """
    try:
        fraction_digits = getattr(widths, "fraction", constants.DEFAULT_FRACTION_DIGITS)
        chain_operands = getattr(widths, "chain", constants.DEFAULT_CHAIN_OPERANDS)
        integer_width = integer_cap or addsub_width(widths)
        operand_count = random_source.randint(2, chain_operands)
        if allow_invalid and random_source.random() < 0.05:
            operand_count = chain_operands + 1
        pieces = []
        if random_source.random() < 0.3:
            pieces.append(random_source.choice(constants.LEADING_SIGN_CHARS))
        for operand_index in range(operand_count):
            if operand_index:
                pieces.append(random_source.choice(ADD_SUB_OPERATORS))
            operand = random_decimal_text(random_source, integer_width, fraction_digits)
            if allow_invalid and random_source.random() < 0.03:
                operand = f"{operand.split(constants.CHAR_PERIOD)[0]}{constants.CHAR_PERIOD}" \
                          f"{random_number_text(random_source, fraction_digits + 1)}"
            pieces.append(operand)
        return "".join(pieces) + constants.CHAR_EQUAL
    except Exception as error:
        raise RuntimeError(f"random_chain_expression failed: {error}") from error


def make_random_source(seed):
    """Return a seeded random.Random.

    Args:
        seed: integer seed.
    """
    try:
        return random.Random(seed)
    except Exception as error:
        raise RuntimeError(f"make_random_source failed: {error}") from error
