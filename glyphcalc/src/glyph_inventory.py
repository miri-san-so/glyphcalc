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
              aV{v}                                       A digit of x and / confirmed
              dT{v} dV{v}                                 one-digit right operand of /
              opT_{raw} opV_{raw}                         x / operator tagged / confirmed (per typed glyph)
              eqAT eqDT, eqX eqD{d}                       '=' tagged / confirmed; eqAT tags the '=' of
                                                          + - chains and of x (B position-free)
              pad bq                                      zero-width padding (x, /); blank rod or blanked
                                                          result digit (GDEF LIGATURE: SEAL skips it)
              slotD                                       empty result slot of /
  + - chain   xT{t}_{v} xI{t}_{v} ptT{t}                  TAG: digit of operand t (t = 1 is the LAST
  (D-SYNTAX, D-CHAIN)                                              operand, also B of x), integer digit left of
                                                          its point, its point (only with 1..F digits)
              oT{t}_{raw} sgT_{raw}                       TAG: operator with operand t on its right,
                                                          leading sign of the first operand
              cd{t}{s}_{v} cp{t}{s}                       CONFIRM: digit / point of operand t; s is the
                                                          term sign (P plus, N minus, H ASCII hyphen)
              oV{t}_{raw} sgV_{raw} eqC                   CONFIRM: operator, leading sign, '='
              pad{t} vpt{t}                               PAD_OPERANDS: fraction padding / virtual point
              sgnSlot stopC slotC                         PAD: sign slot, top rod, value rods
              rv{a}_{L|X} nrX stopX ovfC ptrL ptrX        FETCH_t: column sum a (-9M..9M) live / exhausted
                                                          in this pass, never-real rod, top rod, overflow,
                                                          point rod
              dH{v} ptH padH                              operand glyph already read (GDEF LIGATURE:
                                                          later FETCH passes skip it; dH shows its digit)
              ne{e}_{c} ptc{c}                            NORMALIZE: signed digit e and carry c
              sgU sg{n9..p9}{P|M} pU pP pM                LOCAL: sign of the result (first non-zero digit)
              rs{v}_{b} rn{v}_{b} rnz pR{U|P|M}{b}        RIPPLE: magnitude digit + borrow out
  tiers       ovf1 topL topLX vL nrXL rvL{a}_{L|X}        v3 prototype (--tier1-digits, research/v3-tiers-v2.md):
                                                          short top rod saw a digit, long top rod, long
                                                          slot, long rod family
              hd{t}{P|N}_{v} hpt{t} hpad{t}               operand t hidden by the short tier (GDEF
                                                          LIGATURE; UNHIDE restores it)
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
  back end    h{v} hMinus hPoint hRem hErr                final hidden result (after ZEROS); hRem only
                                                          under ss02 (the remainder form, D55)
              hDivPt{r} hBar{v}                           division point carrying the remainder r and
                                                          barred repetend digit (REM_INSERT, D55)
              hRemForm{r}                                 ss02 (D55): REMFORM_JOIN's hidden ligature of
                                                          the point and fraction, split into hRem h{r}
              eqDone                                      '=' of a finished expression (SEAL)
              hs{v} hsMinus hsPoint hsRem hsErr           sealed result not yet revealed (SEAL): a solid
              hsDivPt{r} hsBar{v}                         block with the underbar, digit width (D50)
              res{v} resMinus resPoint resRem resErr      visible, underlined result (SEAL writes
              resDivPt{r} resBar{v}                       the last one, REVEAL the rest); resBar draws
                                                          the digit with a bar over it (D55)

