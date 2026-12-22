"""Glyph naming scheme and inventory for the GlyphCalc v1 fixed-frame engine.

Every glyph is described by a GlyphSpec:
  * ``component``: the raw glyph whose outline it re-uses (TrueType composite), a tuple of glyph
    names for a multi-component composite, None for a raw outline glyph, or ``""`` for an
    empty glyph;
  * ``display``: the text it represents (used by the test harness to decode shaped output);
  * ``advance``: 600 (monospace), 1000 for full-width digits, 0 for every invisible glyph
    (research/03 rule 4.1.5: internal and blank glyphs have zero advance);
  * ``is_result``: True for the visible result glyphs (underlined; COLR ghost-8 in the LCD build).

State glyph families (N = max digits per operand), see gsub_program.py for how they flow:

  front end   aT{v}_{p} aO{v} aF{v}_{p} aV{v}            A digits (tagged, overflow, first, confirmed)
              bT{v}_{p} bO{v}                             B digits of + and - (tagged, overflow)
              baF{v}_{p} baV{v} / bsF{v}_{p} bsV{v}       B digits confirmed for + / for -
              dT{v} dV{v}                                 one-digit right operand of x and /
              opT_{raw} opV_{raw}                         operator tagged / confirmed (per typed glyph)
              eqAT eqMT eqDT, eqA eqS eqM{d} eqD{d}       '=' tagged / confirmed (op and digit known)
              pad padB bq                                 zero-width padding and blanked result digit
              slotA slotS slotM slotD                     empty result slots, typed by operator
  add         sa{v} s{t} ra{v}_{c}                        copied A, column sum, result + carry out
  sub         ta{v} sd{n9..p9} sgU sg{n9..p9}{P|M}        copied A, column difference, signed
              rs{v}_{b} rn{v}_{b} rminus                  result (positive / negative) + borrow out
  mul         ma{v} sm{v}_{d} rm{v}_{c}                   copied A, broadcast multiplier, result
  div         da{v} q{d}_{r}_{v}                          copied A, quotient digit + running remainder
  back end    h{v} hMinus hRem hErr                       final hidden result (after ZEROS)
              eqDone                                      '=' of a finished expression (SEAL)
              res{v} resMinus resRem resErr               visible, underlined result (REVEAL)

Every computed glyph stays invisible (empty, zero advance) until the last lookup, REVEAL, turns
the hidden result into visible glyphs next to a sealed '=' (decision D33, fail-closed).
"""

from dataclasses import dataclass

import constants

DIGIT_VALUES = range(constants.RADIX)
NONZERO_DIGITS = range(1, constants.RADIX)
MAX_ADD_SUM = 18
MAX_MUL_CARRY = 8
SIGN_POSITIVE = "P"
SIGN_NEGATIVE = "M"
SIGNS = (SIGN_POSITIVE, SIGN_NEGATIVE)

GLYPH_PAD_A = "pad"
GLYPH_PAD_B = "padB"
GLYPH_BLANK = "bq"
GLYPH_SLOT = {
    constants.OPERATOR_ADD: "slotA",
    constants.OPERATOR_SUB: "slotS",
    constants.OPERATOR_MUL: "slotM",
    constants.OPERATOR_DIV: "slotD",
}
GLYPH_EQ_TAG_ADDSUB = "eqAT"
GLYPH_EQ_TAG_MUL = "eqMT"
GLYPH_EQ_TAG_DIV = "eqDT"
GLYPH_EQ_ADD = "eqA"
GLYPH_EQ_SUB = "eqS"
GLYPH_SIGN_UNDECIDED = "sgU"
GLYPH_EQ_DONE = "eqDone"
GLYPH_UNDERBAR = "underbar"
HIDDEN_PREFIX = "h"
VISIBLE_PREFIX = "res"
HIDDEN_MINUS = "hMinus"
HIDDEN_REMAINDER = "hRem"
HIDDEN_ERROR = "hErr"
VISIBLE_MINUS = "resMinus"
VISIBLE_REMAINDER = "resRem"
VISIBLE_ERROR = "resErr"
# hidden final glyph -> (visible glyph, raw glyph it shows, display text)
HIDDEN_TO_VISIBLE = {
    **{f"{HIDDEN_PREFIX}{value}": (f"{VISIBLE_PREFIX}{value}", constants.DIGIT_NAMES[value], str(value))
       for value in range(constants.RADIX)},
    HIDDEN_MINUS: (VISIBLE_MINUS, constants.GLYPH_HYPHEN, constants.DISPLAY_RESULT_MINUS),
    HIDDEN_REMAINDER: (VISIBLE_REMAINDER, constants.GLYPH_LETTER_R, constants.DISPLAY_REMAINDER),
    HIDDEN_ERROR: (VISIBLE_ERROR, constants.GLYPH_LETTER_E, constants.DISPLAY_ERROR),
}
FULLWIDTH_ADVANCE = constants.UNITS_PER_EM


