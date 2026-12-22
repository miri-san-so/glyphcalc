"""Glyph naming scheme and glyph inventory for the GlyphCalc GSUB state machine.

Every internal state glyph displays exactly one visible character (or nothing). The
inventory records, for each glyph, which raw outline it re-uses (TrueType composite)
and which text it displays; the test harness uses the emitted display map to turn a
shaped glyph sequence back into the text a reader would see.
"""

from dataclasses import dataclass
from typing import Optional

import constants

GHOST_GLYPH = "ghost8"


@dataclass(frozen=True)
class GlyphSpec:
    """Description of one glyph in the font.

    Attributes:
        name: post-table glyph name.
        display: text the glyph shows to a reader ("" for invisible glyphs).
        component: raw glyph whose outline this glyph re-uses, or None if the glyph
            is itself a raw outline glyph (or empty).
        advance: horizontal advance width in font units.
    """

    name: str
    display: str
    component: Optional[str]
    advance: int


def join_name(*parts):
    """Join name parts with the glyph-name separator.

    Args:
        parts: name fragments (converted to str).
    """
    try:
        return constants.SEP.join(str(part) for part in parts)
    except Exception as error:
        raise RuntimeError(f"join_name{parts} failed: {error}") from error


def digit_name(digit_value):
    """Return the raw glyph name of a digit.

    Args:
        digit_value: integer 0..9.
    """
    try:
        return constants.DIGIT_NAMES[digit_value]
    except Exception as error:
        raise RuntimeError(f"digit_name({digit_value}) failed: {error}") from error


def tag_b(digit_value):
    """Return the TAG-pass glyph of a B digit.

    Args:
        digit_value: integer 0..9.
    """
    try:
        return join_name(constants.PREFIX_TAG_B, digit_value)
    except Exception as error:
        raise RuntimeError(f"tag_b failed: {error}") from error


def tag_a(digit_value):
    """Return the TAG-pass glyph of a non-leading A digit.

    Args:
        digit_value: integer 0..9.
    """
    try:
        return join_name(constants.PREFIX_TAG_A, digit_value)
    except Exception as error:
        raise RuntimeError(f"tag_a failed: {error}") from error


def tag_a_start(digit_value):
    """Return the TAG-pass glyph of the leading A digit (valid predecessor).

    Args:
        digit_value: integer 0..9.
    """
    try:
        return join_name(constants.PREFIX_TAG_A_START, digit_value)
    except Exception as error:
        raise RuntimeError(f"tag_a_start failed: {error}") from error


def tag_op(operator):
    """Return the TAG-pass glyph of an operator.

    Args:
        operator: constants.OPERATOR_PLUS or constants.OPERATOR_MINUS.
    """
    try:
        return join_name(constants.PREFIX_TAG_OP, operator)
    except Exception as error:
        raise RuntimeError(f"tag_op failed: {error}") from error


def a_unprocessed(digit_value):
    """Return the glyph of a confirmed, not yet consumed A digit.

    Args:
        digit_value: integer 0..9.
    """
    try:
        return join_name(constants.PREFIX_A_UNPROCESSED, digit_value)
    except Exception as error:
        raise RuntimeError(f"a_unprocessed failed: {error}") from error


def a_done(digit_value):
    """Return the glyph of a consumed A digit.

    Args:
        digit_value: integer 0..9.
    """
    try:
        return join_name(constants.PREFIX_A_DONE, digit_value)
    except Exception as error:
        raise RuntimeError(f"a_done failed: {error}") from error


def a_carrier(digit_value, carried_value):
    """Return the glyph of a consumed A digit that transports a value rightwards.

    Args:
        digit_value: displayed digit 0..9.
        carried_value: transported A-column value 0..9.
    """
    try:
        return join_name(constants.PREFIX_A_CARRIER, digit_value, carried_value)
    except Exception as error:
        raise RuntimeError(f"a_carrier failed: {error}") from error


def op_confirmed(operator):
    """Return the glyph of a confirmed operator.

    Args:
        operator: operator key.
    """
    try:
        return join_name(constants.PREFIX_OP, operator)
    except Exception as error:
        raise RuntimeError(f"op_confirmed failed: {error}") from error


def op_carrier(operator, carried_value):
    """Return the glyph of an operator transporting an A-column value.

    Args:
        operator: operator key.
        carried_value: 0..9.
    """
    try:
        return join_name(constants.PREFIX_OP_CARRIER, operator, carried_value)
    except Exception as error:
        raise RuntimeError(f"op_carrier failed: {error}") from error