Every computed glyph stays invisible (empty, zero advance) until SEAL, the last forward lookup,
has sealed the whole result of an expression from its '=' to its last glyph; only then does the
last glyph become visible, and REVEAL (Type 8) uncovers the sealed glyphs from right to left
(decision D33, fail-closed; D36 made both lookups O(1) per glyph). The sealed glyphs are the one
exception to "invisible" (D50): each draws a solid block at digit width, because from HarfBuzz 15.2
an abort can stop REVEAL part-way, and the unrevealed part must then show as blocks, not vanish and
leave a truncated number. REVEAL turns every block into its digit (or back into the hidden glyph when
SEAL was cut inside that expression), so a finished shaping never shows one.
"""

import dataclasses
from dataclasses import dataclass

import bead_glyphs
import constants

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
    constants.OPERATOR_DIV: "slotD",
}
GLYPH_EQ_TAG_ADDSUB = "eqAT"
GLYPH_EQ_TAG_DIV = "eqDT"
GLYPH_SIGN_UNDECIDED = "sgU"

# + - chains (decisions D-SYNTAX grammar, D-CHAIN mechanism; research/v2-syntax.md). Term signs of a
# confirmed digit: P plus (or first operand), N minus (U+2212 operator or a leading sign), H minus
# typed as an ASCII hyphen (the hyphen guard needs to tell it apart: `2024-12-23=`).
TERM_PLUS = "P"
TERM_MINUS = "N"
TERM_HYPHEN = "H"
TERM_SIGNS = (TERM_PLUS, TERM_MINUS, TERM_HYPHEN)
TERM_SIGN_VALUE = {TERM_PLUS: 1, TERM_MINUS: -1, TERM_HYPHEN: -1}
OPERATOR_TERM_SIGN = {constants.GLYPH_PLUS: TERM_PLUS, constants.GLYPH_HYPHEN: TERM_HYPHEN,
                      constants.GLYPH_MINUS: TERM_MINUS}
FLAG_LIVE = "L"
FLAG_EXHAUSTED = "X"
ROD_FLAGS = (FLAG_LIVE, FLAG_EXHAUSTED)
POINT_UNDECIDED = "U"
POINT_SIGNS = (POINT_UNDECIDED, SIGN_POSITIVE, SIGN_NEGATIVE)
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
GLYPH_NEGATIVE_ZERO = "rnz"
# Tiered rods (v3 item 2.7 prototype, research/v3-tiers-v2.md; only with --tier1-digits):
#   ovf1        the short top rod (column R1+1) read a digit: the expression needs the long tier
#   topL topLX  the long top rod (column R+1) and its exhausted state
#   vL nrXL     a long value slot and a long slot that no operand reached (exhausted)
#   rvL{a}_{L|X} long rod family (FETCH_1L..FETCH_ML), as rv{a}_{L|X}
#   hd{t}{s}_{v} hpt{t} hpad{t}  operand t hidden by the SHORT tier (GDEF ligature, signed, per
#               operand, so UNHIDE can restore cd{t}{s}_{v} / cp{t}P / pad{t}); same look as dH / ptH / padH
GLYPH_TIER1_OVERFLOW = "ovf1"
GLYPH_LONG_TOP = "topL"
GLYPH_LONG_TOP_EXHAUSTED = "topLX"
GLYPH_LONG_SLOT = "vL"
GLYPH_LONG_NEVER_EXHAUSTED = "nrXL"
# Term signs a hidden short-tier digit keeps: P, or N for both N and H (the hyphen guard is done).
TIER_HIDDEN_SIGNS = (TERM_PLUS, TERM_MINUS)
TIER_HIDDEN_SIGN_OF = {TERM_PLUS: TERM_PLUS, TERM_MINUS: TERM_MINUS, TERM_HYPHEN: TERM_MINUS}
HIDDEN_POINT = "hPoint"
VISIBLE_POINT = "resPoint"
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
# D55 (v2.1): exact decimal division. A division with a nonzero remainder r ends in a division point that
# carries r (h/hs/res + DivPt{r}: drawn as '.', r is for the ss02 remainder form) and the fraction digits
# of r/d; the repeating digits (repetend) use barred digit glyphs (h/hs/res + Bar{v}: the digit with a bar
# over it). Outline helper GLYPH_OVERBAR is the bar (zero advance, component only, never shaped).
GLYPH_OVERBAR = "overbar"
BARRED_INFIX = "Bar"
DIVISION_POINT_INFIX = "DivPt"
# ss02 (D55): REMFORM_JOIN's output, a hidden ligature of the division point and the fraction that
# REMFORM_SPLIT expands into hRem and the remainder digit (both before SEAL: invisible until sealed).
REMAINDER_FORM_PREFIX = "hRemForm"
DIVISION_DIVISORS = range(2, constants.RADIX)


def division_fraction(divisor, remainder):
    """Return the fraction digits of remainder / divisor in standard form: [(digit, barred), ...].

    Long division that remembers the remainder before every digit: the first remainder seen twice starts
    the repetend, so the pre-period is the shortest and the repetend the shortest one (1/6 = 0.16 with the
    6 barred, never 0.1 6 6 barred). A terminating fraction has no barred digit (7/8 = 0.875).

    Args:
        divisor: 2..9.
        remainder: 1..divisor-1.
    """
    try:
        digits, seen_at = [], {}
        current = remainder
        while current and current not in seen_at:
            seen_at[current] = len(digits)
            digits.append(constants.RADIX * current // divisor)
            current = constants.RADIX * current % divisor
        repetend_start = seen_at[current] if current else len(digits)
        return [(digit, index >= repetend_start) for index, digit in enumerate(digits)]
    except Exception as error:
        raise RuntimeError(f"division_fraction({divisor}, {remainder}) failed: {error}") from error


# (divisor, nonzero remainder) -> fraction digits; every pair a single-digit division can end with.
DIVISION_FRACTIONS = {(divisor, remainder): division_fraction(divisor, remainder)
                      for divisor in DIVISION_DIVISORS for remainder in range(1, divisor)}
# Digits that occur in some repetend (1..8): only they get barred glyphs.
REPETEND_DIGITS = tuple(sorted({digit for fraction in DIVISION_FRACTIONS.values()
                                for digit, barred in fraction if barred}))
DIVISION_REMAINDERS = tuple(sorted({remainder for _divisor, remainder in DIVISION_FRACTIONS}))


def barred_glyph(prefix, value):
    """Return the barred digit glyph of one state family (D55).

    Args:
        prefix: HIDDEN_PREFIX, SEALED_PREFIX or VISIBLE_PREFIX.
        value: a REPETEND_DIGITS digit.
    """
    try:
        return f"{prefix}{BARRED_INFIX}{value}"
    except Exception as error:
        raise RuntimeError(f"barred_glyph({prefix}, {value}) failed: {error}") from error


def division_point_glyph(prefix, remainder):
    """Return the division point glyph of one state family that carries the remainder (D55).

    Args:
        prefix: HIDDEN_PREFIX, SEALED_PREFIX or VISIBLE_PREFIX.
        remainder: a DIVISION_REMAINDERS value.
    """
    try:
        return f"{prefix}{DIVISION_POINT_INFIX}{remainder}"
    except Exception as error:
        raise RuntimeError(f"division_point_glyph({prefix}, {remainder}) failed: {error}") from error


def remainder_form_glyph(remainder):
    """Return the ss02 hidden remainder-form ligature of ``remainder`` (D55).

    Args:
        remainder: a DIVISION_REMAINDERS value.
    """
    try:
        return f"{REMAINDER_FORM_PREFIX}{remainder}"
    except Exception as error:
        raise RuntimeError(f"remainder_form_glyph({remainder}) failed: {error}") from error


def fraction_glyphs(prefix, divisor, remainder):
    """Return the glyph names (one state family) of the division point and fraction of remainder/divisor.

    Args:
        prefix: HIDDEN_PREFIX or VISIBLE_PREFIX.
        divisor: 2..9.
        remainder: 1..divisor-1.
    """
    try:
        return [division_point_glyph(prefix, remainder)] + [
            barred_glyph(prefix, digit) if barred else f"{prefix}{digit}"
            for digit, barred in DIVISION_FRACTIONS[(divisor, remainder)]]
    except Exception as error:
        raise RuntimeError(f"fraction_glyphs({prefix}, {divisor}, {remainder}) failed: {error}") from error


# hidden final glyph -> (visible glyph, raw glyph it shows, display text)
HIDDEN_TO_VISIBLE = {
    **{f"{HIDDEN_PREFIX}{value}": (f"{VISIBLE_PREFIX}{value}", constants.DIGIT_NAMES[value], str(value))
       for value in range(constants.RADIX)},
    HIDDEN_MINUS: (VISIBLE_MINUS, constants.GLYPH_HYPHEN, constants.DISPLAY_RESULT_MINUS),
    HIDDEN_POINT: (VISIBLE_POINT, constants.GLYPH_PERIOD, constants.CHAR_PERIOD),
    HIDDEN_REMAINDER: (VISIBLE_REMAINDER, constants.GLYPH_LETTER_R, constants.DISPLAY_REMAINDER),
    HIDDEN_ERROR: (VISIBLE_ERROR, constants.GLYPH_LETTER_E, constants.DISPLAY_ERROR),
    # D55: appended last, so the hidden, sealed and visible blocks each stay one glyph-ID range.
    **{barred_glyph(HIDDEN_PREFIX, value): (barred_glyph(VISIBLE_PREFIX, value), constants.DIGIT_NAMES[value],
                                            str(value) + constants.CHAR_COMBINING_OVERLINE)
       for value in REPETEND_DIGITS},
    **{division_point_glyph(HIDDEN_PREFIX, remainder): (division_point_glyph(VISIBLE_PREFIX, remainder),
                                                        constants.GLYPH_PERIOD, constants.CHAR_PERIOD)
       for remainder in DIVISION_REMAINDERS},
}
# Visible result glyphs drawn with more than (raw glyph, underbar): the barred digits (D55).
VISIBLE_EXTRA_COMPONENTS = {barred_glyph(VISIBLE_PREFIX, value): (GLYPH_OVERBAR,) for value in REPETEND_DIGITS}
# hidden final glyph -> its sealed form (SEAL): a pending block until REVEAL uncovers it (D50)
HIDDEN_TO_SEALED = {
    hidden_name: SEALED_PREFIX + hidden_name[len(HIDDEN_PREFIX):] for hidden_name in HIDDEN_TO_VISIBLE
}
FULLWIDTH_ADVANCE = constants.UNITS_PER_EM
# Kinds of the multi-digit division grid's glyph entries (div_grid.inventory_entries).
GRID_ENTRY_DIGIT = "digit"
GRID_ENTRY_OPERATOR = "operator"
GRID_ENTRY_EQUAL = "equal"
GRID_ENTRY_BLANK = "blank"
GRID_ENTRY_SEALED = "sealed"
GRID_ENTRY_RESULT_EMPTY = "result_empty"
GRID_ENTRY_HIDDEN_FINAL = "hidden_final"   # a hidden final result glyph (empty, zero advance)
GRID_ENTRY_COMPOSITE = "composite"         # argument (display text, component names, is_result)
GRID_ENTRY_HELPER = "helper"               # an outline helper (component only, zero advance)

# Glyph-name templates of the + - chain families (one place, so the generator and the inventory agree).
CHAIN_NAMES = {
    "tag_digit": "xT{}_{}",
    "tag_integer": "xI{}_{}",
    "tag_point": "ptT{}",
    "tag_operator": "oT{}_{}",
    "confirmed_operator": "oV{}_{}",
    "tag_sign": "sgT_{}",
    "confirmed_sign": "sgV_{}",
    "confirmed_digit": "cd{}{}_{}",
    "confirmed_point": "cp{}{}",
    "pad": "pad{}",
    "virtual_point": "vpt{}",
    "hidden_digit": "dH{}",
    "real_rod": "rv{}_{}",
    "long_rod": "rvL{}_{}",
    "tier_hidden_digit": "hd{}{}_{}",
    "tier_hidden_point": "hpt{}",
    "tier_hidden_pad": "hpad{}",
    "normalized": "ne{}_{}",
    "point_carry": "ptc{}",
    "point_signed": "p{}",
    "point_rippled": "pR{}{}",
}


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
    """Return the grid cell after MUL_CSA: low digit and high digit of its sum s (s mod 10, s div 10).

    csa grid (v3.3): a carry-save pair. ripple grid (v3.4, research/mul-ripple.md): the cell's final digit
    and its carry out into the left neighbour (s <= 99, so the carry is a digit too).

    Args:
        cell_kind: CELL_BODY, CELL_TAIL or CELL_TOP.
        low: s mod 10.
        high: s div 10.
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


