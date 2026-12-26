"""The running-total register of x (v4, decision D67, research/v4-mul-register.md): `--mul-grid register`.

v3.4 multiplies on a grid of |B| rows of N+1 cells (one row per B digit, research/mul-ripple.md). The register
keeps ONE row of 2N+1 cells after '=' and adds a*b_p*10^p into it place by place, so the work per place is
|A|+2 cells, not a whole row of N+1 plus its reads. PAD writes, after the '=' of x (eqX):

    eqX  mZ x N (cells 2N .. N+1)  mBLT (cell N)  mBL x N (cells N-1 .. 0)  mEND

Pipeline (top-level lookups, in LookupList order, between NORMALIZE and the division grid):

    MUL_LOAD_A  Type 8, IgnoreLigatures IgnoreMarks (CONFIRM's B digits bx* are ligatures, mZ a mark): cell
                k < N reads a_k at view distance N+3 (mM{a}_0); the cell just above A's top digit (a pad cell,
                or mBLT when |A| = N) becomes the window's top cell mM0_0; the cells above it become mZ.
    MUL_B_OPEN  Type 1: every bx* becomes mBo{v} (a base glyph that draws v), so the grid view sees B.
    per place p = 0 .. N-1:
      MUL_SHIFT_p Type 6 F2 (p >= 1): a window cell mC takes a from its right neighbour (a moves one cell
                up); the window's bottom cell (right neighbour mF or mEND) retires to mF{d}; the mZ just
                above the window becomes its new top cell.
      MUL_XB_p  Type 6 F2, IgnoreLigatures IgnoreMarks (left to right): for p >= 1 the open B digit next to
                eqX (b_{p-1}) is used up first (mBo -> mBd, a ligature, so the view skips it); then the
                window's top cell (the first cell after eqX in this view) reads the open digit next to eqX,
                b_p, and writes the last-place family mL when OP stands left of it (B's top place); every
                other window cell copies x from its left neighbour. Once B is used up nothing matches.
      MUL_ACC_p Type 8, one subtable per carry-in: s = r + x*a + carry-in (s <= 99, as carry <= x);
                mP -> mC{carry}_{a}_{digit}, mL -> mK{carry}_{digit} (final). At p = 0 every r is 0, so a
                carry is at most 8 and ACC_0 has no carry-in 9 subtable.
    MUL_REG_READ Type 8: the completion chain. From mEND leftwards, mF / mK / mZ become the product rod
                digits xr{d} only next to mEND or an xr; eqX becomes eqXV only next to an xr, i.e. only
                when every cell of the expression is final.

ZEROS, SEAL and REVEAL are v3.4's: ZEROS blanks the leading zeros after eqXV (2N+1 rod digits, as v3.4's
top rod and 2N product rods), SEAL seals from eqX / eqXV. An unfinished register leaves a non-sealable cell
right of '=', so SEAL never starts there (D33). A B of more than N digits still has an open digit left of
b_{N-1} at the last place, so its window never writes mL and the expression shows no result (as v3.4's top rod).
"""

import constants
import glyph_inventory as inventory

DIGITS = range(constants.RADIX)
INDENT = "    "
CLASS_B_OPEN = "MRB_OPEN"               # every open B digit mBo*
CLASS_B_VALUE = "MRB_{value}"            # the open B digit of value v
CLASS_PRODUCT_X = "MRPX_{value}"         # mP{x}_*
CLASS_LAST_X = "MRLX_{value}"            # mL{x}_*
CLASS_RIGHT_A = "MRRA_{value}"           # mC*_{a}_*: a right neighbour holding a = value
CLASS_CARRY_IN = "MRCIN_{carry}"         # every right neighbour that passes carry c
CLASS_WINDOW = "MRM"
CLASS_OPEN = "MR_OPEN"
CLASS_CARRIED = "MRC"
CLASS_FINAL_END = "MRFE"
CLASS_LOAD_WILD = "MRW_LOAD"
CLASS_A_DIGIT = "MRA_DIGIT"
CLASS_B_CONFIRMED = "BX_ALL"
CLASS_OPERATOR = "OPV_MUL"
CLASS_ROD_DIGITS = "XR_ALL"
TYPE_CHAIN_CONTEXT = 6
CHAIN_FORMAT_CLASSES = 2


