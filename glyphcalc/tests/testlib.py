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
      division result (D55, v2.1): the exact decimal A/B. The integer quotient, then, when the remainder
      is not 0, '.' and the fraction in standard form: the shortest pre-period, then the shortest
      repetend, each repetend digit followed by U+0305 COMBINING OVERLINE (the font draws it as one
      barred digit glyph): `17/5=3.4`, `7/8=0.875`, `15/5=3`, `10/3=3.3\u0305`, `1/6=0.16\u0305`,
      `22/7=3.1\u03054\u03052\u03058\u03055\u03057\u0305`; 'E' when B = 0. An Oracle with the
      remainder division form (ss02, and every font built before D55) gives `17/5=3r2` (no `r0`).
    "digit" in the guards below means any digit-like character: ASCII, full-width, and the digits of
      other notations the font covers (mathematical, super/subscript, Arabic-Indic, Devanagari,
      circled; RT4-A9); only ASCII digits form operands
    right guard: '=' is not followed by a digit, by '=', by a combining mark (RT4-A2: `2+2=\u03385`),
      by [sign]point digit (`2+2=-.5`, D-SYNTAX; the point or a point look-alike, RT5-A3), or (RT4-A3)
      directly by ANY covered visible character and then a digit (`5+3=$9`, `2+2=,5`, `3-5=-2`), or
      (RT5-A4) by such a character, then a sign, point, dash, currency sign or [sign]point, and then a
      digit (`7-9=(-2)`, `2+2=$-3+5=`, `7-9=\u2013.5`); nor, across any number of space-like characters,
      by a digit, by a sign, point, dash or currency sign and then a digit (D42 widened by RT4-A3:
      `7-9= -2`, `5+3= $9`), or by [sign]point digit -- unless that is the leftmost element of an
      expression the font tags (a chain of at most M operands with fractions of at most F digits
      whose own '=' is not guarded, or a multiplicative expression whose A fits): `1+1= 2+2=` and
      `2+2= -3+5=` compute both, since `-3+5=` is itself valid (only - and \u2212 can lead a chain)
    left boundary (character just before A, or before the chain's sign):
      a space-like character preceded (through any number of spaces, D40) by a digit, an operator or a
      look-alike operator (RT4-A1: `1 + 2*3=`, `- 5+3=`, `10 - 3+2=`, `1 - -3+5=`), or by a letter
      x / X that itself follows one of those (directly or across spaces: `2 x 3+4=`) -> invalid;
      a space run after an '=' that itself follows a blocked space run (RT5-A5: ` 2+2 = 5+1=`, a prose
      equality) -> invalid;
      a chain's sign is written directly before its first digit (`-3+5=`)
      loose:  start of text, a space-like character, or a character the font does not cover
              (a browser shapes it in a fallback font, i.e. a new run) -> valid; any other
              covered character (letters, punctuation, digits, '=', operators) -> invalid
      strict: only a space-like character, or an '=' that does not follow a digit, directly or
              across a blocked space run (RT4-A8: ` 2+2=5+1=` is a run-on chain; RT5-A5: ` 1+1 =2+3=`)
              -> valid; start of text -> invalid; nothing at all in a line whose script HarfBuzz
              guesses as right-to-left (D41)
      a chain's sign (both modes) needs a space-like character before it (RT5-B1: at a run start it
              may follow a run split, `5\u00a0-1.5+2=` in Firefox; strict also takes a valid '=');
              and the character before that space run must be a hard boundary (RT5-A1): the start
              of text, '=', , ; : ?, a character the font does not cover, or a word of 2+ letters
              (ASCII, Greek, Cyrillic) whose own left neighbour is the start of text, a space, '=',
              , ; : ? or an uncovered character (or that is longer than WORD_LOOKBACK_LETTERS);
              so `(2+3) -3+5=`, `x -1.5+0.5=`, `2ab -3+5=` show nothing, `Balance -3+5=` computes
    default-ignorable characters the font does not cover (ZWSP, ZWJ, SHY, LRM, VS16, ...) are
    transparent on HarfBuzz engines (its context matching skips them, RT4-A11): the policy is
    applied to the line without them, e.g. `1\u200b29+871=` is 129+871

Anything that is not such an expression must render exactly as typed.
"""

import json
import math
import os
import random
import re
import atexit
import shutil
import subprocess
import sys
import tempfile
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
DIGIT_ANY_CHARS = DIGITS + constants.FULLWIDTH_DIGIT_CHARS + constants.FOREIGN_DIGIT_CHARS + constants.NUMBER_FORM_CHARS
SPACE_RUN_BLOCKER_CHARS = DIGIT_ANY_CHARS + constants.SPACE_RUN_BLOCKER_CHARS
# HarfBuzz's hb_unicode_funcs_t::is_default_ignorable (hb-unicode.hh), as code-point ranges. RT7 F1: U+180F
# (FVS4, default-ignorable since Unicode 14) is in it in HarfBuzz 15.2.0 (0x180B..0x180F) and not in 2.6.4 to 14.2.1
# (0x180B..0x180E). The newer range is used: the font covers U+180F (constants.HIDDEN_IGNORABLE_CHARS), so it is
# never transparent, and its shared glyph decodes as the typed character on every release.
DEFAULT_IGNORABLE_RANGES = (
    (0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x17B4, 0x17B5), (0x180B, 0x180F),
    (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F), (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF),
    (0xFFF0, 0xFFF8), (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF),
)
BIDI_RIGHT_TO_LEFT = ("R", "AL", "AN")
BIDI_LEFT_TO_RIGHT = "L"
LETTER_CATEGORY_PREFIX = "L"
MATH_ALPHANUMERIC_RANGE = range(0x1D400, 0x1D800)
RIGHT_TO_LEFT_SCRIPT_DIGITS = constants.ARABIC_INDIC_DIGIT_CHARS + constants.EXTENDED_ARABIC_INDIC_DIGIT_CHARS
RESULT_OPEN = "\u27e6"    # marks the start of a run of visible result glyphs in decoded text
RESULT_CLOSE = "\u27e7"
CANDIDATE_PATTERN = re.compile(rf"(?<![0-9])([0-9]+)([{re.escape(ALL_OPERATOR_CHARS)}])([0-9]+)=")
COVERED_CODEPOINTS = frozenset(constants.CMAP_ENTRIES)
# The primes of the radix: a reduced fraction terminates after as many digits as their largest exponent.
PRE_PERIOD_PRIMES = (2, 5)


class OperandWidths(int):
    """N, the operand width of x and /, as an int that also carries W (``.addsub``), the operand
    width of + and - (v2, decision D36). Every test passes it where v1 passed N, so the helpers
    below can size + / - operands by W and x / / operands by N."""

    def __new__(cls, max_digits, addsub_digits=None, fraction_digits=constants.DEFAULT_FRACTION_DIGITS,
                chain_operands=constants.DEFAULT_CHAIN_OPERANDS, division_form=constants.DIVISION_FORM_DECIMAL,
                div_digits=1):
        """Create the value.

        Args:
            max_digits: N.
            addsub_digits: W (None: same as N, the v1 meaning).
            fraction_digits: F, fraction digits of a + / - operand (D-SYNTAX; 0: no decimals).
            chain_operands: M, operands of a + / - chain (D-SYNTAX; 2: pairs only).
            division_form: DIVISION_FORM_DECIMAL (D55) or DIVISION_FORM_REMAINDER (fonts before D55).
            div_digits: K, the longest divisor of / (1 in the shipped fonts; the v3 prototype built with
                --div-digits K divides by 2..K digits on a grid, research/v3-div-v2.md).
        """
        try:
            value = int.__new__(cls, max_digits)
            value.addsub = int(max_digits) if addsub_digits is None else int(addsub_digits)
            value.fraction = int(fraction_digits)
            value.chain = int(chain_operands)
            value.division = division_form
            value.divisor = int(div_digits)
            value.div_trim = False
            # v3.3: the grid mode (--div-grid) and whether KDIV_NULLS runs (--copy-null), set by load_display_map.
            value.div_grid = constants.DIV_GRID_UNIFORM
            value.null_pass = False
            # v4 (D68): the division path, set by load_display_map (serial: typed divisors of 2..20 digits).
            value.div_path = constants.DIV_PATH_GRID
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
    """Return the widths of the shipped fonts (N = 20, W = 169; K = constants.DEFAULT_DIV_DIGITS, 1 unless a
    test tree makes the multi-digit division grid the default build, research/v3-div-v2.md)."""
    try:
        return OperandWidths(constants.DEFAULT_MAX_DIGITS, constants.DEFAULT_ADDSUB_DIGITS,
                             div_digits=constants.DEFAULT_DIV_DIGITS or 1)
    except Exception as error:
        raise RuntimeError(f"default_widths failed: {error}") from error


def fonts_div_digits():
    """Return K of the built fonts in fonts/ (their Regular display map), or 1 for main's build (v3 item 2.1)."""
    try:
        with open(constants.font_paths(constants.STYLE_REGULAR)["display_map"], encoding="utf-8") as display_file:
            return json.load(display_file).get(constants.DISPLAY_KEY_DIV_DIGITS) or 1
    except Exception as error:
        raise RuntimeError(f"fonts_div_digits failed: {error}") from error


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