def chain_name(template, *values):
    """Return a + - chain glyph name from a CHAIN_NAMES template (one place for every family).

    Args:
        template: key of CHAIN_NAMES.
        values: the values the template formats.
    """
    try:
        return CHAIN_NAMES[template].format(*values)
    except Exception as error:
        raise RuntimeError(f"chain_name({template}, {values}) failed: {error}") from error


def tag_digit(operand_index, value):
    """Return the TAG glyph of a digit of operand t right of any point (``xT{t}_{v}``).

    Args:
        operand_index: t, 1 = the last operand.
        value: digit 0..9.
    """
    try:
        return chain_name("tag_digit", operand_index, value)
    except Exception as error:
        raise RuntimeError(f"digit_name failed: {error}") from error


def tag_integer_digit(operand_index, value):
    """Return the TAG glyph of an integer digit left of operand t's point (``xI{t}_{v}``).

    Args:
        operand_index: t.
        value: digit 0..9.
    """
    try:
        return chain_name("tag_integer", operand_index, value)
    except Exception as error:
        raise RuntimeError(f"tag_integer_digit failed: {error}") from error


def tag_point(operand_index):
    """Return the TAG glyph of operand t's point.

    Args:
        operand_index: t.
    """
    try:
        return chain_name("tag_point", operand_index)
    except Exception as error:
        raise RuntimeError(f"tag_point failed: {error}") from error


def tag_operator(operand_index, raw_glyph):
    """Return the TAG glyph of the operator with operand t on its right.

    Args:
        operand_index: t (1..M-1).
        raw_glyph: plus, hyphen or minus.
    """
    try:
        return chain_name("tag_operator", operand_index, raw_glyph)
    except Exception as error:
        raise RuntimeError(f"tag_operator failed: {error}") from error


def confirmed_operator(operand_index, raw_glyph):
    """Return the CONFIRM glyph of the operator with operand t on its right.

    Args:
        operand_index: t (1..M-1).
        raw_glyph: plus, hyphen or minus.
    """
    try:
        return chain_name("confirmed_operator", operand_index, raw_glyph)
    except Exception as error:
        raise RuntimeError(f"confirmed_operator failed: {error}") from error


def tag_sign(raw_glyph):
    """Return the TAG glyph of a leading sign.

    Args:
        raw_glyph: hyphen or minus.
    """
    try:
        return chain_name("tag_sign", raw_glyph)
    except Exception as error:
        raise RuntimeError(f"tag_sign failed: {error}") from error


def confirmed_sign(raw_glyph):
    """Return the CONFIRM glyph of a leading sign.

    Args:
        raw_glyph: hyphen or minus.
    """
    try:
        return chain_name("confirmed_sign", raw_glyph)
    except Exception as error:
        raise RuntimeError(f"confirmed_sign failed: {error}") from error


def confirmed_digit(operand_index, term_sign, value):
    """Return the CONFIRM glyph of a digit of operand t whose term has sign s.

    Args:
        operand_index: t.
        term_sign: TERM_PLUS, TERM_MINUS or TERM_HYPHEN.
        value: digit 0..9.
    """
    try:
        return chain_name("confirmed_digit", operand_index, term_sign, value)
    except Exception as error:
        raise RuntimeError(f"confirmed_digit failed: {error}") from error


def confirmed_point(operand_index, term_sign):
    """Return the CONFIRM glyph of operand t's point (it carries the term sign into the fraction).

    Args:
        operand_index: t.
        term_sign: TERM_PLUS, TERM_MINUS or TERM_HYPHEN.
    """
    try:
        return chain_name("confirmed_point", operand_index, term_sign)
    except Exception as error:
        raise RuntimeError(f"confirmed_point failed: {error}") from error


def pad_glyph(operand_index):
    """Return the zero-width fraction padding glyph of operand t.

    Args:
        operand_index: t.
    """
    try:
        return chain_name("pad", operand_index)
    except Exception as error:
        raise RuntimeError(f"pad_glyph failed: {error}") from error


def virtual_point(operand_index):
    """Return the zero-width virtual point of an integer operand t.

    Args:
        operand_index: t.
    """
    try:
        return chain_name("virtual_point", operand_index)
    except Exception as error:
        raise RuntimeError(f"virtual_point failed: {error}") from error


def hidden_operand_digit(value):
    """Return the operand digit already read (GDEF ligature; it still shows the digit).

    Args:
        value: digit 0..9.
    """
    try:
        return chain_name("hidden_digit", value)
    except Exception as error:
        raise RuntimeError(f"hidden_operand_digit failed: {error}") from error