def is_register():
    """Return True when this build multiplies with the register (constants.MUL_GRID_STATE)."""
    try:
        return constants.MUL_GRID_STATE["mode"] == constants.MUL_GRID_REGISTER
    except Exception as error:
        raise RuntimeError(f"is_register failed: {error}") from error


def glyph_list(names):
    """Format glyph names as an inline feature-file class ``[a b c]``.

    Args:
        names: iterable of glyph names or @class references.
    """
    try:
        return "[" + " ".join(names) + "]"
    except Exception as error:
        raise RuntimeError(f"glyph_list failed: {error}") from error


def repeat(element, count):
    """Return ``count`` copies of one context element separated by spaces.

    Args:
        element: glyph name or @class reference.
        count: number of copies (0 gives an empty string).
    """
    try:
        return " ".join([element] * count)
    except Exception as error:
        raise RuntimeError(f"repeat({element}) failed: {error}") from error


def open_b(value):
    """Return the open (not yet used) B digit glyph of value ``value``.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.MULR_PREFIX_B_OPEN}{value}"
    except Exception as error:
        raise RuntimeError(f"open_b({value}) failed: {error}") from error


def done_b(value):
    """Return the used-up B digit glyph of value ``value``.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.MULR_PREFIX_B_DONE}{value}"
    except Exception as error:
        raise RuntimeError(f"done_b({value}) failed: {error}") from error


def window_cell(a_value, running):
    """Return the window cell that waits for x: a of A and the running total digit r.

    Args:
        a_value: digit of A at this cell's place.
        running: running total digit r.
    """
    try:
        return f"{constants.MULR_PREFIX_WINDOW}{a_value}_{running}"
    except Exception as error:
        raise RuntimeError(f"window_cell({a_value}, {running}) failed: {error}") from error


def product_cell(x_value, a_value, running, last=False):
    """Return the window cell that knows x = b_p (mP), or the same at B's top place (mL).

    Args:
        x_value: b_p.
        a_value: digit of A.
        running: running total digit r.
        last: True at B's top place.
    """
    try:
        prefix = constants.MULR_PREFIX_LAST if last else constants.MULR_PREFIX_PRODUCT
        return f"{prefix}{x_value}_{a_value}_{running}"
    except Exception as error:
        raise RuntimeError(f"product_cell({x_value}, {a_value}, {running}) failed: {error}") from error


def carried_cell(carry, a_value, digit):
    """Return the window cell after ACC: carry out, a of A, new running digit.

    Args:
        carry: carry out into the left neighbour.
        a_value: digit of A.
        digit: new running total digit.
    """
    try:
        return f"{constants.MULR_PREFIX_CARRIED}{carry}_{a_value}_{digit}"
    except Exception as error:
        raise RuntimeError(f"carried_cell({carry}, {a_value}, {digit}) failed: {error}") from error


def final_cell(digit):
    """Return the retired (final) cell of digit ``digit``.

    Args:
        digit: final product digit.
    """
    try:
        return f"{constants.MULR_PREFIX_FINAL}{digit}"
    except Exception as error:
        raise RuntimeError(f"final_cell({digit}) failed: {error}") from error


def kept_cell(carry, digit):
    """Return the top-place cell after ACC: final digit, carry kept for the left neighbour.

    Args:
        carry: carry out.
        digit: final product digit.
    """
    try:
        return f"{constants.MULR_PREFIX_KEPT}{carry}_{digit}"
    except Exception as error:
        raise RuntimeError(f"kept_cell({carry}, {digit}) failed: {error}") from error


def carry_out(x_value, a_value, running, carry_in):
    """Return (carry, digit) of r + x*a + carry-in; raise if the sum leaves two digits (it never does).

    Args:
        x_value: b_p.
        a_value: digit of A.
        running: running total digit r.
        carry_in: carry of the right neighbour (<= 9).
    """
    try:
        total = running + x_value * a_value + carry_in
        if total >= constants.RADIX * constants.RADIX:
            raise ValueError(f"sum {total} needs three digits")
        return total // constants.RADIX, total % constants.RADIX
    except Exception as error:
        raise RuntimeError(f"carry_out({x_value}, {a_value}, {running}, {carry_in}) failed: {error}") from error


