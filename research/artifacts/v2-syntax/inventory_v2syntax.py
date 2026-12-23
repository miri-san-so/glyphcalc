"""Glyph inventory of the v2-syntax prototype: a signed multi-operand decimal accumulator for + and -.

The x and / glyphs (and the shared back end) come unchanged from glyphcalc/src/glyph_inventory.py;
this module appends the glyphs of the new + / - engine (research/v2-syntax.md section 4):

  TAG        xT{t}_{v}   digit of operand t (t = 1 is the last operand), before any point (R->L)
             xI{t}_{v}   integer digit of operand t left of its point
             ptT{t}      point of operand t (only tagged when 1..F digits follow it)
             oT{t}_{raw} operator with operand t on its right (raw: plus, hyphen, minus)
             sgT_{raw}   leading sign of the first operand (raw: hyphen, minus)
  CONFIRM    cd{t}{s}_{v} digit of operand t with term sign s (P plus, N minus, H minus typed as
                         ASCII hyphen: the hyphen guard needs it)
             cp{t}{s}    point of operand t; oV{t}_{raw} operator; sgV_{raw} sign; eqC '='
  PAD        pad{t} vpt{t}  zero-width fraction padding / virtual point of operand t
             sgnSlot stopC slotC   sign slot, overflow rod, value rods (inserted after '=')
  FETCH      rv{a}_{L|X} real rod: accumulated column value a (-9M..9M), live / exhausted in this pass
             nrX         never-real rod exhausted in this pass (slotC is the live never-real rod)
             ptrL ptrX   point rod; stopX ovfC stop rod exhausted / operand too long
  hidden     dH{v} ptH padH  operand glyphs already read (GDEF LIGATURE: later passes skip them)
  NORMALIZE  ne{e}_{c}   signed digit e (-9..9) with carry c (-(M-1)..M-1) to the next column
             ptc{c}      point rod passing carry c; trl byd: trailing / leading blank rods (MARK)
  LOCAL      sg{e}{P|M} sgU (shared with v1), pU pP pM point rod with the sign
  RIPPLE     rs{v}_{b} rn{v}_{b} (shared), rnz negative leading zero, pR{P|M|U}{b} point rod
  ZEROS      blk (MARK) blank sign slot or leading zero; hPoint; SEAL hsPoint; REVEAL resPoint

Every internal glyph is empty with zero advance (fail-closed, D33). The three blank kinds trl, byd
and blk are GDEF MARKS: LOCAL, RIPPLE, ZEROS, SEAL and REVEAL ignore marks, so the leading and
trailing blank rods cost no work and no forward-pass operations (research/v2-syntax.md section 5).
"""

from dataclasses import dataclass

import syntax_constants as names
from syntax_constants import constants
import glyph_inventory as inventory

SIGN_PLUS = "P"
SIGN_MINUS = "N"
SIGN_HYPHEN = "H"
TERM_SIGNS = (SIGN_PLUS, SIGN_MINUS, SIGN_HYPHEN)
TERM_SIGN_VALUE = {SIGN_PLUS: 1, SIGN_MINUS: -1, SIGN_HYPHEN: -1}
ADDITIVE_RAW_OPERATORS = (constants.GLYPH_PLUS, constants.GLYPH_HYPHEN, constants.GLYPH_MINUS)
SIGN_RAW_GLYPHS = (constants.GLYPH_HYPHEN, constants.GLYPH_MINUS)
OPERATOR_TERM_SIGN = {constants.GLYPH_PLUS: SIGN_PLUS, constants.GLYPH_HYPHEN: SIGN_HYPHEN,
                      constants.GLYPH_MINUS: SIGN_MINUS}
FLAG_LIVE = "L"
FLAG_EXHAUSTED = "X"
ROD_FLAGS = (FLAG_LIVE, FLAG_EXHAUSTED)
POINT_SIGNS = ("U", "P", "M")

