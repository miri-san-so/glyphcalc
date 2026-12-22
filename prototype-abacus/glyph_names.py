"""Glyph naming helpers and glyph inventories for the fixed-frame calculator font."""

import constants as const


def tagged_digit(operand, value, position):
    """Return the name of an operand digit tagged with its value and position from the right.

    Args:
        operand: const.OPERAND_A or const.OPERAND_B.
        value: digit value 0..9.
        position: 1-based position counted from the right end of the operand.
    """
    try:
        return const.TAGGED_DIGIT_TEMPLATE.format(operand=operand, value=value, position=position)
    except Exception as error:
        raise RuntimeError(f"tagged_digit({operand}, {value}, {position}) failed: {error}") from error


def tagged_operator(operator):
    """Return the glyph name of a validated (tagged) operator."""
    try:
        return const.TAGGED_OPERATOR_TEMPLATE.format(operator=operator)
    except Exception as error:
        raise RuntimeError(f"tagged_operator({operator}) failed: {error}") from error


def rod(operator):
    """Return the name of an empty result rod inserted for the given operator."""
    try:
        return const.ROD_TEMPLATE.format(operator=operator)
    except Exception as error:
        raise RuntimeError(f"rod({operator}) failed: {error}") from error


def rod_with_b(operator, value):
    """Return the name of a rod that has read the B digit of its column."""
    try:
        return const.ROD_WITH_B_TEMPLATE.format(operator=operator, value=value)
    except Exception as error:
        raise RuntimeError(f"rod_with_b({operator}, {value}) failed: {error}") from error


def rod_with_ab(operator, a_value, b_value):
    """Return the name of a rod that has read both digits of its column (split variant)."""
    try:
        return const.ROD_WITH_AB_TEMPLATE.format(operator=operator, a_value=a_value, b_value=b_value)
    except Exception as error:
        raise RuntimeError(f"rod_with_ab({operator}, {a_value}, {b_value}) failed: {error}") from error


def rods_with_ab(operator):
    """Return all rab glyphs of one operator, ordered by (a, b)."""
    try:
        return [rod_with_ab(operator, a_value, b_value) for a_value in const.DIGIT_VALUES for b_value in const.DIGIT_VALUES]
    except Exception as error:
        raise RuntimeError(f"rods_with_ab({operator}) failed: {error}") from error


def signed_suffix(value):
    """Return a glyph-name-safe spelling of a possibly negative integer (n3 for -3)."""
    try:
        return f"n{-value}" if value < 0 else str(value)
    except Exception as error:
        raise RuntimeError(f"signed_suffix({value}) failed: {error}") from error


def column(sign, value):
    """Return the name of a rod holding column value `value` in sign mode `sign`."""
    try:
        return const.COLUMN_TEMPLATE.format(sign=sign, value=signed_suffix(value))
    except Exception as error:
        raise RuntimeError(f"column({sign}, {value}) failed: {error}") from error


def carried(sign, carry_out, digit):
    """Return the name of a rod after the carry ripple (digit, carry-out, sign flag)."""
    try:
        return const.CARRIED_TEMPLATE.format(sign=sign, carry=signed_suffix(carry_out), digit=digit)
    except Exception as error:
        raise RuntimeError(f"carried({sign}, {carry_out}, {digit}) failed: {error}") from error


def result_digit(digit):
    """Return the name of a displayed result digit."""
    try:
        return const.RESULT_DIGIT_TEMPLATE.format(digit=digit)
    except Exception as error:
        raise RuntimeError(f"result_digit({digit}) failed: {error}") from error


def bead_digit(digit):
    """Return the name of a soroban-rod picture of a digit (ss01 display mode)."""
    try:
        return const.BEAD_DIGIT_TEMPLATE.format(digit=digit)
    except Exception as error:
        raise RuntimeError(f"bead_digit({digit}) failed: {error}") from error


def computed(carry_out, zero_flag, digit):
    """Return the compact-variant rod state after COMPUTE (digit, carry-out, lower-zero flag)."""
    try:
        return const.COMPUTED_TEMPLATE.format(carry=signed_suffix(carry_out), zero_flag=int(zero_flag), digit=digit)
    except Exception as error:
        raise RuntimeError(f"computed({carry_out}, {zero_flag}, {digit}) failed: {error}") from error


def computed_states():
    """Return every (carry_out, zero_flag, digit) triple of the compact variant."""
    try:
        return [
            (carry_out, zero_flag, digit)
            for carry_out in const.CARRY_VALUES
            for zero_flag in (False, True)
            for digit in const.DIGIT_VALUES
        ]
    except Exception as error:
        raise RuntimeError(f"computed_states() failed: {error}") from error