def real_rod(accumulated, flag):
    """Return the FETCH state of a rod that has read at least one real digit.

    Args:
        accumulated: the column value so far.
        flag: FLAG_LIVE or FLAG_EXHAUSTED (in the current pass).
    """
    try:
        return chain_name("real_rod", signed_name(accumulated), flag)
    except Exception as error:
        raise RuntimeError(f"real_rod failed: {error}") from error


def long_rod(accumulated, flag):
    """Return the FETCH_tL state of a long-tier rod that has read at least one real digit (tiers only).

    Args:
        accumulated: the column value so far.
        flag: FLAG_LIVE or FLAG_EXHAUSTED (in the current pass).
    """
    try:
        return chain_name("long_rod", signed_name(accumulated), flag)
    except Exception as error:
        raise RuntimeError(f"long_rod failed: {error}") from error


def tier_hidden_digit(operand_index, term_sign, value):
    """Return the short-tier hidden form of a digit of operand t (tiers only; GDEF ligature).

    Args:
        operand_index: t.
        term_sign: TERM_PLUS or TERM_MINUS (TIER_HIDDEN_SIGN_OF maps TERM_HYPHEN to TERM_MINUS).
        value: digit 0..9.
    """
    try:
        return chain_name("tier_hidden_digit", operand_index, term_sign, value)
    except Exception as error:
        raise RuntimeError(f"tier_hidden_digit failed: {error}") from error


def tier_hidden_point(operand_index):
    """Return the short-tier hidden form of operand t's real point (tiers only; GDEF ligature).

    Args:
        operand_index: t.
    """
    try:
        return chain_name("tier_hidden_point", operand_index)
    except Exception as error:
        raise RuntimeError(f"tier_hidden_point failed: {error}") from error


def tier_hidden_pad(operand_index):
    """Return the short-tier hidden form of operand t's padding and virtual point (tiers only).

    Args:
        operand_index: t.
    """
    try:
        return chain_name("tier_hidden_pad", operand_index)
    except Exception as error:
        raise RuntimeError(f"tier_hidden_pad failed: {error}") from error


def normalized_rod(digit, carry):
    """Return the NORMALIZE state: signed digit and the carry it passes to its left neighbour.

    Args:
        digit: -9..9.
        carry: -(M-1)..M-1.
    """
    try:
        return chain_name("normalized", signed_name(digit), signed_name(carry))
    except Exception as error:
        raise RuntimeError(f"normalized_rod failed: {error}") from error


def point_carry(carry):
    """Return the NORMALIZE state of the point rod passing ``carry``.

    Args:
        carry: -(M-1)..M-1.
    """
    try:
        return chain_name("point_carry", signed_name(carry))
    except Exception as error:
        raise RuntimeError(f"point_carry failed: {error}") from error


def point_signed(sign_letter):
    """Return the LOCAL state of the point rod (U undecided, P positive, M negative).

    Args:
        sign_letter: one of POINT_SIGNS.
    """
    try:
        return chain_name("point_signed", sign_letter)
    except Exception as error:
        raise RuntimeError(f"real_rod failed: {error}") from error


def point_rippled(sign_letter, borrow):
    """Return the RIPPLE state of the point rod (sign as learnt, borrow passed through).

    Args:
        sign_letter: one of POINT_SIGNS.
        borrow: 0 or 1.
    """
    try:
        return chain_name("point_rippled", sign_letter, borrow)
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


def accumulator_limit(chain_operands=constants.DEFAULT_CHAIN_OPERANDS):
    """Return 9 M, the largest magnitude a column sum of M signed digits can reach.

    Args:
        chain_operands: M.
    """
    try:
        return (constants.RADIX - 1) * chain_operands
    except Exception as error:
        raise RuntimeError(f"accumulator_limit failed: {error}") from error


def carry_limit(chain_operands=constants.DEFAULT_CHAIN_OPERANDS):
    """Return M - 1, the largest carry magnitude between two columns of a chain.

    Args:
        chain_operands: M.
    """
    try:
        return chain_operands - 1
    except Exception as error:
        raise RuntimeError(f"carry_limit failed: {error}") from error


