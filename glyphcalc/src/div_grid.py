"""v3 item 2.1 (D58 draft, in the v3.0 fonts with K = 2): division by a multi-digit divisor (research/v3-div-v2.md).

Only used by a build with ``build_font.py --div-digits K``. With K = None (the default) nothing here
is called, and the shipped fonts stay byte-identical.

A / B with A of 1..N digits and B of 2..K digits (a one-digit B keeps the v2.1 path, D55). Display
option (c): the long division continues for F = 8 fraction digits; the exact decimal (bar over the
repetend, as D55) when the expansion ends or repeats within them, else the 8 digits truncated and the
cut marker `…`. Under ss02: `quotient r remainder` for every division.

    TAG       '=' preceded by digit, operator, 2..K digits becomes kdEqT; B digits get their
              position from the right (kdT{v}_{p}); the operator is tagged as for a one-digit B
    CONFIRM   the operator of a grid division becomes kdOp_{raw}; B digits are confirmed left to
              right (first digit kdF / kdFz, then kdV / kdVz, a zero chain for B = 0); '=' becomes
              kdEq (B > 0) or kdEq0 (B = 0)
    KDIV_FORM ss02 only: kdEq becomes kdEqR (the remainder form layout)
    PAD       B padded to K digits, N slots after the operator; after kdEq the N quotient rods, the
              point rod, F fraction rods and the marker rod; after kdEqR the N quotient rods, the 'r'
              rod and K remainder rods; hErr after kdEq0
    KDIV_NULLS    speed-copy (--copy-null prepass): Type 6, forward; a slot whose distance-2t glyph is not A's
                  padding or digit becomes the null slot now (one walk, not KDIV_COPY's eleven)
    KDIV_COPY     Type 8: slot t reads A position t at distance 2t (padding: a null slot, a mark)
    KDIV_EXPAND   Type 2: every copied slot becomes its phase block (5K+15 glyphs); slot 1 also
                  gets the F fraction phases (dividend 0) on its left
    KDIV_FILL_B   Type 8, IgnoreMarks: every cell gets its divisor digit
    KDIV_CASCADE  Type 8: every row of every phase and every row head, in one pass
    KDIV_QREAD    Type 8, IgnoreLigatures (marks: the null slot only): quotient rod p reads head 4
                  of slot p
    KDIV_RREAD    Type 8, IgnoreLigatures (marks: null slot and cells): remainder rod j reads slot 1's
                  final-row cell j (ss02 layout only)
    KDIV_EQ0..F   Type 8, view of the final rows (cells are GDEF marks in a mark filtering set):
                  EQ0 tests r_j = 0, EQp tests r_j = r_{j-p}, an equality chain over the K remainder
                  cells; the phase's c_K cell keeps the result (kdS)
    KDIV_DECIDE   Type 8: c_{K+1} of every phase records the first event (kdD: pre, evZ, ev{p}, post)
    KDIV_STATUS   Type 8: head 4 of every fraction phase becomes its digit with a status (hidden,
                  plain, barred, cut); slot 1's head 4 records whether the result is an integer
    KDIV_FREAD    Type 8, IgnoreLigatures (marks: the null slot only): the marker rod, the fraction
                  rods and the point rod become hidden final glyphs, marker first (right to left)
    ZEROS     leading quotient zeros blank; ss02 layout: 'r' after the quotient when the remainder is
              not 0, the leading remainder zeros after 'r' become the empty result glyph hNull

Layout after KDIV_EXPAND (left to right; the most significant phase is the rightmost block, so
every Type 8 pass meets the phases in the order of long division):

    A(N, padded)  op  [fraction phase F] .. [fraction phase 1] [block slot 1] .. [block slot |A|]
        null..null  B(K, padded)  =  qrod_N .. qrod_1  ptrod frod_1 .. frod_F mkrod
    block: [row 5: c_{K+1} .. c_0] h4 [row 4] h3 [row 3] h2 [row 2] h1 [row 1] dividend

Row 5 of slot 1 and of every fraction phase is the final row (kind F): its cells hold the remainder
r_j of phase j (j = 0 for slot 1) and are GDEF marks, so a mark filtering set shows them to the
comparison passes and hides them from QREAD and FREAD.
"""

import constants
import glyph_inventory as inventory

DIGITS = range(constants.RADIX)
INDENT = "    "


def glyph_list(names):
    """Format glyph names as an inline feature-file class ``[a b c]``.

    Args:
        names: iterable of glyph names or @class references.
    """
    try:
        return "[" + " ".join(names) + "]"
    except Exception as error:
        raise RuntimeError(f"glyph_list failed: {error}") from error


def sized_grid():
    """Return True when the build uses the divisor-sized grid (grid-a, research/grid-a.md): K = 2 blocks for a
    2-digit divisor, the K = 3 grid for a 3-digit divisor."""
    try:
        return constants.KDIV_GRID_STATE["mode"] in (constants.DIV_GRID_SIZED, constants.DIV_GRID_SHARED)
    except Exception as error:
        raise RuntimeError(f"sized_grid failed: {error}") from error


def split_grid():
    """Return True for the sized grid with its own K = 2 blocks and passes (`--div-grid sized`)."""
    try:
        return constants.KDIV_GRID_STATE["mode"] == constants.DIV_GRID_SIZED
    except Exception as error:
        raise RuntimeError(f"split_grid failed: {error}") from error


def shared_grid():
    """Return True for the sized grid that runs K = 2 inside the K = 3 lookups (`--div-grid shared`): a 2-digit
    divisor's block is the K = 3 block with every row's top cell c_{K+1} a dummy that CASCADE sets from c_K's sign
    in one rule, so 4 of the 5 columns are computed."""
    try:
        return constants.KDIV_GRID_STATE["mode"] == constants.DIV_GRID_SHARED
    except Exception as error:
        raise RuntimeError(f"shared_grid failed: {error}") from error


def small_name(name):
    """Return the small grid's (K = 2) copy of a grid glyph name: kdvb1 -> kd2vb1, kdOp_slash -> kd2Op_slash.

    Args:
        name: a grid glyph name (starts with KDIV_PREFIX_FAMILY).
    """
    try:
        if not name.startswith(constants.KDIV_PREFIX_FAMILY):
            raise ValueError(f"{name} is not a grid glyph")
        return constants.KDIV_PREFIX_SMALL + name[len(constants.KDIV_PREFIX_FAMILY):]
    except Exception as error:
        raise RuntimeError(f"small_name({name}) failed: {error}") from error


def small_names(names):
    """Return small_name of every name.

    Args:
        names: iterable of grid glyph names.
    """
    try:
        return [small_name(name) for name in names]
    except Exception as error:
        raise RuntimeError(f"small_names failed: {error}") from error


def repeat_class(class_name, count):
    """Return ``count`` copies of ``@class_name`` separated by spaces.

    Args:
        class_name: class name without the @.
        count: number of copies.
    """
    try:
        return " ".join([f"@{class_name}"] * count)
    except Exception as error:
        raise RuntimeError(f"repeat_class({class_name}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Glyph names
# ---------------------------------------------------------------------------
def b_tag(value, position):
    """Return the TAG glyph of a B digit.

    Args:
        value: digit 0..9.
        position: 1..K from the right.
    """
    try:
        return f"{constants.KDIV_PREFIX_B_TAG}{value}_{position}"
    except Exception as error:
        raise RuntimeError(f"b_tag({value}, {position}) failed: {error}") from error


def b_first(value, position):
    """Return the confirmed first-digit glyph of B (nonzero first digit).

    Args:
        value: digit 0..9 (0 is never produced; kept so the class mirrors the tag class).
        position: 1..K.
    """
    try:
        return f"{constants.KDIV_PREFIX_B_FIRST}{value}_{position}"
    except Exception as error:
        raise RuntimeError(f"b_first({value}, {position}) failed: {error}") from error


def b_first_zero(position):
    """Return the confirmed first-digit glyph of B when that digit is 0.

    Args:
        position: 1..K.
    """
    try:
        return f"{constants.KDIV_PREFIX_B_FIRST_ZERO}{position}"
    except Exception as error:
        raise RuntimeError(f"b_first_zero({position}) failed: {error}") from error


def b_confirmed(value):
    """Return the confirmed B digit glyph.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.KDIV_PREFIX_B_CONFIRMED}{value}"
    except Exception as error:
        raise RuntimeError(f"b_confirmed({value}) failed: {error}") from error


def grid_operator(raw_glyph):
    """Return the confirmed operator glyph of a grid division.

    Args:
        raw_glyph: raw division operator glyph name.
    """
    try:
        return f"{constants.KDIV_PREFIX_OPERATOR}{raw_glyph}"
    except Exception as error:
        raise RuntimeError(f"grid_operator({raw_glyph}) failed: {error}") from error


def division_raw_operators():
    """Return the raw division operator glyph names, in class order."""
    try:
        return list(constants.OPERATOR_GLYPHS[constants.OPERATOR_DIV])
    except Exception as error:
        raise RuntimeError(f"division_raw_operators failed: {error}") from error


def slot(index):
    """Return the slot glyph of position ``index``.

    Args:
        index: 1..N.
    """
    try:
        return f"{constants.KDIV_PREFIX_SLOT}{index}"
    except Exception as error:
        raise RuntimeError(f"slot({index}) failed: {error}") from error


def cell_name(prefix, row_kind, value=None):
    """Return a grid cell glyph name (blank, blank top, filled).

    Args:
        prefix: KDIV_PREFIX_BLANK, KDIV_PREFIX_BLANK_TOP or KDIV_PREFIX_FILLED.
        row_kind: a KDIV_ROW_KINDS entry.
        value: the divisor digit of a filled cell, else None.
    """
    try:
        return f"{prefix}{row_kind}" if value is None else f"{prefix}{row_kind}_{value}"
    except Exception as error:
        raise RuntimeError(f"cell_name({prefix}, {row_kind}) failed: {error}") from error


def dividend(value):
    """Return the dividend glyph of a phase.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.KDIV_PREFIX_DIVIDEND}{value}"
    except Exception as error:
        raise RuntimeError(f"dividend({value}) failed: {error}") from error


def c0_blank(value):
    """Return row 1's c_0 that carries the dividend digit (v3-compact trim: no dividend glyph).

    Args:
        value: the phase's dividend digit 0..9.
    """
    try:
        return f"{constants.KDIV_PREFIX_C0_BLANK}{value}"
    except Exception as error:
        raise RuntimeError(f"c0_blank({value}) failed: {error}") from error


def c0_filled(value, b_value):
    """Return row 1's c_0 after FILL_B (trim): dividend digit and divisor digit b_0.

    Args:
        value: the dividend digit 0..9.
        b_value: the divisor digit 0..9.
    """
    try:
        return f"{constants.KDIV_PREFIX_C0_FILLED}{value}_{b_value}"
    except Exception as error:
        raise RuntimeError(f"c0_filled({value}, {b_value}) failed: {error}") from error


def head_blank(head_kind):
    """Return the blank head glyph of a row.

    Args:
        head_kind: "1".."4".
    """
    try:
        return f"{constants.KDIV_PREFIX_HEAD_BLANK}{head_kind}"
    except Exception as error:
        raise RuntimeError(f"head_blank({head_kind}) failed: {error}") from error


def head_states(head_kind):
    """Return the (partial quotient, sign) pairs a row head of kind 1..4 can hold.

    Args:
        head_kind: "1".."4".
    """
    try:
        partials = [constants.KDIV_TRIAL_WEIGHTS[0]]
        for weight in constants.KDIV_TRIAL_WEIGHTS[1:int(head_kind)]:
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
        return f"{constants.KDIV_PREFIX_HEAD}{head_kind}_{partial}_{sign}"
    except Exception as error:
        raise RuntimeError(f"head_glyph({head_kind}, {partial}, {sign}) failed: {error}") from error


def op_carry_tags(final_row=False):
    """Return every (operation, carry) tag of a CASCADE output (19; 3 in the final row).

    Args:
        final_row: True for the final row (add or idle, carry 0..1).
    """
    try:
        if final_row:
            return [(constants.KDIV_OP_ADD, 0), (constants.KDIV_OP_ADD, 1), (constants.KDIV_OP_IDLE, 0)]
        carries = range(constants.KDIV_CARRY_MIN, constants.KDIV_CARRY_MAX + 1)
        tags = [(constants.KDIV_OP_SUB, carry) for carry in carries if carry <= 0]
        tags += [(constants.KDIV_OP_ADD, carry) for carry in carries if carry >= 0]
        tags.append((constants.KDIV_OP_IDLE, 0))
        return tags
    except Exception as error:
        raise RuntimeError(f"op_carry_tags failed: {error}") from error


def tag_name(operation, carry):
    """Return the class-name suffix of an (operation, carry) tag, e.g. Sm3, A2, I0.

    Args:
        operation: KDIV_OP_SUB, KDIV_OP_ADD or KDIV_OP_IDLE.
        carry: signed carry.
    """
    try:
        carry_text = f"{constants.KDIV_CARRY_NEGATIVE}{-carry}" if carry < 0 else str(carry)
        return f"{operation}{carry_text}"
    except Exception as error:
        raise RuntimeError(f"tag_name({operation}, {carry}) failed: {error}") from error


def out_glyph(digit, operation, carry, final_row=False):
    """Return the CASCADE output glyph of a cell.

    Args:
        digit: the cell's digit.
        operation: the row's operation.
        carry: signed carry out.
        final_row: True for the final row (base glyph family).
    """
    try:
        prefix = constants.KDIV_PREFIX_FINAL_OUT if final_row else constants.KDIV_PREFIX_OUT
        return f"{prefix}{digit}_{tag_name(operation, carry)}"
    except Exception as error:
        raise RuntimeError(f"out_glyph({digit}, {operation}, {carry}) failed: {error}") from error