def b_unprocessed(digit_value, sign_flag):
    """Return the glyph of a confirmed, unconsumed B digit.

    Args:
        digit_value: displayed digit 0..9.
        sign_flag: constants.SIGN_FLAG_POSITIVE or SIGN_FLAG_NEGATIVE.
    """
    try:
        return join_name(constants.PREFIX_B_UNPROCESSED, digit_value, sign_flag)
    except Exception as error:
        raise RuntimeError(f"b_unprocessed failed: {error}") from error


def b_carrier(digit_value, sign_flag, carried_value):
    """Return the glyph of an unconsumed B digit transporting an A-column value.

    Args:
        digit_value: displayed digit.
        sign_flag: sign flag.
        carried_value: 0..9.
    """
    try:
        return join_name(constants.PREFIX_B_CARRIER, digit_value, sign_flag, carried_value)
    except Exception as error:
        raise RuntimeError(f"b_carrier failed: {error}") from error


def b_done(digit_value, sign_flag):
    """Return the glyph of a consumed B digit.

    Args:
        digit_value: displayed digit.
        sign_flag: sign flag.
    """
    try:
        return join_name(constants.PREFIX_B_DONE, digit_value, sign_flag)
    except Exception as error:
        raise RuntimeError(f"b_done failed: {error}") from error


def b_sum_carrier(digit_value, sign_flag, column_sum):
    """Return the glyph of a consumed B digit transporting a column sum.

    Args:
        digit_value: displayed digit.
        sign_flag: sign flag.
        column_sum: 0..18.
    """
    try:
        return join_name(constants.PREFIX_B_SUM_CARRIER, digit_value, sign_flag, column_sum)
    except Exception as error:
        raise RuntimeError(f"b_sum_carrier failed: {error}") from error


def eq_confirmed(operator):
    """Return the glyph of a confirmed '=' that remembers the operator.

    Args:
        operator: operator key.
    """
    try:
        return join_name(constants.PREFIX_EQ, operator)
    except Exception as error:
        raise RuntimeError(f"eq_confirmed failed: {error}") from error


def result_digit(digit_value, carry_out):
    """Return the glyph of a computed result digit with its column carry-out.

    Args:
        digit_value: 0..9.
        carry_out: 0 or 1.
    """
    try:
        return join_name(constants.PREFIX_RESULT, digit_value, carry_out)
    except Exception as error:
        raise RuntimeError(f"result_digit failed: {error}") from error


def result_negative(digit_value):
    """Return the glyph of a result digit known to belong to a negative result.

    Args:
        digit_value: 0..9.
    """
    try:
        return join_name(constants.PREFIX_RESULT_NEGATIVE, digit_value)
    except Exception as error:
        raise RuntimeError(f"result_negative failed: {error}") from error


def result_complement(digit_value):
    """Return the glyph of a complemented (magnitude) digit of a negative result.

    Args:
        digit_value: 0..9.
    """
    try:
        return join_name(constants.PREFIX_RESULT_COMPLEMENT, digit_value)
    except Exception as error:
        raise RuntimeError(f"result_complement failed: {error}") from error


def result_final(digit_value):
    """Return the final displayed result glyph (COLR-capable).

    Args:
        digit_value: 0..9.
    """
    try:
        return join_name(constants.PREFIX_RESULT_FINAL, digit_value)
    except Exception as error:
        raise RuntimeError(f"result_final failed: {error}") from error


def digit_range():
    """Return the decimal digit values 0..9 as a range."""
    try:
        return range(constants.RADIX)
    except Exception as error:
        raise RuntimeError(f"digit_range failed: {error}") from error


def sum_range():
    """Return the possible column sums 0..18 (before carry-in)."""
    try:
        return range(constants.MAX_DIGIT_SUM + 1)
    except Exception as error:
        raise RuntimeError(f"sum_range failed: {error}") from error


def b_digit_value(digit_value, sign_flag):
    """Return the arithmetic value of a B digit (nine's complement for subtraction).

    Args:
        digit_value: displayed digit.
        sign_flag: sign flag.
    """
    try:
        if sign_flag == constants.SIGN_FLAG_NEGATIVE:
            return constants.RADIX - 1 - digit_value
        return digit_value
    except Exception as error:
        raise RuntimeError(f"b_digit_value failed: {error}") from error