def is_default_ignorable(character):
    """Return True if HarfBuzz treats the character as default-ignorable.

    Args:
        character: one character.
    """
    try:
        code_point = ord(character)
        return any(first <= code_point <= last for first, last in DEFAULT_IGNORABLE_RANGES)
    except Exception as error:
        raise RuntimeError(f"is_default_ignorable({character!r}) failed: {error}") from error


def is_transparent(character):
    """Return True if HarfBuzz's context matching steps over the character: a default-ignorable that
    the font does not cover (it is .notdef during GSUB and hidden afterwards).

    Args:
        character: one character.
    """
    try:
        return is_default_ignorable(character) and ord(character) not in COVERED_CODEPOINTS
    except Exception as error:
        raise RuntimeError(f"is_transparent({character!r}) failed: {error}") from error


def guessed_right_to_left(text):
    """Return True if HarfBuzz's guess_segment_properties makes the line a right-to-left-script run.

    HarfBuzz takes the script of the first character whose script is not Common or Inherited. The
    test corpus only needs this approximation: a right-to-left letter or an Arabic-Indic digit
    decides right-to-left; a letter of a left-to-right script (not a mathematical letter, which is
    Common) or a Devanagari digit decides left-to-right.

    Args:
        text: input line.
    """
    try:
        for character in text:
            if character in RIGHT_TO_LEFT_SCRIPT_DIGITS:
                return True
            if character in constants.DEVANAGARI_DIGIT_CHARS:
                return False
            bidi_class = unicodedata.bidirectional(character)
            if bidi_class in BIDI_RIGHT_TO_LEFT:
                return True
            if bidi_class == BIDI_LEFT_TO_RIGHT and unicodedata.category(character).startswith(LETTER_CATEGORY_PREFIX) \
                    and ord(character) not in MATH_ALPHANUMERIC_RANGE:
                return False
        return False
    except Exception as error:
        raise RuntimeError(f"guessed_right_to_left failed: {error}") from error


def is_mark_glyph_character(character):
    """Return True if the font draws the character with its combining-mark glyph.

    Args:
        character: one character.
    """
    try:
        return constants.CMAP_ENTRIES.get(ord(character)) == constants.GLYPH_COMBINING_MARK
    except Exception as error:
        raise RuntimeError(f"is_mark_glyph_character({character!r}) failed: {error}") from error