def family_window():
    """Return every mM cell, a-major."""
    try:
        return [window_cell(a_value, running) for a_value in DIGITS for running in DIGITS]
    except Exception as error:
        raise RuntimeError(f"family_window failed: {error}") from error


def family_product(last=False):
    """Return every mP (or mL) cell, x-major.

    Args:
        last: True for the mL family.
    """
    try:
        return [product_cell(x_value, a_value, running, last) for x_value in DIGITS for a_value in DIGITS
                for running in DIGITS]
    except Exception as error:
        raise RuntimeError(f"family_product failed: {error}") from error


def family_carried():
    """Return every mC cell, carry-major."""
    try:
        return [carried_cell(carry, a_value, digit) for carry in DIGITS for a_value in DIGITS for digit in DIGITS]
    except Exception as error:
        raise RuntimeError(f"family_carried failed: {error}") from error


def family_final():
    """Return every mF cell."""
    try:
        return [final_cell(digit) for digit in DIGITS]
    except Exception as error:
        raise RuntimeError(f"family_final failed: {error}") from error


def family_kept():
    """Return every mK cell, carry-major."""
    try:
        return [kept_cell(carry, digit) for carry in DIGITS for digit in DIGITS]
    except Exception as error:
        raise RuntimeError(f"family_kept failed: {error}") from error


def inventory_load_glyphs():
    """Return the register glyphs that sit in LOAD_A's wildcard range (between opV_x and eqX): mBL, mBLT."""
    try:
        return [constants.GLYPH_MULR_BLANK, constants.GLYPH_MULR_BLANK_TOP]
    except Exception as error:
        raise RuntimeError(f"inventory_load_glyphs failed: {error}") from error


def inventory_cell_glyphs():
    """Return the hidden register cells that follow eqXV in glyph order (each family one ID range)."""
    try:
        return ([constants.GLYPH_MULR_ZERO, constants.GLYPH_MULR_END] + family_window() + family_product()
                + family_product(last=True) + family_carried() + family_final() + family_kept())
    except Exception as error:
        raise RuntimeError(f"inventory_cell_glyphs failed: {error}") from error


def inventory_b_glyphs():
    """Return [(glyph, digit it draws)] of the open and the used-up B digits (open first)."""
    try:
        return [(open_b(value), value) for value in DIGITS] + [(done_b(value), value) for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"inventory_b_glyphs failed: {error}") from error


def layout_glyphs():
    """Return the x-only glyphs the v4 layout puts in category M (glyph_blocks.py): the confirmed x operators,
    LOAD_A's blanks, eqX and eqXV, the bx row heads, the open and used-up B digits, every register cell and the
    product rod digits xr*. No other line makes them (MEASURED on 3,017 non-x lines, research/v4-mul-register.md)."""
    try:
        names = [inventory.operator_confirmed(raw_glyph) for raw_glyph in constants.OPERATOR_GLYPHS[constants.OPERATOR_MUL]]
        names += inventory_load_glyphs() + [constants.GLYPH_EQ_MUL, constants.GLYPH_EQ_MUL_DONE]
        names += [inventory.b_confirmed(row_kind, value) for row_kind in constants.MUL_ROW_KINDS for value in DIGITS]
        names += [name for name, _value in inventory_b_glyphs()] + inventory_cell_glyphs()
        names += [inventory.rod_digit(value) for value in DIGITS]
        return names
    except Exception as error:
        raise RuntimeError(f"layout_glyphs failed: {error}") from error


def layout_categories(names):
    """Return {name: M} for the register build's x-only glyphs present in names, with MUL_ACC's product cells in
    the sub-category M/P (glyph_blocks lane API).

    Args:
        names: the inventory's glyph names in natural order.
    """
    try:
        present = set(names)
        categories = {name: constants.LAYOUT_CATEGORY_MUL for name in layout_glyphs() if name in present}
        for name in family_product() + family_product(last=True):
            if name in present:
                categories[name] = constants.MULR_LAYOUT_PRODUCT
        return categories
    except Exception as error:
        raise RuntimeError(f"layout_categories failed: {error}") from error