@dataclass(frozen=True)
class GlyphSpec:
    """Description of one glyph in the font."""

    name: str
    display: str
    component: object  # None = raw outline, "" = empty glyph, str or tuple = referenced glyph(s)
    advance: int = constants.ADVANCE_WIDTH
    is_result: bool = False


def digit_name(value):
    """Return the raw glyph name of a digit.

    Args:
        value: integer 0..9.
    """
    try:
        return constants.DIGIT_NAMES[value]
    except Exception as error:
        raise RuntimeError(f"digit_name({value}) failed: {error}") from error


def family(prefix, values=DIGIT_VALUES, suffix=""):
    """Return glyph names ``{prefix}{value}{suffix}`` for every value.

    Args:
        prefix: glyph name prefix.
        values: iterable of values.
        suffix: glyph name suffix.
    """
    try:
        return [f"{prefix}{value}{suffix}" for value in values]
    except Exception as error:
        raise RuntimeError(f"family({prefix}) failed: {error}") from error


def positioned(prefix, position):
    """Return the 10 glyph names ``{prefix}{value}_{position}`` (one per digit value).

    Args:
        prefix: glyph name prefix (aT, aF, bT, baF, bsF).
        position: digit position counted from the right, 1-based.
    """
    try:
        return [f"{prefix}{value}_{position}" for value in DIGIT_VALUES]
    except Exception as error:
        raise RuntimeError(f"positioned({prefix}, {position}) failed: {error}") from error


def all_positioned(prefix, max_digits):
    """Return ``{prefix}{value}_{position}`` for all positions 1..N, ordered position-major.

    Args:
        prefix: glyph name prefix.
        max_digits: N.
    """
    try:
        return [name for position in range(1, max_digits + 1) for name in positioned(prefix, position)]
    except Exception as error:
        raise RuntimeError(f"all_positioned({prefix}) failed: {error}") from error


def repeated_family(prefix, max_digits):
    """Return ``{prefix}0..9`` repeated N times (output side of a position-erasing class map).

    Args:
        prefix: glyph name prefix of the 10-glyph target family ('' for raw digits).
        max_digits: N.
    """
    try:
        one_round = list(constants.DIGIT_NAMES) if prefix == "" else family(prefix)
        return one_round * max_digits
    except Exception as error:
        raise RuntimeError(f"repeated_family({prefix}) failed: {error}") from error


def operator_tag(raw_glyph):
    """Return the TAG-pass state glyph name of an operator glyph.

    Args:
        raw_glyph: raw operator glyph name.
    """
    try:
        return f"opT_{raw_glyph}"
    except Exception as error:
        raise RuntimeError(f"operator_tag({raw_glyph}) failed: {error}") from error


def operator_confirmed(raw_glyph):
    """Return the CONFIRM-pass state glyph name of an operator glyph.

    Args:
        raw_glyph: raw operator glyph name.
    """
    try:
        return f"opV_{raw_glyph}"
    except Exception as error:
        raise RuntimeError(f"operator_confirmed({raw_glyph}) failed: {error}") from error


def signed_value_name(value):
    """Return the name fragment for a signed digit difference -9..9 (n9..n1, 0, p1..p9).

    Args:
        value: integer -9..9.
    """
    try:
        if value < 0:
            return f"n{-value}"
        if value > 0:
            return f"p{value}"
        return "0"
    except Exception as error:
        raise RuntimeError(f"signed_value_name({value}) failed: {error}") from error


def difference_glyph(value):
    """Return the SUB column-difference glyph name ``sd{signed}``.

    Args:
        value: a_k - b_k, integer -9..9.
    """
    try:
        return f"sd{signed_value_name(value)}"
    except Exception as error:
        raise RuntimeError(f"difference_glyph({value}) failed: {error}") from error


def signed_difference_glyph(value, sign):
    """Return the SUB signed-difference glyph ``sg{signed}{P|M}``.

    Args:
        value: a_k - b_k, integer -9..9.
        sign: SIGN_POSITIVE (A > B) or SIGN_NEGATIVE (A < B).
    """
    try:
        return f"sg{signed_value_name(value)}{sign}"
    except Exception as error:
        raise RuntimeError(f"signed_difference_glyph({value}, {sign}) failed: {error}") from error