GLYPH_EQ_CHAIN = "eqC"
GLYPH_SIGN_SLOT = "sgnSlot"
GLYPH_STOP_ROD = "stopC"
GLYPH_STOP_EXHAUSTED = "stopX"
GLYPH_OVERFLOW_ROD = "ovfC"
GLYPH_VALUE_SLOT = "slotC"
GLYPH_NEVER_EXHAUSTED = "nrX"
GLYPH_POINT_LIVE = "ptrL"
GLYPH_POINT_EXHAUSTED = "ptrX"
GLYPH_HIDDEN_POINT = "ptH"
GLYPH_HIDDEN_PAD = "padH"
GLYPH_TRAILING = "trl"
GLYPH_LEADING = "byd"
GLYPH_BLANK_MARK = "blk"
GLYPH_NEGATIVE_ZERO = "rnz"
GLYPH_HIDDEN_POINT_FINAL = "hPoint"
GLYPH_SEALED_POINT = "hsPoint"
GLYPH_VISIBLE_POINT = "resPoint"
MARK_GLYPHS = (GLYPH_TRAILING, GLYPH_LEADING, GLYPH_BLANK_MARK)


@dataclass(frozen=True)
class SyntaxParams:
    """Build parameters of one prototype font."""

    rod_count: int = names.DEFAULT_ROD_COUNT
    fraction_digits: int = names.DEFAULT_FRACTION_DIGITS
    chain_operands: int = names.DEFAULT_CHAIN_OPERANDS
    negative_first: bool = True
    hyphen_guard: bool = True
    sign_guard: bool = True
    boundary_mode: str = constants.BOUNDARY_LOOSE
    mul_digits: int = names.DEFAULT_MUL_DIGITS

    @property
    def integer_digits(self):
        """WI: integer digits per + / - operand (rods minus the point and fraction rods)."""
        try:
            return self.rod_count - (self.fraction_digits + 1 if self.fraction_digits else 0)
        except Exception as error:
            raise RuntimeError(f"integer_digits failed: {error}") from error

    @property
    def carry_limit(self):
        """C = M - 1: the largest carry magnitude between two columns."""
        try:
            return self.chain_operands - 1
        except Exception as error:
            raise RuntimeError(f"carry_limit failed: {error}") from error

    @property
    def accumulator_limit(self):
        """9 M: the largest accumulated column magnitude."""
        try:
            return (constants.RADIX - 1) * self.chain_operands
        except Exception as error:
            raise RuntimeError(f"accumulator_limit failed: {error}") from error

    def features(self):
        """Return the syntax_constants.FEATURE_* names this font implements."""
        try:
            switched_on = []
            if self.fraction_digits > 0:
                switched_on.append(names.FEATURE_DECIMALS)
            if self.negative_first:
                switched_on.append(names.FEATURE_NEGATIVE_FIRST)
            if self.chain_operands > 2:
                switched_on.append(names.FEATURE_CHAINS)
            if self.hyphen_guard:
                switched_on.append(names.FEATURE_HYPHEN_GUARD)
            if self.sign_guard:
                switched_on.append(names.FEATURE_SIGN_GUARD)
            return tuple(switched_on)
        except Exception as error:
            raise RuntimeError(f"features failed: {error}") from error


def signed_name(value):
    """Return a glyph-name fragment for any integer: n12, 0, p7.

    Args:
        value: integer.
    """
    try:
        if value < 0:
            return f"n{-value}"
        if value > 0:
            return f"p{value}"
        return "0"
    except Exception as error:
        raise RuntimeError(f"signed_name({value}) failed: {error}") from error


def tag_digit(operand_index, value):
    """Return the TAG glyph of a digit of operand t before any point (``xT{t}_{v}``).

    Args:
        operand_index: t, 1 = the last operand.
        value: digit 0..9.
    """
    try:
        return f"xT{operand_index}_{value}"
    except Exception as error:
        raise RuntimeError(f"tag_digit failed: {error}") from error


def tag_integer_digit(operand_index, value):
    """Return the TAG glyph of an integer digit left of operand t's point (``xI{t}_{v}``).

    Args:
        operand_index: t.
        value: digit 0..9.
    """
    try:
        return f"xI{operand_index}_{value}"
    except Exception as error:
        raise RuntimeError(f"tag_integer_digit failed: {error}") from error