def layout_junctions(names):
    """Return the junction that keeps MUL_LOAD_A's wildcard (pad aV* | opV_x mBL mBLT eqX) one ID range across the
    F | M boundary (glyph_blocks lane API).

    Args:
        names: the inventory's glyph names in natural order.
    """
    try:
        left_run = tuple([inventory.GLYPH_PAD_A] + [f"aV{value}" for value in DIGITS])
        right_run = tuple([inventory.operator_confirmed(raw_glyph)
                           for raw_glyph in constants.OPERATOR_GLYPHS[constants.OPERATOR_MUL]]
                          + inventory_load_glyphs() + [constants.GLYPH_EQ_MUL])
        start = names.index(left_run[0])
        if tuple(names[start:start + len(left_run) + len(right_run)]) != left_run + right_run:
            raise ValueError("MUL_LOAD_A's wildcard is not one run in the natural order")
        return [(constants.LAYOUT_CATEGORY_FRONT, left_run, constants.LAYOUT_CATEGORY_MUL, right_run)]
    except Exception as error:
        raise RuntimeError(f"layout_junctions failed: {error}") from error


def gdef_ligatures():
    """Return the register glyphs of the GDEF LIGATURE class: the used-up B digits (the grid view skips them;
    a ligature keeps its advance)."""
    try:
        return [done_b(value) for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"gdef_ligatures failed: {error}") from error


def gdef_marks():
    """Return the register glyphs of the GDEF MARK class: mZ (hidden from LOAD_A's and XB's views)."""
    try:
        return [constants.GLYPH_MULR_ZERO]
    except Exception as error:
        raise RuntimeError(f"gdef_marks failed: {error}") from error


def pad_tail(max_digits):
    """Return the glyphs PAD writes after eqX (eqX itself first): the 2N+1 cells and mEND.

    Args:
        max_digits: N.
    """
    try:
        return ([constants.GLYPH_EQ_MUL] + [constants.GLYPH_MULR_ZERO] * max_digits
                + [constants.GLYPH_MULR_BLANK_TOP] + [constants.GLYPH_MULR_BLANK] * max_digits
                + [constants.GLYPH_MULR_END])
    except Exception as error:
        raise RuntimeError(f"pad_tail({max_digits}) failed: {error}") from error


def emit_classes(writer, max_digits):
    """Emit the register's glyph classes (after emit_mul_classes: @BX_ALL, @OPV_MUL and @XR_ALL exist).

    Args:
        writer: gsub_program.FeaWriter.
        max_digits: N (unused: no class depends on it; kept for the caller's signature).
    """
    try:
        a_digits = inventory.family("aV")
        writer.define_class(CLASS_A_DIGIT, a_digits)
        # LOAD_A's wildcard: every glyph of x's view between a_k and cell k (one ID range, D19).
        writer.define_class(CLASS_LOAD_WILD, [inventory.GLYPH_PAD_A] + a_digits + [f"@{CLASS_OPERATOR}"]
                            + inventory_load_glyphs() + [constants.GLYPH_EQ_MUL])
        writer.define_class(CLASS_WINDOW, family_window())
        writer.define_class(CLASS_OPEN, family_window() + family_product() + family_product(last=True)
                            + family_carried())
        writer.define_class(CLASS_CARRIED, family_carried())
        writer.define_class(CLASS_FINAL_END, family_final() + [constants.GLYPH_MULR_END])
        for value in DIGITS:
            writer.define_class(CLASS_PRODUCT_X.format(value=value),
                                [product_cell(value, a_value, running) for a_value in DIGITS for running in DIGITS])
            writer.define_class(CLASS_LAST_X.format(value=value),
                                [product_cell(value, a_value, running, True) for a_value in DIGITS
                                 for running in DIGITS])
            writer.define_class(CLASS_RIGHT_A.format(value=value),
                                [carried_cell(carry, value, digit) for carry in DIGITS for digit in DIGITS])
            carry_sources = ([carried_cell(value, a_value, digit) for a_value in DIGITS for digit in DIGITS]
                             + [kept_cell(value, digit) for digit in DIGITS])
            if value == 0:
                carry_sources += [f"@{CLASS_FINAL_END}"]
            writer.define_class(CLASS_CARRY_IN.format(carry=value), carry_sources)
        writer.define_class(CLASS_B_OPEN, [open_b(value) for value in DIGITS])
        for value in DIGITS:
            writer.define_class(CLASS_B_VALUE.format(value=value), [open_b(value)])
    except Exception as error:
        raise RuntimeError(f"emit_classes failed: {error}") from error


