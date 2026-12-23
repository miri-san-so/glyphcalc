"""Glyph naming scheme and inventory for the GlyphCalc fixed-frame engine (v2, decision D36), with the
multi-digit multiplication grid (decision D43, research/v2-multiply.md).

Every glyph is described by a GlyphSpec:
  * ``component``: the raw glyph whose outline it re-uses (TrueType composite), a tuple of glyph
    names for a multi-component composite, None for a raw outline glyph, or ``""`` for an
    empty glyph;
  * ``display``: the text it represents (used by the test harness to decode shaped output);
  * ``advance``: 600 (monospace), 1000 for full-width digits, 0 for every invisible glyph
    (research/03 rule 4.1.5: internal and blank glyphs have zero advance);
  * ``is_result``: True for the visible result glyphs (underlined; COLR ghost-8 in the LCD build).

State glyph families (N = max digits per operand), see gsub_program.py for how they flow:

  front end   aT{v}_{p} aO{v} aF{v}_{p}                  A digits of x and / (tagged, overflow, first)
              aP{v}                                       A digits of + and - (tagged, no position)
              aV{v}                                       A digit confirmed (every operator)
              bT{v}                                       B digits of + and - (tagged, no position)
              baV{v} / bsV{v}                             B digits confirmed for + / for - (GDEF
                                                          LIGATURE class: FETCH_A skips them)
              dT{v} dV{v}                                 one-digit right operand of x and /
              opT_{raw} opV_{raw}                         operator tagged / confirmed (per typed glyph)
              eqAT eqDT, eqA eqS eqX eqD{d}              '=' tagged / confirmed (op and digit known);
                                                          eqAT also tags '=' of x (B of any length)
              pad bq                                      zero-width padding (x, /), blanked result digit
              slotA slotS slotD                           empty result rods, typed by operator
              stopA stopS                                 the top rod of + / - (column W+1)
  add         bA{v} bAx                                   rod holding b_k (FETCH_B) / B exhausted
              s{t} sx{v}                                  column sum a_k+b_k (FETCH_A) / A exhausted
              ra{v}_{c}                                   result digit + carry out (RIPPLE)
              ovfA                                        top rod saw a digit: an operand is too long
  sub         bS{v} bSx, sd{n9..p9} dx{v}                 as for add; dx{v}: A exhausted, value -v
              sgU sg{n9..p9}{P|M}                         signed column difference (LOCAL)
              rs{v}_{b} rn{v}_{b}                         result (positive / negative) + borrow out
              ovfS
  overflow    dead                                        every rod of a too-long + / - expression
  mul (grid)  bx{K}{v}                                    confirmed B digit of x = row head of row kind
                                                          K in L M T U (GDEF LIGATURE: the grid views
                                                          skip it)
              xb{Lb Lt U}{b} / xb{Mb Mt T}{b}             blank cells (b baked in by PAD); the second
                                                          group is GDEF MARK (hidden from FILL_A0)
              xf{R Q P}_{a}_{b}                           filled cell: body / tail / top-row (FILL_A*)
              xs{R Q P}_{low}_{high}                      carry-save pair (CSA); xsR* is GDEF MARK
              xc_{d}_{c}_{h}                              top-row digit, carry out, own high (CARRY)
              eqX topX rodX ovfX xr{v}                    '=', overflow rod, product rods (READ)
  div         da{v} q{d}_{r}_{v}                          copied A, quotient digit + running remainder
  back end    h{v} hMinus hRem hErr                       final hidden result (after ZEROS)
              eqDone                                      '=' of a finished expression (SEAL)
              hs{v} hsMinus hsRem hsErr                   sealed hidden result (SEAL)
              res{v} resMinus resRem resErr               visible, underlined result (SEAL writes
                                                          the last one, REVEAL the rest)

Every computed glyph stays invisible (empty, zero advance) until SEAL, the last forward lookup,
has sealed the whole result of an expression from its '=' to its last glyph; only then does the
last glyph become visible, and REVEAL (Type 8) uncovers the sealed glyphs from right to left
(decision D33, fail-closed; D36 made both lookups O(1) per glyph).
"""

from dataclasses import dataclass

import bead_glyphs
import constants
import div_constants