def quotient_rod(position):
    """Return the quotient rod of a position.

    Args:
        position: 1..N.
    """
    try:
        return f"{constants.KDIV_PREFIX_QUOTIENT_ROD}{position}"
    except Exception as error:
        raise RuntimeError(f"quotient_rod({position}) failed: {error}") from error


def quotient_digit(value):
    """Return the quotient digit glyph a rod becomes.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.KDIV_PREFIX_QUOTIENT_DIGIT}{value}"
    except Exception as error:
        raise RuntimeError(f"quotient_digit({value}) failed: {error}") from error


def remainder_digit(value, flag):
    """Return the remainder digit glyph a rod becomes.

    Args:
        value: digit 0..9.
        flag: KDIV_FLAG_NONZERO (a nonzero digit at or right of this rod) or KDIV_FLAG_ZERO.
    """
    try:
        return f"{constants.KDIV_PREFIX_REMAINDER_DIGIT}{value}{flag}"
    except Exception as error:
        raise RuntimeError(f"remainder_digit({value}, {flag}) failed: {error}") from error


def remainder_digits():
    """Return every remainder digit glyph, in class order (value-major, flag n then z)."""
    try:
        return [remainder_digit(value, flag) for value in DIGITS
                for flag in (constants.KDIV_FLAG_NONZERO, constants.KDIV_FLAG_ZERO)]
    except Exception as error:
        raise RuntimeError(f"remainder_digits failed: {error}") from error


def equal_forms():
    """Return the confirmed '=' glyphs of a grid division (they join the eqD family's classes): kdEq,
    kdEq0 (B = 0) and kdEqR (ss02)."""
    try:
        return [constants.KDIV_GLYPH_EQ, constants.KDIV_GLYPH_EQ_ZERO, constants.KDIV_GLYPH_EQ_REMAINDER]
    except Exception as error:
        raise RuntimeError(f"equal_forms failed: {error}") from error


def confirmed_b_glyphs(div_digits):
    """Return every confirmed B glyph of the grid (first digits, confirmed digits, zero chain).

    Args:
        div_digits: K.
    """
    try:
        positions = range(1, div_digits + 1)
        names = [b_first(value, position) for position in positions for value in DIGITS]
        names += [b_first_zero(position) for position in positions]
        names += [b_confirmed(value) for value in DIGITS] + [constants.KDIV_GLYPH_B_ZERO_SO_FAR]
        return names
    except Exception as error:
        raise RuntimeError(f"confirmed_b_glyphs failed: {error}") from error


def remainder_cell(value, equal):
    """Return a final-row cell after an EQ pass (display option (c)).

    Args:
        value: the cell's digit.
        equal: 1 if this cell and every cell right of it in the phase matched in the latest pass.
    """
    try:
        return f"{constants.KDIV_PREFIX_CELL}{value}_{equal}"
    except Exception as error:
        raise RuntimeError(f"remainder_cell({value}, {equal}) failed: {error}") from error


def summary_states():
    """Return the states of a phase's summary cell c_K: none, zero, then the match distance 1..F."""
    try:
        return ([constants.KDIV_SUMMARY_NONE, constants.KDIV_SUMMARY_ZERO]
                + [str(shift) for shift in range(1, constants.KDIV_FRACTION_DIGITS + 1)])
    except Exception as error:
        raise RuntimeError(f"summary_states failed: {error}") from error


def summary_glyph(state):
    """Return the summary cell glyph of a state.

    Args:
        state: a summary_states() entry.
    """
    try:
        return f"{constants.KDIV_PREFIX_SUMMARY}{state}"
    except Exception as error:
        raise RuntimeError(f"summary_glyph({state}) failed: {error}") from error


def repeat_decision(shift):
    """Return the decision state of a first event r_j = r_{j-shift}.

    Args:
        shift: 1..F.
    """
    try:
        return f"{constants.KDIV_DECISION_REPEAT}{shift}"
    except Exception as error:
        raise RuntimeError(f"repeat_decision({shift}) failed: {error}") from error


def decision_states():
    """Return the states of a phase's decision cell c_{K+1}: pre, evZ, ev1..evF, post."""
    try:
        return ([constants.KDIV_DECISION_PRE, constants.KDIV_DECISION_ZERO]
                + [repeat_decision(shift) for shift in range(1, constants.KDIV_FRACTION_DIGITS + 1)]
                + [constants.KDIV_DECISION_POST])
    except Exception as error:
        raise RuntimeError(f"decision_states failed: {error}") from error


def decision_glyph(state):
    """Return the decision cell glyph of a state.

    Args:
        state: a decision_states() entry.
    """
    try:
        return f"{constants.KDIV_PREFIX_DECISION}{state}"
    except Exception as error:
        raise RuntimeError(f"decision_glyph({state}) failed: {error}") from error


def fraction_holder(value, status):
    """Return a fraction phase's quotient holder after KDIV_STATUS.

    Args:
        value: the fraction digit.
        status: a KDIV_STATUSES entry.
    """
    try:
        return f"{constants.KDIV_PREFIX_FRACTION_HOLDER}{value}{status}"
    except Exception as error:
        raise RuntimeError(f"fraction_holder({value}, {status}) failed: {error}") from error


def point_holder(status):
    """Return slot 1's quotient holder after KDIV_STATUS (integer result or not).

    Args:
        status: KDIV_POINT_INTEGER or KDIV_POINT_FRACTION.
    """
    try:
        return f"{constants.KDIV_PREFIX_POINT_HOLDER}{status}"
    except Exception as error:
        raise RuntimeError(f"point_holder({status}) failed: {error}") from error


def fraction_rod(position):
    """Return the rod of fraction digit ``position``.

    Args:
        position: 1..F.
    """
    try:
        return f"{constants.KDIV_PREFIX_FRACTION_ROD}{position}"
    except Exception as error:
        raise RuntimeError(f"fraction_rod({position}) failed: {error}") from error


def extra_barred(prefix):
    """Return the barred digit glyphs of one state family that v2.1 lacks (0 and 9).

    Args:
        prefix: inventory.HIDDEN_PREFIX, SEALED_PREFIX or VISIBLE_PREFIX.
    """
    try:
        return [inventory.barred_glyph(prefix, value) for value in constants.KDIV_EXTRA_BARRED_DIGITS]
    except Exception as error:
        raise RuntimeError(f"extra_barred({prefix}) failed: {error}") from error


def final_glyph_extras():
    """Return (hidden, sealed, visible) final result glyphs of the grid, index-aligned: the empty
    glyph, the barred 0 and 9 and the cut marker (they join SEAL's and REVEAL's families)."""
    try:
        hidden = [constants.KDIV_HIDDEN_NULL] + extra_barred(inventory.HIDDEN_PREFIX) + [constants.KDIV_HIDDEN_CUT]
        sealed = [constants.KDIV_SEALED_NULL] + extra_barred(inventory.SEALED_PREFIX) + [constants.KDIV_SEALED_CUT]
        visible = ([constants.KDIV_VISIBLE_NULL] + extra_barred(inventory.VISIBLE_PREFIX)
                   + [constants.KDIV_VISIBLE_CUT])
        return hidden, sealed, visible
    except Exception as error:
        raise RuntimeError(f"final_glyph_extras failed: {error}") from error


def holder_value(partial, sign):
    """Return the quotient digit a head-4 state holds (partial - sign; impossible states wrap).

    Args:
        partial: partial quotient.
        sign: 1 if the last trial row was negative.
    """
    try:
        return (partial - sign) % constants.RADIX
    except Exception as error:
        raise RuntimeError(f"holder_value({partial}, {sign}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Glyph inventory
# ---------------------------------------------------------------------------
def inventory_entries(max_digits, div_digits, div_trim=False):
    """Return the grid glyphs as (name, kind, argument), in glyph order.

    Kinds: "digit" (looks like digit ``argument``), "operator" (looks like raw glyph ``argument``),
    "equal" (looks like '='), "blank" (empty, zero advance). The block is appended after every
    shipped glyph, so no shipped glyph ID moves. Order keeps each grid wildcard one or two ID
    ranges: COPY = [pad aV*] + [kdOp* kdslot*], FILL_B = kdhb..kddvd (+ kdpad..kdVz),
    CASCADE = kddvd..kdhd4, QREAD = kdhd4..kdqrod, RREAD = kdvF..kdrr.

    Args:
        max_digits: N.
        div_digits: K.
        div_trim: the v3-compact trims: the ten dividend glyphs are replaced (in place) by row 1's c_0
            blanks kdvz{d}, and the hundred filled c_0 glyphs are appended last.
    """
    try:
        entries = []
        positions = range(1, div_digits + 1)
        for value in DIGITS:
            for position in positions:
                entries.append((b_tag(value, position), inventory.GRID_ENTRY_DIGIT, value))
        entries.append((constants.KDIV_GLYPH_EQ_TAG, inventory.GRID_ENTRY_EQUAL, None))
        for position in positions:
            for value in DIGITS:
                entries.append((b_first(value, position), inventory.GRID_ENTRY_DIGIT, value))
        for position in positions:
            entries.append((b_first_zero(position), inventory.GRID_ENTRY_DIGIT, 0))
        entries.append((constants.KDIV_GLYPH_B_PAD, inventory.GRID_ENTRY_BLANK, None))
        for value in DIGITS:
            entries.append((b_confirmed(value), inventory.GRID_ENTRY_DIGIT, value))
        entries.append((constants.KDIV_GLYPH_B_ZERO_SO_FAR, inventory.GRID_ENTRY_DIGIT, 0))
        for raw_glyph in division_raw_operators():
            entries.append((grid_operator(raw_glyph), inventory.GRID_ENTRY_OPERATOR, raw_glyph))
        for index in range(1, max_digits + 1):
            entries.append((slot(index), inventory.GRID_ENTRY_BLANK, None))
        for value in DIGITS:
            entries.append((f"{constants.KDIV_PREFIX_COPIED}{value}", inventory.GRID_ENTRY_BLANK, None))
            entries.append((f"{constants.KDIV_PREFIX_COPIED_LAST}{value}", inventory.GRID_ENTRY_BLANK, None))
        for row_kind in constants.KDIV_ROW_KINDS:
            entries.append((cell_name(constants.KDIV_PREFIX_BLANK, row_kind), inventory.GRID_ENTRY_BLANK, None))
            entries.append((cell_name(constants.KDIV_PREFIX_BLANK_TOP, row_kind), inventory.GRID_ENTRY_BLANK, None))
        for head_kind in constants.KDIV_HEAD_KINDS:
            entries.append((head_blank(head_kind), inventory.GRID_ENTRY_BLANK, None))
        for row_kind in constants.KDIV_ROW_KINDS:
            for value in DIGITS:
                entries.append((cell_name(constants.KDIV_PREFIX_FILLED, row_kind, value), inventory.GRID_ENTRY_BLANK, None))
        for value in DIGITS:
            entries.append((c0_blank(value) if div_trim else dividend(value), inventory.GRID_ENTRY_BLANK, None))
        for digit in DIGITS:
            for operation, carry in op_carry_tags():
                entries.append((out_glyph(digit, operation, carry), inventory.GRID_ENTRY_BLANK, None))
        for head_kind in constants.KDIV_HEAD_KINDS[:-1]:
            for partial, sign in head_states(head_kind):
                entries.append((head_glyph(head_kind, partial, sign), inventory.GRID_ENTRY_BLANK, None))
        for digit in DIGITS:
            for operation, carry in op_carry_tags(final_row=True):
                entries.append((out_glyph(digit, operation, carry, final_row=True), inventory.GRID_ENTRY_BLANK, None))
        last_head = constants.KDIV_HEAD_KINDS[-1]
        for partial, sign in head_states(last_head):
            entries.append((head_glyph(last_head, partial, sign), inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.KDIV_GLYPH_NULL, inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.KDIV_GLYPH_EQ, inventory.GRID_ENTRY_EQUAL, None))
        for position in range(max_digits, 0, -1):
            entries.append((quotient_rod(position), inventory.GRID_ENTRY_BLANK, None))
        for value in DIGITS:
            entries.append((quotient_digit(value), inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.KDIV_GLYPH_REMAINDER_TOP, inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.KDIV_GLYPH_REMAINDER_ROD, inventory.GRID_ENTRY_BLANK, None))
        for name in remainder_digits():
            entries.append((name, inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.KDIV_GLYPH_EQ_ZERO, inventory.GRID_ENTRY_EQUAL, None))
        # Display option (c): appended after the option (a) glyphs.
        entries.append((constants.KDIV_GLYPH_EQ_REMAINDER, inventory.GRID_ENTRY_EQUAL, None))
        for value in DIGITS:
            for equal in (0, 1):
                entries.append((remainder_cell(value, equal), inventory.GRID_ENTRY_BLANK, None))
        for state in summary_states():
            entries.append((summary_glyph(state), inventory.GRID_ENTRY_BLANK, None))
        for state in decision_states():
            entries.append((decision_glyph(state), inventory.GRID_ENTRY_BLANK, None))
        for value in DIGITS:
            for status in constants.KDIV_STATUSES:
                entries.append((fraction_holder(value, status), inventory.GRID_ENTRY_BLANK, None))
        for status in (constants.KDIV_POINT_INTEGER, constants.KDIV_POINT_FRACTION):
            entries.append((point_holder(status), inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.KDIV_GLYPH_POINT_ROD, inventory.GRID_ENTRY_BLANK, None))
        for position in range(1, constants.KDIV_FRACTION_DIGITS + 1):
            entries.append((fraction_rod(position), inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.KDIV_GLYPH_MARKER_ROD, inventory.GRID_ENTRY_BLANK, None))
        entries.append((constants.GLYPH_PENDING_CUT, inventory.GRID_ENTRY_HELPER, None))
        if div_trim:
            for value in DIGITS:
                for b_value in DIGITS:
                    entries.append((c0_filled(value, b_value), inventory.GRID_ENTRY_BLANK, None))
        if sized_grid():
            entries += small_inventory_entries(max_digits)
        return entries
    except Exception as error:
        raise RuntimeError(f"inventory_entries(N={max_digits}, K={div_digits}) failed: {error}") from error


def small_blank_names(max_digits):
    """Return the small grid's (K = 2) glyphs that draw nothing, in glyph order: slots, copied slots, blank
    cells, head blanks, filled cells, row 1's c_0 (blank and filled) and the spacer.

    Args:
        max_digits: N.
    """
    try:
        names = [slot(index) for index in range(1, max_digits + 1)]
        for value in DIGITS:
            names += [f"{constants.KDIV_PREFIX_COPIED}{value}", f"{constants.KDIV_PREFIX_COPIED_LAST}{value}"]
        for row_kind in constants.KDIV_ROW_KINDS:
            names += [cell_name(constants.KDIV_PREFIX_BLANK, row_kind), cell_name(constants.KDIV_PREFIX_BLANK_TOP, row_kind)]
        names += [head_blank(head_kind) for head_kind in constants.KDIV_HEAD_KINDS]
        names += [cell_name(constants.KDIV_PREFIX_FILLED, row_kind, value)
                  for row_kind in constants.KDIV_ROW_KINDS for value in DIGITS]
        names += [c0_blank(value) for value in DIGITS]
        names += [c0_filled(value, b_value) for value in DIGITS for b_value in DIGITS]
        return small_names(names) + [constants.KDIV_GLYPH_SPACER]
    except Exception as error:
        raise RuntimeError(f"small_blank_names failed: {error}") from error


def small_inventory_entries(max_digits):
    """Return the small grid's glyphs as (name, kind, argument), appended after every other grid glyph (grid-a):
    its two operators (they look like the raw operator) and small_blank_names.

    Args:
        max_digits: N.
    """
    try:
        entries = []
        if shared_grid():
            # speed-dummy: the two dummies come first, right after the kdvzf block that ends FILL_B's wildcard
            # (WILD_KFILLB), so that wildcard keeps v3.2's 2 glyph-ID ranges.
            entries += [(name, inventory.GRID_ENTRY_BLANK, None)
                        for name in (constants.KDIV_GLYPH_DUMMY, constants.KDIV_GLYPH_DUMMY_FINAL)]
        entries += [(small_name(grid_operator(raw_glyph)), inventory.GRID_ENTRY_OPERATOR, raw_glyph)
                    for raw_glyph in division_raw_operators()]
        if shared_grid():
            names = small_blank_names(max_digits)[:max_digits + 2 * constants.RADIX]   # slots, copied slots
        else:
            names = small_blank_names(max_digits)
        entries += [(name, inventory.GRID_ENTRY_BLANK, None) for name in names]
        return entries
    except Exception as error:
        raise RuntimeError(f"small_inventory_entries failed: {error}") from error


def result_family_entries():
    """Return the grid's final result glyphs as {family: [(name, kind, argument)]} for the hidden, sealed
    and visible families: the empty glyph, the barred 0 and 9 and the cut marker. build_inventory puts each
    list right after the shipped glyphs of its family, so SEAL's and REVEAL's classes stay one ID range."""
    try:
        hidden, sealed, visible = final_glyph_extras()
        barred_sealed = sealed[1:1 + len(constants.KDIV_EXTRA_BARRED_DIGITS)]
        barred_visible = visible[1:1 + len(constants.KDIV_EXTRA_BARRED_DIGITS)]
        return {
            inventory.HIDDEN_PREFIX: [(name, inventory.GRID_ENTRY_HIDDEN_FINAL, None) for name in hidden],
            inventory.SEALED_PREFIX: (
                [(constants.KDIV_SEALED_NULL, inventory.GRID_ENTRY_SEALED, None)]
                + [(name, inventory.GRID_ENTRY_COMPOSITE,
                    (constants.DISPLAY_PENDING, (constants.GLYPH_PENDING_BLOCK, inventory.GLYPH_UNDERBAR), False))
                   for name in barred_sealed]
                + [(constants.KDIV_SEALED_CUT, inventory.GRID_ENTRY_COMPOSITE,
                    (constants.DISPLAY_PENDING_CUT, (constants.GLYPH_PENDING_CUT, inventory.GLYPH_UNDERBAR), False))]),
            inventory.VISIBLE_PREFIX: (
                [(constants.KDIV_VISIBLE_NULL, inventory.GRID_ENTRY_RESULT_EMPTY, None)]
                + [(name, inventory.GRID_ENTRY_COMPOSITE,
                    (str(value) + constants.CHAR_COMBINING_OVERLINE,
                     (constants.DIGIT_NAMES[value], inventory.GLYPH_UNDERBAR, inventory.GLYPH_OVERBAR), True))
                   for value, name in zip(constants.KDIV_EXTRA_BARRED_DIGITS, barred_visible)]
                + [(constants.KDIV_VISIBLE_CUT, inventory.GRID_ENTRY_COMPOSITE,
                    (constants.CHAR_ELLIPSIS, (constants.GLYPH_ELLIPSIS, inventory.GLYPH_UNDERBAR), True))]),
        }
    except Exception as error:
        raise RuntimeError(f"result_family_entries failed: {error}") from error


# ---------------------------------------------------------------------------
# Classes
# ---------------------------------------------------------------------------
def emit_classes(writer, max_digits, div_digits, div_trim=False, copy_null=None):
    """Emit the glyph classes of the grid (before the guard classes that list KDT_ALL and KDV_ALL).

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K.
        div_trim: the v3-compact trims (row 1's c_0 classes instead of the dividend glyphs; AF_P{p}).
        copy_null: constants.COPY_NULL_CHOICES (speed-copy); a KDIV_NULLS build also gets WILD_KNULL.
    """
    try:
        positions = range(1, div_digits + 1)
        for position in positions:
            writer.define_class(f"KDT_{position}", [b_tag(value, position) for value in DIGITS])
        writer.define_class("KDT_ALL", [b_tag(value, position) for position in positions for value in DIGITS])
        writer.define_class("KDT_ZERO", [b_tag(0, position) for position in positions])
        writer.define_class("KDF_ALL", [b_first(value, position) for position in positions for value in DIGITS])
        writer.define_class("KDFZ", [b_first_zero(position) for position in positions])
        writer.define_class("KDV", [b_confirmed(value) for value in DIGITS])
        writer.define_class("KDV_PER_TAG", [b_confirmed(value) for _position in positions for value in DIGITS])
        writer.define_class("RAW_PER_KDT", [constants.DIGIT_NAMES[value] for _position in positions
                                            for value in DIGITS])
        writer.define_class("KDV_ALL", confirmed_b_glyphs(div_digits))
        slots = [slot(index) for index in range(1, max_digits + 1)]
        if sized_grid():
            # grid-a: the K = 3 operators, the small grid's operators, and both under KDOP (COPY, UNPAD, STATUS).
            writer.define_class("KDOP_BIG", [grid_operator(raw_glyph) for raw_glyph in division_raw_operators()])
            writer.define_class("KDOP_SMALL", small_names(grid_operator(raw_glyph)
                                                          for raw_glyph in division_raw_operators()))
            writer.define_class("KDOP", ["@KDOP_BIG", "@KDOP_SMALL"])
            slots += small_names(slots)
        else:
            writer.define_class("KDOP", [grid_operator(raw_glyph) for raw_glyph in division_raw_operators()])
        writer.define_class("WILD_KCOPY", [inventory.GLYPH_PAD_A] + inventory.family("aV") + ["@KDOP"] + slots)
        if uses_null_pass(copy_null, div_trim):
            # speed-copy: KDIV_COPY's wildcard plus the null slot, which KDIV_NULLS may already have written left
            # of a slot; KDIV_COPY and KDIV_NULLS then both read the stream as v3.2's KDIV_COPY did.
            writer.define_class(constants.KDIV_CLASS_WILD_NULL, ["@WILD_KCOPY", constants.KDIV_GLYPH_NULL])
            writer.define_class(constants.KDIV_CLASS_COPY_SOURCE, [inventory.GLYPH_PAD_A] + inventory.family("aV"))
        # FILL_B.
        row_kinds = constants.KDIV_ROW_KINDS
        c0_blanks = [c0_blank(value) for value in DIGITS] if div_trim else []
        writer.define_class("KVB_ALL", [cell_name(constants.KDIV_PREFIX_BLANK, kind) for kind in row_kinds] + c0_blanks)
        writer.define_class("KVBT_ALL", [cell_name(constants.KDIV_PREFIX_BLANK_TOP, kind) for kind in row_kinds])
        c0_all = [c0_filled(value, b_value) for value in DIGITS for b_value in DIGITS] if div_trim else []
        writer.define_class("KVF_ALL", [cell_name(constants.KDIV_PREFIX_FILLED, kind, value)
                                        for kind in row_kinds for value in DIGITS] + c0_all)
        dividends = [] if div_trim else [dividend(value) for value in DIGITS]
        heads_blank = [head_blank(kind) for kind in constants.KDIV_HEAD_KINDS]
        for value in DIGITS:
            c0_with_b = [c0_filled(dividend_value, value) for dividend_value in DIGITS] if div_trim else []
            writer.define_class(f"KVF_B{value}", [cell_name(constants.KDIV_PREFIX_FILLED, kind, value)
                                                  for kind in row_kinds] + c0_with_b)
            if div_trim:
                writer.define_class(f"KVF_R1_B{value}", [cell_name(constants.KDIV_PREFIX_FILLED, "1", value)]
                                    + c0_with_b)
            sources = [b_confirmed(value)]
            if value == 0:
                sources += [constants.KDIV_GLYPH_B_PAD, constants.KDIV_GLYPH_B_ZERO_SO_FAR]
            writer.define_class(f"KB_SRC{value}", sources)
        if div_trim:
            writer.define_class("KVB_R1", [cell_name(constants.KDIV_PREFIX_BLANK, "1")] + c0_blanks)
            writer.define_class("KVF_C0", c0_all)
            for position in range(1, max_digits + 1):
                writer.define_class(f"AF_P{position}", [f"aF{value}_{position}" for value in DIGITS])
        dummies = [constants.KDIV_GLYPH_DUMMY, constants.KDIV_GLYPH_DUMMY_FINAL] if shared_grid() else []
        writer.define_class("WILD_KFILLB", heads_blank + ["@KVF_ALL"] + dividends + dummies)
        writer.define_class("WILD_KFILLB_B", ["@KVF_ALL"] + dividends + [constants.KDIV_GLYPH_B_PAD, "@KDV",
                                                                         constants.KDIV_GLYPH_B_ZERO_SO_FAR])
        # CASCADE.
        for kind in row_kinds:
            writer.define_class(f"KVF_ROW{kind}", [cell_name(constants.KDIV_PREFIX_FILLED, kind, value)
                                                   for value in DIGITS])
        writer.define_class("KVF_234", [f"@KVF_ROW{kind}" for kind in ("2", "3", "4")])
        writer.define_class("KVF_5F", [f"@KVF_ROW{constants.KDIV_ROW_CORRECTION}",
                                       f"@KVF_ROW{constants.KDIV_ROW_FINAL}"])
        writer.define_class("KVF_2345F", ["@KVF_234", "@KVF_5F"])
        outputs = [out_glyph(digit, operation, carry) for digit in DIGITS for operation, carry in op_carry_tags()]
        final_tags = op_carry_tags(final_row=True)
        final_outputs = [out_glyph(digit, operation, carry, final_row=True) for digit in DIGITS
                         for operation, carry in final_tags]
        for operation, carry in op_carry_tags():
            members = [out_glyph(digit, operation, carry) for digit in DIGITS]
            if (operation, carry) in final_tags:
                members += [out_glyph(digit, operation, carry, final_row=True) for digit in DIGITS]
            writer.define_class(f"KOPC_{tag_name(operation, carry)}", members)
        for digit in DIGITS:
            writer.define_class(f"KDIG_{digit}", [out_glyph(digit, operation, carry)
                                                  for operation, carry in op_carry_tags()])
            writer.define_class(f"KFIN_DIG_{digit}", [out_glyph(digit, operation, carry, final_row=True)
                                                      for operation, carry in final_tags])
        negative = constants.KDIV_NEGATIVE_TOP_DIGIT
        writer.define_class("KDIV_NEG", [out_glyph(digit, operation, carry) for digit in DIGITS if digit >= negative
                                         for operation, carry in op_carry_tags()])
        writer.define_class("KDIV_NONNEG", [out_glyph(digit, operation, carry) for digit in DIGITS if digit < negative
                                            for operation, carry in op_carry_tags()])
        head_states_all = []
        for head_kind in constants.KDIV_HEAD_KINDS:
            for sign in (0, 1):
                writer.define_class(f"KH{head_kind}_S{sign}", [
                    head_glyph(head_kind, partial, state_sign)
                    for partial, state_sign in head_states(head_kind) if state_sign == sign])
            head_states_all += [head_glyph(head_kind, partial, sign) for partial, sign in head_states(head_kind)]
        writer.define_class("WILD_KCASC", dividends + outputs + head_states_all + final_outputs)
        # QREAD / RREAD.
        last_head = constants.KDIV_HEAD_KINDS[-1]
        for value in DIGITS:
            writer.define_class(f"KH4_Q{value}", [head_glyph(last_head, partial, sign)
                                                  for partial, sign in head_states(last_head)
                                                  if partial - sign == value])
        rods = [quotient_rod(position) for position in range(max_digits, 0, -1)]
        holders = [head_glyph(last_head, partial, sign) for partial, sign in head_states(last_head)]
        grid_equals = [constants.KDIV_GLYPH_EQ, constants.KDIV_GLYPH_EQ_REMAINDER]
        writer.define_class("WILD_KQREAD", holders + [constants.KDIV_GLYPH_NULL] + grid_equals + rods)
        quotient_digits = [quotient_digit(value) for value in DIGITS]
        writer.define_class("KQR_ALL", quotient_digits)
        writer.define_class("WILD_KRREAD", final_outputs + holders + [constants.KDIV_GLYPH_NULL] + grid_equals + rods
                            + quotient_digits + [constants.KDIV_GLYPH_REMAINDER_TOP,
                                                 constants.KDIV_GLYPH_REMAINDER_ROD])
        writer.define_class("KRR_ALL", remainder_digits())
        writer.define_class("KRR_N", [remainder_digit(value, constants.KDIV_FLAG_NONZERO) for value in DIGITS])
        writer.define_class("KRR_ZERO", [remainder_digit(0, constants.KDIV_FLAG_NONZERO),
                                         remainder_digit(0, constants.KDIV_FLAG_ZERO)])
        emit_fraction_classes(writer, max_digits)
        if split_grid():
            emit_small_classes(writer)
    except Exception as error:
        raise RuntimeError(f"emit_classes(N={max_digits}, K={div_digits}) failed: {error}") from error


def emit_small_classes(writer):
    """Emit the small grid's (K = 2, grid-a) FILL_B and CASCADE classes. Its cells and head blanks have their own
    names (kd2...); the CASCADE outputs are shared with the K = 3 grid.

    Args:
        writer: FeaWriter.
    """
    try:
        row_kinds = constants.KDIV_ROW_KINDS
        c0_blanks = small_names(c0_blank(value) for value in DIGITS)
        c0_all = small_names(c0_filled(value, b_value) for value in DIGITS for b_value in DIGITS)
        writer.define_class("KVB2_ALL", small_names(cell_name(constants.KDIV_PREFIX_BLANK, kind) for kind in row_kinds)
                            + c0_blanks)
        writer.define_class("KVBT2_ALL", small_names(cell_name(constants.KDIV_PREFIX_BLANK_TOP, kind)
                                                     for kind in row_kinds))
        writer.define_class("KVF2_ALL", small_names(cell_name(constants.KDIV_PREFIX_FILLED, kind, value)
                                                    for kind in row_kinds for value in DIGITS) + c0_all)
        for value in DIGITS:
            c0_with_b = small_names(c0_filled(dividend_value, value) for dividend_value in DIGITS)
            writer.define_class(f"KVF2_B{value}", small_names(cell_name(constants.KDIV_PREFIX_FILLED, kind, value)
                                                              for kind in row_kinds) + c0_with_b)
            writer.define_class(f"KVF2_R1_B{value}", [small_name(cell_name(constants.KDIV_PREFIX_FILLED, "1", value))]
                                + c0_with_b)
        writer.define_class("KVB2_R1", [small_name(cell_name(constants.KDIV_PREFIX_BLANK, "1"))] + c0_blanks)
        writer.define_class("KVF2_C0", c0_all)
        heads_blank = small_names(head_blank(kind) for kind in constants.KDIV_HEAD_KINDS)
        writer.define_class("WILD_KFILLB2", heads_blank + ["@KVF2_ALL"])
        writer.define_class("WILD_KFILLB2_B", ["@KVF2_ALL", constants.KDIV_GLYPH_B_PAD, "@KDV",
                                               constants.KDIV_GLYPH_B_ZERO_SO_FAR])
        for kind in row_kinds:
            writer.define_class(f"KVF2_ROW{kind}", small_names(cell_name(constants.KDIV_PREFIX_FILLED, kind, value)
                                                               for value in DIGITS))
        writer.define_class("KVF2_234", [f"@KVF2_ROW{kind}" for kind in ("2", "3", "4")])
        writer.define_class("KVF2_5F", [f"@KVF2_ROW{constants.KDIV_ROW_CORRECTION}",
                                        f"@KVF2_ROW{constants.KDIV_ROW_FINAL}"])
        writer.define_class("KVF2_2345F", ["@KVF2_234", "@KVF2_5F"])
        final_outputs = [out_glyph(digit, operation, carry, final_row=True) for digit in DIGITS
                         for operation, carry in op_carry_tags(final_row=True)]
        # The small CASCADE's view: every glyph but the marks other than the null slot and the final-row cells
        # (so the spacer kd2sp, a mark, is skipped).
        writer.define_class("KMS_CASC2", [constants.KDIV_GLYPH_NULL] + final_outputs)
    except Exception as error:
        raise RuntimeError(f"emit_small_classes failed: {error}") from error


def emit_fraction_classes(writer, max_digits):
    """Emit the classes of display option (c): row-1 reads of a final row, the final-row cell states,
    the two mark filtering sets, the head-4 status outputs and the FREAD wildcard.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        final_tags = op_carry_tags(final_row=True)
        final_outputs = [out_glyph(digit, operation, carry, final_row=True) for digit in DIGITS
                         for operation, carry in final_tags]
        # CASCADE row 1 reads the previous phase's remainder: a final row for fraction phase 1 and on.
        for digit in DIGITS:
            writer.define_class(f"KDIGF_{digit}", [f"@KDIG_{digit}", f"@KFIN_DIG_{digit}"])
        cells = [remainder_cell(value, equal) for value in DIGITS for equal in (0, 1)]
        summaries = [summary_glyph(state) for state in summary_states()]
        decisions = [decision_glyph(state) for state in decision_states()]
        cell_inputs = final_outputs + cells
        cell_values = [digit for digit in DIGITS for _tag in final_tags] + [value for value in DIGITS for _equal in (0, 1)]
        writer.define_class("KCELL_IN", cell_inputs)
        for equal in (0, 1):
            writer.define_class(f"KCELL_E{equal}", [remainder_cell(value, equal) for value in cell_values])
        for value in DIGITS:
            writer.define_class(f"KCD_{value}", [out_glyph(value, operation, carry, final_row=True)
                                                 for operation, carry in final_tags]
                                + [remainder_cell(value, 0), remainder_cell(value, 1)])
        writer.define_class("KC_E1", [remainder_cell(value, 1) for value in DIGITS])
        writer.define_class("KC_ANY", cell_inputs + summaries + decisions)
        writer.define_class("KS_ALL", summaries)
        writer.define_class("KD_ALL", decisions)
        writer.define_class("KTOP_IN", [out_glyph(0, operation, carry, final_row=True)
                                        for operation, carry in final_tags])
        writer.define_class("KD_DONE", decisions[1:])
        writer.define_class("KD_REPEAT", [decision_glyph(repeat_decision(shift))
                                          for shift in range(1, constants.KDIV_FRACTION_DIGITS + 1)])
        for distance in range(1, constants.KDIV_FRACTION_DIGITS):
            writer.define_class(f"KD_REPEAT_GT{distance}",
                                [decision_glyph(repeat_decision(shift))
                                 for shift in range(distance + 1, constants.KDIV_FRACTION_DIGITS + 1)])
        # Mark filtering sets: the null slot alone (QREAD, FREAD), or with every final-row cell state
        # (RREAD and the comparison passes).
        writer.define_class("KMS_NULL", [constants.KDIV_GLYPH_NULL])
        writer.define_class("KMS_CELLS", [constants.KDIV_GLYPH_NULL] + cell_inputs + summaries + decisions)
        # Head 4 (KH_ANY, in head_states order) and its STATUS outputs.
        last_head = constants.KDIV_HEAD_KINDS[-1]
        states = head_states(last_head)
        writer.define_class("KH_ANY", [head_glyph(last_head, partial, sign) for partial, sign in states])
        for status in constants.KDIV_STATUSES:
            writer.define_class(f"KFD_{status}", [fraction_holder(holder_value(partial, sign), status)
                                                  for partial, sign in states])
        for value in DIGITS:
            writer.define_class(f"KFD_SHOWN_{value}", [fraction_holder(value, constants.KDIV_STATUS_PLAIN),
                                                       fraction_holder(value, constants.KDIV_STATUS_CUT)])
            writer.define_class(f"KFD_BARRED_{value}", [fraction_holder(value, constants.KDIV_STATUS_BARRED)])
        writer.define_class("KFD_HIDDEN", [fraction_holder(value, constants.KDIV_STATUS_HIDDEN) for value in DIGITS])
        writer.define_class("KFD_NOT_CUT", [fraction_holder(value, status) for value in DIGITS
                                            for status in constants.KDIV_STATUSES
                                            if status != constants.KDIV_STATUS_CUT])
        fraction_holders = [fraction_holder(value, status) for value in DIGITS for status in constants.KDIV_STATUSES]
        point_holders = [point_holder(status) for status in (constants.KDIV_POINT_INTEGER,
                                                             constants.KDIV_POINT_FRACTION)]
        rods = [quotient_rod(position) for position in range(max_digits, 0, -1)]
        fraction_rods = [fraction_rod(position) for position in range(1, constants.KDIV_FRACTION_DIGITS + 1)]
        writer.define_class("WILD_KFREAD", ["@KH_ANY", constants.KDIV_GLYPH_NULL, constants.KDIV_GLYPH_EQ]
                            + rods + ["@KQR_ALL", constants.KDIV_GLYPH_POINT_ROD] + fraction_rods
                            + fraction_holders + point_holders)
    except Exception as error:
        raise RuntimeError(f"emit_fraction_classes failed: {error}") from error


# ---------------------------------------------------------------------------
# Rules added to shared lookups (TAG, CONFIRM, PAD, ZEROS)
# ---------------------------------------------------------------------------
def emit_tag_equal_rules(writer, div_digits):
    """TAG: '=' of A / B with 2..K digits of B becomes kdEqT (after the one-digit rule).

    Args:
        writer: FeaWriter.
        div_digits: K.
    """
    try:
        for b_length in range(constants.KDIV_MIN_DIVISOR_DIGITS, div_digits + 1):
            b_digits = repeat_class("RAW_DIGIT", b_length)
            writer.rule(f"rsub @RAW_DIGIT @OP_RAW_DIV {b_digits} {constants.GLYPH_EQUAL}' "
                        f"by {constants.KDIV_GLYPH_EQ_TAG}")
    except Exception as error:
        raise RuntimeError(f"emit_tag_equal_rules failed: {error}") from error


def emit_tag_digit_rules(writer, div_digits):
    """TAG: the B digits left of kdEqT carry their position from the right.

    kdEqT was only written when exactly 2..K raw digits sit between the operator and '=', so the
    position never exceeds the length of B.

    Args:
        writer: FeaWriter.
        div_digits: K.
    """
    try:
        writer.rule(f"rsub @RAW_DIGIT' {constants.KDIV_GLYPH_EQ_TAG} by @KDT_1")
        for position in range(1, div_digits):
            writer.rule(f"rsub @RAW_DIGIT' @KDT_{position} by @KDT_{position + 1}")
    except Exception as error:
        raise RuntimeError(f"emit_tag_digit_rules failed: {error}") from error


def emit_tag_operator_rule(writer):
    """TAG: the operator before a tagged multi-digit B is tagged as for a one-digit B.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.rule("rsub @RAW_DIGIT @OP_RAW_DIV' @KDT_ALL by @OPT_DIV")
    except Exception as error:
        raise RuntimeError(f"emit_tag_operator_rule failed: {error}") from error


def emit_confirm_operator_rule(writer):
    """CONFIRM: a tagged '/' or '÷' before a tagged multi-digit B becomes the grid operator.

    Runs after the rule that reverts the operator of an invalid A.

    Args:
        writer: FeaWriter.
    """
    try:
        if sized_grid():
            # grid-a: the first B digit's position is |B|; a 2-digit divisor gets the small grid's operator.
            writer.rule(f"sub @OPT_DIV' @KDT_{constants.KDIV_SMALL_DIGITS} by @KDOP_SMALL")
            writer.rule("sub @OPT_DIV' @KDT_ALL by @KDOP_BIG")
            return
        writer.rule("sub @OPT_DIV' @KDT_ALL by @KDOP")
    except Exception as error:
        raise RuntimeError(f"emit_confirm_operator_rule failed: {error}") from error


def emit_confirm_rules(writer):
    """CONFIRM: B digits after a grid operator are confirmed left to right; '=' learns whether B = 0.

    Backtrack sees the glyphs this pass has rewritten, so a reverted operator reverts every B digit
    and then '='.

    Args:
        writer: FeaWriter.
    """
    try:
        zero_left = glyph_list(["@KDFZ", constants.KDIV_GLYPH_B_ZERO_SO_FAR])
        confirmed_left = glyph_list(["@KDFZ", constants.KDIV_GLYPH_B_ZERO_SO_FAR, "@KDF_ALL", "@KDV"])
        writer.rule("sub @KDOP @KDT_ZERO' by @KDFZ")
        writer.rule("sub @KDOP @KDT_ALL' by @KDF_ALL")
        writer.rule(f"sub {zero_left} @KDT_ZERO' by {constants.KDIV_GLYPH_B_ZERO_SO_FAR}")
        writer.rule(f"sub {confirmed_left} @KDT_ALL' by @KDV_PER_TAG")
        writer.rule("sub @KDT_ALL' by @RAW_PER_KDT")
        writer.rule(f"sub {zero_left} {constants.KDIV_GLYPH_EQ_TAG}' by {constants.KDIV_GLYPH_EQ_ZERO}")
        writer.rule(f"sub {glyph_list(['@KDF_ALL', '@KDV'])} {constants.KDIV_GLYPH_EQ_TAG}' "
                    f"by {constants.KDIV_GLYPH_EQ}")
        writer.rule(f"sub {constants.KDIV_GLYPH_EQ_TAG}' by {constants.GLYPH_EQUAL}")
    except Exception as error:
        raise RuntimeError(f"emit_confirm_rules failed: {error}") from error


def emit_pad_rules(writer, max_digits, div_digits):
    """PAD: B padded to K digits; N slots after the grid operator; after kdEq the quotient rods, the
    point rod, F fraction rods and the marker rod; after kdEqR (ss02) the quotient rods, the 'r' rod and
    K remainder rods; hErr after kdEq0.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K.
    """
    try:
        for position in range(1, div_digits + 1):
            # grid-a: each grid is as wide as its B (|B| = K), so B is never padded.
            padding = [] if split_grid() else [constants.KDIV_GLYPH_B_PAD] * (div_digits - position)
            for value in DIGITS:
                writer.rule(f"sub {b_first(value, position)} by {' '.join(padding + [b_confirmed(value)])}")
            writer.rule(f"sub {b_first_zero(position)} by "
                        f"{' '.join(padding + [constants.KDIV_GLYPH_B_ZERO_SO_FAR])}")
        slots = " ".join(slot(index) for index in range(1, max_digits + 1))
        for raw_glyph in division_raw_operators():
            writer.rule(f"sub {grid_operator(raw_glyph)} by {grid_operator(raw_glyph)} {slots}")
        if sized_grid():
            small_slots = " ".join(small_name(slot(index)) for index in range(1, max_digits + 1))
            for raw_glyph in division_raw_operators():
                operator = small_name(grid_operator(raw_glyph))
                writer.rule(f"sub {operator} by {operator} {small_slots}")
        quotient_rods = [quotient_rod(position) for position in range(max_digits, 0, -1)]
        decimal_rods = ([constants.KDIV_GLYPH_POINT_ROD]
                        + [fraction_rod(position) for position in range(1, constants.KDIV_FRACTION_DIGITS + 1)]
                        + [constants.KDIV_GLYPH_MARKER_ROD])
        remainder_rods = [constants.KDIV_GLYPH_REMAINDER_TOP] + [constants.KDIV_GLYPH_REMAINDER_ROD] * div_digits
        writer.rule(f"sub {constants.KDIV_GLYPH_EQ} by {constants.KDIV_GLYPH_EQ} {' '.join(quotient_rods + decimal_rods)}")
        writer.rule(f"sub {constants.KDIV_GLYPH_EQ_REMAINDER} by {constants.KDIV_GLYPH_EQ_REMAINDER} "
                    f"{' '.join(quotient_rods + remainder_rods)}")
        writer.rule(f"sub {constants.KDIV_GLYPH_EQ_ZERO} by {constants.KDIV_GLYPH_EQ_ZERO} {inventory.HIDDEN_ERROR}")
    except Exception as error:
        raise RuntimeError(f"emit_pad_rules failed: {error}") from error


def emit_unpad_nested(writer, max_digits):
    """Emit KDIV_UNPAD_A (nested Type 1, v3-compact trim): the first A digit aF{v}_{p} becomes aV{v}, so PAD
    adds no padding before it.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_KDIV_UNPAD_A)
        for position in range(1, max_digits + 1):
            for value in DIGITS:
                writer.rule(f"sub aF{value}_{position} by aV{value}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_unpad_nested failed: {error}") from error


def emit_unpad_rules(writer, max_digits):
    """PAD_OPERANDS (v3-compact trim): the first digit of a grid division's A (p digits, then the grid operator)
    calls KDIV_UNPAD_A. One rule per p; the rules differ only in their input class and lookahead length, so
    feaLib can keep them in one class-based subtable.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.line(f"{INDENT}subtable;")
        for position in range(1, max_digits + 1):
            run = repeat_class("AV", position - 1)
            writer.rule(f"sub @AF_P{position}' lookup {constants.LOOKUP_KDIV_UNPAD_A} {run} @KDOP".replace("  ", " "))
    except Exception as error:
        raise RuntimeError(f"emit_unpad_rules failed: {error}") from error


def emit_zero_rules(writer):
    """ZEROS: the grid's quotient (and, in the ss02 layout, remainder) become hidden final glyphs.

    The fraction, the point and the marker are already hidden final glyphs (KDIV_FREAD).
    Leading quotient zeros become blanks (bq, left of the result). 'r' follows the quotient when
    the remainder is not 0, and the leading zeros of the remainder after it become the empty result
    glyph hNull (sealed and revealed like a digit, so the result stays one unbroken run). A zero
    remainder leaves only blanks after the quotient (trailing, after SEAL's END).

    Args:
        writer: FeaWriter.
    """
    try:
        blank = inventory.GLYPH_BLANK
        hidden_digits = [f"{inventory.HIDDEN_PREFIX}{value}" for value in DIGITS]
        grid_equals = [constants.KDIV_GLYPH_EQ, constants.KDIV_GLYPH_EQ_REMAINDER]
        writer.rule(f"sub {glyph_list(grid_equals + [blank])} {quotient_digit(0)}' @KQR_ALL by {blank}")
        writer.rule(f"sub {constants.KDIV_GLYPH_REMAINDER_TOP}' @KRR_N by {inventory.HIDDEN_REMAINDER}")
        writer.rule(f"sub {constants.KDIV_GLYPH_REMAINDER_TOP}' by {blank}")
        after_r = glyph_list([inventory.HIDDEN_REMAINDER, constants.KDIV_HIDDEN_NULL])
        writer.rule(f"sub {after_r} @KRR_ZERO' by {constants.KDIV_HIDDEN_NULL}")
        writer.rule(f"sub {blank} @KRR_ALL' by {blank}")
        writer.rule(f"sub @KQR_ALL' by {glyph_list(hidden_digits)}")
        writer.rule(f"sub @KRR_ALL' by {glyph_list([hidden for hidden in hidden_digits for _flag in (0, 1)])}")
    except Exception as error:
        raise RuntimeError(f"emit_zero_rules failed: {error}") from error


def emit_form(writer):
    """Emit KDIV_FORM (Type 1, under ss02 only, after CONFIRM): kdEq becomes kdEqR, so PAD lays out the
    remainder form (`q r rem`) instead of the decimal.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_KDIV_FORM)
        writer.rule(f"sub {constants.KDIV_GLYPH_EQ} by {constants.KDIV_GLYPH_EQ_REMAINDER}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_form failed: {error}") from error


# ---------------------------------------------------------------------------
# The grid lookups
# ---------------------------------------------------------------------------
def uses_null_pass(copy_null, div_trim):
    """Return True if a build gets KDIV_NULLS (speed-copy): copy_null is not v32 and the v3-compact trim is on
    (without the trim A is padded and no slot is ever left for KDIV_COPY's fallback).

    Args:
        copy_null: constants.COPY_NULL_CHOICES, or None for constants.DEFAULT_COPY_NULL.
        div_trim: the v3-compact trims.
    """
    try:
        if copy_null is None:
            copy_null = constants.DEFAULT_COPY_NULL
        return bool(div_trim) and copy_null != constants.COPY_NULL_V32
    except Exception as error:
        raise RuntimeError(f"uses_null_pass({copy_null}) failed: {error}") from error


def emit_null_slot_nested(writer, max_digits):
    """Emit KDIV_NULL_SLOT (nested Type 1, speed-copy): every slot becomes the null slot. Only KDIV_NULLS calls it.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        slots = [slot(index) for index in range(1, max_digits + 1)]
        if sized_grid():
            # v3.3-speed: a 2-digit divisor's slots (kd2slot{t}) are nulled like kdslot{t} (KDIV_COPY's fallback
            # lists both).
            slots += small_names(slots)
        writer.begin_lookup(constants.LOOKUP_KDIV_NULL_SLOT)
        writer.rule(f"sub {glyph_list(slots)} by {constants.KDIV_GLYPH_NULL}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_null_slot_nested failed: {error}") from error


def emit_nulls(writer, max_digits, copy_null):
    """Emit KDIV_NULLS (Type 6, forward, speed-copy): the slots KDIV_COPY would make null become null first.

    Slot t keeps its glyph if KDIV_COPY's own context matches it: A's padding or a digit at distance 2t, every
    glyph between in KDIV_COPY's wildcard (here WILD_KNULL, which adds the null slot: the pass runs left to right,
    so a slot left of t may already be null; it was a slot, a wildcard, in KDIV_COPY's view). That is one ignore
    rule per slot, one walk. Every other slot calls KDIV_NULL_SLOT, which is exactly what KDIV_COPY's fallback
    would do. A slot this pass leaves (a cut budget, a refused nested call) still meets KDIV_COPY unchanged.

    Args:
        writer: FeaWriter.
        max_digits: N.
        copy_null: constants.COPY_NULL_PREPASS, or COPY_NULL_CHAIN (first: a slot right after a null slot becomes
            null with no walk; in a grid division the slots are consecutive, so slot t-1 null means t-1 > |A|).
    """
    try:
        sized = sized_grid()
        slots = [slot(index) for index in range(1, max_digits + 1)]
        # v3.3-speed: with the shared grid, kd2slot{t} has exactly kdslot{t}'s KDIV_COPY rules (the same subtables,
        # input class [kdslot{t} kd2slot{t}]), so each rule here takes both glyphs in the same way.
        later_slots = slots[1:] + (small_names(slots[1:]) if sized else [])
        all_slots = slots + (small_names(slots) if sized else [])
        writer.begin_lookup(constants.LOOKUP_KDIV_NULLS)
        if copy_null == constants.COPY_NULL_CHAIN:
            writer.rule(f"sub {constants.KDIV_GLYPH_NULL} {glyph_list(later_slots)}' "
                        f"lookup {constants.LOOKUP_KDIV_NULL_SLOT}")
        for slot_index in range(1, max_digits + 1):
            wildcards = repeat_class(constants.KDIV_CLASS_WILD_NULL, 2 * slot_index - 1)
            slot_glyphs = glyph_list([slot(slot_index), small_name(slot(slot_index))]) if sized else slot(slot_index)
            writer.rule(f"ignore sub @{constants.KDIV_CLASS_COPY_SOURCE} {wildcards} {slot_glyphs}'")
        writer.rule(f"sub {glyph_list(all_slots)}' lookup {constants.LOOKUP_KDIV_NULL_SLOT}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_nulls failed: {error}") from error


def emit_copy(writer, max_digits, div_trim=False, copy_null=None):
    """Emit KDIV_COPY (Type 8): slot t after the operator reads A position t at distance 2t.

    A is padded to exactly N digits, so position t is the t-th glyph left of the operator and slot
    t the t-th glyph right of it. Padding becomes a null slot (no phase). Slot 1 (the last phase)
    gets its own copied glyph, so that its block's correction row is the final row.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_trim: v3-compact: a grid division's A is not padded, so a slot past A's first digit finds no
            pad; one context-free fallback (the last subtable) makes every slot no digit rule read a null
            slot. A slot that PAD made always has its A converted (PAD meets A before the operator), so
            only slots t > |A| reach the fallback.
        copy_null: constants.COPY_NULL_CHOICES (speed-copy). With KDIV_NULLS the wildcard also lists the null
            slot (WILD_KNULL) and the padding rule of each slot comes after its ten digit rules (the eleven
            read the same glyph, so they are exclusive; a grid division's A has no padding since the trim).
            The fallback stays: it is what a slot KDIV_NULLS left (a cut budget) still meets.
    """
    try:
        null_pass = uses_null_pass(copy_null, div_trim)
        wild_class = constants.KDIV_CLASS_WILD_NULL if null_pass else "WILD_KCOPY"
        writer.begin_lookup(constants.LOOKUP_KDIV_COPY)
        sized = sized_grid()
        for slot_index in range(1, max_digits + 1):
            wildcards = repeat_class(wild_class, 2 * slot_index - 1)
            prefix = constants.KDIV_PREFIX_COPIED_LAST if slot_index == 1 else constants.KDIV_PREFIX_COPIED
            # grid-a / speed-dummy: the small grid's slot t shares the rules of slot t (same context) and copies
            # into its own family, so KDIV_EXPAND knows the block width.
            slot_glyphs = glyph_list([slot(slot_index), small_name(slot(slot_index))]) if sized else slot(slot_index)
            null_output = glyph_list([constants.KDIV_GLYPH_NULL] * 2) if sized else constants.KDIV_GLYPH_NULL
            pad_rule = f"rsub {inventory.GLYPH_PAD_A} {wildcards} {slot_glyphs}' by {null_output}"
            if not null_pass:
                writer.rule(pad_rule)
            for value in DIGITS:
                copied = f"{prefix}{value}"
                output = glyph_list([copied, small_name(copied)]) if sized else copied
                writer.rule(f"rsub aV{value} {wildcards} {slot_glyphs}' by {output}")
            if null_pass:
                writer.rule(pad_rule)
        if div_trim:
            slots = [slot(index) for index in range(1, max_digits + 1)]
            if sized:
                slots += small_names(slots)
            writer.rule(f"rsub {glyph_list(slots)}' by {glyph_list([constants.KDIV_GLYPH_NULL] * len(slots))}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_copy failed: {error}") from error


def row_cells(row_kind, div_digits):
    """Return the K+2 blank cells of one row, c_{K+1} .. c_0 (the top two have b = 0).

    Args:
        row_kind: a KDIV_ROW_KINDS entry.
        div_digits: K.
    """
    try:
        top = cell_name(constants.KDIV_PREFIX_BLANK_TOP, row_kind)
        body = cell_name(constants.KDIV_PREFIX_BLANK, row_kind)
        return [top, top] + [body] * div_digits
    except Exception as error:
        raise RuntimeError(f"row_cells({row_kind}) failed: {error}") from error


def phase_block(value, div_digits, final_block, div_trim=False):
    """Return the glyph sequence of one phase block.

    Args:
        value: the phase's dividend digit.
        div_digits: K.
        final_block: True for slot 1 and the fraction phases, whose correction row is the final row.
        div_trim: v3-compact: no dividend glyph; row 1's c_0 (the last cell) carries the dividend digit.
    """
    try:
        correction_kind = constants.KDIV_ROW_FINAL if final_block else constants.KDIV_ROW_CORRECTION
        sequence = row_cells(correction_kind, div_digits)
        for head_kind in reversed(constants.KDIV_HEAD_KINDS):
            sequence += [head_blank(head_kind)] + row_cells(head_kind, div_digits)
        if div_trim:
            sequence[-1] = c0_blank(value)
        else:
            sequence.append(dividend(value))
        return sequence
    except Exception as error:
        raise RuntimeError(f"phase_block({value}) failed: {error}") from error


def shared_phase_block(value, final_block):
    """Return the block of a 2-digit divisor in the shared mode (grid-a): the K = 3 trimmed block (29 glyphs) with
    the top cell c_{K+1} of every row replaced by a dummy (kd2x; kd2xF in a final row). FILL_B leaves the dummies
    alone (they are no FILL_B input), the K = 3 CASCADE computes c_K .. c_0 as for any B < 100 (b_2 = 0 from the
    pad), and one CASCADE rule sets each dummy from c_K's sign (ten's complement over K + 1 = 4 digits: the K = 2
    algorithm), so the row heads read the sign they would read on a K = 2 grid.

    Args:
        value: the phase's dividend digit.
        final_block: True for slot 1 and the fraction phases.
    """
    try:
        big_digits = constants.KDIV_SMALL_DIGITS + 1
        block = phase_block(value, big_digits, final_block, True)
        row_length = big_digits + 2
        final_kind = constants.KDIV_ROW_FINAL if final_block else constants.KDIV_ROW_CORRECTION
        heads = [head_blank(kind) for kind in constants.KDIV_HEAD_KINDS]
        result = []
        at_row_start = True
        for name in block:
            if at_row_start:
                is_final = name == cell_name(constants.KDIV_PREFIX_BLANK_TOP, final_kind) and final_block
                result.append(constants.KDIV_GLYPH_DUMMY_FINAL if is_final else constants.KDIV_GLYPH_DUMMY)
                at_row_start = False
                continue
            result.append(name)
            at_row_start = name in heads
        if len(result) != 5 * row_length + len(heads) or result.count(constants.KDIV_GLYPH_DUMMY_FINAL) != (
                1 if final_block else 0):
            raise ValueError(f"unexpected block layout {result}")
        return result
    except Exception as error:
        raise RuntimeError(f"shared_phase_block({value}) failed: {error}") from error


def small_phase_block(value, final_block):
    """Return one phase block of the small grid (grid-a, K = 2, trimmed: 24 glyphs). A final block starts with the
    spacer kd2sp: a mark that FILL_B and the small CASCADE skip and KDIV_SPACER turns into a zero final cell, so
    the final row then shows K + 3 = 5 cells like a K = 3 final row (c_{K+1} and c_K of a final row are 0).

    Args:
        value: the phase's dividend digit.
        final_block: True for slot 1 and the fraction phases.
    """
    try:
        if shared_grid():
            return shared_phase_block(value, final_block)
        block = small_names(phase_block(value, constants.KDIV_SMALL_DIGITS, final_block, True))
        return [constants.KDIV_GLYPH_SPACER] + block if final_block else block
    except Exception as error:
        raise RuntimeError(f"small_phase_block({value}) failed: {error}") from error


def emit_expand(writer, div_digits, div_trim=False):
    """Emit KDIV_EXPAND (Type 2): every copied slot becomes its phase block; slot 1 (the last integer
    phase) also gets the F fraction phases (dividend 0) on its left. Slot 1 and every fraction phase
    end in a final row.

    Args:
        writer: FeaWriter.
        div_digits: K.
        div_trim: v3-compact: blocks of 5K+14 glyphs (no dividend glyph).
    """
    try:
        writer.begin_lookup(constants.LOOKUP_KDIV_EXPAND)
        fraction_phases = []
        for _phase in range(constants.KDIV_FRACTION_DIGITS):
            fraction_phases += phase_block(0, div_digits, True, div_trim)
        for value in DIGITS:
            for prefix, final_block in ((constants.KDIV_PREFIX_COPIED, False),
                                        (constants.KDIV_PREFIX_COPIED_LAST, True)):
                leading = fraction_phases if final_block else []
                writer.rule(f"sub {prefix}{value} by "
                            f"{' '.join(leading + phase_block(value, div_digits, final_block, div_trim))}")
        if sized_grid():
            small_fraction = []
            for _phase in range(constants.KDIV_FRACTION_DIGITS):
                small_fraction += small_phase_block(0, True)
            for value in DIGITS:
                for prefix, final_block in ((constants.KDIV_PREFIX_COPIED, False),
                                            (constants.KDIV_PREFIX_COPIED_LAST, True)):
                    leading = small_fraction if final_block else []
                    writer.rule(f"sub {small_name(prefix + str(value))} by "
                                f"{' '.join(leading + small_phase_block(value, final_block))}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_expand failed: {error}") from error


def emit_fill_b(writer, div_digits, div_trim=False):
    """Emit KDIV_FILL_B (Type 8, IgnoreMarks): every cell gets its divisor digit b_j.

    The first phase's row 1 reads B at distance K+1 (the null slots are marks and hidden); every
    other row copies b from the same column of the row to its right, at the row stride K+3. The top
    two cells of every row have b = 0 (B < 10^K).

    Args:
        writer: FeaWriter.
        div_digits: K.
        div_trim: v3-compact: with no dividend glyph, row 1 copies from the previous phase's row 5 at K+2
            (its own rules, first: the K+3 rule would read one column off there) and the first phase reads
            B at K.
    """
    try:
        stride = div_digits + 3
        writer.begin_lookup(constants.LOOKUP_KDIV_FILL_B)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_MARKS};")
        top_outputs = glyph_list([cell_name(constants.KDIV_PREFIX_FILLED, kind, 0)
                                  for kind in constants.KDIV_ROW_KINDS])
        writer.rule(f"rsub @KVBT_ALL' by {top_outputs}")
        copy_wildcards = repeat_class("WILD_KFILLB", stride - 1)
        read_wildcards = repeat_class("WILD_KFILLB_B", div_digits - (1 if div_trim else 0))
        if div_trim:
            row1_wildcards = repeat_class("WILD_KFILLB", stride - 2)
            for value in DIGITS:
                writer.rule(f"rsub @KVB_R1' {row1_wildcards} @KVF_B{value} by @KVF_R1_B{value}")
        for value in DIGITS:
            writer.rule(f"rsub @KVB_ALL' {copy_wildcards} @KVF_B{value} by @KVF_B{value}")
        for value in DIGITS:
            writer.rule(f"rsub @KVB_ALL' {read_wildcards} @KB_SRC{value} by @KVF_B{value}")
        if split_grid():
            emit_small_fill_b(writer)
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fill_b failed: {error}") from error


def emit_small_fill_b(writer):
    """Emit the small grid's FILL_B rules (grid-a, K = 2, trimmed), inside KDIV_FILL_B (IgnoreMarks, so the spacer
    is skipped): the same four kinds of rule as the K = 3 grid at the K = 2 strides. Their inputs are the small
    grid's blank cells only, so no K = 3 cell can match them and no small cell matches a K = 3 rule.

    Args:
        writer: FeaWriter.
    """
    try:
        small_digits = constants.KDIV_SMALL_DIGITS
        stride = small_digits + 3
        top_outputs = glyph_list(small_names(cell_name(constants.KDIV_PREFIX_FILLED, kind, 0)
                                             for kind in constants.KDIV_ROW_KINDS))
        writer.rule(f"rsub @KVBT2_ALL' by {top_outputs}")
        row1_wildcards = repeat_class("WILD_KFILLB2", stride - 2)
        for value in DIGITS:
            writer.rule(f"rsub @KVB2_R1' {row1_wildcards} @KVF2_B{value} by @KVF2_R1_B{value}")
        copy_wildcards = repeat_class("WILD_KFILLB2", stride - 1)
        for value in DIGITS:
            writer.rule(f"rsub @KVB2_ALL' {copy_wildcards} @KVF2_B{value} by @KVF2_B{value}")
        read_wildcards = repeat_class("WILD_KFILLB2_B", small_digits - 1)
        for value in DIGITS:
            writer.rule(f"rsub @KVB2_ALL' {read_wildcards} @KB_SRC{value} by @KVF2_B{value}")
    except Exception as error:
        raise RuntimeError(f"emit_small_fill_b failed: {error}") from error


def sign_of(operation):
    """Return the multiplier of an operation (sub -1, add +1, idle 0).

    Args:
        operation: KDIV_OP_SUB, KDIV_OP_ADD or KDIV_OP_IDLE.
    """
    try:
        return {constants.KDIV_OP_SUB: -1, constants.KDIV_OP_ADD: 1, constants.KDIV_OP_IDLE: 0}[operation]
    except Exception as error:
        raise RuntimeError(f"sign_of({operation}) failed: {error}") from error


def cell_outputs(input_kinds, x_value, operation, carry_in):
    """Return the CASCADE output class for the filled cells of ``input_kinds`` (kind-major, b-minor).

    total = x + op * w * b + carry_in; the cell keeps total mod 10 and passes (op, floor(total / 10))
    left. Combinations that cannot occur map to a harmless idle glyph.

    Args:
        input_kinds: row kinds of the input class, in class order.
        x_value: the previous row's digit in this column.
        operation: the row's operation.
        carry_in: signed carry from the right neighbour.
    """
    try:
        outputs = []
        for kind in input_kinds:
            final_row = kind == constants.KDIV_ROW_FINAL
            allowed = op_carry_tags(final_row=final_row)
            for b_value in DIGITS:
                total = x_value + sign_of(operation) * constants.KDIV_ROW_WEIGHT[kind] * b_value + carry_in
                digit = total % constants.RADIX
                carry_out = (total - digit) // constants.RADIX
                if (operation, carry_out) not in allowed:
                    outputs.append(out_glyph(digit, constants.KDIV_OP_IDLE, 0, final_row=final_row))
                    continue
                outputs.append(out_glyph(digit, operation, carry_out, final_row=final_row))
        return glyph_list(outputs)
    except Exception as error:
        raise RuntimeError(f"cell_outputs failed: {error}") from error


def family_head_blank(head_kind, small):
    """Return the blank head of a row in the K = 3 grid or (grid-a) the small grid.

    Args:
        head_kind: "1".."4".
        small: True for the small grid's name.
    """
    try:
        return small_name(head_blank(head_kind)) if small else head_blank(head_kind)
    except Exception as error:
        raise RuntimeError(f"family_head_blank({head_kind}) failed: {error}") from error


def ordered_tags(tags, grid_order):
    """Return the (operation, carry) tags in the order of their CASCADE subtables.

    Args:
        tags: the tags of a group of mutually exclusive rules, in v3.1's order.
        grid_order: constants.GRID_ORDER_CHOICES; frequency puts constants.KDIV_FREQUENT_TAGS first (grid-b B0),
            the others after them in v3.1's order.
    """
    try:
        if grid_order != constants.GRID_ORDER_FREQUENCY:
            return list(tags)
        ranking = {tag: rank for rank, tag in enumerate(constants.KDIV_FREQUENT_TAGS)}
        unranked = len(ranking)
        return sorted(tags, key=lambda tag: (ranking.get(tag, unranked), tags.index(tag)))
    except Exception as error:
        raise RuntimeError(f"ordered_tags failed: {error}") from error


def ordered_digits(grid_order):
    """Return the digits in the order of their CASCADE subtables (v3.1: 0..9; frequency: most often read first).

    Args:
        grid_order: constants.GRID_ORDER_CHOICES.
    """
    try:
        if grid_order != constants.GRID_ORDER_FREQUENCY:
            return list(DIGITS)
        return list(constants.KDIV_FREQUENT_DIGITS)
    except Exception as error:
        raise RuntimeError(f"ordered_digits failed: {error}") from error


def emit_cascade(writer, div_digits, div_trim=False, grid_order=constants.DEFAULT_GRID_ORDER, small=False):
    """Emit KDIV_CASCADE (Type 8): every row of every phase, and every row head, in one pass.

    Type 8 meets the blocks first phase first, the rows of a block in order, and the cells of a row
    least significant first, so every value a cell needs is already computed (raster-scan lemma,
    research/05 §6.3, mirrored): its right neighbour's (op, carry) at distance 1, the previous row's
    digit at distance K+3 (the row stride), or for row 1 the previous phase's remainder one column
    lower at K+4 (x 10 + the dividend digit, which sits right of c_0); for fraction phase 1 and on that
    remainder is a final row (KDIGF).

    Args:
        writer: FeaWriter.
        div_digits: K.
        div_trim: v3-compact: row 1's c_0 carries its dividend digit (one context-free rule), and row 1's c_j
            reads the previous phase's remainder at K+3 (no dividend glyph between the blocks).
        grid_order: constants.GRID_ORDER_CHOICES (grid-b B0): the order of the subtables inside each group of
            mutually exclusive rules (disjoint neighbour tags, disjoint digit classes); the groups keep their order.
        small: grid-a: emit KDIV_CASCADE2, the same rules for the small grid (K = 2): its own cell classes
            (KVF2_*) and head blanks as inputs, the shared outputs as context, and a view that skips the spacer.
    """
    try:
        digits = ordered_digits(grid_order)
        sub_tags = ordered_tags([tag for tag in op_carry_tags() if tag[0] == constants.KDIV_OP_SUB], grid_order)
        kinds_234 = ("2", "3", "4")
        kinds_5f = (constants.KDIV_ROW_CORRECTION, constants.KDIV_ROW_FINAL)
        kinds_2345f = kinds_234 + kinds_5f
        same_row = repeat_class("WILD_KCASC", div_digits + 1)
        shifted = repeat_class("WILD_KCASC", div_digits + (1 if div_trim else 2))
        family = "KVF2_" if small else "KVF_"
        writer.begin_lookup(constants.LOOKUP_KDIV_CASCADE_SMALL if small else constants.LOOKUP_KDIV_CASCADE)
        if small:
            writer.line(f"{INDENT}lookupflag UseMarkFilteringSet @KMS_CASC2;")
        # Row 1, c_0: the dividend digit is the right neighbour (trim: c_0 itself); row 1 always subtracts 8B.
        if div_trim:
            outputs = " ".join(cell_outputs(('1',), value, constants.KDIV_OP_SUB, 0)[1:-1] for value in DIGITS)
            writer.rule(f"rsub @{family}C0' by [{outputs}]")
        for value in DIGITS if not div_trim else ():
            writer.rule(f"rsub @{family}ROW1' {dividend(value)} "
                        f"by {cell_outputs(('1',), value, constants.KDIV_OP_SUB, 0)}")
        # Row 1, c_j: the previous phase's remainder digit c_{j-1}; the first phase reads 0.
        for operation, carry in sub_tags:
            neighbour = f"@KOPC_{tag_name(operation, carry)}"
            for value in digits:
                writer.rule(f"rsub @{family}ROW1' {neighbour} {shifted} @KDIGF_{value} "
                            f"by {cell_outputs(('1',), value, operation, carry)}")
            writer.rule(f"rsub @{family}ROW1' {neighbour} by {cell_outputs(('1',), 0, operation, carry)}")
        # Rows 2..4, c_0: the head of the row to the right gives the sign, hence the operation.
        for kind in kinds_234:
            previous_head = constants.KDIV_HEAD_KINDS[int(kind) - 2]
            for sign in (0, 1):
                operation = constants.KDIV_OP_ADD if sign else constants.KDIV_OP_SUB
                for value in digits:
                    writer.rule(f"rsub @{family}ROW{kind}' @KH{previous_head}_S{sign} {same_row} @KDIG_{value} "
                                f"by {cell_outputs((kind,), value, operation, 0)}")
        # Row 5 (and the final row), c_0: add B back if row 4 is negative, else idle.
        for sign in (0, 1):
            operation = constants.KDIV_OP_ADD if sign else constants.KDIV_OP_IDLE
            for value in digits:
                writer.rule(f"rsub @{family}5F' @KH4_S{sign} {same_row} @KDIG_{value} "
                            f"by {cell_outputs(kinds_5f, value, operation, 0)}")
        # Rows 2..5 and final, c_j: the right neighbour's (op, carry) and the previous row's digit.
        for operation, carry in ordered_tags(op_carry_tags(), grid_order):
            neighbour = f"@KOPC_{tag_name(operation, carry)}"
            for value in digits:
                writer.rule(f"rsub @{family}2345F' {neighbour} {same_row} @KDIG_{value} "
                            f"by {cell_outputs(kinds_2345f, value, operation, carry)}")
        if shared_grid() and not small:
            # grid-a shared mode: a small block's dummy top cell copies c_K's sign (its right neighbour, done);
            # in a final row it is the zero top cell (r < B < 100).
            negative = out_glyph(constants.RADIX - 1, constants.KDIV_OP_IDLE, 0)
            non_negative = out_glyph(0, constants.KDIV_OP_IDLE, 0)
            writer.rule(f"rsub {constants.KDIV_GLYPH_DUMMY}' @KDIV_NEG by {negative}")
            writer.rule(f"rsub {constants.KDIV_GLYPH_DUMMY}' @KDIV_NONNEG by {non_negative}")
            writer.rule(f"rsub {constants.KDIV_GLYPH_DUMMY_FINAL}' by "
                        f"{out_glyph(0, constants.KDIV_OP_IDLE, 0, final_row=True)}")
        # Heads: row r's sign (top digit >= 5) and the partial quotient.
        first_head = constants.KDIV_HEAD_KINDS[0]
        first_weight = constants.KDIV_TRIAL_WEIGHTS[0]
        writer.rule(f"rsub {family_head_blank(first_head, small)}' @KDIV_NEG by {head_glyph(first_head, first_weight, 1)}")
        writer.rule(f"rsub {family_head_blank(first_head, small)}' @KDIV_NONNEG by {head_glyph(first_head, first_weight, 0)}")
        for head_index in range(1, len(constants.KDIV_HEAD_KINDS)):
            head_kind = constants.KDIV_HEAD_KINDS[head_index]
            previous_kind = constants.KDIV_HEAD_KINDS[head_index - 1]
            weight = constants.KDIV_TRIAL_WEIGHTS[head_index]
            for partial, sign in head_states(previous_kind):
                new_partial = partial - weight if sign else partial + weight
                previous_glyph = head_glyph(previous_kind, partial, sign)
                for row_sign, sign_class in ((1, "@KDIV_NEG"), (0, "@KDIV_NONNEG")):
                    writer.rule(f"rsub {family_head_blank(head_kind, small)}' {sign_class} {same_row} {previous_glyph} "
                                f"by {head_glyph(head_kind, new_partial, row_sign)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_cascade failed: {error}") from error


def emit_qread(writer, max_digits):
    """Emit KDIV_QREAD (Type 8, IgnoreLigatures): quotient rod p reads head 4 of slot p.

    In this view (IgnoreLigatures, the null slot the only mark) only the operator, the head-4
    holders, the N-|A| null slots, '=' and the rods are visible: holder p is N-p+1 glyphs left of '='
    and rod p is N-p+1 glyphs right of it.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_KDIV_QREAD)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES} UseMarkFilteringSet @KMS_NULL;")
        for position in range(1, max_digits + 1):
            distance = 2 * (max_digits - position + 1)
            wildcards = repeat_class("WILD_KQREAD", distance - 1)
            rod = quotient_rod(position)
            writer.rule(f"rsub {constants.KDIV_GLYPH_NULL} {wildcards} {rod}' by {quotient_digit(0)}")
            for value in DIGITS:
                writer.rule(f"rsub @KH4_Q{value} {wildcards} {rod}' by {quotient_digit(value)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_qread failed: {error}") from error


def emit_rread(writer, max_digits, div_digits):
    """Emit KDIV_RREAD (Type 8, IgnoreLigatures, marks: null slot and cells): remainder rod j (ss02
    layout) reads slot 1's final-row c_j.

    Distance 2N+K+2 for every j (the fraction phases are left of slot 1). Each rod also records whether
    a nonzero remainder digit is at or
    right of it (its right neighbour, already rewritten), so ZEROS can place 'r' and blank a zero
    remainder.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K.
    """
    try:
        wildcards = repeat_class("WILD_KRREAD", 2 * max_digits + div_digits + 1)
        rod = constants.KDIV_GLYPH_REMAINDER_ROD
        writer.begin_lookup(constants.LOOKUP_KDIV_RREAD)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES} UseMarkFilteringSet @KMS_CELLS;")
        for value in DIGITS:
            writer.rule(f"rsub @KFIN_DIG_{value} {wildcards} {rod}' @KRR_N "
                        f"by {remainder_digit(value, constants.KDIV_FLAG_NONZERO)}")
        for value in DIGITS:
            flag = constants.KDIV_FLAG_NONZERO if value else constants.KDIV_FLAG_ZERO
            writer.rule(f"rsub @KFIN_DIG_{value} {wildcards} {rod}' by {remainder_digit(value, flag)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_rread failed: {error}") from error


def comparison_view(writer):
    """Write the lookup flag of the comparison passes: IgnoreLigatures, marks: the final-row cells.

    In this view a phase is its K+2 final-row cells and its head 4: [c_{K+1} c_K c_{K-1} .. c_0] h4,
    a stride of K+3 glyphs. Rows 1..4, heads 1..3 and the dividend are ligatures (hidden); the
    correction rows of the integer phases 2..|A| are ligatures too, so only slot 1 and the fraction
    phases show cells, and the rules spell out every glyph between two phases (no wildcards): a rule can
    never reach a phase of another expression.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES} UseMarkFilteringSet @KMS_CELLS;")
    except Exception as error:
        raise RuntimeError(f"comparison_view failed: {error}") from error


def phase_group(div_digits):
    """Return the classes of one whole phase in the comparison view: K+2 cells, then head 4.

    Args:
        div_digits: K.
    """
    try:
        return ["@KC_ANY"] * (div_digits + 2) + ["@KH_ANY"]
    except Exception as error:
        raise RuntimeError(f"phase_group failed: {error}") from error


def emit_equal_pass(writer, div_digits, shift):
    """Emit KDIV_EQ{shift} (Type 8): every remainder r_j tests r_j = 0 (shift 0) or r_j = r_{j-shift}.

    Right to left, cell c_i of phase j becomes kdc{v}_1 when its digit equals the digit in the same
    column of phase j-shift (shift x (K+3) glyphs to the right) and its right neighbour c_{i-1} is
    kdc_1 from this pass (c_0 has no neighbour condition); else kdc{v}_0. The phase's c_K then reads
    c_{K-1}: all K digits equal. EQ0 writes the summary (kdSz or kdSn); EQ{shift} overwrites it with
    kdS{shift} on a match. Up to the first event the match is unique (r_0 .. r_{J-1} are distinct and
    not 0), so the order of the passes does not matter there. A phase with j < shift finds no phase at
    that distance (the glyph there is not a cell), so it never matches.

    Args:
        writer: FeaWriter.
        div_digits: K.
        shift: 0..F.
    """
    try:
        writer.begin_lookup(f"{constants.LOOKUP_KDIV_EQ_PREFIX}{shift}")
        comparison_view(writer)
        middle = []
        for _phase in range(shift - 1):
            middle += phase_group(div_digits)
        for column in range(div_digits):
            own_tail = (["@KC_E1"] + ["@KC_ANY"] * (column - 1) if column else []) + ["@KH_ANY"]
            if shift == 0:
                writer.rule(f"rsub @KCD_0' {' '.join(own_tail)} by {remainder_cell(0, 1)}")
            else:
                counterpart_lead = ["@KC_ANY"] * (div_digits + 1 - column)
                for value in DIGITS:
                    context = own_tail + middle + counterpart_lead + [f"@KCD_{value}"]
                    writer.rule(f"rsub @KCD_{value}' {' '.join(context)} by {remainder_cell(value, 1)}")
            fallback_tail = ["@KC_ANY"] * column + ["@KH_ANY"]
            writer.rule(f"rsub @KCELL_IN' {' '.join(fallback_tail)} by @KCELL_E0")
        summary_tail = " ".join(["@KC_E1"] + ["@KC_ANY"] * (div_digits - 1) + ["@KH_ANY"])
        if shift == 0:
            writer.rule(f"rsub @KCELL_IN' {summary_tail} by {summary_glyph(constants.KDIV_SUMMARY_ZERO)}")
            plain_tail = " ".join(["@KC_ANY"] * div_digits + ["@KH_ANY"])
            writer.rule(f"rsub @KCELL_IN' {plain_tail} by {summary_glyph(constants.KDIV_SUMMARY_NONE)}")
        else:
            writer.rule(f"rsub @KS_ALL' {summary_tail} by {summary_glyph(str(shift))}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_equal_pass({shift}) failed: {error}") from error


def emit_decide(writer, div_digits):
    """Emit KDIV_DECIDE (Type 8): c_{K+1} of every phase records the first event, right to left
    (slot 1 first, then fraction phase 1, 2, ...).

    post if the previous phase (K+3 glyphs to the right, already rewritten) holds an event or post;
    else from the phase's own summary: pre (none), evZ (r_j = 0: the decimal ends), ev{p}
    (r_j = r_{j-p}: the repetend is the last p digits).

    Args:
        writer: FeaWriter.
        div_digits: K.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_KDIV_DECIDE)
        comparison_view(writer)
        own_tail = " ".join(["@KS_ALL"] + ["@KC_ANY"] * div_digits + ["@KH_ANY"])
        writer.rule(f"rsub @KTOP_IN' {own_tail} @KD_DONE by {decision_glyph(constants.KDIV_DECISION_POST)}")
        writer.rule(f"rsub @KTOP_IN' {summary_glyph(constants.KDIV_SUMMARY_NONE)} "
                    f"by {decision_glyph(constants.KDIV_DECISION_PRE)}")
        writer.rule(f"rsub @KTOP_IN' {summary_glyph(constants.KDIV_SUMMARY_ZERO)} "
                    f"by {decision_glyph(constants.KDIV_DECISION_ZERO)}")
        for shift in range(1, constants.KDIV_FRACTION_DIGITS + 1):
            writer.rule(f"rsub @KTOP_IN' {summary_glyph(str(shift))} by {decision_glyph(repeat_decision(shift))}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_decide failed: {error}") from error


def emit_status(writer, div_digits):
    """Emit KDIV_STATUS (Type 8): head 4 of every fraction phase k becomes its digit and a status.

    hidden after the first event (post); plain at an end (evZ); barred at a repeat (ev{p}: d_J is the
    last repetend digit); before the event (pre): barred if the event phase k+d, d glyph groups to
    the left, repeats with p > d (digit k is inside the repetend d_{J-p+1} .. d_J), else plain; cut for
    phase F when no event happened at all (the operator is its left neighbour). A fraction phase has
    the next phase's decision cell on its right; slot 1 has not, and its head 4 becomes kdptI (r_0 = 0:
    an integer, no point) or kdptF.

    Args:
        writer: FeaWriter.
        div_digits: K.
    """
    try:
        own = ["@KS_ALL"] + ["@KC_ANY"] * div_digits
        own_text = " ".join(own)
        writer.begin_lookup(constants.LOOKUP_KDIV_STATUS)
        comparison_view(writer)
        pre = decision_glyph(constants.KDIV_DECISION_PRE)
        writer.rule(f"rsub {decision_glyph(constants.KDIV_DECISION_POST)} {own_text} @KH_ANY' @KD_ALL "
                    f"by @KFD_{constants.KDIV_STATUS_HIDDEN}")
        writer.rule(f"rsub {decision_glyph(constants.KDIV_DECISION_ZERO)} {own_text} @KH_ANY' @KD_ALL "
                    f"by @KFD_{constants.KDIV_STATUS_PLAIN}")
        writer.rule(f"rsub @KD_REPEAT {own_text} @KH_ANY' @KD_ALL by @KFD_{constants.KDIV_STATUS_BARRED}")
        writer.rule(f"rsub @KDOP {pre} {own_text} @KH_ANY' @KD_ALL by @KFD_{constants.KDIV_STATUS_CUT}")
        for distance in range(1, constants.KDIV_FRACTION_DIGITS):
            backtrack = [f"@KD_REPEAT_GT{distance}"] + own + ["@KH_ANY"]
            for _phase in range(distance - 1):
                backtrack += ["@KD_ALL"] + own + ["@KH_ANY"]
            backtrack += [pre] + own
            writer.rule(f"rsub {' '.join(backtrack)} @KH_ANY' @KD_ALL by @KFD_{constants.KDIV_STATUS_BARRED}")
        writer.rule(f"rsub {pre} {own_text} @KH_ANY' @KD_ALL by @KFD_{constants.KDIV_STATUS_PLAIN}")
        writer.rule(f"rsub {decision_glyph(constants.KDIV_DECISION_ZERO)} {own_text} @KH_ANY' "
                    f"by {point_holder(constants.KDIV_POINT_INTEGER)}")
        writer.rule(f"rsub @KD_ALL {own_text} @KH_ANY' by {point_holder(constants.KDIV_POINT_FRACTION)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_status failed: {error}") from error


def emit_fread(writer, max_digits, grid_order=constants.DEFAULT_GRID_ORDER):
    """Emit KDIV_FREAD (Type 8, IgnoreLigatures, the null slot the only mark): the decimal rods become
    hidden final glyphs.

    In this view the fraction phases show only their head 4: kdfd_k is k glyphs left of slot 1's
    kdpt, which is N glyphs left of '='. Fraction rod k reads kdfd_k at distance 2N+2k+1, the point rod
    reads kdpt at 2N+1, the marker rod reads kdfd_F at 2N+F+F+2. Right to left, the marker rod is
    written first: it becomes the blank unless phase F's status is a proven end (hidden, plain or
    barred), so a digit is never written without its marker. A rod that finds nothing becomes a blank
    (fraction) or the point.

    The context-free fallbacks of the rods (marker, fraction rods, point rod) share one subtable at the end
    (v3.0: 9 fewer subtables, so the sanitizer's 16,384-subtable cap still fits 8 full walks). A Type 8
    lookup tries its subtables in order for each glyph, and no rule after a rod's own rules covers that
    rod, so moving its fallback to the end changes nothing.

    grid-b B0 (``grid_order`` frequency): each fraction rod tries its hidden rule first. Its class (status hidden)
    is disjoint from the shown and barred classes, so the order changes only how many rules a rod walks: a
    rod after the end of an exact decimal (most rods of `17/50=`) walks one rule instead of 21.

    Args:
        writer: FeaWriter.
        max_digits: N.
        grid_order: constants.GRID_ORDER_CHOICES.
    """
    try:
        hidden_first = grid_order == constants.GRID_ORDER_FREQUENCY
        digits = constants.KDIV_FRACTION_DIGITS
        blank = inventory.GLYPH_BLANK
        fallback_inputs, fallback_outputs = [], []
        writer.begin_lookup(constants.LOOKUP_KDIV_FREAD)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES} UseMarkFilteringSet @KMS_NULL;")
        marker_wild = repeat_class("WILD_KFREAD", 2 * max_digits + 2 * digits + 1)
        writer.rule(f"rsub @KFD_NOT_CUT {marker_wild} {constants.KDIV_GLYPH_MARKER_ROD}' by {blank}")
        fallback_inputs.append(constants.KDIV_GLYPH_MARKER_ROD)
        fallback_outputs.append(constants.KDIV_HIDDEN_CUT)
        for position in range(digits, 0, -1):
            wildcards = repeat_class("WILD_KFREAD", 2 * max_digits + 2 * position)
            rod = fraction_rod(position)
            if hidden_first:
                writer.rule(f"rsub @KFD_HIDDEN {wildcards} {rod}' by {blank}")
            for value in DIGITS:
                writer.rule(f"rsub @KFD_SHOWN_{value} {wildcards} {rod}' by {inventory.HIDDEN_PREFIX}{value}")
                writer.rule(f"rsub @KFD_BARRED_{value} {wildcards} {rod}' "
                            f"by {inventory.barred_glyph(inventory.HIDDEN_PREFIX, value)}")
            if not hidden_first:
                writer.rule(f"rsub @KFD_HIDDEN {wildcards} {rod}' by {blank}")
            fallback_inputs.append(rod)
            fallback_outputs.append(blank)
        point_wild = repeat_class("WILD_KFREAD", 2 * max_digits)
        writer.rule(f"rsub {point_holder(constants.KDIV_POINT_INTEGER)} {point_wild} "
                    f"{constants.KDIV_GLYPH_POINT_ROD}' by {blank}")
        fallback_inputs.append(constants.KDIV_GLYPH_POINT_ROD)
        fallback_outputs.append(inventory.HIDDEN_POINT)
        writer.rule(f"rsub [{' '.join(fallback_inputs)}]' by [{' '.join(fallback_outputs)}]")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fread failed: {error}") from error


def emit_spacer(writer):
    """Emit KDIV_SPACER (Type 1, grid-a): the spacer of every small final row becomes a zero final-row cell, so a
    K = 2 final row shows c_{K+1} .. c_0 = 0 0 0 r_1 r_0 like a K = 3 final row, and every later pass (QREAD,
    RREAD, EQ0..EQ8, DECIDE, STATUS, FREAD) reads both grids with the K = 3 rules.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_KDIV_SPACER)
        writer.rule(f"sub {constants.KDIV_GLYPH_SPACER} by "
                    f"{out_glyph(0, constants.KDIV_OP_IDLE, 0, final_row=True)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_spacer failed: {error}") from error