def tag_point(operand_index):
    """Return the TAG glyph of operand t's point.

    Args:
        operand_index: t.
    """
    try:
        return f"ptT{operand_index}"
    except Exception as error:
        raise RuntimeError(f"tag_point failed: {error}") from error


def tag_operator(operand_index, raw_glyph):
    """Return the TAG glyph of the operator that has operand t on its right.

    Args:
        operand_index: t (1..M-1).
        raw_glyph: plus, hyphen or minus.
    """
    try:
        return f"oT{operand_index}_{raw_glyph}"
    except Exception as error:
        raise RuntimeError(f"tag_operator failed: {error}") from error


def confirmed_operator(operand_index, raw_glyph):
    """Return the CONFIRM glyph of the operator that has operand t on its right.

    Args:
        operand_index: t (1..M-1).
        raw_glyph: plus, hyphen or minus.
    """
    try:
        return f"oV{operand_index}_{raw_glyph}"
    except Exception as error:
        raise RuntimeError(f"confirmed_operator failed: {error}") from error


def tag_sign(raw_glyph):
    """Return the TAG glyph of a leading sign.

    Args:
        raw_glyph: hyphen or minus.
    """
    try:
        return f"sgT_{raw_glyph}"
    except Exception as error:
        raise RuntimeError(f"tag_sign failed: {error}") from error


def confirmed_sign(raw_glyph):
    """Return the CONFIRM glyph of a leading sign.

    Args:
        raw_glyph: hyphen or minus.
    """
    try:
        return f"sgV_{raw_glyph}"
    except Exception as error:
        raise RuntimeError(f"confirmed_sign failed: {error}") from error


def confirmed_digit(operand_index, term_sign, value):
    """Return the CONFIRM glyph of a digit of operand t whose term has sign s.

    Args:
        operand_index: t.
        term_sign: SIGN_PLUS, SIGN_MINUS or SIGN_HYPHEN.
        value: digit 0..9.
    """
    try:
        return f"cd{operand_index}{term_sign}_{value}"
    except Exception as error:
        raise RuntimeError(f"confirmed_digit failed: {error}") from error


def confirmed_point(operand_index, term_sign):
    """Return the CONFIRM glyph of operand t's point (it carries the term sign to the fraction).

    Args:
        operand_index: t.
        term_sign: SIGN_PLUS, SIGN_MINUS or SIGN_HYPHEN.
    """
    try:
        return f"cp{operand_index}{term_sign}"
    except Exception as error:
        raise RuntimeError(f"confirmed_point failed: {error}") from error


def pad_glyph(operand_index):
    """Return the zero-width fraction padding glyph of operand t.

    Args:
        operand_index: t.
    """
    try:
        return f"pad{operand_index}"
    except Exception as error:
        raise RuntimeError(f"pad_glyph failed: {error}") from error


def virtual_point(operand_index):
    """Return the zero-width virtual point of an integer operand t.

    Args:
        operand_index: t.
    """
    try:
        return f"vpt{operand_index}"
    except Exception as error:
        raise RuntimeError(f"virtual_point failed: {error}") from error


def hidden_digit(value):
    """Return the hidden (GDEF ligature) glyph of an operand digit already read.

    Args:
        value: digit 0..9.
    """
    try:
        return f"dH{value}"
    except Exception as error:
        raise RuntimeError(f"hidden_digit failed: {error}") from error


def real_rod(accumulated, flag):
    """Return the FETCH state of a rod that has read at least one real digit.

    Args:
        accumulated: the column value so far.
        flag: FLAG_LIVE or FLAG_EXHAUSTED (this pass).
    """
    try:
        return f"rv{signed_name(accumulated)}_{flag}"
    except Exception as error:
        raise RuntimeError(f"real_rod failed: {error}") from error


def normalized_rod(digit, carry):
    """Return the NORMALIZE state: signed digit and the carry it passes to its left neighbour.

    Args:
        digit: -9..9.
        carry: -(M-1)..M-1.
    """
    try:
        return f"ne{signed_name(digit)}_{signed_name(carry)}"
    except Exception as error:
        raise RuntimeError(f"normalized_rod failed: {error}") from error