def build_inventory(max_digits, fraction_digits=constants.DEFAULT_FRACTION_DIGITS,
                    chain_operands=constants.DEFAULT_CHAIN_OPERANDS, tier1_digits=constants.DEFAULT_TIER1_DIGITS,
                    qmark=constants.DEFAULT_QMARK_STYLE, div_digits=constants.DEFAULT_DIV_DIGITS,
                    div_trim=constants.DEFAULT_DIV_TRIM):
    """Return the ordered list of GlyphSpec for a font with N = max_digits.

    Args:
        max_digits: maximum digits per operand of x and / (N).
        fraction_digits: F, fraction digits per + / - operand (D-SYNTAX).
        chain_operands: M, operands per + / - chain (D-SYNTAX).
        tier1_digits: W1 of the tiered rods (D56, the default since v3.0), or None (v2's single frame: no
            tier glyphs).
        qmark: the `=?` drawing (v3 item 2.8, D57, default stacked:D): the recognised '=' states draw `=?`,
            and eqShown and qmarkTail are appended after the v2.1 glyphs. None or False: no mark (v2.1's '=').
        div_digits: K of the multi-digit division grid (v3 item 2.1, D58, default 2): its final result glyphs
            join the hidden, sealed and visible families, every other grid glyph is appended last (after
            eqShown and qmarkTail); with `=?` the grid's confirmed '=' forms draw `=?` too. None: one-digit
            division only (no grid glyphs).
        div_trim: the v3-compact grid trims (div_grid.inventory_entries).
    """
    try:
        inventory = []
        seen_names = set()
        # v4 (glyph_blocks.py): inventory positions of the spans the glyph-ID layout must keep together.
        layout_marks = {}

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
            text_advance = FULLWIDTH_ADVANCE if character in constants.FULLWIDTH_ADVANCE_CHARS else constants.ADVANCE_WIDTH
            if character in constants.ZERO_ADVANCE_INERT_CHARS:
                text_advance = constants.ZERO_WIDTH
            add(text_name, character, None, advance=text_advance)
        add(constants.GLYPH_COMBINING_MARK, constants.DISPLAY_EMPTY, None, advance=constants.ZERO_WIDTH)
        # RT7 F1: one inert glyph for every hidden default-ignorable (no outline, no advance).
        add(constants.GLYPH_HIDDEN_IGNORABLE, constants.DISPLAY_EMPTY, None, advance=constants.ZERO_WIDTH)
        add(constants.GLYPH_GHOST, constants.DISPLAY_EMPTY, None)
        add(GLYPH_UNDERBAR, constants.DISPLAY_EMPTY, None)

        # Front end: TAG-pass and transient CONFIRM-pass glyphs.
        for value in DIGIT_VALUES:
            for position in range(1, max_digits + 1):
                for prefix in ("aT", "aF"):
                    add_digit_state(f"{prefix}{value}_{position}", value)
            for prefix in ("aO", "dT"):
                add_digit_state(f"{prefix}{value}", value)
        for operator_key in (constants.OPERATOR_MUL, constants.OPERATOR_DIV):
            for raw_glyph in constants.OPERATOR_GLYPHS[operator_key]:
                add(operator_tag(raw_glyph), constants.RAW_GLYPH_CHARS[raw_glyph], raw_glyph)

        def add_raw_like(name, raw_glyph):
            """Append a state glyph that shows the raw glyph ``raw_glyph`` (operator, point, sign)."""
            try:
                add(name, constants.RAW_GLYPH_CHARS[raw_glyph], raw_glyph)
            except Exception as inner_error:
                raise RuntimeError(f"add_raw_like({name}) failed: {inner_error}") from inner_error

        def add_blank(name):
            """Append a zero-width empty glyph that may legitimately stay in the output."""
            try:
                add(name, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
            except Exception as inner_error:
                raise RuntimeError(f"add_blank({name}) failed: {inner_error}") from inner_error

        # + - chains, TAG pass (D-SYNTAX): operand t counted from the right, its point, the operators
        # and the leading sign.
        operand_indices = range(1, chain_operands + 1)
        operator_indices = range(1, chain_operands)
        for operand_index in operand_indices:
            for value in DIGIT_VALUES:
                add_digit_state(tag_digit(operand_index, value), value)
            for value in DIGIT_VALUES:
                add_digit_state(tag_integer_digit(operand_index, value), value)
            add_raw_like(tag_point(operand_index), constants.GLYPH_PERIOD)
        for operand_index in operator_indices:
            for raw_glyph in constants.ADDITIVE_OPERATOR_GLYPHS:
                add_raw_like(tag_operator(operand_index, raw_glyph), raw_glyph)
        for raw_glyph in constants.LEADING_SIGN_GLYPHS:
            add_raw_like(tag_sign(raw_glyph), raw_glyph)
            add_raw_like(confirmed_sign(raw_glyph), raw_glyph)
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
        # thousands of times. Order (D-CHAIN):
        #   [eqC sgnSlot stopC stopX ovfC slotC nrX ptrL ptrX rv*] [oV1_* .. oV{M-1}_*]
        #   [operand 1: cd1* cp1* pad1 vpt1] .. [operand M]  [pad aV*] [opV_x .. x grid ..] [/ ..]
        # so that FETCH_t = frame + operators 1..t-1 (one range) + operand t (one range), the x
        # views end with [pad aV*] next to opV_x, and LAYOUT_DIV stays two ranges.
        layout_marks[LAYOUT_MARK_FRAME] = len(inventory)
        add(GLYPH_EQ_CHAIN, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        for name in (GLYPH_SIGN_SLOT, GLYPH_STOP_ROD, GLYPH_STOP_EXHAUSTED, GLYPH_OVERFLOW_ROD,
                     GLYPH_VALUE_SLOT, GLYPH_NEVER_EXHAUSTED, GLYPH_POINT_LIVE, GLYPH_POINT_EXHAUSTED):
            add_hidden_state(name)
        for accumulated in range(-accumulator_limit(chain_operands), accumulator_limit(chain_operands) + 1):
            for flag in ROD_FLAGS:
                add_hidden_state(real_rod(accumulated, flag))
        if tier1_digits is not None:
            # Tiered rods: the long-tier frame glyphs stay inside the frame block, so every WILD_t
            # (frame + operators 1..t-1, then operand t) is still two ID ranges (research/v3-tiers-v2.md §2.6).
            for name in (GLYPH_TIER1_OVERFLOW, GLYPH_LONG_TOP, GLYPH_LONG_TOP_EXHAUSTED, GLYPH_LONG_SLOT,
                         GLYPH_LONG_NEVER_EXHAUSTED):
                add_hidden_state(name)
            for accumulated in range(-accumulator_limit(chain_operands), accumulator_limit(chain_operands) + 1):
                for flag in ROD_FLAGS:
                    add_hidden_state(long_rod(accumulated, flag))
        for operand_index in operator_indices:
            for raw_glyph in constants.ADDITIVE_OPERATOR_GLYPHS:
                add_raw_like(confirmed_operator(operand_index, raw_glyph), raw_glyph)
        for operand_index in operand_indices:
            for term_sign in TERM_SIGNS:
                for value in DIGIT_VALUES:
                    add_digit_state(confirmed_digit(operand_index, term_sign, value), value)
                add_raw_like(confirmed_point(operand_index, term_sign), constants.GLYPH_PERIOD)
            add_blank(pad_glyph(operand_index))
            add_blank(virtual_point(operand_index))
        layout_marks[LAYOUT_MARK_PAD] = len(inventory)
        add(GLYPH_PAD_A, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
        for value in DIGIT_VALUES:
            add_digit_state(f"aV{value}", value)
        layout_marks[LAYOUT_MARK_PAD_END] = len(inventory)
        # Multiplication grid block (research/v2-multiply.md). Order keeps every grid wildcard one
        # contiguous range: FILL_A0 = opV_x .. xf*, FILL_A = xf* .. bx*, CSA = bx* .. xs*,
        # READ = xsQ* .. rodX.
        add_operator_confirmed(constants.OPERATOR_MUL)
        if constants.MUL_GRID_STATE["mode"] == constants.MUL_GRID_REGISTER:
            # v4 (D67, mul_register.py): no grid. mBL and mBLT sit between opV_x and eqX, so LOAD_A's wildcard
            # (pad .. eqX) is one ID range; CONFIRM still writes the bx row heads, MUL_B_OPEN opens them.
            import mul_register  # mul_register imports this module
            for name in mul_register.inventory_load_glyphs():
                add_grid_cell(name)
            add(constants.GLYPH_EQ_MUL, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
            add(constants.GLYPH_EQ_MUL_DONE, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
            for row_kind in constants.MUL_ROW_KINDS:
                for value in DIGIT_VALUES:
                    add_digit_state(b_confirmed(row_kind, value), value)
            for name, value in mul_register.inventory_b_glyphs():
                add_digit_state(name, value)
            for name in mul_register.inventory_cell_glyphs():
                add_grid_cell(name)
        else:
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
            if constants.MUL_GRID_STATE["mode"] == constants.MUL_GRID_CSA:
                # v3.3's top row after MUL_CARRY. The ripple grid (v3.4, research/mul-ripple.md) has no MUL_CARRY: its
                # top row stays in xsP, so these 200 glyphs are not made.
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
        layout_marks[LAYOUT_MARK_DIV_ONE] = len(inventory)
        for value in DIGIT_VALUES:
            add_digit_state(f"dV{value}", value)
        add_operator_confirmed(constants.OPERATOR_DIV)
        for value in NONZERO_DIGITS:
            add(f"eqD{value}", constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        add_hidden_state(GLYPH_SLOT[constants.OPERATOR_DIV])
        for value in DIGIT_VALUES:
            add_hidden_state(f"da{value}")
        add("eqD0", constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        layout_marks[LAYOUT_MARK_DIV_ONE_END] = len(inventory)
        add(GLYPH_BLANK, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)

        # + - chains after FETCH (D-CHAIN): operand glyphs already read (GDEF ligatures that keep
        # their look), NORMALIZE states, and the point rod through LOCAL and RIPPLE.
        for value in DIGIT_VALUES:
            add_digit_state(hidden_operand_digit(value), value)
        add_raw_like(GLYPH_HIDDEN_POINT, constants.GLYPH_PERIOD)
        add_blank(GLYPH_HIDDEN_PAD)
        if tier1_digits is not None:
            # Operand t hidden by the short tier (per operand and sign, so UNHIDE can restore it).
            for operand_index in operand_indices:
                for term_sign in TIER_HIDDEN_SIGNS:
                    for value in DIGIT_VALUES:
                        add_digit_state(tier_hidden_digit(operand_index, term_sign, value), value)
                add_raw_like(tier_hidden_point(operand_index), constants.GLYPH_PERIOD)
                add_blank(tier_hidden_pad(operand_index))
        for digit in signed_range():
            for carry in range(-carry_limit(chain_operands), carry_limit(chain_operands) + 1):
                add_hidden_state(normalized_rod(digit, carry))
        for carry in range(-carry_limit(chain_operands), carry_limit(chain_operands) + 1):
            add_hidden_state(point_carry(carry))
        for sign_letter in POINT_SIGNS:
            add_hidden_state(point_signed(sign_letter))
            for borrow in range(2):
                add_hidden_state(point_rippled(sign_letter, borrow))
        add_hidden_state(GLYPH_NEGATIVE_ZERO)

        # Subtraction sign states and results.
        add_hidden_state(GLYPH_SIGN_UNDECIDED)
        for sign in SIGNS:
            for difference in signed_range():
                add_hidden_state(signed_difference_glyph(difference, sign))
        for value in DIGIT_VALUES:
            for borrow in range(2):
                add_hidden_state(f"rs{value}_{borrow}")
                add_hidden_state(f"rn{value}_{borrow}")

        # Division by one digit: quotient states and result decorations.
        layout_marks[LAYOUT_MARK_QUOTIENT] = len(inventory)
        for divisor in NONZERO_DIGITS:
            for remainder in range(divisor):
                for digit in DIGIT_VALUES:
                    add_hidden_state(quotient_glyph(divisor, remainder, digit))
        layout_marks[LAYOUT_MARK_QUOTIENT_END] = len(inventory)

        def add_grid_entry(name, kind, argument):
            """Append one glyph of the multi-digit division grid (div_grid entry kinds)."""
            try:
                if kind == GRID_ENTRY_DIGIT:
                    add_digit_state(name, argument)
                elif kind == GRID_ENTRY_OPERATOR:
                    add_raw_like(name, argument)
                elif kind == GRID_ENTRY_EQUAL:
                    add(name, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
                elif kind == GRID_ENTRY_SEALED:
                    # The sealed empty result glyph draws nothing (not a D51 block): it stands for no
                    # character of the shown result, so a block would add one block too many.
                    add(name, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
                elif kind == GRID_ENTRY_RESULT_EMPTY:
                    add(name, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH, is_result=True)
                elif kind == GRID_ENTRY_HIDDEN_FINAL:
                    add_hidden_state(name)
                elif kind == GRID_ENTRY_COMPOSITE:
                    display_text, component_names, is_result = argument
                    add(name, display_text, component_names, is_result=is_result)
                elif kind == GRID_ENTRY_HELPER:
                    add(name, constants.DISPLAY_EMPTY, None, advance=constants.ZERO_WIDTH)
                else:
                    add_grid_cell(name)
            except Exception as inner_error:
                raise RuntimeError(f"add_grid_entry({name}) failed: {inner_error}") from inner_error

        # Multi-digit division prototype: its final result glyphs join each family right after the
        # shipped ones (one ID range per family for SEAL and REVEAL); a default build has none.
        result_extras = {}
        if div_digits:
            div_grid = division_module()  # only a division build needs it (it imports this module)
            result_extras = div_grid.result_family_entries()

        # Back end: hidden final result (contiguous IDs next to each other so that the REVEAL
        # wildcard class is one range), the sealed '=', and the visible underlined result.
        layout_marks[LAYOUT_MARK_BACK] = len(inventory)
        for hidden_name in HIDDEN_TO_VISIBLE:
            add_hidden_state(hidden_name)
        for entry in result_extras.get(HIDDEN_PREFIX, ()):
            add_grid_entry(*entry)
        for sealed_name in HIDDEN_TO_SEALED.values():
            # D50: a pending block (digit width), not an empty glyph, so a reveal cut short shows blocks.
            add(sealed_name, constants.DISPLAY_PENDING, (constants.GLYPH_PENDING_BLOCK, GLYPH_UNDERBAR))
        for entry in result_extras.get(SEALED_PREFIX, ()):
            add_grid_entry(*entry)
        add(GLYPH_DEAD, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
        add(GLYPH_EQ_DONE, constants.CHAR_EQUAL, constants.GLYPH_EQUAL)
        for hidden_name, (visible_name, raw_glyph, display_text) in HIDDEN_TO_VISIBLE.items():
            add(visible_name, display_text, (raw_glyph, GLYPH_UNDERBAR) + VISIBLE_EXTRA_COMPONENTS.get(visible_name, ()),
                is_result=True)
        for entry in result_extras.get(VISIBLE_PREFIX, ()):
            add_grid_entry(*entry)
        layout_marks[LAYOUT_MARK_BACK_END] = len(inventory)
        # ss01 soroban rods (D39): raw outlines from bead_glyphs, shown in place of result digits.
        for value in DIGIT_VALUES:
            add(bead_glyphs.bead_glyph_name(value), str(value), None, is_result=True)
        # Outline helper of the pending blocks (D50). Last, so that adding it moves no other glyph ID.
        add(constants.GLYPH_PENDING_BLOCK, constants.DISPLAY_EMPTY, None, advance=constants.ZERO_WIDTH)
        # Outline helper of the barred digits (D55): the bar, a component only.
        add(GLYPH_OVERBAR, constants.DISPLAY_EMPTY, None, advance=constants.ZERO_WIDTH)
        # ss02 hidden remainder-form ligatures (D55): intermediate states, last for the same reason.
        for remainder in DIVISION_REMAINDERS:
            add_hidden_state(remainder_form_glyph(remainder))
        if qmark:
            inventory[:] = qmark_inventory(inventory, qmark)
            seen_names.update(spec.name for spec in inventory)
        if div_digits:
            if not constants.serial_path():
                # The grid block is one protected D span; the serial path tags its own glyphs (div_serial).
                layout_marks[LAYOUT_MARK_GRID] = len(inventory)
            for name, kind, argument in div_grid.inventory_entries(max_digits, div_digits, div_trim):
                add_grid_entry(name, kind, argument)
            if qmark:
                marked = set(div_grid.equal_forms())
                inventory[:] = [qmark_spec(spec, qmark) if spec.name in marked else spec for spec in inventory]
        # v4: one shared glyph-ID layout after every lane has added its glyphs (glyph_blocks.py); unchanged
        # when no lane tags a glyph M or D.
        inventory[:] = layout_inventory(inventory, layout_marks)
        return inventory
    except Exception as error:
        raise RuntimeError(f"build_inventory(N={max_digits}) failed: {error}") from error


def division_module():
    """Return the division module of the build (imported here, because both import this module): div_serial for
    the v4 serial path (D68, the default), div_grid for `--div-path grid`."""
    try:
        if constants.serial_path():
            import div_serial
            return div_serial
        import div_grid
        return div_grid
    except Exception as error:
        raise RuntimeError(f"division_module failed: {error}") from error


# ---------------------------------------------------------------------------
# v4 shared glyph-ID layout (glyph_blocks.py, research/v4-glyph-blocks.md)
# ---------------------------------------------------------------------------
LAYOUT_MARK_FRAME = "frame"              # eqC .. the last operand of the + - chain (the WILD_t ranges)
LAYOUT_MARK_PAD = "pad"                  # pad aV0..aV9: LAYOUT_DIV's first range, MUL_LOAD_A's wildcard head
LAYOUT_MARK_PAD_END = "pad_end"
LAYOUT_MARK_DIV_ONE = "div_one"          # dV* opV_slash opV_divide eqD1..9 slotD da* eqD0: LAYOUT_DIV's second range
LAYOUT_MARK_DIV_ONE_END = "div_one_end"
LAYOUT_MARK_QUOTIENT = "quotient"        # the one-digit division's quotient states q{d}_{r}_{v}
LAYOUT_MARK_QUOTIENT_END = "quotient_end"
LAYOUT_MARK_BACK = "back"                # hidden final .. visible final (HIDDEN_FINAL, SEALED_DIGIT, VISIBLE_FINAL)
LAYOUT_MARK_BACK_END = "back_end"
LAYOUT_MARK_GRID = "grid"                # the multi-digit division grid, appended last
LAYOUT_SPANS = ((LAYOUT_MARK_FRAME, LAYOUT_MARK_PAD), (LAYOUT_MARK_PAD, LAYOUT_MARK_PAD_END),
                (LAYOUT_MARK_DIV_ONE, LAYOUT_MARK_DIV_ONE_END), (LAYOUT_MARK_BACK, LAYOUT_MARK_BACK_END))


def layout_lane_modules():
    """Return the lane modules that tag glyphs for the v4 layout, in a fixed order.

    A lane module has layout_categories(names) -> {name: category} and may have layout_junctions(names) and
    layout_protected(names) (glyph_blocks.plan_layout's arguments): the x register (mul_register, D67) in a register
    build. v4-merge80 has no lane: its order is unchanged.
    """
    try:
        modules = []
        if constants.MUL_GRID_STATE["mode"] == constants.MUL_GRID_REGISTER:
            import mul_register  # v4 x register (D67): its x-only glyphs are M
            modules.append(mul_register)
        if constants.serial_path():
            # D68: the serial division's machine glyphs are D (div_serial.layout_categories).
            modules.append(division_module())
        return modules
    except Exception as error:
        raise RuntimeError(f"layout_lane_modules failed: {error}") from error


def division_layout_categories(names, marks):
    """Return {name: D} for the division glyphs of the inventory: the TAG and confirmed forms of a one-digit
    divisor, the one-digit division block, its quotient states and the multi-digit grid (when built).

    Args:
        names: glyph names in natural order.
        marks: build_inventory's layout marks.
    """
    try:
        division = constants.LAYOUT_CATEGORY_DIV
        tagged = {}
        for value in DIGIT_VALUES:
            tagged[f"dT{value}"] = division
        for raw_glyph in constants.OPERATOR_GLYPHS[constants.OPERATOR_DIV]:
            tagged[operator_tag(raw_glyph)] = division
        sections = [(LAYOUT_MARK_DIV_ONE, LAYOUT_MARK_DIV_ONE_END), (LAYOUT_MARK_QUOTIENT, LAYOUT_MARK_QUOTIENT_END)]
        for start_mark, end_mark in sections:
            for name in names[marks[start_mark]:marks[end_mark]]:
                tagged[name] = division
        if LAYOUT_MARK_GRID in marks:
            for name in names[marks[LAYOUT_MARK_GRID]:]:
                tagged[name] = division
        present = set(names)
        return {name: category for name, category in tagged.items() if name in present}
    except Exception as error:
        raise RuntimeError(f"division_layout_categories failed: {error}") from error


def layout_text_glyphs():
    """Return the glyphs a plain, non-computing run of text carries (they stay in category F): .notdef, every cmap
    target and the space-run states (MEASURED with the message callback on prose, punctuation, other scripts, marks,
    default ignorables and non-computing digits in plain, ss01 and ss02: nothing else enters such a buffer)."""
    try:
        return {constants.NOTDEF} | set(constants.CMAP_ENTRIES.values()) | set(constants.SPACE_STATE_GLYPHS)
    except Exception as error:
        raise RuntimeError(f"layout_text_glyphs failed: {error}") from error


def front_state_categories(names, categories):
    """Return {name: F/S} for the untagged glyphs that are not text glyphs: the front end's internal states. With
    residues of their own, a lookup that reads only such states is skipped on prose, as in v3.4's natural order
    (research/v4-glyph-blocks.md section 2).

    Args:
        names: glyph names in natural order.
        categories: {name: category} of the tagged glyphs.
    """
    try:
        text_glyphs = layout_text_glyphs()
        return {name: constants.LAYOUT_FRONT_STATE for name in names
                if name not in categories and name not in text_glyphs}
    except Exception as error:
        raise RuntimeError(f"front_state_categories failed: {error}") from error


def layout_protected(names, marks):
    """Return the name spans no layout cut may split: the + - frame, pad aV*, the one-digit division block, the
    back end and the grid block.

    Args:
        names: glyph names in natural order.
        marks: build_inventory's layout marks.
    """
    try:
        spans = [tuple(names[marks[start]:marks[end]]) for start, end in LAYOUT_SPANS if start in marks and end in marks]
        if LAYOUT_MARK_GRID in marks:
            spans.append(tuple(names[marks[LAYOUT_MARK_GRID]:]))
        return [span for span in spans if span]
    except Exception as error:
        raise RuntimeError(f"layout_protected failed: {error}") from error


def layout_inventory(inventory, marks):
    """Return the inventory in the v4 layout's glyph order (glyph_blocks.arrange), fillers included; the same
    list when no lane tags a glyph M or D.

    Args:
        inventory: GlyphSpec list in natural order.
        marks: build_inventory's layout marks.
    """
    try:
        import glyph_blocks  # v4 only
        names = [spec.name for spec in inventory]
        lanes = layout_lane_modules()
        categories = {}
        junctions = []
        protected = layout_protected(names, marks)
        for module in lanes:
            categories.update(module.layout_categories(names))
            if hasattr(module, "layout_junctions"):
                junctions += module.layout_junctions(names)
            if hasattr(module, "layout_protected"):
                protected += module.layout_protected(names)
        constants.LAYOUT_STATE["categories"] = {}
        constants.LAYOUT_STATE["plan"] = None
        if not glyph_blocks.is_active(names, categories):
            return inventory
        division = division_layout_categories(names, marks)
        categories = dict(division, **categories)
        categories = dict(front_state_categories(names, categories), **categories)
        constants.LAYOUT_STATE["categories"] = categories
        if constants.LAYOUT_STATE["mode"] == constants.LAYOUT_MODE_NATURAL:
            return inventory
        plan = glyph_blocks.plan_layout(names, categories, protected=protected, junctions=junctions)
        constants.LAYOUT_STATE["plan"] = plan
        order = plan.order
        by_name = {spec.name: spec for spec in inventory}
        return [by_name[name] if name in by_name else layout_filler_spec(name) for name in order]
    except Exception as error:
        raise RuntimeError(f"layout_inventory failed: {error}") from error


def layout_filler_spec(name):
    """Return the GlyphSpec of a layout filler: empty, zero advance, never drawn.

    Args:
        name: the filler's name (glyph_blocks.filler_name).
    """
    try:
        return GlyphSpec(name, constants.DISPLAY_EMPTY, "", advance=constants.ZERO_WIDTH)
    except Exception as error:
        raise RuntimeError(f"layout_filler_spec({name}) failed: {error}") from error


def qmark_glyph_names(div_digits=None):
    """Return the '=' states that draw `=?` in a qmark build (v3 item 2.8): the ones CONFIRM writes for a
    recognised expression (eqC, eqX, eqD0..eqD9) and the sealed eqDone. TAG's candidates eqAT / eqDT stay
    plain: CONFIRM turns most of them back into '=' (dates, `x1=`), so marking them would put a '?' on text
    that is not an expression whenever an abort lands in TAG or CONFIRM. A grid build (v3 item 2.1) adds the
    grid's confirmed '=' forms kdEq, kdEq0 and kdEqR (its candidate kdEqT stays plain, like eqDT).

    Args:
        div_digits: K of a grid build, or None.
    """
    try:
        names = ([GLYPH_EQ_CHAIN, constants.GLYPH_EQ_MUL] + [f"eqD{value}" for value in DIGIT_VALUES]
                 + [GLYPH_EQ_DONE])
        if constants.MUL_GRID_STATE["mode"] == constants.MUL_GRID_REGISTER:
            names.append(constants.GLYPH_EQ_MUL_DONE)   # v4 (D67): eqX once the register is final
        if div_digits:
            names += division_module().equal_forms()
        return names
    except Exception as error:
        raise RuntimeError(f"qmark_glyph_names failed: {error}") from error


def qmark_spec(spec, style=constants.DEFAULT_QMARK_STYLE):
    """Return a GlyphSpec redrawn as `=?` in the given qmark style (its display text stays '=').

    Args:
        spec: the plain '=' state's GlyphSpec.
        style: see qmark_inventory.
    """
    try:
        is_variant = style in constants.QMARK_VARIANT_STYLES
        advance = (constants.ADVANCE_WIDTH if is_variant or style == constants.QMARK_STYLE_STACKED
                   else constants.QMARK_ADVANCE)
        components = ((constants.GLYPH_QMARK_TAIL,) if is_variant
                      else (constants.GLYPH_EQUAL, constants.GLYPH_QMARK_TAIL))
        return dataclasses.replace(spec, component=components, advance=advance)
    except Exception as error:
        raise RuntimeError(f"qmark_spec({spec.name}) failed: {error}") from error


def qmark_inventory(inventory, style=constants.DEFAULT_QMARK_STYLE):
    """Return a qmark build's inventory: every qmark glyph draws `=?` (its display text stays '=', so its post
    name and PDF text stay '='), and two glyphs are appended last, so no other glyph ID moves: eqShown (a
    plain '=' that REVEAL_EQ writes next to a revealed result) and the outline helper qmarkTail.

    Args:
        inventory: the list of GlyphSpec without the mark.
        style: constants.QMARK_STYLE_WIDE (two cells), QMARK_STYLE_STACKED (the '?' above the '=', one cell)
            or a one-cell variant (QMARK_VARIANT_STYLES: qmarkTail draws the whole mark, its own '=' included);
            True (the plain --qmark of the first prototype) means wide.
    """
    try:
        marked = set(qmark_glyph_names())
        patched = []
        for spec in inventory:
            if spec.name in marked:
                spec = qmark_spec(spec, style)
                marked.discard(spec.name)
            patched.append(spec)
        if marked:
            raise ValueError(f"qmark glyphs missing from the inventory: {sorted(marked)}")
        patched.append(GlyphSpec(constants.GLYPH_EQ_SHOWN, constants.CHAR_EQUAL, constants.GLYPH_EQUAL))
        patched.append(GlyphSpec(constants.GLYPH_QMARK_TAIL, constants.DISPLAY_EMPTY, None,
                                 advance=constants.ZERO_WIDTH))
        return patched
    except Exception as error:
        raise RuntimeError(f"qmark_inventory failed: {error}") from error


def result_layer_glyph(spec):
    """Return the raw glyph drawn in currentColor on top of the ghost for a result glyph.

    Args:
        spec: GlyphSpec with is_result True.
    """
    try:
        return spec.component[0] if isinstance(spec.component, tuple) else spec.component
    except Exception as error:
        raise RuntimeError(f"result_layer_glyph({spec.name}) failed: {error}") from error


def result_layer_glyphs(spec):
    """Return every glyph drawn in currentColor on top of the ghost for a result glyph: the raw glyph,
    and the bar of a barred digit (D55). The underbar is not drawn in the LCD look.

    Args:
        spec: GlyphSpec with is_result True.
    """
    try:
        extras = VISIBLE_EXTRA_COMPONENTS.get(spec.name, ())
        if not extras and isinstance(spec.component, tuple):
            # v3 prototype result glyphs (the barred 0 and 9): every component after the raw glyph but
            # the underbar, exactly what VISIBLE_EXTRA_COMPONENTS lists for the shipped barred digits.
            extras = tuple(name for name in spec.component[1:] if name != GLYPH_UNDERBAR)
        return [result_layer_glyph(spec)] + list(extras)
    except Exception as error:
        raise RuntimeError(f"result_layer_glyphs({spec.name}) failed: {error}") from error


def has_color_layers(spec):
    """Return True if the LCD build gives this glyph COLRv0 layers (ghost 8 + the lit glyph).

    Result glyphs drawn from components get layers; the bead rods (raw outlines, D39) keep their own look,
    and an empty result glyph (component "", the v3 prototype's resNull) draws nothing, so it gets no
    layer (RT6-B B4: a layer named "" broke the COLR build).

    Args:
        spec: GlyphSpec.
    """
    try:
        return spec.is_result and spec.component is not None and spec.component != ""
    except Exception as error:
        raise RuntimeError(f"has_color_layers({spec.name}) failed: {error}") from error