def emit_grid_lookups(writer, max_digits, div_digits, div_trim=False, grid_order=constants.DEFAULT_GRID_ORDER,
                      copy_null=None):
    """Emit the grid lookups in execution order (after MUL_READ, before LOCAL).

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K.
        div_trim: the v3-compact trims (COPY fallback, EXPAND, FILL_B, CASCADE).
        grid_order: constants.GRID_ORDER_CHOICES, the order of CASCADE's exclusive subtables (grid-b B0).
        copy_null: constants.COPY_NULL_CHOICES (speed-copy): KDIV_NULLS before KDIV_COPY unless v32.
    """
    try:
        if uses_null_pass(copy_null, div_trim):
            emit_nulls(writer, max_digits, copy_null or constants.DEFAULT_COPY_NULL)
        emit_copy(writer, max_digits, div_trim, copy_null)
        emit_expand(writer, div_digits, div_trim)
        emit_fill_b(writer, div_digits, div_trim)
        emit_cascade(writer, div_digits, div_trim, grid_order)
        if split_grid():
            emit_cascade(writer, constants.KDIV_SMALL_DIGITS, True, grid_order, small=True)
            emit_spacer(writer)
        emit_qread(writer, max_digits)
        emit_rread(writer, max_digits, div_digits)
        for shift in range(constants.KDIV_FRACTION_DIGITS + 1):
            emit_equal_pass(writer, div_digits, shift)
        emit_decide(writer, div_digits)
        emit_status(writer, div_digits)
        emit_fread(writer, max_digits, grid_order)
    except Exception as error:
        raise RuntimeError(f"emit_grid_lookups failed: {error}") from error