def point_carry(carry):
    """Return the NORMALIZE state of the point rod passing ``carry``.

    Args:
        carry: -(M-1)..M-1.
    """
    try:
        return f"ptc{signed_name(carry)}"
    except Exception as error:
        raise RuntimeError(f"point_carry failed: {error}") from error


def point_signed(sign_letter):
    """Return the LOCAL state of the point rod (U undecided, P positive, M negative).

    Args:
        sign_letter: one of POINT_SIGNS.
    """
    try:
        return f"p{sign_letter}"
    except Exception as error:
        raise RuntimeError(f"point_signed failed: {error}") from error


def point_rippled(sign_letter, borrow):
    """Return the RIPPLE state of the point rod (sign as learnt, borrow passed through).

    Args:
        sign_letter: one of POINT_SIGNS.
        borrow: 0 or 1.
    """
    try:
        return f"pR{sign_letter}{borrow}"
    except Exception as error:
        raise RuntimeError(f"point_rippled failed: {error}") from error


def truncated_division(value):
    """Return (digit, carry) with value = 10 carry + digit, |digit| <= 9, carry rounded toward 0.

    Args:
        value: integer.
    """
    try:
        carry = abs(value) // constants.RADIX * (1 if value >= 0 else -1)
        return value - constants.RADIX * carry, carry
    except Exception as error:
        raise RuntimeError(f"truncated_division({value}) failed: {error}") from error