def emit_nested(writer):
    """Emit the register's nested Type 1 lookups (called from SHIFT and XB).

    Args:
        writer: gsub_program.FeaWriter.
    """
    try:
        for value in DIGITS:
            writer.begin_lookup(constants.MULR_NESTED_X_TEMPLATE.format(value=value))
            for a_value in DIGITS:
                for running in DIGITS:
                    writer.rule(f"sub {window_cell(a_value, running)} by {product_cell(value, a_value, running)}")
            writer.end_lookup()
            writer.begin_lookup(constants.MULR_NESTED_XL_TEMPLATE.format(value=value))
            for a_value in DIGITS:
                for running in DIGITS:
                    writer.rule(f"sub {window_cell(a_value, running)} "
                                f"by {product_cell(value, a_value, running, True)}")
            writer.end_lookup()
            writer.begin_lookup(constants.MULR_NESTED_SHIFT_TEMPLATE.format(value=value))
            for carry in DIGITS:
                for a_value in DIGITS:
                    for digit in DIGITS:
                        writer.rule(f"sub {carried_cell(carry, a_value, digit)} by {window_cell(value, digit)}")
            if value == 0:
                writer.rule(f"sub {constants.GLYPH_MULR_ZERO} by {window_cell(0, 0)}")
            writer.end_lookup()
        writer.begin_lookup(constants.LOOKUP_MULR_RETIRE)
        for carry in DIGITS:
            for a_value in DIGITS:
                for digit in DIGITS:
                    writer.rule(f"sub {carried_cell(carry, a_value, digit)} by {final_cell(digit)}")
        writer.end_lookup()
        writer.begin_lookup(constants.LOOKUP_MULR_TAKE_B)
        for value in DIGITS:
            writer.rule(f"sub {open_b(value)} by {done_b(value)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_nested failed: {error}") from error


def emit_b_open(writer):
    """Emit MUL_B_OPEN (Type 1, after LOAD_A): CONFIRM's B digits bx* (ligatures, so LOAD_A's view skips B)
    become the base glyphs mBo{v}, which the grid view of XB sees. Both draw the digit.

    Args:
        writer: gsub_program.FeaWriter.
    """
    try:
        kinds = len(constants.MUL_ROW_KINDS)
        targets = [open_b(value) for _kind in range(kinds) for value in DIGITS]
        writer.begin_lookup(constants.LOOKUP_MULR_B_OPEN)
        writer.rule(f"sub @{CLASS_B_CONFIRMED} by {glyph_list(targets)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_b_open failed: {error}") from error


def emit_load_a(writer, max_digits):
    """Emit MUL_LOAD_A (Type 8, IgnoreLigatures IgnoreMarks): the register reads A.

    View of one x expression: pad x (N-|A|), a_{|A|-1} .. a_0, OP, eqX, mBLT, mBL x N (CONFIRM's B digits
    are ligatures, the mZ cells marks). Cell k < N then reads a_k at distance N+3.

    Args:
        writer: gsub_program.FeaWriter.
        max_digits: N.
    """
    try:
        wild = repeat(f"@{CLASS_LOAD_WILD}", max_digits + 2)
        short = repeat(f"@{CLASS_LOAD_WILD}", max_digits + 1)
        pad = inventory.GLYPH_PAD_A
        blank = constants.GLYPH_MULR_BLANK
        blank_top = constants.GLYPH_MULR_BLANK_TOP
        zero = constants.GLYPH_MULR_ZERO
        top = window_cell(0, 0)
        writer.begin_lookup(constants.LOOKUP_MULR_LOAD_A)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_GRID_VIEW};")
        writer.rule(f"rsub {pad} @{CLASS_A_DIGIT} {short} {blank}' by {top}")
        writer.rule(f"rsub {pad} {wild} {blank}' by {zero}")
        for value in DIGITS:
            writer.rule(f"rsub aV{value} {wild} {blank}' by {window_cell(value, 0)}")
        writer.rule(f"rsub @{CLASS_A_DIGIT} {short} {blank_top}' by {top}")
        writer.rule(f"rsub {pad} {short} {blank_top}' by {zero}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_load_a failed: {error}") from error