# ---------------------------------------------------------------------------
# GDEF
# ---------------------------------------------------------------------------
def gdef_ligatures(div_digits, div_trim=False):
    """Return the grid glyphs in the GDEF ligature class (hidden from QREAD, RREAD and SEAL).

    B digits and padding, the cells of every non-final row, the heads of rows 1..3 and the
    dividend glyphs. Head 4 (the quotient holder) and the final row stay bases.

    Args:
        div_digits: K.
        div_trim: v3-compact: row 1's c_0 glyphs instead of the dividend glyphs.
    """
    try:
        names = [constants.KDIV_GLYPH_B_PAD] + confirmed_b_glyphs(div_digits)
        for row_kind in constants.KDIV_ROW_KINDS:
            if row_kind == constants.KDIV_ROW_FINAL:
                continue
            names += [cell_name(constants.KDIV_PREFIX_BLANK, row_kind),
                      cell_name(constants.KDIV_PREFIX_BLANK_TOP, row_kind)]
            names += [cell_name(constants.KDIV_PREFIX_FILLED, row_kind, value) for value in DIGITS]
        for head_kind in constants.KDIV_HEAD_KINDS[:-1]:
            names.append(head_blank(head_kind))
            names += [head_glyph(head_kind, partial, sign) for partial, sign in head_states(head_kind)]
        if div_trim:
            names += [c0_blank(value) for value in DIGITS]
            names += [c0_filled(value, b_value) for value in DIGITS for b_value in DIGITS]
        else:
            names += [dividend(value) for value in DIGITS]
        names += [out_glyph(digit, operation, carry) for digit in DIGITS for operation, carry in op_carry_tags()]
        if split_grid():
            names += small_gdef_ligatures()
        if shared_grid():
            names += [constants.KDIV_GLYPH_DUMMY, constants.KDIV_GLYPH_DUMMY_FINAL]
        return names
    except Exception as error:
        raise RuntimeError(f"gdef_ligatures failed: {error}") from error