def build_inventory_v2(params):
    """Return the ordered GlyphSpec list: the v1/D36 glyphs, then the new + / - engine.

    Glyph IDs of the new engine are ordered so that every FETCH wildcard class is at most two
    contiguous ID ranges (RT2: the sanitizer cost depends on glyph order):
      [frame: eqC sgnSlot stopC stopX ovfC slotC nrX ptrL ptrX rv*] [operators oV1.. oV{M-1}]
      [operand 1 glyphs] [operand 2 glyphs] ... [operand M glyphs]
    so pass t's wildcard = frame + operators 1..t-1 (one range) + operand t (one range).

    Args:
        params: SyntaxParams.
    """
    try:
        specs = list(inventory.build_inventory(params.mul_digits))
        seen_names = {spec.name for spec in specs}

        def add(name, display, component, advance=constants.ADVANCE_WIDTH, is_result=False):
            """Append one GlyphSpec, refusing duplicates."""
            try:
                if name in seen_names:
                    raise ValueError(f"duplicate glyph {name}")
                seen_names.add(name)
                specs.append(inventory.GlyphSpec(name, display, component, advance, is_result))
            except Exception as inner_error:
                raise RuntimeError(f"add({name}) failed: {inner_error}") from inner_error

        def add_hidden(name):
            """Append an internal state glyph (empty, zero advance, shows the leak marker)."""
            try:
                add(name, constants.DISPLAY_UNFINISHED, "", advance=constants.ZERO_WIDTH)
            except Exception as inner_error:
                raise RuntimeError(f"add_hidden({name}) failed: {inner_error}") from inner_error

        def add_blank(name):
            """Append a legitimately left-over empty glyph (displays nothing)."""
            try:
                add(name, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
            except Exception as inner_error:
                raise RuntimeError(f"add_blank({name}) failed: {inner_error}") from inner_error

        def add_digit_like(name, value):
            """Append a glyph that shows digit ``value`` (operand digit states)."""
            try:
                add(name, str(value), constants.DIGIT_NAMES[value])
            except Exception as inner_error:
                raise RuntimeError(f"add_digit_like({name}) failed: {inner_error}") from inner_error

        def add_raw_like(name, raw_glyph):
            """Append a glyph that shows the raw glyph ``raw_glyph`` (operators, points, signs)."""
            try:
                add(name, constants.RAW_GLYPH_CHARS[raw_glyph], raw_glyph)
            except Exception as inner_error:
                raise RuntimeError(f"add_raw_like({name}) failed: {inner_error}") from inner_error

        operand_indices = range(1, params.chain_operands + 1)
        operator_indices = range(1, params.chain_operands)
        decimals = params.fraction_digits > 0

        # TAG-pass glyphs.
        for operand_index in operand_indices:
            for value in inventory.DIGIT_VALUES:
                add_digit_like(tag_digit(operand_index, value), value)
                if decimals:
                    add_digit_like(tag_integer_digit(operand_index, value), value)
            if decimals:
                add_raw_like(tag_point(operand_index), constants.GLYPH_PERIOD)
        for operand_index in operator_indices:
            for raw_glyph in ADDITIVE_RAW_OPERATORS:
                add_raw_like(tag_operator(operand_index, raw_glyph), raw_glyph)
        if params.negative_first:
            for raw_glyph in SIGN_RAW_GLYPHS:
                add_raw_like(tag_sign(raw_glyph), raw_glyph)
                add_raw_like(confirmed_sign(raw_glyph), raw_glyph)

        # Frame block (FETCH wildcard part 1): '=', sign slot, stop rod, value rods and their states.
        add(GLYPH_EQ_CHAIN, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        for name in (GLYPH_SIGN_SLOT, GLYPH_STOP_ROD, GLYPH_STOP_EXHAUSTED, GLYPH_OVERFLOW_ROD,
                     GLYPH_VALUE_SLOT, GLYPH_NEVER_EXHAUSTED):
            add_hidden(name)
        if decimals:
            add_hidden(GLYPH_POINT_LIVE)
            add_hidden(GLYPH_POINT_EXHAUSTED)
        for accumulated in range(-params.accumulator_limit, params.accumulator_limit + 1):
            for flag in ROD_FLAGS:
                add_hidden(real_rod(accumulated, flag))
        # Operators (FETCH wildcard part 1, after the frame).
        for operand_index in operator_indices:
            for raw_glyph in ADDITIVE_RAW_OPERATORS:
                add_raw_like(confirmed_operator(operand_index, raw_glyph), raw_glyph)
        # Operand blocks (FETCH wildcard part 2): confirmed digits, points, padding.
        for operand_index in operand_indices:
            for term_sign in TERM_SIGNS:
                for value in inventory.DIGIT_VALUES:
                    add_digit_like(confirmed_digit(operand_index, term_sign, value), value)
                if decimals:
                    add_raw_like(confirmed_point(operand_index, term_sign), constants.GLYPH_PERIOD)
            if decimals:
                add_blank(pad_glyph(operand_index))
                add_blank(virtual_point(operand_index))

        # Hidden operand glyphs (GDEF ligatures; they keep their advance and outline).
        for value in inventory.DIGIT_VALUES:
            add_digit_like(hidden_digit(value), value)
        if decimals:
            add_raw_like(GLYPH_HIDDEN_POINT, constants.GLYPH_PERIOD)
            add_blank(GLYPH_HIDDEN_PAD)

        # NORMALIZE, LOCAL, RIPPLE, ZEROS states of the new engine.
        for digit in inventory.signed_range():
            for carry in range(-params.carry_limit, params.carry_limit + 1):
                add_hidden(normalized_rod(digit, carry))
        if decimals:
            for carry in range(-params.carry_limit, params.carry_limit + 1):
                add_hidden(point_carry(carry))
            for sign_letter in POINT_SIGNS:
                add_hidden(point_signed(sign_letter))
                for borrow in range(2):
                    add_hidden(point_rippled(sign_letter, borrow))
        add_hidden(GLYPH_NEGATIVE_ZERO)
        for name in MARK_GLYPHS:
            add_blank(name)
        if decimals:
            add_hidden(GLYPH_HIDDEN_POINT_FINAL)
            add_hidden(GLYPH_SEALED_POINT)
            add(GLYPH_VISIBLE_POINT, constants.CHAR_PERIOD, (constants.GLYPH_PERIOD, inventory.GLYPH_UNDERBAR),
                is_result=True)
        return specs
    except Exception as error:
        raise RuntimeError(f"build_inventory_v2 failed: {error}") from error