def build_inventory():
    """Return the ordered list of GlyphSpec for every glyph in the font."""
    try:
        specs = []
        advance = constants.ADVANCE_WIDTH

        def add(name, display, component):
            """Append one glyph spec with the standard advance (zero if invisible)."""
            try:
                width = advance if display != constants.DISPLAY_EMPTY else constants.ZERO_WIDTH
                specs.append(GlyphSpec(name, display, component, width))
            except Exception as error:
                raise RuntimeError(f"add({name}) failed: {error}") from error

        specs.append(GlyphSpec(constants.NOTDEF, "\ufffd", None, advance))
        specs.append(GlyphSpec(constants.GLYPH_SPACE, constants.CHAR_SPACE, None, advance))
        for digit_value in digit_range():
            add(digit_name(digit_value), constants.DIGIT_CHARS[digit_value], None)
        add(constants.GLYPH_PLUS, constants.CHAR_PLUS, None)
        add(constants.GLYPH_MINUS, constants.CHAR_MINUS, None)
        add(constants.GLYPH_EQUAL, constants.CHAR_EQUAL, None)
        add(constants.GLYPH_PERIOD, constants.CHAR_PERIOD, None)
        add(constants.GLYPH_COMMA, constants.CHAR_COMMA, None)
        specs.append(GlyphSpec(GHOST_GLYPH, constants.DISPLAY_EMPTY, None, advance))

        def add_digit_state(name, digit_value):
            """Append a state glyph that displays a digit."""
            try:
                add(name, constants.DIGIT_CHARS[digit_value], digit_name(digit_value))
            except Exception as error:
                raise RuntimeError(f"add_digit_state({name}) failed: {error}") from error

        # TAG stage
        add(constants.PREFIX_TAG_EQ, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        for digit_value in digit_range():
            add_digit_state(tag_b(digit_value), digit_value)
            add_digit_state(tag_a(digit_value), digit_value)
            add_digit_state(tag_a_start(digit_value), digit_value)
        for operator in constants.OPERATORS:
            raw_glyph = constants.OPERATOR_RAW_GLYPH[operator]
            add(tag_op(operator), constants.OPERATOR_CHAR[operator], raw_glyph)
            add(op_confirmed(operator), constants.OPERATOR_CHAR[operator], raw_glyph)
            add(eq_confirmed(operator), constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
            for carried_value in digit_range():
                add(op_carrier(operator, carried_value), constants.OPERATOR_CHAR[operator], raw_glyph)
        # Confirmed operands and transport carriers
        for digit_value in digit_range():
            add_digit_state(a_unprocessed(digit_value), digit_value)
            add_digit_state(a_done(digit_value), digit_value)
            for carried_value in digit_range():
                add_digit_state(a_carrier(digit_value, carried_value), digit_value)
            for sign_flag in constants.SIGN_FLAGS:
                add_digit_state(b_unprocessed(digit_value, sign_flag), digit_value)
                add_digit_state(b_done(digit_value, sign_flag), digit_value)
                for carried_value in digit_range():
                    add_digit_state(b_carrier(digit_value, sign_flag, carried_value), digit_value)
                for column_sum in sum_range():
                    add_digit_state(b_sum_carrier(digit_value, sign_flag, column_sum), digit_value)
        # Result digits
        for digit_value in digit_range():
            for carry_out in (0, 1):
                add_digit_state(result_digit(digit_value, carry_out), digit_value)
            add_digit_state(result_negative(digit_value), digit_value)
            add_digit_state(result_complement(digit_value), digit_value)
            add_digit_state(result_final(digit_value), digit_value)
        add(constants.GLYPH_RESULT_ZERO_RUN, constants.DIGIT_CHARS[0], digit_name(0))
        add(constants.GLYPH_RESULT_MINUS, constants.CHAR_MINUS, constants.GLYPH_MINUS)
        add(constants.GLYPH_RESULT_FINAL_MINUS, constants.CHAR_MINUS, constants.GLYPH_MINUS)
        add(constants.GLYPH_BLANK, constants.DISPLAY_EMPTY, None)
        names = [spec.name for spec in specs]
        if len(names) != len(set(names)):
            raise ValueError("duplicate glyph names in inventory")
        return specs
    except Exception as error:
        raise RuntimeError(f"build_inventory failed: {error}") from error