class Oracle:
    """Reference implementation of the input policy for one set of widths and one boundary mode."""

    def __init__(self, max_digits, boundary_mode=constants.BOUNDARY_LOOSE, decomposes=True, skips_ignorables=None,
                 division_form=None):
        """Store the policy parameters.

        Args:
            max_digits: N, maximum digits per operand of x and / (an OperandWidths also gives W, F
                and M).
            boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
            decomposes: whether the engine decomposes uncovered precomposed characters (HarfBuzz
                does, CoreText does not); see is_covered.
            skips_ignorables: whether uncovered default-ignorables are transparent (HarfBuzz: yes);
                None means the same as ``decomposes`` (HarfBuzz-like engines).
            division_form: DIVISION_FORM_DECIMAL or DIVISION_FORM_REMAINDER (ss02, D55); None takes the
                form of the widths (an OperandWidths read from a display map), else decimal.
        """
        try:
            self.max_digits = int(max_digits)
            self.div_digits = getattr(max_digits, "divisor", 1)
            self.division_form = division_form or getattr(max_digits, "division", constants.DIVISION_FORM_DECIMAL)
            if self.division_form not in constants.DIVISION_FORMS:
                raise ValueError(f"unknown division form {self.division_form!r}")
            self.addsub_digits = addsub_width(max_digits)
            self.fraction_digits = getattr(max_digits, "fraction", constants.DEFAULT_FRACTION_DIGITS)
            self.chain_operands = getattr(max_digits, "chain", constants.DEFAULT_CHAIN_OPERANDS)
            self.boundary_mode = boundary_mode
            self.decomposes = decomposes
            self.skips_ignorables = decomposes if skips_ignorables is None else skips_ignorables
        except Exception as error:
            raise RuntimeError(f"Oracle init failed: {error}") from error

    def left_boundary_ok(self, text, start, signed=False):
        """Return True if the character before the leftmost element (at ``start``) allows an expression.

        Args:
            text: the whole line.
            start: index of the first digit of A, or of a chain's sign.
            signed: True when the leftmost element is a chain's leading sign (RT5-A1, RT5-B1).
        """
        try:
            strict = self.boundary_mode == constants.BOUNDARY_STRICT
            if start == 0:
                # RT5-B1: a sign at the run start may follow a run split; it starts no chain.
                return not strict and not signed
            previous = text[start - 1]
            if previous in constants.SPACE_LIKE_CHARS:
                if self.space_run_blocked(text, start - 1):
                    return False
                return not signed or self.sign_space_boundary_ok(text, start - 1)
            if previous == constants.CHAR_EQUAL:
                # RT4-A8: an '=' right after a digit closes an earlier equation, it is no start marker;
                # RT5-A5: nor is an '=' after a space run that follows a digit (` 1+1 =2+3=`).
                if not strict or (start >= 2 and text[start - 2] in DIGIT_ANY_CHARS):
                    return False
                return not (start >= 2 and text[start - 2] in constants.SPACE_LIKE_CHARS
                            and self.space_run_blocked(text, start - 2))
            if strict or signed:
                return False
            return not is_covered(previous, self.decomposes)
        except Exception as error:
            raise RuntimeError(f"left_boundary_ok failed: {error}") from error

    def is_word_start(self, character):
        """Return True if a word may begin right after this character (RT5-A1): a space, '=', clause
        punctuation, or a character the font does not cover.

        Args:
            character: one character.
        """
        try:
            return (character in constants.SPACE_LIKE_CHARS or character == constants.CHAR_EQUAL
                    or character in constants.HARD_PUNCTUATION_CHARS or not is_covered(character, self.decomposes))
        except Exception as error:
            raise RuntimeError(f"is_word_start({character!r}) failed: {error}") from error

    def sign_space_boundary_ok(self, text, last_space):
        """Return True if the space run ending at ``last_space`` may stand before a chain's sign (RT5-A1).

        The character before the run must be a hard boundary: the start of text, '=', clause
        punctuation, an uncovered character, or a word of at least two letters that starts a word
        (or is longer than the font's look-back). Operand-ending glyphs, a single letter (a
        variable), digits, operators and symbols are not (`(2+3) -3+5=`, `x -1.5+0.5=`).

        Args:
            text: the whole line.
            last_space: index of the last space of the run (the run is not blocked).
        """
        try:
            before_spaces = last_space
            while before_spaces >= 0 and text[before_spaces] in constants.SPACE_LIKE_CHARS:
                before_spaces -= 1
            if before_spaces < 0:
                return True
            character = text[before_spaces]
            if character not in constants.WORD_LETTER_CHARS:
                return self.is_word_start(character)
            cursor = before_spaces
            while cursor >= 0 and text[cursor] in constants.WORD_LETTER_CHARS:
                cursor -= 1
            letter_count = before_spaces - cursor
            if letter_count < 2:
                return False
            if letter_count > constants.WORD_LOOKBACK_LETTERS or cursor < 0:
                return True
            return self.is_word_start(text[cursor])
        except Exception as error:
            raise RuntimeError(f"sign_space_boundary_ok failed: {error}") from error

    def space_run_blocked(self, text, last_space):
        """Return True if the space run ending at ``last_space`` cannot be a left boundary of A.

        It is blocked when the character before the run is a digit (D40), an operator or a
        look-alike operator (RT4-A1), or a letter x / X that directly follows such a character
        or a blocked space run (`2 x 3+4=`): CONFIRM's spD chain.

        Args:
            text: the whole line.
            last_space: index of the last space of the run.
        """
        try:
            before_spaces = last_space
            while before_spaces >= 0 and text[before_spaces] in constants.SPACE_LIKE_CHARS:
                before_spaces -= 1
            if before_spaces < 0:
                return False
            character = text[before_spaces]
            if character in SPACE_RUN_BLOCKER_CHARS:
                return True
            if character == constants.CHAR_EQUAL and before_spaces >= 1 \
                    and text[before_spaces - 1] in constants.SPACE_LIKE_CHARS:
                # RT5-A5: `2+2 = 5+1=` is a prose equality; the expression after it does not compute.
                return self.space_run_blocked(text, before_spaces - 1)
            if character in constants.TIMES_LETTER_CHARS and before_spaces >= 1:
                previous = text[before_spaces - 1]
                if previous in SPACE_RUN_BLOCKER_CHARS:
                    return True
                if previous in constants.SPACE_LIKE_CHARS:
                    return self.space_run_blocked(text, before_spaces - 1)
            return False
        except Exception as error:
            raise RuntimeError(f"space_run_blocked failed: {error}") from error

    def signed_number_at(self, text, index):
        """Return True if a written signed or decimal number starts at ``index`` (D42 / RT4-A3 / D-SYNTAX):
        a sign, point, dash or currency sign and then a digit, or [+ - \u2212] point digit.

        Args:
            text: the whole line.
            index: position to look at.
        """
        try:
            if index + 1 < len(text) and text[index] in constants.SIGN_POINT_CHARS \
                    and text[index + 1] in DIGIT_ANY_CHARS:
                return True
            cursor = index
            if cursor < len(text) and text[cursor] in constants.GUARD_SIGN_CHARS:
                cursor += 1
            return cursor + 1 < len(text) and text[cursor] in constants.POINT_LIKE_CHARS \
                and text[cursor + 1] in DIGIT_ANY_CHARS
        except Exception as error:
            raise RuntimeError(f"signed_number_at failed: {error}") from error

    def visible_signed_answer_at(self, text, index):
        """Return True if a sign, point, dash or currency sign and a digit, or [+ - \u2212] point digit,
        starts at ``index`` (the second glyph of an RT5-A4 written answer such as `=(-2)`).

        Args:
            text: the whole line.
            index: position right after the visible glyph that follows '='.
        """
        try:
            if index + 1 < len(text) and text[index] in constants.SIGN_POINT_CHARS \
                    and text[index + 1] in DIGIT_ANY_CHARS:
                return True
            return index + 2 < len(text) and text[index] in constants.GUARD_SIGN_CHARS \
                and text[index + 1] in constants.POINT_LIKE_CHARS and text[index + 2] in DIGIT_ANY_CHARS
        except Exception as error:
            raise RuntimeError(f"visible_signed_answer_at failed: {error}") from error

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
            if is_mark_glyph_character(following):
                # RT4-A2/A10: '=' + a combining mark (a decomposed \u2260, CGJ) is not a plain '='.
                return False
            if self.signed_number_at(text, end):
                # D42 / D-SYNTAX: a written signed or decimal answer (`3-5=-2`, `2+2=.5`, `2+2=-.5`).
                return False
            if ord(following) in COVERED_CODEPOINTS and following not in constants.SPACE_LIKE_CHARS \
                    and end + 1 < len(text) and text[end + 1] in DIGIT_ANY_CHARS:
                # RT4-A3: any visible glyph and then a digit is a written answer (`5+3=$9`).
                return False
            if ord(following) in COVERED_CODEPOINTS and following not in constants.SPACE_LIKE_CHARS \
                    and self.visible_signed_answer_at(text, end + 1):
                # RT5-A4: a visible glyph, then a sign or point and a digit (`7-9=(-2)`, `2+2=$-3+5=`).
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
            if operator_char in DIV_OPERATORS and not 1 <= len(right_text) <= self.div_digits:
                return False
            return self.right_guard_ok(text, equal_index + 1)
        except Exception as error:
            raise RuntimeError(f"starts_expression failed: {error}") from error

    def form_of(self, right_text):
        """Return the division form of a divisor: the v3 grid (B of 2..K digits, research/v3-div-v2.md,
        display option (c)) shows the decimal cut after KDIV_FRACTION_DIGITS digits unless it ends or
        repeats within them (`1/97=0.01030927…`, `1000/37=27.0̅2̅7̅`), and the remainder form under ss02;
        a one-digit B shows the oracle's form.

        Args:
            right_text: digits of B.
        """
        try:
            if len(right_text) > constants.SERIAL_SHORT_DIVISOR_DIGITS and self.division_form == constants.DIVISION_FORM_DECIMAL:
                return constants.DIVISION_FORM_LONG
            if len(right_text) >= constants.KDIV_MIN_DIVISOR_DIGITS and self.division_form == constants.DIVISION_FORM_DECIMAL:
                return constants.DIVISION_FORM_CUT
            return self.division_form
        except Exception as error:
            raise RuntimeError(f"form_of({right_text!r}) failed: {error}") from error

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
                return 1 <= len(left_text) <= self.max_digits and 1 <= len(right_text) <= self.div_digits
            return 1 <= len(left_text) <= self.addsub_digits and 1 <= len(right_text) <= self.addsub_digits
        except Exception as error:
            raise RuntimeError(f"operands_ok failed: {error}") from error

    def expressions(self, text):
        """Return a list of (end index after '=', result text) for every valid expression.

        Uncovered default-ignorables are removed first on engines that skip them (the indexes
        returned are those of the original line).

        Args:
            text: input line.
        """
        try:
            if self.skips_ignorables and any(is_transparent(character) for character in text):
                kept = [index for index, character in enumerate(text) if not is_transparent(character)]
                stripped = "".join(text[index] for index in kept)
                return [(kept[end - 1] + 1, result) for end, result in self.expressions_in(stripped)]
            return self.expressions_in(text)
        except Exception as error:
            raise RuntimeError(f"expressions({text!r}) failed: {error}") from error

    def expressions_in(self, text):
        """Return a list of (end index after '=', result text) for every valid expression of a line
        that holds no transparent character.

        Args:
            text: input line.
        """
        try:
            if self.boundary_mode == constants.BOUNDARY_STRICT and guessed_right_to_left(text):
                return []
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
                        found.append((equal_index + 1, compute_result(left_text, operator_char, right_text,
                                                                      self.form_of(right_text))))
                    continue
                chain = self.parse_additive(text, equal_index)
                if chain is None or not self.chain_is_valid(chain):
                    continue
                if not self.left_boundary_ok(text, chain.start_index, signed=chain.sign_char is not None):
                    continue
                if not self.right_guard_ok(text, chain.end_index):
                    continue
                found.append((chain.end_index, chain_result(chain)))
            return found
        except Exception as error:
            raise RuntimeError(f"expressions_in({text!r}) failed: {error}") from error

    def chain_is_recognised(self, chain):
        """Return True if CONFIRM recognises this chain whatever its integer widths (v3 item 2.8): TAG
        tags it (operand count, fractions) and the hyphen guard holds. A recognised chain that is too wide
        gets no result (ZEROS kills its rods); a qmark font shows its '=' as `=?`.

        Args:
            chain: AdditiveChain.
        """
        try:
            if not self.chain_is_taggable(chain):
                return False
            for left_operator, right_operator in zip(chain.operators, chain.operators[1:]):
                if left_operator == constants.CHAR_HYPHEN and right_operator == constants.CHAR_HYPHEN:
                    return False
            return True
        except Exception as error:
            raise RuntimeError(f"chain_is_recognised failed: {error}") from error

    def unfinished_equals(self, text):
        """Return the indexes of every '=' of a recognised expression that gets no result (v3 item 2.8):
        a + - chain with an integer part over W, or x with A of 1..N digits and B over N digits, with every
        boundary and guard rule of ``expressions``. A qmark font draws exactly these '=' as `=?` when the
        shaping finishes. (x or / with A over N digits is NOT recognised: TAG stops counting at N + 1.)

        Uncovered default-ignorables are removed first on engines that skip them, as in ``expressions``.

        Args:
            text: input line.
        """
        try:
            if self.skips_ignorables and any(is_transparent(character) for character in text):
                kept = [index for index, character in enumerate(text) if not is_transparent(character)]
                stripped = "".join(text[index] for index in kept)
                return [kept[index] for index in self.unfinished_equals_in(stripped)]
            return self.unfinished_equals_in(text)
        except Exception as error:
            raise RuntimeError(f"unfinished_equals({text!r}) failed: {error}") from error

    def unfinished_equals_in(self, text):
        """Return unfinished_equals for a line that holds no transparent character.

        Args:
            text: input line.
        """
        try:
            if self.boundary_mode == constants.BOUNDARY_STRICT and guessed_right_to_left(text):
                return []
            found = []
            for equal_index, character in enumerate(text):
                if character != constants.CHAR_EQUAL:
                    continue
                multiplicative = self.multiplicative_at(text, equal_index)
                if multiplicative is not None:
                    start, left_text, operator_char, right_text = multiplicative
                    if operator_char in MUL_OPERATORS and 1 <= len(left_text) <= self.max_digits \
                            and len(right_text) > self.max_digits \
                            and self.left_boundary_ok(text, start) \
                            and self.right_guard_ok(text, equal_index + 1):
                        found.append(equal_index)
                    continue
                chain = self.parse_additive(text, equal_index)
                if chain is None or not self.chain_is_recognised(chain) or self.chain_is_valid(chain):
                    continue
                if not self.left_boundary_ok(text, chain.start_index, signed=chain.sign_char is not None):
                    continue
                if not self.right_guard_ok(text, chain.end_index):
                    continue
                found.append(equal_index)
            return found
        except Exception as error:
            raise RuntimeError(f"unfinished_equals_in({text!r}) failed: {error}") from error

    def render(self, text, mark_results=False, mark_qmark=False):
        """Return what a correct GlyphCalc font must display for one line of text.

        Args:
            text: input line.
            mark_results: wrap each inserted result in RESULT_OPEN / RESULT_CLOSE.
            mark_qmark: put QMARK_SENTINEL after every recognised '=' without a result (what a qmark font
                draws as `=?`, v3 item 2.8).
        """
        try:
            insertions = [(end, f"{RESULT_OPEN}{result}{RESULT_CLOSE}" if mark_results else result)
                          for end, result in self.expressions(text)]
            if mark_qmark:
                insertions += [(index + 1, constants.QMARK_SENTINEL) for index in self.unfinished_equals(text)]
            pieces = []
            cursor = 0
            for end, inserted in sorted(insertions, key=lambda insertion: insertion[0]):
                pieces.append(text[cursor:end])
                pieces.append(inserted)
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