def small_gdef_ligatures():
    """Return the small grid's (grid-a) GDEF ligatures, as for the K = 3 grid: the cells of every non-final row, the
    blank heads of rows 1..3 and row 1's c_0 glyphs. Its final-row cells, head 4, slots and operators stay bases."""
    try:
        names = []
        for row_kind in constants.KDIV_ROW_KINDS:
            if row_kind == constants.KDIV_ROW_FINAL:
                continue
            names += [cell_name(constants.KDIV_PREFIX_BLANK, row_kind), cell_name(constants.KDIV_PREFIX_BLANK_TOP, row_kind)]
            names += [cell_name(constants.KDIV_PREFIX_FILLED, row_kind, value) for value in DIGITS]
        names += [head_blank(head_kind) for head_kind in constants.KDIV_HEAD_KINDS[:-1]]
        names += [c0_blank(value) for value in DIGITS]
        names += [c0_filled(value, b_value) for value in DIGITS for b_value in DIGITS]
        return small_names(names)
    except Exception as error:
        raise RuntimeError(f"small_gdef_ligatures failed: {error}") from error


def gdef_marks():
    """Return the grid glyphs in the GDEF mark class: the null slot (hidden from FILL_B only) and every
    final-row cell state after CASCADE (shown only to the views whose mark filtering set lists them)."""
    try:
        final_outputs = [out_glyph(digit, operation, carry, final_row=True) for digit in DIGITS
                         for operation, carry in op_carry_tags(final_row=True)]
        cells = [remainder_cell(value, equal) for value in DIGITS for equal in (0, 1)]
        spacer = [constants.KDIV_GLYPH_SPACER] if split_grid() else []
        return ([constants.KDIV_GLYPH_NULL] + final_outputs + cells + [summary_glyph(state) for state in summary_states()]
                + [decision_glyph(state) for state in decision_states()] + spacer)
    except Exception as error:
        raise RuntimeError(f"gdef_marks failed: {error}") from error