def quotient_glyph(divisor, remainder, digit):
    """Return the DIV quotient state glyph ``q{d}_{r}_{v}``.

    Args:
        divisor: 1..9.
        remainder: running remainder after this digit, 0..divisor-1.
        digit: quotient digit 0..9.
    """
    try:
        return f"q{divisor}_{remainder}_{digit}"
    except Exception as error:
        raise RuntimeError(f"quotient_glyph failed: {error}") from error


def signed_range():
    """Return the integers -9..9 in ascending order."""
    try:
        return range(-(constants.RADIX - 1), constants.RADIX)
    except Exception as error:
        raise RuntimeError(f"signed_range failed: {error}") from error


def build_inventory(max_digits):
    """Return the ordered list of GlyphSpec for a font with N = max_digits.

    Args:
        max_digits: maximum digits per operand (N).
    """
    try:
        inventory = []
        seen_names = set()

        def add(name, display, component, advance=constants.ADVANCE_WIDTH, is_result=False):
            """Append one GlyphSpec, refusing duplicate names."""
            try:
                if name in seen_names:
                    raise ValueError(f"duplicate glyph {name}")
                seen_names.add(name)
                inventory.append(GlyphSpec(name, display, component, advance, is_result))
            except Exception as inner_error:
                raise RuntimeError(f"add({name}) failed: {inner_error}") from inner_error

        def add_digit_state(name, value, is_result=False):
            """Append a state glyph that looks like digit ``value``."""
            try:
                add(name, str(value), digit_name(value), is_result=is_result)
            except Exception as inner_error:
                raise RuntimeError(f"add_digit_state({name}) failed: {inner_error}") from inner_error

        def add_hidden_state(name):
            """Append an intermediate state glyph: empty, zero advance, never in a final result."""
            try:
                add(name, constants.DISPLAY_UNFINISHED, "", advance=constants.ZERO_WIDTH)
            except Exception as inner_error:
                raise RuntimeError(f"add_hidden_state({name}) failed: {inner_error}") from inner_error

        # Raw, cmap-mapped glyphs and the ghost layer.
        add(constants.NOTDEF, constants.DISPLAY_EMPTY, None)
        for value in DIGIT_VALUES:
            add(digit_name(value), str(value), None)
        for raw_name, character in constants.RAW_GLYPH_CHARS.items():
            add(raw_name, character, None)
        for text_name, character in constants.TEXT_GLYPH_CHARS.items():
            text_advance = FULLWIDTH_ADVANCE if text_name in constants.FULLWIDTH_DIGIT_NAMES else constants.ADVANCE_WIDTH
            add(text_name, character, None, advance=text_advance)
        add(constants.GLYPH_COMBINING_MARK, constants.DISPLAY_EMPTY, None, advance=constants.ZERO_WIDTH)
        add(constants.GLYPH_GHOST, constants.DISPLAY_EMPTY, None)
        add(GLYPH_UNDERBAR, constants.DISPLAY_EMPTY, None)

        # Front end: TAG-pass and transient CONFIRM-pass glyphs.
        for value in DIGIT_VALUES:
            for position in range(1, max_digits + 1):
                for prefix in ("aT", "aF", "bT", "baF", "bsF"):
                    add_digit_state(f"{prefix}{value}_{position}", value)
            for prefix in ("aO", "bO", "dT"):
                add_digit_state(f"{prefix}{value}", value)
        for raw_glyph in constants.ALL_OPERATOR_GLYPHS:
            add(operator_tag(raw_glyph), constants.RAW_GLYPH_CHARS[raw_glyph], raw_glyph)
        for eq_name in (GLYPH_EQ_TAG_ADDSUB, GLYPH_EQ_TAG_MUL, GLYPH_EQ_TAG_DIV):
            add(eq_name, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)

        def add_operator_confirmed(operator_key):
            """Append the confirmed operator glyphs of one operator family."""
            try:
                for raw_glyph in constants.OPERATOR_GLYPHS[operator_key]:
                    add(operator_confirmed(raw_glyph), constants.RAW_GLYPH_CHARS[raw_glyph], raw_glyph)
            except Exception as inner_error:
                raise RuntimeError(f"add_operator_confirmed({operator_key}) failed: {inner_error}") from inner_error

        # Layout block. Glyph IDs are ordered so that every @LAYOUT_* wildcard class of the long
        # fixed-distance reads is one or two contiguous ID ranges. Coverage tables then compile
        # to a few 6-byte ranges instead of ~55-entry glyph lists, which keeps the HarfBuzz
        # sanitizer byte budget (decision D21) far away: the long rules reference these
        # coverages about 2,000 times. Order:
        #   [add only] [padB pad aV*] [sub only] [mul only] [dV*] [div only]
        add_operator_confirmed(constants.OPERATOR_ADD)
        for value in DIGIT_VALUES:
            add_digit_state(f"baV{value}", value)
        add(GLYPH_EQ_ADD, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_hidden_state(GLYPH_SLOT[constants.OPERATOR_ADD])
        for value in DIGIT_VALUES:
            add_hidden_state(f"sa{value}")
        for total in range(MAX_ADD_SUM + 1):
            add_hidden_state(f"s{total}")
        add(GLYPH_PAD_B, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
        add(GLYPH_PAD_A, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
        for value in DIGIT_VALUES:
            add_digit_state(f"aV{value}", value)
        add_operator_confirmed(constants.OPERATOR_SUB)
        for value in DIGIT_VALUES:
            add_digit_state(f"bsV{value}", value)
        add(GLYPH_EQ_SUB, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_hidden_state(GLYPH_SLOT[constants.OPERATOR_SUB])
        for value in DIGIT_VALUES:
            add_hidden_state(f"ta{value}")
        for difference in signed_range():
            add_hidden_state(difference_glyph(difference))
        add_operator_confirmed(constants.OPERATOR_MUL)
        for value in DIGIT_VALUES:
            add(f"eqM{value}", constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_hidden_state(GLYPH_SLOT[constants.OPERATOR_MUL])
        for value in DIGIT_VALUES:
            add_hidden_state(f"ma{value}")
        for value in DIGIT_VALUES:
            add_digit_state(f"dV{value}", value)
        add_operator_confirmed(constants.OPERATOR_DIV)
        for value in NONZERO_DIGITS:
            add(f"eqD{value}", constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_hidden_state(GLYPH_SLOT[constants.OPERATOR_DIV])
        for value in DIGIT_VALUES:
            add_hidden_state(f"da{value}")
        add("eqD0", constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add(GLYPH_BLANK, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)

        # Addition results.
        for value in DIGIT_VALUES:
            for carry in range(2):
                add_hidden_state(f"ra{value}_{carry}")

        # Subtraction sign states and results.
        add_hidden_state(GLYPH_SIGN_UNDECIDED)
        for sign in SIGNS:
            for difference in signed_range():
                add_hidden_state(signed_difference_glyph(difference, sign))
        for value in DIGIT_VALUES:
            for borrow in range(2):
                add_hidden_state(f"rs{value}_{borrow}")
                add_hidden_state(f"rn{value}_{borrow}")

        # Multiplication by one digit: broadcast states and results.
        for value in DIGIT_VALUES:
            for multiplier in DIGIT_VALUES:
                add_hidden_state(f"sm{value}_{multiplier}")
        for value in DIGIT_VALUES:
            for carry in range(MAX_MUL_CARRY + 1):
                add_hidden_state(f"rm{value}_{carry}")

        # Division by one digit: quotient states and result decorations.
        for divisor in NONZERO_DIGITS:
            for remainder in range(divisor):
                for digit in DIGIT_VALUES:
                    add_hidden_state(quotient_glyph(divisor, remainder, digit))

        # Back end: hidden final result (contiguous IDs next to each other so that the REVEAL
        # wildcard class is one range), the sealed '=', and the visible underlined result.
        for hidden_name in HIDDEN_TO_VISIBLE:
            add_hidden_state(hidden_name)
        add(GLYPH_EQ_DONE, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        for hidden_name, (visible_name, raw_glyph, display_text) in HIDDEN_TO_VISIBLE.items():
            add(visible_name, display_text, (raw_glyph, GLYPH_UNDERBAR), is_result=True)
        return inventory
    except Exception as error:
        raise RuntimeError(f"build_inventory(N={max_digits}) failed: {error}") from error


def result_layer_glyph(spec):
    """Return the raw glyph drawn in currentColor on top of the ghost for a result glyph.

    Args:
        spec: GlyphSpec with is_result True.
    """
    try:
        return spec.component[0] if isinstance(spec.component, tuple) else spec.component
    except Exception as error:
        raise RuntimeError(f"result_layer_glyph({spec.name}) failed: {error}") from error