def build_oracle_pattern(max_digits, boundary_mode=constants.BOUNDARY_LOOSE, decomposes=True, division_form=None):
    """Return the Oracle for N = max_digits (kept under its v1 name for the test scripts).

    Args:
        max_digits: maximum digits per operand.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        decomposes: False for CoreText (see is_covered).
        division_form: None (the form of max_digits, see Oracle), DIVISION_FORM_DECIMAL or DIVISION_FORM_REMAINDER.
    """
    try:
        return Oracle(max_digits, boundary_mode, decomposes, division_form=division_form)
    except Exception as error:
        raise RuntimeError(f"build_oracle_pattern failed: {error}") from error


def multiplicative_order(base, modulus):
    """Return the smallest k >= 1 with base**k = 1 (mod modulus), for a modulus coprime to base.

    Args:
        base: the base (10).
        modulus: modulus > 1, coprime to base.
    """
    try:
        order, power = 1, base % modulus
        while power != 1:
            power = power * base % modulus
            order += 1
        return order
    except Exception as error:
        raise RuntimeError(f"multiplicative_order({base}, {modulus}) failed: {error}") from error


def decimal_periods(remainder, right_value):
    """Return (pre-period, period) of remainder / right_value by number theory (D55): with
    q = d / gcd(r, d), the pre-period is the larger exponent of 2 and 5 in q, the period the
    multiplicative order of 10 modulo q without its factors 2 and 5 (0 when that part is 1).

    Args:
        remainder: 1 <= r < right_value.
        right_value: B >= 2.
    """
    try:
        reduced = right_value // math.gcd(remainder, right_value)
        exponents, core = {}, reduced
        for prime in PRE_PERIOD_PRIMES:
            exponents[prime] = 0
            while core % prime == 0:
                core //= prime
                exponents[prime] += 1
        pre_period = max(exponents.values())
        period = 0 if core == 1 else multiplicative_order(constants.RADIX, core)
        return pre_period, period
    except Exception as error:
        raise RuntimeError(f"decimal_periods({remainder}, {right_value}) failed: {error}") from error