def emit_shift(writer, place):
    """Emit MUL_SHIFT_p (Type 6 format 2, no flag, left to right; p >= 1).

    Lookahead sees the right neighbour as ACC_{p-1} left it. Rule order: shift a cell (its right neighbour is
    a window cell), else retire it (its right neighbour is final or mEND); an mZ next to the top cell (a = 0)
    becomes the new top cell.

    Args:
        writer: gsub_program.FeaWriter.
        place: p.
    """
    try:
        writer.begin_lookup(constants.MULR_SHIFT_TEMPLATE.format(place=place))
        for value in DIGITS:
            writer.rule(f"sub @{CLASS_CARRIED}' lookup {constants.MULR_NESTED_SHIFT_TEMPLATE.format(value=value)} "
                        f"@{CLASS_RIGHT_A.format(value=value)}")
        writer.rule(f"sub @{CLASS_CARRIED}' lookup {constants.LOOKUP_MULR_RETIRE} @{CLASS_FINAL_END}")
        writer.rule(f"sub {constants.GLYPH_MULR_ZERO}' lookup {constants.MULR_NESTED_SHIFT_TEMPLATE.format(value=0)} "
                    f"@{CLASS_RIGHT_A.format(value=0)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_shift({place}) failed: {error}") from error


def emit_xb(writer, place):
    """Emit MUL_XB_p (Type 6 format 2, IgnoreLigatures IgnoreMarks, left to right): the window reads x = b_p.

    In this view the used-up B digits (ligatures) and the mZ cells (marks) are skipped, so the open digit
    next to eqX is the lowest one not used yet. For p >= 1 that is b_{p-1}, used at place p-1: the pass
    reaches it before the window (it is left of eqX) and uses it up, so the window's top cell then reads
    b_p. Backtrack sees the cells this pass has already rewritten, so x runs down the window from its top
    cell. In each input class the rules are tried in order: the last-place rule (OP left of the digit) comes
    before the plain one.

    Args:
        writer: gsub_program.FeaWriter.
        place: p.
    """
    try:
        equal = constants.GLYPH_EQ_MUL
        writer.begin_lookup(constants.MULR_XB_TEMPLATE.format(place=place))
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_GRID_VIEW};")
        if place:
            writer.rule(f"sub @{CLASS_B_OPEN}' lookup {constants.LOOKUP_MULR_TAKE_B} {equal}")
        for value in DIGITS:
            writer.rule(f"sub @{CLASS_PRODUCT_X.format(value=value)} @{CLASS_WINDOW}' "
                        f"lookup {constants.MULR_NESTED_X_TEMPLATE.format(value=value)}")
        for value in DIGITS:
            writer.rule(f"sub @{CLASS_LAST_X.format(value=value)} @{CLASS_WINDOW}' "
                        f"lookup {constants.MULR_NESTED_XL_TEMPLATE.format(value=value)}")
        for value in DIGITS:
            writer.rule(f"sub @{CLASS_OPERATOR} @{CLASS_B_VALUE.format(value=value)} {equal} "
                        f"@{CLASS_WINDOW}' lookup {constants.MULR_NESTED_XL_TEMPLATE.format(value=value)}")
        for value in DIGITS:
            writer.rule(f"sub @{CLASS_B_VALUE.format(value=value)} {equal} "
                        f"@{CLASS_WINDOW}' lookup {constants.MULR_NESTED_X_TEMPLATE.format(value=value)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_xb({place}) failed: {error}") from error