DIGIT_VALUES = range(constants.RADIX)
NONZERO_DIGITS = range(1, constants.RADIX)
MAX_ADD_SUM = 18
SIGN_POSITIVE = "P"
SIGN_NEGATIVE = "M"
SIGNS = (SIGN_POSITIVE, SIGN_NEGATIVE)

GLYPH_PAD_A = "pad"
GLYPH_BLANK = "bq"
GLYPH_DEAD = "dead"
GLYPH_SLOT = {
    constants.OPERATOR_ADD: "slotA",
    constants.OPERATOR_SUB: "slotS",
    constants.OPERATOR_DIV: "slotD",
}
# The top rod of + / - (column W+1): it holds the final carry or the sign, and it is the rod that
# detects a too-long operand (it can only read a digit when an operand has more than W digits).
GLYPH_STOP = {
    constants.OPERATOR_ADD: "stopA",
    constants.OPERATOR_SUB: "stopS",
}
GLYPH_OVERFLOW = {
    constants.OPERATOR_ADD: "ovfA",
    constants.OPERATOR_SUB: "ovfS",
}
# FETCH_B: a rod of + / - that read its B digit ("bA{v}"), or found B exhausted ("bAx").
FETCHED_B_PREFIX = {
    constants.OPERATOR_ADD: "bA",
    constants.OPERATOR_SUB: "bS",
}
EXHAUSTED_SUFFIX = "x"
# FETCH_A: the rod found A exhausted; it keeps the B digit (+: sum = b; -: difference = -b).
A_EXHAUSTED_PREFIX = {
    constants.OPERATOR_ADD: "sx",
    constants.OPERATOR_SUB: "dx",
}
# FETCH_A: the rod found BOTH operands exhausted (D38). RIPPLE blanks it directly (Type 8, no
# nested call), so the per-rod forward passes only ever touch the columns that hold digits.
BOTH_EXHAUSTED = {
    constants.OPERATOR_ADD: "sxx",
    constants.OPERATOR_SUB: "dxx",
}
GLYPH_EQ_TAG_ADDSUB = "eqAT"
GLYPH_EQ_TAG_DIV = "eqDT"
GLYPH_EQ_ADD = "eqA"
GLYPH_EQ_SUB = "eqS"
GLYPH_SIGN_UNDECIDED = "sgU"
GLYPH_EQ_DONE = "eqDone"
GLYPH_UNDERBAR = "underbar"
HIDDEN_PREFIX = "h"
SEALED_PREFIX = "hs"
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
    # v3 division: an empty, zero-width result glyph (a leading zero of the remainder after 'r'),
    # sealed and revealed like a digit so the REVEAL chain never has to cross a blank.
    div_constants.HIDDEN_NULL: (div_constants.VISIBLE_NULL, "", constants.DISPLAY_EMPTY),
}
# hidden final glyph -> its sealed form (SEAL), still empty and zero-width
HIDDEN_TO_SEALED = {
    hidden_name: SEALED_PREFIX + hidden_name[len(HIDDEN_PREFIX):] for hidden_name in HIDDEN_TO_VISIBLE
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


def b_confirmed(row_kind, value):
    """Return the confirmed B digit of x that heads a grid row of kind ``row_kind``.

    Args:
        row_kind: ROW_LOW, ROW_MIDDLE, ROW_TOP or ROW_SINGLE.
        value: digit 0..9.
    """
    try:
        return f"{constants.MUL_PREFIX_B_CONFIRMED}{row_kind}{value}"
    except Exception as error:
        raise RuntimeError(f"b_confirmed({row_kind}, {value}) failed: {error}") from error


def blank_cell(blank_kind, b_value):
    """Return the blank grid cell inserted by PAD (the multiplier digit b is baked in).

    Args:
        blank_kind: one of constants.MUL_BLANKS_READING_A + BLANKS_READING_ROW.
        b_value: multiplier digit 0..9 of the row.
    """
    try:
        return f"{constants.MUL_PREFIX_BLANK}{blank_kind}{b_value}"
    except Exception as error:
        raise RuntimeError(f"blank_cell({blank_kind}, {b_value}) failed: {error}") from error


def filled_cell(cell_kind, a_value, b_value):
    """Return the grid cell that knows a_{k'} and b_j (FILL_A0 / FILL_A output).

    Args:
        cell_kind: CELL_BODY, CELL_TAIL or CELL_TOP.
        a_value: digit of A for this cell (0 above A).
        b_value: multiplier digit of the row.
    """
    try:
        return f"{constants.MUL_PREFIX_FILLED}{cell_kind}_{a_value}_{b_value}"
    except Exception as error:
        raise RuntimeError(f"filled_cell({cell_kind}, {a_value}, {b_value}) failed: {error}") from error


def sum_cell(cell_kind, low, high):
    """Return the carry-save grid cell (CSA output): low digit and high digit of its column sum.

    Args:
        cell_kind: CELL_BODY, CELL_TAIL or CELL_TOP.
        low: column sum mod 10.
        high: column sum div 10.
    """
    try:
        return f"{constants.MUL_PREFIX_SUM}{cell_kind}_{low}_{high}"
    except Exception as error:
        raise RuntimeError(f"sum_cell({cell_kind}, {low}, {high}) failed: {error}") from error


def carried_cell(digit, carry, high):
    """Return the top-row cell after CARRY: final digit, carry out, and its own high digit.

    Args:
        digit: final product digit of the column.
        carry: carry out of the resolution (0 or 1).
        high: the cell's own carry-save high digit (added to the next column).
    """
    try:
        return f"{constants.MUL_PREFIX_CARRIED}_{digit}_{carry}_{high}"
    except Exception as error:
        raise RuntimeError(f"carried_cell({digit}, {carry}, {high}) failed: {error}") from error


def rod_digit(value):
    """Return the product rod glyph holding digit ``value`` (READ output).

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.MUL_PREFIX_ROD_DIGIT}{value}"
    except Exception as error:
        raise RuntimeError(f"rod_digit({value}) failed: {error}") from error


def head_states(head_kind):
    """Return the (partial quotient, sign) pairs a row head of kind 1..4 can hold.

    Args:
        head_kind: "1".."4".
    """
    try:
        partials = [div_constants.TRIAL_WEIGHTS[0]]
        for weight in div_constants.TRIAL_WEIGHTS[1:int(head_kind)]:
            partials = sorted({partial + delta for partial in partials for delta in (weight, -weight)})
        return [(partial, sign) for partial in partials for sign in (0, 1)]
    except Exception as error:
        raise RuntimeError(f"head_states({head_kind}) failed: {error}") from error


def head_glyph(head_kind, partial, sign):
    """Return the name of a computed row head.

    Args:
        head_kind: "1".."4".
        partial: partial quotient after this row.
        sign: 1 if this row's result is negative.
    """
    try:
        return f"{div_constants.PREFIX_HEAD}{head_kind}_{partial}_{sign}"
    except Exception as error:
        raise RuntimeError(f"head_glyph failed: {error}") from error


def op_carry_tags(final_row=False):
    """Return every (op, carry) tag of a CASCADE output (19 combinations; 3 in the final row).

    Args:
        final_row: True for the final row (only add or idle, carry 0..1).
    """
    try:
        if final_row:
            return [(div_constants.OP_ADD, 0), (div_constants.OP_ADD, 1), (div_constants.OP_IDLE, 0)]
        tags = [(div_constants.OP_SUB, carry) for carry in div_constants.CARRY_RANGE if carry <= 0]
        tags += [(div_constants.OP_ADD, carry) for carry in div_constants.CARRY_RANGE if carry >= 0]
        tags.append((div_constants.OP_IDLE, 0))
        return tags
    except Exception as error:
        raise RuntimeError(f"op_carry_tags failed: {error}") from error


def out_glyph(digit, operation, carry, final_row=False):
    """Return the CASCADE output glyph name of a cell.

    Args:
        digit: the cell's result digit.
        operation: OP_SUB / OP_ADD / OP_IDLE of its row.
        carry: signed carry out (-8..8), written 'm3' for -3.
        final_row: True for the final row (base glyph family).
    """
    try:
        prefix = div_constants.PREFIX_FINAL_OUT if final_row else div_constants.PREFIX_OUT
        carry_text = f"m{-carry}" if carry < 0 else str(carry)
        return f"{prefix}{digit}_{operation}{carry_text}"
    except Exception as error:
        raise RuntimeError(f"out_glyph failed: {error}") from error


def build_inventory(max_digits, div_digits=div_constants.DEFAULT_DIV_DIGITS):
    """Return the ordered list of GlyphSpec for a font with N = max_digits.

    Args:
        max_digits: maximum digits per operand (N).
        div_digits: K, maximum digits of the divisor B (v3 division grid).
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
                for prefix in ("aT", "aF"):
                    add_digit_state(f"{prefix}{value}_{position}", value)
            for prefix in ("aO", "aP", "bT"):
                add_digit_state(f"{prefix}{value}", value)
            for position in range(1, div_digits + 1):
                add_digit_state(f"{div_constants.PREFIX_B_TAG}{value}_{position}", value)
                add_digit_state(f"{div_constants.PREFIX_B_FIRST}{value}_{position}", value)
        for position in range(1, div_digits + 1):
            add_digit_state(f"{div_constants.PREFIX_B_FIRST_ZERO}{position}", 0)
        for raw_glyph in constants.ALL_OPERATOR_GLYPHS:
            add(operator_tag(raw_glyph), constants.RAW_GLYPH_CHARS[raw_glyph], raw_glyph)
        for eq_name in (GLYPH_EQ_TAG_ADDSUB, GLYPH_EQ_TAG_DIV):
            add(eq_name, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)

        def add_grid_cell(name):
            """Append a grid cell glyph: empty, zero advance, and part of every finished x expression
            (the grid stays in the buffer, hidden), so it displays as nothing, like the padding."""
            try:
                add(name, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
            except Exception as inner_error:
                raise RuntimeError(f"add_grid_cell({name}) failed: {inner_error}") from inner_error

        def add_operator_confirmed(operator_key):
            """Append the confirmed operator glyphs of one operator family."""
            try:
                for raw_glyph in constants.OPERATOR_GLYPHS[operator_key]:
                    add(operator_confirmed(raw_glyph), constants.RAW_GLYPH_CHARS[raw_glyph], raw_glyph)
            except Exception as inner_error:
                raise RuntimeError(f"add_operator_confirmed({operator_key}) failed: {inner_error}") from inner_error

        # Space-run state glyphs (D40): visible-width, empty outline (they look exactly like a space).
        for space_state in constants.SPACE_STATE_GLYPHS:
            add(space_state, constants.CHAR_SPACE, "")

        # Layout block. Glyph IDs are ordered so that every wildcard class of the long
        # fixed-distance reads is one or two contiguous ID ranges. Coverage tables then compile
        # to a few 6-byte ranges instead of long glyph lists, which keeps the HarfBuzz sanitizer
        # byte budget (decision D21, RT2) far away: the long rules reference these coverages
        # thousands of times. Order (D36):
        #   [baV* slotA stopA bA* bAx ovfA eqA opV_plus] [pad aV*]
        #   [opV_hyphen opV_minus eqS ovfS bSx bS* stopS slotS bsV*] [mul only] [dV*] [div only]
        # so that FETCH_B+ = baV0..eqA, FETCH_A+ = stopA..aV9, FETCH_A- = aV0..stopS and
        # FETCH_B- = eqS..bsV9 are single ranges, and LAYOUT_DIV stays two ranges.
        for value in DIGIT_VALUES:
            add_digit_state(f"baV{value}", value)
        add_hidden_state(GLYPH_SLOT[constants.OPERATOR_ADD])
        add_hidden_state(GLYPH_STOP[constants.OPERATOR_ADD])
        for value in DIGIT_VALUES:
            add_hidden_state(f"{FETCHED_B_PREFIX[constants.OPERATOR_ADD]}{value}")
        add_hidden_state(FETCHED_B_PREFIX[constants.OPERATOR_ADD] + EXHAUSTED_SUFFIX)
        add_hidden_state(GLYPH_OVERFLOW[constants.OPERATOR_ADD])
        add(GLYPH_EQ_ADD, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_operator_confirmed(constants.OPERATOR_ADD)
        add(GLYPH_PAD_A, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
        for value in DIGIT_VALUES:
            add_digit_state(f"aV{value}", value)
        add_operator_confirmed(constants.OPERATOR_SUB)
        add(GLYPH_EQ_SUB, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_hidden_state(GLYPH_OVERFLOW[constants.OPERATOR_SUB])
        add_hidden_state(FETCHED_B_PREFIX[constants.OPERATOR_SUB] + EXHAUSTED_SUFFIX)
        for value in DIGIT_VALUES:
            add_hidden_state(f"{FETCHED_B_PREFIX[constants.OPERATOR_SUB]}{value}")
        add_hidden_state(GLYPH_STOP[constants.OPERATOR_SUB])
        add_hidden_state(GLYPH_SLOT[constants.OPERATOR_SUB])
        for value in DIGIT_VALUES:
            add_digit_state(f"bsV{value}", value)
        # Multiplication grid block (research/v2-multiply.md). Order keeps every grid wildcard one
        # contiguous range: FILL_A0 = opV_x .. xf*, FILL_A = xf* .. bx*, CSA = bx* .. xs*,
        # READ = xsQ* .. rodX.
        add_operator_confirmed(constants.OPERATOR_MUL)
        for blank_kind in constants.MUL_BLANKS_READING_A + constants.MUL_BLANKS_READING_ROW:
            for value in DIGIT_VALUES:
                add_grid_cell(blank_cell(blank_kind, value))
        for cell_kind in constants.MUL_CELL_KINDS:
            for a_value in DIGIT_VALUES:
                for b_value in DIGIT_VALUES:
                    add_grid_cell(filled_cell(cell_kind, a_value, b_value))
        for row_kind in constants.MUL_ROW_KINDS:
            for value in DIGIT_VALUES:
                add_digit_state(b_confirmed(row_kind, value), value)
        for cell_kind in constants.MUL_CELL_KINDS:
            for low in DIGIT_VALUES:
                for high in DIGIT_VALUES:
                    add_grid_cell(sum_cell(cell_kind, low, high))
        for digit in DIGIT_VALUES:
            for carry in range(2):
                for high in DIGIT_VALUES:
                    add_grid_cell(carried_cell(digit, carry, high))
        add(constants.GLYPH_EQ_MUL, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_hidden_state(constants.GLYPH_TOP_ROD_MUL)
        add_hidden_state(constants.GLYPH_ROD_MUL)
        add_hidden_state(constants.GLYPH_OVERFLOW_MUL)
        for value in DIGIT_VALUES:
            add_hidden_state(rod_digit(value))
        # v3 division grid block. Order keeps every grid wildcard one or two ID ranges:
        # COPY = [pad aV*] + [opV_div dslot*], FILL_B = hb..dvd (+ dpad..dVz), CASCADE = dvd..hd4,
        # QREAD = hd4..qrod, RREAD = vF..qr.
        add(div_constants.GLYPH_B_PAD, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
        for value in DIGIT_VALUES:
            add_digit_state(f"{div_constants.PREFIX_B_CONFIRMED}{value}", value)
        add_digit_state(div_constants.GLYPH_B_ZERO_SO_FAR, 0)
        add_operator_confirmed(constants.OPERATOR_DIV)
        for slot_index in range(1, max_digits + 1):
            add_hidden_state(f"{div_constants.PREFIX_SLOT}{slot_index}")
        for value in DIGIT_VALUES:
            add_hidden_state(f"{div_constants.PREFIX_COPIED}{value}")
            add_hidden_state(f"{div_constants.PREFIX_COPIED_LAST}{value}")
        for row_kind in div_constants.ROW_KINDS:
            add_grid_cell(f"{div_constants.PREFIX_BLANK}{row_kind}")
            add_grid_cell(f"{div_constants.PREFIX_BLANK_TOP}{row_kind}")
        for head_kind in div_constants.HEAD_KINDS:
            add_grid_cell(f"{div_constants.PREFIX_HEAD_BLANK}{head_kind}")
        for row_kind in div_constants.ROW_KINDS:
            for value in DIGIT_VALUES:
                add_grid_cell(f"{div_constants.PREFIX_FILLED}{row_kind}_{value}")
        for value in DIGIT_VALUES:
            add_grid_cell(f"{div_constants.PREFIX_DIVIDEND}{value}")
        for digit in DIGIT_VALUES:
            for operation, carry in op_carry_tags():
                add_grid_cell(out_glyph(digit, operation, carry))
        for head_kind in div_constants.HEAD_KINDS[:-1]:
            for partial, sign in head_states(head_kind):
                add_grid_cell(head_glyph(head_kind, partial, sign))
        for digit in DIGIT_VALUES:
            for operation, carry in op_carry_tags(final_row=True):
                add_grid_cell(out_glyph(digit, operation, carry, final_row=True))
        for partial, sign in head_states(div_constants.HEAD_KINDS[-1]):
            add_grid_cell(head_glyph(div_constants.HEAD_KINDS[-1], partial, sign))
        add_grid_cell(div_constants.GLYPH_NULL)
        add(div_constants.GLYPH_EQ_DIV, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        for position in range(max_digits, 0, -1):
            add_hidden_state(f"{div_constants.PREFIX_QUOTIENT_ROD}{position}")
        for value in DIGIT_VALUES:
            add_hidden_state(f"{div_constants.PREFIX_QUOTIENT_DIGIT}{value}")
        add_hidden_state(div_constants.GLYPH_REMAINDER_TOP)
        add_hidden_state(div_constants.GLYPH_REMAINDER_ROD)
        for value in DIGIT_VALUES:
            for flag in (div_constants.FLAG_NONZERO, div_constants.FLAG_ZERO):
                add_hidden_state(f"{div_constants.PREFIX_REMAINDER_DIGIT}{value}{flag}")
        add(div_constants.GLYPH_EQ_DIV_ZERO, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add(GLYPH_BLANK, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)

        # Addition: column sums (FETCH_A), then results.
        for total in range(MAX_ADD_SUM + 1):
            add_hidden_state(f"s{total}")
        for value in DIGIT_VALUES:
            add_hidden_state(f"{A_EXHAUSTED_PREFIX[constants.OPERATOR_ADD]}{value}")
        add_hidden_state(BOTH_EXHAUSTED[constants.OPERATOR_ADD])
        for value in DIGIT_VALUES:
            for carry in range(2):
                add_hidden_state(f"ra{value}_{carry}")

        # Subtraction column differences (FETCH_A).
        for difference in signed_range():
            add_hidden_state(difference_glyph(difference))
        for value in DIGIT_VALUES:
            add_hidden_state(f"{A_EXHAUSTED_PREFIX[constants.OPERATOR_SUB]}{value}")
        add_hidden_state(BOTH_EXHAUSTED[constants.OPERATOR_SUB])

        # Subtraction sign states and results.
        add_hidden_state(GLYPH_SIGN_UNDECIDED)
        for sign in SIGNS:
            for difference in signed_range():
                add_hidden_state(signed_difference_glyph(difference, sign))
        for value in DIGIT_VALUES:
            for borrow in range(2):
                add_hidden_state(f"rs{value}_{borrow}")
                add_hidden_state(f"rn{value}_{borrow}")


        # Back end: hidden final result (contiguous IDs next to each other so that the REVEAL
        # wildcard class is one range), the sealed '=', and the visible underlined result.
        for hidden_name in HIDDEN_TO_VISIBLE:
            add_hidden_state(hidden_name)
        for sealed_name in HIDDEN_TO_SEALED.values():
            add_hidden_state(sealed_name)
        add(GLYPH_DEAD, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
        add(GLYPH_EQ_DONE, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        for hidden_name, (visible_name, raw_glyph, display_text) in HIDDEN_TO_VISIBLE.items():
            if hidden_name == div_constants.HIDDEN_NULL:
                add(visible_name, display_text, "", advance=constants.ZERO_WIDTH, is_result=True)
                continue
            add(visible_name, display_text, (raw_glyph, GLYPH_UNDERBAR), is_result=True)
        # ss01 soroban rods (D39): raw outlines from bead_glyphs, shown in place of result digits.
        for value in DIGIT_VALUES:
            add(bead_glyphs.bead_glyph_name(value), str(value), None, is_result=True)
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