def grid_interaction_lines(max_digits, prefix):
    """Return the lines where the v3.0 division grid meets the other v3.0 items (tiers, `=?`, the cut marker): a
    grid division next to + / - sums on the long tier, A of N digits (computes) and of N+1 digits (not
    recognised: a bare '='), an over-limit x (`=?`) beside a grid result, and a typed U+2026 next to a result
    and to the cut marker. Empty unless the build has the grid (K >= 2 in ``max_digits.divisor``).

    Args:
        max_digits: OperandWidths of the build.
        prefix: strict sentinel or nothing.
    """
    try:
        if getattr(max_digits, "divisor", 1) < constants.KDIV_MIN_DIVISOR_DIGITS:
            return []
        widest = "9" * int(max_digits)
        too_wide = "9" * (int(max_digits) + 1)
        long_tier = "1" * (constants.DEFAULT_TIER1_DIGITS + 5)
        ellipsis = constants.CHAR_ELLIPSIS
        return [
            f"{prefix}{long_tier}+1= {prefix}{widest}/37= {prefix}{too_wide}/37= end",
            f"{prefix}{too_wide}+1= {prefix}1/97= {prefix}{widest}/99=",
            f"{prefix}{widest}/12= {prefix}{long_tier}-{long_tier}9=",
            f"{prefix}3\u00d7{too_wide}= {prefix}1000/37= {prefix}1/97=",
            f"{prefix}1/97={ellipsis} {prefix}1000/37=",
            f"a{ellipsis}b {prefix}17/50= {ellipsis} {prefix}1/81=",
        ]
    except Exception as error:
        raise RuntimeError(f"grid_interaction_lines failed: {error}") from error