def carry_ins(place):
    """Return the carry-ins ACC_p needs a subtable for: 0..9, but 0..8 at p = 0 (every r is 0 there, so
    s = x*a + c <= 81 + 8 and no carry exceeds 8, by induction from the bottom cell's 0).

    Args:
        place: p.
    """
    try:
        return range(constants.RADIX - 1) if place == 0 else DIGITS
    except Exception as error:
        raise RuntimeError(f"carry_ins({place}) failed: {error}") from error


def emit_acc(writer, place):
    """Emit MUL_ACC_p (Type 8, right to left): every window cell adds x*a and its right neighbour's carry.

    Args:
        writer: gsub_program.FeaWriter.
        place: p.
    """
    try:
        writer.begin_lookup(constants.MULR_ACC_TEMPLATE.format(place=place))
        for carry_in in carry_ins(place):
            inputs, outputs = [], []
            for x_value in DIGITS:
                for a_value in DIGITS:
                    for running in DIGITS:
                        carry, digit = carry_out(x_value, a_value, running, carry_in)
                        inputs.append(product_cell(x_value, a_value, running))
                        outputs.append(carried_cell(carry, a_value, digit))
            for x_value in DIGITS:
                for a_value in DIGITS:
                    for running in DIGITS:
                        carry, digit = carry_out(x_value, a_value, running, carry_in)
                        inputs.append(product_cell(x_value, a_value, running, True))
                        outputs.append(kept_cell(carry, digit))
            writer.rule(f"rsub {glyph_list(inputs)}' @{CLASS_CARRY_IN.format(carry=carry_in)} "
                        f"by {glyph_list(outputs)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_acc({place}) failed: {error}") from error


def emit_read(writer):
    """Emit MUL_REG_READ (Type 8, right to left): the completion chain from mEND to eqX.

    Args:
        writer: gsub_program.FeaWriter.
    """
    try:
        inputs, outputs = [], []
        for digit in DIGITS:
            inputs.append(final_cell(digit))
            outputs.append(inventory.rod_digit(digit))
        for carry in DIGITS:
            for digit in DIGITS:
                inputs.append(kept_cell(carry, digit))
                outputs.append(inventory.rod_digit(digit))
        inputs += [constants.GLYPH_MULR_ZERO, constants.GLYPH_EQ_MUL]
        outputs += [inventory.rod_digit(0), constants.GLYPH_EQ_MUL_DONE]
        writer.begin_lookup(constants.LOOKUP_MULR_READ)
        writer.rule(f"rsub {glyph_list(inputs)}' [{constants.GLYPH_MULR_END} @{CLASS_ROD_DIGITS}] "
                    f"by {glyph_list(outputs)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_read failed: {error}") from error


def zeros_rules():
    """Return ZEROS' register rule (rule text, no semicolon): the rod digits right of an unfinished cell
    (MUL_REG_READ's chain stopped there: B longer than N digits) become 'dead', and ZEROS' dead cascade takes the
    rest, as v3.4's overflow rod did. They are never sealed and draw nothing."""
    try:
        return [f"sub @{CLASS_OPEN} @{CLASS_ROD_DIGITS}' by {inventory.GLYPH_DEAD}"]
    except Exception as error:
        raise RuntimeError(f"zeros_rules failed: {error}") from error


def emit_lookups(writer, max_digits):
    """Emit the nested and top-level register lookups, in execution order (they replace v3.4's grid).

    Args:
        writer: gsub_program.FeaWriter.
        max_digits: N.
    """
    try:
        emit_nested(writer)
        emit_load_a(writer, max_digits)
        emit_b_open(writer)
        for place in constants.mul_register_places(max_digits):
            if place:
                emit_shift(writer, place)
            emit_xb(writer, place)
            emit_acc(writer, place)
        emit_read(writer)
    except Exception as error:
        raise RuntimeError(f"emit_lookups failed: {error}") from error


def nested_lookup_names():
    """Return the names of the register's nested lookups."""
    try:
        names = []
        for value in DIGITS:
            names += [constants.MULR_NESTED_X_TEMPLATE.format(value=value),
                      constants.MULR_NESTED_XL_TEMPLATE.format(value=value),
                      constants.MULR_NESTED_SHIFT_TEMPLATE.format(value=value)]
        return names + [constants.LOOKUP_MULR_RETIRE, constants.LOOKUP_MULR_TAKE_B]
    except Exception as error:
        raise RuntimeError(f"nested_lookup_names failed: {error}") from error