def result_digit_negative(digit):
    """Return the compact-variant result digit glyph in negative mode."""
    try:
        return result_digit(digit) + const.RESULT_NEGATIVE_SUFFIX
    except Exception as error:
        raise RuntimeError(f"result_digit_negative({digit}) failed: {error}") from error


def column_values():
    """Return every column value a rod can hold after READ_A, as (sign, value) pairs."""
    try:
        pairs = [(const.SIGN_POSITIVE, value) for value in range(const.COLUMN_VALUE_MIN, const.COLUMN_VALUE_MAX + 1)]
        pairs += [(const.SIGN_NEGATIVE, value) for value in range(const.COLUMN_VALUE_MIN, 10)]
        pairs.append((const.SIGN_UNDECIDED, 0))
        return pairs
    except Exception as error:
        raise RuntimeError(f"column_values() failed: {error}") from error


def carried_states():
    """Return every (sign, carry_out, digit) triple a rod can hold after the carry ripple."""
    try:
        return [
            (sign, carry_out, digit)
            for sign in (const.SIGN_POSITIVE, const.SIGN_NEGATIVE)
            for carry_out in const.CARRY_VALUES
            for digit in const.DIGIT_VALUES
        ]
    except Exception as error:
        raise RuntimeError(f"carried_states() failed: {error}") from error


def raw_glyphs():
    """Return the cmap-mapped glyph names (without .notdef)."""
    try:
        return list(const.DIGIT_NAMES) + [
            const.GLYPH_PLUS,
            const.GLYPH_HYPHEN,
            const.GLYPH_EQUAL,
            const.GLYPH_PERIOD,
            const.GLYPH_COMMA,
            const.GLYPH_SPACE,
        ]
    except Exception as error:
        raise RuntimeError(f"raw_glyphs() failed: {error}") from error


def tagged_digits(operand, frame_width):
    """Return all tagged digit glyph names of one operand for a frame of width `frame_width`."""
    try:
        return [
            tagged_digit(operand, value, position)
            for position in range(1, frame_width + 1)
            for value in const.DIGIT_VALUES
        ]
    except Exception as error:
        raise RuntimeError(f"tagged_digits({operand}, {frame_width}) failed: {error}") from error


def mark_glyphs(frame_width, variant=const.DEFAULT_VARIANT):
    """Return glyphs classified as GDEF marks (skipped by IgnoreMarks passes).

    B digits, the tagged operator and the tagged "=" are marks so that the READ_A
    pass sees only A digits and rods, which makes the A-to-rod distance a constant.
    """
    try:
        minus_tags = tagged_digits(const.OPERAND_B_MINUS, frame_width) if variant == const.VARIANT_COMPACT else []
        return (
            tagged_digits(const.OPERAND_B, frame_width)
            + minus_tags
            + [tagged_operator(operator) for operator in const.OPERATORS]
            + [const.EQUAL_TAGGED]
        )
    except Exception as error:
        raise RuntimeError(f"mark_glyphs({frame_width}) failed: {error}") from error


def all_glyph_order(frame_width, variant=const.DEFAULT_VARIANT):
    """Return the complete glyph order of the font for frame width `frame_width` and a variant."""
    try:
        order = [const.NOTDEF] + raw_glyphs()
        order += [result_digit(digit) for digit in const.DIGIT_VALUES]
        order += [const.RESULT_BLANK, const.RESULT_MINUS]
        order += [bead_digit(digit) for digit in const.DIGIT_VALUES]
        order += tagged_digits(const.OPERAND_A, frame_width)
        order += mark_glyphs(frame_width, variant)
        order += [rod(operator) for operator in const.OPERATORS]
        order += [rod_with_b(operator, value) for operator in const.OPERATORS for value in const.DIGIT_VALUES]
        if variant == const.VARIANT_SPLIT:
            order += [glyph for operator in const.OPERATORS for glyph in rods_with_ab(operator)]
        if variant == const.VARIANT_COMPACT:
            order += [computed(carry_out, zero_flag, digit) for carry_out, zero_flag, digit in computed_states()]
            order += [result_digit_negative(digit) for digit in const.DIGIT_VALUES]
            order.append(const.RESULT_BLANK_NEGATIVE)
        else:
            order += [column(sign, value) for sign, value in column_values()]
            order += [carried(sign, carry_out, digit) for sign, carry_out, digit in carried_states()]
        return order
    except Exception as error:
        raise RuntimeError(f"all_glyph_order({frame_width}, {variant}) failed: {error}") from error