def cut_decimal_quotient(left_value, right_value, fraction_digits=constants.KDIV_FRACTION_DIGITS):
    """Return the display of left_value / right_value for a grid divisor (display option (c)).

    The exact decimal of decimal_quotient when the expansion ends or repeats within ``fraction_digits``
    digits (pre-period + period <= fraction_digits); otherwise the integer part, the point, the first
    ``fraction_digits`` fraction digits truncated (not rounded) and CHAR_ELLIPSIS.

    Args:
        left_value: A >= 0.
        right_value: B >= 1.
        fraction_digits: F.
    """
    try:
        quotient, remainder = divmod(left_value, right_value)
        if not remainder:
            return str(quotient)
        pre_period, period = decimal_periods(remainder, right_value)
        if pre_period + period <= fraction_digits:
            return decimal_quotient(left_value, right_value)
        digits = str(remainder * constants.RADIX ** fraction_digits // right_value).rjust(fraction_digits, "0")
        return f"{quotient}{constants.CHAR_PERIOD}{digits}{constants.CHAR_ELLIPSIS}"
    except Exception as error:
        raise RuntimeError(f"cut_decimal_quotient({left_value}, {right_value}) failed: {error}") from error


def long_decimal_quotient(left_value, right_value, fraction_digits=constants.SERIAL_FRACTION_PLACES):
    """Return the display of left_value / right_value for a typed divisor of 4..20 digits (v4 serial division,
    D68, decisions J1, J2, J5): the integer when the remainder is 0; the exact decimal, without repetend bars, when
    it ends within ``fraction_digits`` digits; otherwise the integer part, the point, the first ``fraction_digits``
    fraction digits truncated (not rounded, all zeros included) and CHAR_ELLIPSIS.

    Args:
        left_value: A >= 0.
        right_value: B >= 1.
        fraction_digits: F.
    """
    try:
        quotient, remainder = divmod(left_value, right_value)
        if not remainder:
            return str(quotient)
        scaled, rest = divmod(remainder * constants.RADIX ** fraction_digits, right_value)
        digits = str(scaled).rjust(fraction_digits, "0")
        if rest:
            return f"{quotient}{constants.CHAR_PERIOD}{digits}{constants.CHAR_ELLIPSIS}"
        return f"{quotient}{constants.CHAR_PERIOD}{digits.rstrip('0')}"
    except Exception as error:
        raise RuntimeError(f"long_decimal_quotient({left_value}, {right_value}) failed: {error}") from error


def decimal_quotient(left_value, right_value):
    """Return the exact decimal of left_value / right_value in standard form (D55), repetend digits
    each followed by U+0305.

    Number theory, independent of the font generator's long division: with q = d / gcd(r, d), the
    pre-period is the larger exponent of 2 and 5 in q, and the period is the multiplicative order of 10
    modulo q without its factors 2 and 5 (none when that part is 1).

    Args:
        left_value: A >= 0.
        right_value: B >= 1.
    """
    try:
        quotient, remainder = divmod(left_value, right_value)
        if not remainder:
            return str(quotient)
        reduced = right_value // math.gcd(remainder, right_value)
        exponents, core = {}, reduced
        for prime in PRE_PERIOD_PRIMES:
            exponents[prime] = 0
            while core % prime == 0:
                core //= prime
                exponents[prime] += 1
        pre_period = max(exponents.values())
        period = 0 if core == 1 else multiplicative_order(constants.RADIX, core)
        digits = str(remainder * constants.RADIX ** (pre_period + period) // right_value).rjust(pre_period + period, "0")
        repetend = "".join(digit + constants.CHAR_COMBINING_OVERLINE for digit in digits[pre_period:])
        return f"{quotient}{constants.CHAR_PERIOD}{digits[:pre_period]}{repetend}"
    except Exception as error:
        raise RuntimeError(f"decimal_quotient({left_value}, {right_value}) failed: {error}") from error


def result_units(result):
    """Split a result text into the texts of its glyphs: a barred digit (digit + U+0305) is one glyph.

    Args:
        result: result text as the Oracle writes it.
    """
    try:
        units = []
        for character in result:
            if character == constants.CHAR_COMBINING_OVERLINE and units:
                units[-1] += character
            else:
                units.append(character)
        return units
    except Exception as error:
        raise RuntimeError(f"result_units({result!r}) failed: {error}") from error


def compute_result(left_text, operator_char, right_text, division_form=constants.DIVISION_FORM_DECIMAL):
    """Return the result text the calculator should insert after '='.

    Args:
        left_text: digits of A.
        operator_char: the operator character as typed.
        right_text: digits of B.
        division_form: DIVISION_FORM_DECIMAL (exact decimal, D55), DIVISION_FORM_CUT (a grid divisor of the
            v3 prototype: cut_decimal_quotient) or DIVISION_FORM_REMAINDER (ss02, `3r2`).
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
            if division_form == constants.DIVISION_FORM_DECIMAL:
                return decimal_quotient(left_value, right_value)
            if division_form == constants.DIVISION_FORM_CUT:
                return cut_decimal_quotient(left_value, right_value)
            if division_form == constants.DIVISION_FORM_LONG:
                return long_decimal_quotient(left_value, right_value)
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


def top_level_lookups(display_path):
    """Return the top-level lookup names of a build, from its display map (build_options).

    Args:
        display_path: path of the .display.json file.
    """
    try:
        return build_options(display_path)[0]
    except Exception as error:
        raise RuntimeError(f"top_level_lookups({display_path}) failed: {error}") from error


def load_display_map(display_path=constants.DISPLAY_MAP_PATH):
    """Return (widths, glyph name -> displayed text) written by the font builder.

    ``widths`` is an OperandWidths: N as an int, W as ``.addsub`` (v1 maps have no W: W = N).

    The map gains the key RESULT_GLYPHS_KEY (a set of visible result glyph names) and QMARK_GLYPHS_KEY (the
    glyphs a `=?` font draws as `=?`; empty for a `--qmark off` build).

    Args:
        display_path: path of the .display.json file.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            payload = json.load(display_file)
        display_map = dict(payload["display"])
        display_map[RESULT_GLYPHS_KEY] = frozenset(payload.get("result_glyphs", ()))
        # v3 item 2.8, D57: the '=' glyphs a qmark build draws as `=?` (empty for a `--qmark off` build).
        display_map[QMARK_GLYPHS_KEY] = frozenset(payload.get(constants.DISPLAY_KEY_QMARK_GLYPHS, ()))
        # Cells the `=?` mark adds (wide 1, stacked 0); maps of the first, wide-only prototype lack the key.
        display_map[QMARK_CELLS_KEY] = payload.get(constants.DISPLAY_KEY_QMARK_CELLS,
                                                   1 if display_map[QMARK_GLYPHS_KEY] else 0)
        # Display maps written before the v2 syntax (D-SYNTAX) have no F / M: pairs of integers only; maps
        # written before D55 have no division form: those fonts show the remainder form (`17/5=3r2`).
        widths = OperandWidths(payload["max_digits"], payload.get("addsub_digits"),
                               payload.get("fraction_digits", 0), payload.get("chain_operands", 2),
                               payload.get(constants.DIVISION_FORM_KEY, constants.DIVISION_FORM_REMAINDER),
                               payload.get(constants.DISPLAY_KEY_DIV_DIGITS) or 1)
        # v3.1: the grid trims (research/v3-compact.md); maps written before them have no key (no trims).
        widths.div_trim = bool(payload.get(constants.DISPLAY_KEY_DIV_TRIM, False))
        # v3.3: a K > 1 map names its grid mode only when it is not the default; the null pre-pass shows as a
        # top-level lookup (coverage_div.py models both).
        if widths.divisor > 1:
            widths.div_grid = payload.get(constants.DISPLAY_KEY_DIV_GRID, constants.DEFAULT_DIV_GRID)
        # v4 (D68): a serial map names its path; a map without the key is a grid build (or has no long division).
        # The serial path takes typed divisors of 2..20 digits, so the oracle's K is SERIAL_MAX_DIVISOR_DIGITS.
        if widths.divisor > 1 and payload.get(constants.DISPLAY_KEY_DIV_PATH) == constants.DIV_PATH_SERIAL:
            widths.div_path = constants.DIV_PATH_SERIAL
            widths.divisor = constants.SERIAL_MAX_DIVISOR_DIGITS
        constants.KDIV_PATH_STATE["path"] = widths.div_path
        widths.null_pass = constants.LOOKUP_KDIV_NULLS in payload.get(constants.DISPLAY_KEY_TOP_LEVEL_LOOKUPS, ())
        # v3.4 (research/mul-ripple.md): the x grid's cell rule. A map names it only when it is not the default
        # (v4: register, D67); a map without the key is a register map when it has MUL_LOAD_A, else it was
        # written before v4: ripple, or v3.3's csa grid when it has MUL_CARRY.
        lookup_names = payload.get(constants.DISPLAY_KEY_TOP_LEVEL_LOOKUPS, ())
        if constants.LOOKUP_MULR_LOAD_A in lookup_names:
            default_grid = constants.MUL_GRID_REGISTER
        elif constants.LOOKUP_MUL_CARRY in lookup_names:
            default_grid = constants.MUL_GRID_CSA
        else:
            default_grid = constants.MUL_GRID_RIPPLE
        widths.mul_grid = payload.get(constants.DISPLAY_KEY_MUL_GRID) or default_grid
        return widths, display_map
    except Exception as error:
        raise RuntimeError(f"load_display_map({display_path}) failed: {error}") from error


def tiers_font_paths(build_dir, style_name):
    """Return the artefact paths (ttf, woff2, fea, display_map, stats) of a tiered-rod prototype build.

    The v3 prototype (research/v3-tiers-v2.md) is built with `build_font.py --tier1-digits W1
    --output-dir DIR` as DIR/GlyphCalcTiers-<style>.*; same keys as constants.font_paths.

    Args:
        build_dir: the build's --output-dir.
        style_name: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        stem = os.path.join(os.path.abspath(build_dir),
                            f"{constants.FAMILY_NAME}{constants.TIERS_FAMILY_SUFFIX}-{style_name}")
        return {"ttf": stem + ".ttf", "woff2": stem + ".woff2", "fea": stem + ".fea",
                "display_map": stem + ".display.json", "stats": stem + ".stats.json"}
    except Exception as error:
        raise RuntimeError(f"tiers_font_paths({build_dir}, {style_name}) failed: {error}") from error


SERVED_FONT_PATTERN = re.compile(r"^/fonts/GlyphCalc-(Regular|Strict|LCD)\.(woff2|ttf)$")


def served_font_path(url_path):
    """Return the file a local test server should send for a /fonts/GlyphCalc-<style>.<ext> URL, or None.

    None (serve the project file) unless GLYPHCALC_TIERS_DIR is set: then the test pages, the demo and the
    typing page, which name the shipped fonts by URL, get the tiered-rod builds of the same style.

    Args:
        url_path: request path (query string allowed).
    """
    try:
        if constants.TIERS_DIR is None:
            return None
        match = SERVED_FONT_PATTERN.match(url_path.split("?")[0])
        if match is None:
            return None
        return constants.font_paths(match.group(1))[match.group(2)]
    except Exception as error:
        raise RuntimeError(f"served_font_path({url_path}) failed: {error}") from error


def build_options(display_path):
    """Return (top-level lookup names, W1) of a build from its display map (v3 tiered-rod prototype).

    Every build since v3.0 writes both; a display map from before has neither: its lookups are
    constants.CHAIN_TOP_LEVEL_LOOKUPS and W1 is None (the single frame).

    Args:
        display_path: path of the .display.json file.
    """
    try:
        with open(display_path, encoding="utf-8") as display_file:
            payload = json.load(display_file)
        names = tuple(payload.get(constants.DISPLAY_KEY_TOP_LEVEL_LOOKUPS) or constants.CHAIN_TOP_LEVEL_LOOKUPS)
        return names, payload.get(constants.DISPLAY_KEY_TIER1_DIGITS)
    except Exception as error:
        raise RuntimeError(f"build_options({display_path}) failed: {error}") from error


RESULT_GLYPHS_KEY = "__result_glyphs__"
QMARK_GLYPHS_KEY = "__qmark_glyphs__"
QMARK_CELLS_KEY = "__qmark_cells__"
# RT7 F1: the shared glyph of the hidden default-ignorables decodes as the character typed, like the space glyph.
SOURCE_CHARACTER_GLYPHS = frozenset((constants.NOTDEF, constants.GLYPH_SPACE, constants.GLYPH_HIDDEN_IGNORABLE)
                                    + constants.SPACE_STATE_GLYPHS)


def logical_order(glyph_names, clusters):
    """Return (glyph names, clusters) in logical order: a right-to-left run comes out of the shaper
    in visual order (clusters decreasing), so it is reversed.

    Args:
        glyph_names: shaped glyph names or IDs.
        clusters: cluster value per glyph.
    """
    try:
        if len(clusters) > 1 and clusters[0] > clusters[-1]:
            return list(reversed(glyph_names)), list(reversed(clusters))
        return list(glyph_names), list(clusters)
    except Exception as error:
        raise RuntimeError(f"logical_order failed: {error}") from error


def cluster_spans(clusters, text_length):
    """Return {cluster start: end index} of every cluster (logical order).

    Args:
        clusters: cluster value per glyph, non-decreasing.
        text_length: length of the input line.
    """
    try:
        starts = sorted(set(clusters))
        return {start: (starts[index + 1] if index + 1 < len(starts) else text_length)
                for index, start in enumerate(starts)}
    except Exception as error:
        raise RuntimeError(f"cluster_spans failed: {error}") from error


def source_characters(text, start, end):
    """Return the characters of a cluster that the font draws with a source-character glyph (the
    shared space glyph, the shared hidden-ignorable glyph or .notdef): space-like, uncovered, or
    default-ignorable characters (every hidden default-ignorable is one, RT7 F1).

    Args:
        text: the input line.
        start: first index of the cluster.
        end: index after the cluster.
    """
    try:
        return [character for character in text[start:end]
                if character in constants.SPACE_LIKE_CHARS or ord(character) not in COVERED_CODEPOINTS
                or is_default_ignorable(character)]
    except Exception as error:
        raise RuntimeError(f"source_characters failed: {error}") from error


def composed_source(shown, text, start, end):
    """Return the typed characters of a cluster when the glyph shown is their canonical composition.

    HarfBuzz composes '=' + U+0338 into the font's U+2260 glyph (RT4-A2): the reader sees the
    composed character, which is exactly what was typed, so the decoded text keeps the typed form.

    Args:
        shown: the glyph's display text.
        text: the input line.
        start: first index of the glyph's cluster.
        end: index after the cluster.
    """
    try:
        source = text[start:end]
        if len(source) > 1 and source != shown and unicodedata.normalize("NFC", source) == shown:
            return source
        return shown
    except Exception as error:
        raise RuntimeError(f"composed_source failed: {error}") from error


class MarkDecoder:
    """Shared combining-mark decoding of testlib.decode_glyphs and the outline decoder (RT4-A2).

    A mark glyph is decoded honestly: it rebuilds a precomposed character (HarfBuzz decomposed
    U+00E9 into e + U+0301) ONLY when it directly follows its own base glyph, drawn in the same
    cluster and not as a result glyph. Anywhere else (e.g. after a result digit: the old font drew
    `2+2\u22605` as '=' + result 4 + the mark) it shows the bare combining character, so the line can
    never decode as the precomposed character a reader no longer sees.
    """

    def __init__(self, text):
        """Start decoding one line.

        Args:
            text: the input line.
        """
        try:
            self.text = text
            self.marks_seen = {}
        except Exception as error:
            raise RuntimeError(f"MarkDecoder init failed: {error}") from error

    def decode(self, pieces, cluster, previous_cluster, previous_piece_is_base):
        """Append (or merge) the text of one mark glyph into ``pieces``.

        Args:
            pieces: decoded pieces so far (modified).
            cluster: cluster of the mark glyph.
            previous_cluster: cluster of the glyph just before it (None at the start).
            previous_piece_is_base: True if pieces[-1] is the plain (non-result) text of that glyph.
        """
        try:
            source_character = self.text[cluster]
            decomposed = unicodedata.normalize("NFD", source_character)
            self.marks_seen[cluster] = self.marks_seen.get(cluster, 0) + 1
            mark_count = self.marks_seen[cluster]
            if decomposed != source_character:
                mark_text = decomposed[mark_count] if mark_count < len(decomposed) else ""
                if previous_cluster == cluster and previous_piece_is_base and pieces \
                        and pieces[-1] == decomposed[:mark_count]:
                    merged = decomposed[:mark_count + 1]
                    pieces[-1] = source_character if merged == decomposed else merged
                else:
                    pieces.append(mark_text)
                return
            # The k-th mark glyph of a cluster shows the k-th combining character after its base.
            mark_index = cluster + mark_count
            pieces.append(self.text[mark_index] if mark_index < len(self.text) else "")
        except Exception as error:
            raise RuntimeError(f"MarkDecoder.decode failed: {error}") from error


def qmark_cells(display_map):
    """Return how many cells the `=?` mark of a `=?` font adds to a line (wide 1, stacked 0; 0 for
    main's fonts).

    Args:
        display_map: from load_display_map.
    """
    try:
        return display_map.get(QMARK_CELLS_KEY, 0) if has_qmark(display_map) else 0
    except Exception as error:
        raise RuntimeError(f"qmark_cells failed: {error}") from error


def qmark_width_text(marked_text, cells):
    """Return a marked rendering (Oracle.render(..., mark_qmark=True)) with each sentinel replaced by as many
    '?' as the mark has cells, so that its length is the line's width in cells.

    Args:
        marked_text: rendering with QMARK_SENTINEL after each unfinished '='.
        cells: qmark_cells of the font.
    """
    try:
        return marked_text.replace(constants.QMARK_SENTINEL, "?" * cells)
    except Exception as error:
        raise RuntimeError(f"qmark_width_text failed: {error}") from error


def has_qmark(display_map):
    """Return True if the font of this display map is a `=?` font (it draws `=?`, item 2.8).

    Args:
        display_map: from load_display_map.
    """
    try:
        return bool(display_map.get(QMARK_GLYPHS_KEY))
    except Exception as error:
        raise RuntimeError(f"has_qmark failed: {error}") from error


def decode_glyphs(glyph_names, clusters, text, display_map, mark_results=False, mark_qmark=False):
    """Turn shaped glyph names back into the text a reader would see.

    Characters missing from the font (.notdef) are shown as their source character, which is
    what a browser does with font fallback. The shared space glyph shows the space-like character
    typed, or the default-ignorable HarfBuzz hid in it (RT4-A11: each source glyph of a cluster
    takes the cluster's next such character, so `2+2=\u200d5` no longer decodes as `2+2==5`).
    Combining marks are decoded by MarkDecoder (honestly, RT4-A2).

    Args:
        glyph_names: shaped glyph names.
        clusters: cluster value (character index) per glyph.
        text: the input line.
        display_map: glyph name -> displayed text (from load_display_map).
        mark_results: wrap each run of visible result glyphs in RESULT_OPEN / RESULT_CLOSE.
        mark_qmark: write QMARK_SENTINEL after a '=' glyph that a `=?` font draws as `=?` (v3 item
            2.8). Off, such a glyph decodes as '=', the character it stands for (copy and paste, PDF text).
    """
    try:
        glyph_names, clusters = logical_order(glyph_names, clusters)
        result_glyphs = display_map.get(RESULT_GLYPHS_KEY, frozenset())
        qmark_glyphs = display_map.get(QMARK_GLYPHS_KEY, frozenset()) if mark_qmark else frozenset()
        spans = cluster_spans(clusters, len(text))
        pending_sources = {}
        mark_decoder = MarkDecoder(text)
        pieces = []
        inside_result = False
        previous_cluster = None
        previous_piece_is_base = False
        for glyph_name, cluster in zip(glyph_names, clusters):
            is_result = glyph_name in result_glyphs
            if mark_results and is_result != inside_result:
                pieces.append(RESULT_OPEN if is_result else RESULT_CLOSE)
                inside_result = is_result
            piece_is_base = False
            if glyph_name in SOURCE_CHARACTER_GLYPHS:
                # .notdef (browser fallback) and glyphs shared by several code points (every
                # space-like character, and every hidden default-ignorable, uses the space glyph).
                if cluster not in pending_sources:
                    pending_sources[cluster] = source_characters(text, cluster, spans[cluster])
                queue = pending_sources[cluster]
                pieces.append(queue.pop(0) if queue else text[cluster])
            elif glyph_name == constants.GLYPH_COMBINING_MARK:
                mark_decoder.decode(pieces, cluster, previous_cluster, previous_piece_is_base)
                piece_is_base = previous_piece_is_base   # a further mark may extend the same base
            else:
                pieces.append(composed_source(display_map.get(glyph_name, f"<{glyph_name}>"), text, cluster,
                                              spans[cluster]))
                if glyph_name in qmark_glyphs:
                    pieces.append(constants.QMARK_SENTINEL)
                piece_is_base = not is_result
            previous_cluster = cluster
            previous_piece_is_base = piece_is_base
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

    def __init__(self, font_path, id_names=None):
        """Load the font.

        Args:
            font_path: path of the TTF.
            id_names: the glyph-ID map to decode by (a derived copy, e.g. a decoded WOFF2 or OTS output, whose file
                name does not find the original's map); None looks the map up by the font's path.
        """
        try:
            import uharfbuzz

            self.uharfbuzz = uharfbuzz
            self.font_path = font_path
            with open(font_path, "rb") as font_file:
                font_bytes = font_file.read()
            self.face = uharfbuzz.Face(font_bytes)
            self.font = uharfbuzz.Font(self.face)
            # A name-free font (post format 3, v3-size B) is resolved through its glyph-ID map.
            if id_names is None:
                id_names = constants.load_glyph_id_names(font_path)
            self.glyph_names = [constants.glyph_name_for_id(glyph_id, self.font.glyph_to_string(glyph_id), id_names)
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


def nameless_font_copy(font_path, target_path):
    """Return (path a C driver should shape, internal names by glyph ID or None) for one font.

    The C drivers (hbshape-*, rt4probe-*) print post names. A v3.1 font shares its post names (`uni0020` for every
    hidden glyph), so they would be ambiguous: for such a font this writes a copy whose post table is format 3
    (only `post` differs; shaping never reads it), so the drivers print `gid<N>`, which
    constants.resolve_glyph_name turns into the internal name through the glyph-ID map. A font with unique names
    is returned as it is.

    Args:
        font_path: path of the TTF.
        target_path: where the copy goes (written only when the font has a glyph-ID map).
    """
    try:
        from fontTools.ttLib import TTFont

        id_names = constants.load_glyph_id_names(font_path)
        if id_names is None:
            return font_path, None
        font = TTFont(font_path)
        set_post_nameless(font)
        os.makedirs(os.path.dirname(os.path.abspath(target_path)), exist_ok=True)
        font.save(target_path)
        font.close()
        return target_path, id_names
    except Exception as error:
        raise RuntimeError(f"nameless_font_copy({font_path}) failed: {error}") from error


def set_post_nameless(font):
    """Make a loaded font's post table format 3 (no glyph names), in place.

    Args:
        font: fontTools TTFont.
    """
    try:
        post_table = font[constants.TABLE_POST]
        post_table.formatType = constants.POST_FORMAT_NO_NAMES
        post_table.extraNames = []
        post_table.mapping = {}
        return font
    except Exception as error:
        raise RuntimeError(f"set_post_nameless failed: {error}") from error


def open_font(font_source, **options):
    """Return a fontTools TTFont whose glyph names are the internal (build) names.

    The shipped fonts carry PDF export names in their post table (`uni0031.aP1`, RT4-C C-1); every
    test compares glyph names with the generator's, so the export prefix is removed here, before
    any other table is decompiled with those names.

    A name-free font (post format 3, v3-size B) gets its names from the glyph-ID map next to it.

    Args:
        font_source: path or file object of a TTF / WOFF2.
        options: extra keyword arguments for TTFont; `id_names` (internal names by glyph ID) is taken out and
            used for a file object whose map cannot be found beside it.
    """
    try:
        from fontTools.ttLib import TTFont

        id_names = options.pop("id_names", None) or constants.load_glyph_id_names(font_source)
        font = TTFont(font_source, **options)
        if id_names is not None:
            font.setGlyphOrder(list(id_names))
            return font
        font.setGlyphOrder([constants.internal_glyph_name(name) for name in font.getGlyphOrder()])
        return font
    except Exception as error:
        raise RuntimeError(f"open_font({font_source!r}) failed: {error}") from error

def remove_scratch_dir(path, owner_pid):
    """Delete a scratch folder at interpreter exit, but only in the process that created it.

    Args:
        path: scratch folder made by scratch_dir.
        owner_pid: pid of the creating process (a forked worker that exits must not delete its parent's folder).
    """
    try:
        if os.getpid() == owner_pid:
            shutil.rmtree(path, ignore_errors=True)
    except Exception:
        pass


def scratch_dir(label, per_process=True):
    """Create and return a scratch folder for a test script (never the repo, never a hard-coded path).

    The folder is <GLYPHCALC_SCRATCH or the system temp folder>/glyphcalc-<label>[-<pid>]. A per-process folder
    is removed again at interpreter exit (only the folder this call created, never one the user passed in), so
    concurrent runs (run_all.sh --parallel, other checkouts) never share files. per_process=False gives a fixed
    folder that survives the run (generated data meant to be reused) and is never removed.

    Args:
        label: short name of the script (a constants.SCRATCH_LABEL_* value).
        per_process: True for a throwaway folder named with this process id.
    """
    try:
        parent = os.environ.get(constants.SCRATCH_ENVIRONMENT_VARIABLE) or tempfile.gettempdir()
        name = f"{constants.SCRATCH_PREFIX}-{label}" + (f"-{os.getpid()}" if per_process else "")
        path = os.path.join(parent, name)
        os.makedirs(path, exist_ok=True)
        if per_process:
            atexit.register(remove_scratch_dir, path, os.getpid())
        return path
    except Exception as error:
        raise RuntimeError(f"scratch_dir({label!r}) failed: {error}") from error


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
        id_names = constants.load_glyph_id_names(font_path)
        # A font with an ID map (shared or no post names, v3-size B) is read by glyph ID, not by name.
        id_options = ["--no-glyph-names"] if id_names is not None else []
        completed = subprocess.run(
            [constants.HB_SHAPE_BINARY, "--no-positions", *id_options, f"--text-file={scratch_path}", font_path],
            capture_output=True, text=True, check=True,
        )
        results = []
        for output_line in completed.stdout.strip("\n").split("\n"):
            names, clusters = [], []
            for item in output_line.strip()[1:-1].split("|"):
                glyph_name, _, cluster_text = item.rpartition("=")
                if id_names is not None and glyph_name.isdigit():
                    glyph_name = f"gid{glyph_name}"
                names.append(constants.resolve_glyph_name(glyph_name, id_names))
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