def unwrap(subtable):
    """Return the real subtable behind an Extension (Type 7) subtable, or the subtable itself.

    Args:
        subtable: a GSUB subtable.
    """
    try:
        return subtable.ExtSubTable if hasattr(subtable, "ExtSubTable") else subtable
    except Exception as error:
        raise RuntimeError(f"unwrap failed: {error}") from error


def feature_lookup_map(font, top_level_names):
    """Return {top-level lookup name: LookupList index}: the indices every feature runs, ascending, are the
    top-level lookups in order (constants.top_level_lookups).

    Args:
        font: TTFont with a compiled GSUB.
        top_level_names: the build's top-level lookup names, in LookupList order.
    """
    try:
        table = font["GSUB"].table
        indices = sorted({index for record in table.FeatureList.FeatureRecord
                          for index in record.Feature.LookupListIndex})
        if len(indices) != len(top_level_names):
            raise ValueError(f"{len(indices)} feature lookups, {len(top_level_names)} names")
        return dict(zip(top_level_names, indices))
    except Exception as error:
        raise RuntimeError(f"feature_lookup_map failed: {error}") from error


def called_lookups(lookup):
    """Return the LookupList indices a chain-context lookup calls.

    Args:
        lookup: a GSUB Lookup.
    """
    try:
        called = set()
        for subtable in lookup.SubTable:
            real = unwrap(subtable)
            for rule_set in getattr(real, "ChainSubClassSet", None) or []:
                for rule in (getattr(rule_set, "ChainSubClassRule", None) or []) if rule_set else []:
                    called.update(record.LookupListIndex for record in rule.SubstLookupRecord)
            for record in getattr(real, "SubstLookupRecord", None) or []:
                called.add(record.LookupListIndex)
        return called
    except Exception as error:
        raise RuntimeError(f"called_lookups failed: {error}") from error


def check_compiled(font, top_level_names, max_digits, check_budget=True):
    """Assert the register lookups of a compiled GSUB: every subtable of SHIFT and XB is Type 6 format 2 (no
    silent format 3 fallback in feaLib), and the x lane stays inside constants.MULR_SUBTABLE_BUDGET.
    Return the lane's subtable count (top-level lookups plus every nested lookup they call).

    Args:
        font: TTFont with a compiled GSUB (before or after compaction and Extension wrapping).
        top_level_names: the build's top-level lookup names, in LookupList order.
        max_digits: N.
        check_budget: False to check the formats only (feaLib's output, before compaction merges the nested
            helpers).
    """
    try:
        lookups = font["GSUB"].table.LookupList.Lookup
        by_name = feature_lookup_map(font, top_level_names)
        class_context = set(constants.mul_register_forward_lookups(max_digits)) - {constants.LOOKUP_MULR_B_OPEN}
        lane = [by_name[name] for name in constants.mul_register_lookups(max_digits)]
        nested = set()
        for name in constants.mul_register_lookups(max_digits):
            lookup = lookups[by_name[name]]
            for subtable in lookup.SubTable:
                real = unwrap(subtable)
                if name in class_context:
                    real_type = subtable.ExtensionLookupType if hasattr(subtable, "ExtSubTable") else lookup.LookupType
                    if real_type != TYPE_CHAIN_CONTEXT:
                        raise AssertionError(f"{name}: lookup type {real_type}, expected {TYPE_CHAIN_CONTEXT}")
                    if getattr(real, "Format", None) != CHAIN_FORMAT_CLASSES:
                        raise AssertionError(f"{name}: a format {getattr(real, 'Format', None)} subtable "
                                             f"(the register's class-context lookups must be format 2)")
            nested |= called_lookups(lookup)
        total = sum(len(lookups[index].SubTable) for index in set(lane) | nested)
        if check_budget and total > constants.MULR_SUBTABLE_BUDGET:
            raise AssertionError(f"x lane has {total} subtables, budget {constants.MULR_SUBTABLE_BUDGET}")
        return total
    except Exception as error:
        raise RuntimeError(f"check_compiled failed: {error}") from error
