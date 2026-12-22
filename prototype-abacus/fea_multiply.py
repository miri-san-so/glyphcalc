"""Feature generator for the multiplication prototype: a 2-D "soroban grid" that
computes A*B= in a constant number of GSUB passes (7), independent of W.

Layout after CONFIRM (row j belongs to B digit b_j; each row has 2W hidden cells,
cell k' of row j holds the partial product a_{k'} * b_j, i.e. product column k'+j):

    A  op  b_{L-1} [cells k'=2W-1..0]  ...  b_1 [cells]  b_0 [cells]  =  [2W rods]

Every dependency is at a constant distance (row length 2W+1):
    cell straight above      2W+1 back   (a_{k'} flows down the rows)
    top row -> a_{k'}        2W+2 back   (through b_top and op)
    above-right  (column k)  2W   back   (low digit of the column sum so far)
    above-right2 (column k-1) 2W-1 back  (carry-save high part pushed to column k)
    rod for column k -> last-row cell k   2W+1 back

Carry-save invariant: each cell stores (low, high) with low, high <= 9 and
low' + 10*high' = low_above + a*b + high_above_right <= 9 + 81 + 9 = 99, so the state
space stays at 100 per cell however long the columns are -- the soroban trick of
never letting a rod overflow, applied in two dimensions.

Passes: TAG (R->L), CONFIRM (+ row and rod insertion), FILL_B, FILL_A, CSA,
GRID_CARRY (R->L), FINAL.
"""

import constants as const
from fea_abacus import FeaWriter, fea_class
import glyph_names as names

MULTIPLY_OPERATOR_GLYPHS = (const.GLYPH_ASTERISK, const.GLYPH_TIMES)


def operator_tag(raw_operator_glyph):
    """Return the tagged glyph name of a multiplication operator glyph."""
    try:
        return f"op.{raw_operator_glyph}"
    except Exception as error:
        raise RuntimeError(f"operator_tag({raw_operator_glyph}) failed: {error}") from error


def cell(parity):
    """Return the blank grid cell glyph of a row parity."""
    try:
        return const.CELL_TEMPLATE.format(parity=parity)
    except Exception as error:
        raise RuntimeError(f"cell({parity}) failed: {error}") from error


def cell_with_b(parity, b_value):
    """Return the grid cell state after FILL_B (knows b_j)."""
    try:
        return const.CELL_WITH_B_TEMPLATE.format(parity=parity, b_value=b_value)
    except Exception as error:
        raise RuntimeError(f"cell_with_b({parity}, {b_value}) failed: {error}") from error


def cell_with_ab(parity, a_value, b_value):
    """Return the grid cell state after FILL_A (knows a_{k'} and b_j)."""
    try:
        return const.CELL_WITH_AB_TEMPLATE.format(parity=parity, a_value=a_value, b_value=b_value)
    except Exception as error:
        raise RuntimeError(f"cell_with_ab({parity}, {a_value}, {b_value}) failed: {error}") from error


def cell_sum(parity, low, high):
    """Return the grid cell state after CSA (carry-save pair low, high)."""
    try:
        return const.CELL_SUM_TEMPLATE.format(parity=parity, low=low, high=high)
    except Exception as error:
        raise RuntimeError(f"cell_sum({parity}, {low}, {high}) failed: {error}") from error


def cell_carried(digit, carry, high):
    """Return the last-row cell state after GRID_CARRY (digit, carry-out, own high)."""
    try:
        return const.CELL_CARRIED_TEMPLATE.format(digit=digit, carry=carry, high=high)
    except Exception as error:
        raise RuntimeError(f"cell_carried({digit}, {carry}, {high}) failed: {error}") from error


def hidden_digit(digit):
    """Return the zero-width glyph that hides a final last-row digit (and still carries it)."""
    try:
        return const.HIDDEN_DIGIT_TEMPLATE.format(digit=digit)
    except Exception as error:
        raise RuntimeError(f"hidden_digit({digit}) failed: {error}") from error


def parity_of_position(position):
    """Return the row parity for a B digit at 1-based position `position` (j = position - 1)."""
    try:
        row_index = position - 1
        if row_index == 0:
            return const.PARITY_LAST
        return const.PARITY_ODD if row_index % 2 else const.PARITY_EVEN
    except Exception as error:
        raise RuntimeError(f"parity_of_position({position}) failed: {error}") from error


def multiply_glyph_order(frame_width):
    """Return the complete glyph order of the multiplication font."""
    try:
        order = [const.NOTDEF] + names.raw_glyphs() + list(MULTIPLY_OPERATOR_GLYPHS)
        order += [names.result_digit(digit) for digit in const.DIGIT_VALUES]
        order += [const.RESULT_BLANK]
        order += [names.bead_digit(digit) for digit in const.DIGIT_VALUES]
        order += names.tagged_digits(const.OPERAND_A, frame_width)
        order += names.tagged_digits(const.OPERAND_B, frame_width)
        order += [operator_tag(glyph) for glyph in MULTIPLY_OPERATOR_GLYPHS] + [const.EQUAL_TAGGED]
        order += [cell(parity) for parity in const.PARITIES]
        order += [cell_with_b(parity, b_value) for parity in const.PARITIES for b_value in const.DIGIT_VALUES]
        order += [cell_with_ab(parity, a_value, b_value) for parity in const.PARITIES
                  for a_value in const.DIGIT_VALUES for b_value in const.DIGIT_VALUES]
        order += [cell_sum(parity, low, high) for parity in const.PARITIES
                  for low in const.DIGIT_VALUES for high in const.DIGIT_VALUES]
        order += [cell_carried(digit, carry, high) for digit in const.DIGIT_VALUES for carry in (0, 1)
                  for high in const.DIGIT_VALUES]
        order += [hidden_digit(digit) for digit in const.DIGIT_VALUES] + [const.HIDDEN_CELL, const.ROD_TIMES]
        return order
    except Exception as error:
        raise RuntimeError(f"multiply_glyph_order({frame_width}) failed: {error}") from error


def raw_of(glyph_name):
    """Return the display glyph that a tagged operand/operator glyph reverts to."""
    try:
        if glyph_name == const.EQUAL_TAGGED:
            return const.GLYPH_EQUAL
        if glyph_name.startswith("op."):
            return glyph_name.split(".", 1)[1]
        return const.DIGIT_NAMES[int(glyph_name.split(".")[1])]
    except Exception as error:
        raise RuntimeError(f"raw_of({glyph_name}) failed: {error}") from error


def define_multiply_classes(writer, frame_width):
    """Define the glyph classes of the multiplication passes."""
    try:
        a_tags = names.tagged_digits(const.OPERAND_A, frame_width)
        b_tags = names.tagged_digits(const.OPERAND_B, frame_width)
        op_tags = [operator_tag(glyph) for glyph in MULTIPLY_OPERATOR_GLYPHS]
        writer.define_class("RAW_DIGIT", list(const.DIGIT_NAMES))
        writer.define_class("A_TAG", a_tags)
        writer.define_class("B_TAG", b_tags)
        writer.define_class("OP_TAG", op_tags)
        writer.define_class("DIGIT_ANY", list(const.DIGIT_NAMES) + a_tags + b_tags)
        for position in range(1, frame_width + 1):
            for operand in (const.OPERAND_A, const.OPERAND_B):
                writer.define_class(f"{operand}_P{position}",
                                    [names.tagged_digit(operand, value, position) for value in const.DIGIT_VALUES])
        for value in const.DIGIT_VALUES:
            for operand in (const.OPERAND_A, const.OPERAND_B):
                writer.define_class(f"{operand}_VAL{value}",
                                    [names.tagged_digit(operand, value, position)
                                     for position in range(1, frame_width + 1)])
        a_tag_set = set(a_tags)
        writer.define_class("BLOCKER", [glyph for glyph in multiply_glyph_order(frame_width)
                                        if glyph not in a_tag_set and glyph != const.GLYPH_SPACE])
        writer.define_class("CELL_BLANK", [cell(parity) for parity in const.PARITIES])
        for b_value in const.DIGIT_VALUES:
            writer.define_class(f"FB_B{b_value}", [cell_with_b(parity, b_value) for parity in const.PARITIES])
        fa_all = [cell_with_ab(parity, a_value, b_value) for parity in const.PARITIES
                  for a_value in const.DIGIT_VALUES for b_value in const.DIGIT_VALUES]
        sum_all = [cell_sum(parity, low, high) for parity in const.PARITIES
                   for low in const.DIGIT_VALUES for high in const.DIGIT_VALUES]
        for parity in const.PARITIES:
            for a_value in const.DIGIT_VALUES:
                writer.define_class(f"FA_{parity}_A{a_value}",
                                    [cell_with_ab(parity, a_value, b_value) for b_value in const.DIGIT_VALUES])
            for digit in const.DIGIT_VALUES:
                writer.define_class(f"S_{parity}_LOW{digit}",
                                    [cell_sum(parity, digit, high) for high in const.DIGIT_VALUES])
                writer.define_class(f"S_{parity}_HIGH{digit}",
                                    [cell_sum(parity, low, digit) for low in const.DIGIT_VALUES])
        writer.define_class("MID_FILL", fa_all + b_tags + op_tags + a_tags)
        writer.define_class("MID_SUM", sum_all + fa_all + b_tags)
        for carry in (0, 1):
            for high in const.DIGIT_VALUES:
                writer.define_class(f"T_C{carry}_H{high}",
                                    [cell_carried(digit, carry, high) for digit in const.DIGIT_VALUES])
        for digit in const.DIGIT_VALUES:
            writer.define_class(f"HID_{digit}", [hidden_digit(digit)])
        writer.define_class("MID_ROD", [names.result_digit(digit) for digit in const.DIGIT_VALUES]
                            + [const.RESULT_BLANK, const.GLYPH_EQUAL, const.HIDDEN_CELL]
                            + [hidden_digit(digit) for digit in const.DIGIT_VALUES])
    except Exception as error:
        raise RuntimeError(f"define_multiply_classes({frame_width}) failed: {error}") from error


def emit_multiply_insertions(writer, frame_width):
    """Emit the Type 2 lookups: a 2W-cell row after every B digit, 2W rods after '='."""
    try:
        writer.emit(f"lookup {const.LOOKUP_INSERT_ROW} {{")
        for position in range(1, frame_width + 1):
            row = " ".join([cell(parity_of_position(position))] * (2 * frame_width))
            for value in const.DIGIT_VALUES:
                glyph = names.tagged_digit(const.OPERAND_B, value, position)
                writer.emit(f"    sub {glyph} by {glyph} {row};")
        writer.emit(f"}} {const.LOOKUP_INSERT_ROW};")
        rods = " ".join([const.ROD_TIMES] * (2 * frame_width))
        writer.emit(f"lookup {const.LOOKUP_INSERT_PRODUCT_RODS} {{")
        writer.emit(f"    sub {const.EQUAL_TAGGED} by {const.EQUAL_TAGGED} {rods};")
        writer.emit(f"}} {const.LOOKUP_INSERT_PRODUCT_RODS};")
    except Exception as error:
        raise RuntimeError(f"emit_multiply_insertions({frame_width}) failed: {error}") from error


def emit_multiply_tag(writer, frame_width):
    """Emit TAG (Type 8, right to left) for A op B = with op in {*, x}."""
    try:
        writer.emit(f"lookup {const.LOOKUP_TAG} {{")
        writer.emit(f"    rsub {const.GLYPH_EQUAL}' @DIGIT_ANY by {const.GLYPH_EQUAL};")
        writer.emit(f"    rsub @RAW_DIGIT {const.GLYPH_EQUAL}' by {const.EQUAL_TAGGED};")
        writer.emit(f"    rsub @RAW_DIGIT' {const.EQUAL_TAGGED} by @B_P1;")
        for position in range(2, frame_width + 1):
            writer.emit(f"    rsub @RAW_DIGIT' @B_P{position - 1} by @B_P{position};")
        for glyph in MULTIPLY_OPERATOR_GLYPHS:
            writer.emit(f"    rsub @RAW_DIGIT {glyph}' @B_TAG by {operator_tag(glyph)};")
        writer.emit("    rsub @RAW_DIGIT' @OP_TAG by @A_P1;")
        for position in range(2, frame_width + 1):
            writer.emit(f"    rsub @RAW_DIGIT' @A_P{position - 1} by @A_P{position};")
        writer.emit(f"}} {const.LOOKUP_TAG};")
    except Exception as error:
        raise RuntimeError(f"emit_multiply_tag({frame_width}) failed: {error}") from error


def emit_multiply_confirm(writer):
    """Emit CONFIRM: validate left to right, insert a grid row per B digit and the rods."""
    try:
        a_tags = writer.class_members["A_TAG"]
        b_tags = writer.class_members["B_TAG"]
        op_tags = writer.class_members["OP_TAG"]
        writer.emit(f"lookup {const.LOOKUP_CONFIRM} {{")
        writer.emit(f"    sub @BLOCKER @A_TAG' by {fea_class([raw_of(glyph) for glyph in a_tags])};")
        writer.emit("    ignore sub @A_TAG @OP_TAG';")
        writer.emit(f"    sub @OP_TAG' by {fea_class([raw_of(glyph) for glyph in op_tags])};")
        writer.emit(f"    sub [@OP_TAG @CELL_BLANK] @B_TAG' lookup {const.LOOKUP_INSERT_ROW};")
        writer.emit(f"    sub @B_TAG' by {fea_class([raw_of(glyph) for glyph in b_tags])};")
        writer.emit(f"    sub @CELL_BLANK {const.EQUAL_TAGGED}' lookup {const.LOOKUP_INSERT_PRODUCT_RODS};")
        writer.emit(f"    sub {const.EQUAL_TAGGED}' by {const.GLYPH_EQUAL};")
        writer.emit(f"}} {const.LOOKUP_CONFIRM};")
    except Exception as error:
        raise RuntimeError(f"emit_multiply_confirm failed: {error}") from error


def emit_fill_b(writer):
    """Emit FILL_B: every cell copies b_j from its left neighbour (row head or filled cell)."""
    try:
        writer.emit(f"lookup {const.LOOKUP_FILL_B} {{")
        for b_value in const.DIGIT_VALUES:
            targets = [cell_with_b(parity, b_value) for parity in const.PARITIES]
            writer.emit(f"    sub [@B_VAL{b_value} @FB_B{b_value}] @CELL_BLANK' by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_FILL_B};")
    except Exception as error:
        raise RuntimeError(f"emit_fill_b failed: {error}") from error


def emit_fill_a(writer, frame_width):
    """Emit FILL_A: a_{k'} from the cell straight above (2W+1 back) or, in the top row, from A (2W+2)."""
    try:
        above_window = " ".join(["@MID_FILL"] * (2 * frame_width))
        top_window = " ".join(["@MID_FILL"] * (2 * frame_width + 1))
        writer.emit(f"lookup {const.LOOKUP_FILL_A} {{")
        for parity in const.PARITIES:
            inputs = fea_class([cell_with_b(parity, b_value) for b_value in const.DIGIT_VALUES])
            above = const.PARITY_ABOVE[parity]
            for a_value in const.DIGIT_VALUES:
                targets = fea_class([cell_with_ab(parity, a_value, b_value) for b_value in const.DIGIT_VALUES])
                writer.emit(f"    sub @FA_{above}_A{a_value} {above_window} {inputs}' by {targets};")
            for a_value in const.DIGIT_VALUES:
                targets = fea_class([cell_with_ab(parity, a_value, b_value) for b_value in const.DIGIT_VALUES])
                writer.emit(f"    sub @{const.OPERAND_A}_VAL{a_value} {top_window} {inputs}' by {targets};")
            targets = fea_class([cell_with_ab(parity, 0, b_value) for b_value in const.DIGIT_VALUES])
            writer.emit(f"    sub {inputs}' by {targets};")
        writer.emit(f"}} {const.LOOKUP_FILL_A};")
    except Exception as error:
        raise RuntimeError(f"emit_fill_a({frame_width}) failed: {error}") from error


def emit_csa(writer, frame_width):
    """Emit CSA: carry-save accumulation along product columns (anti-diagonals of the grid)."""
    try:
        pairs = [(a_value, b_value) for a_value in const.DIGIT_VALUES for b_value in const.DIGIT_VALUES]
        both_window = " ".join(["@MID_SUM"] * (2 * frame_width - 2))
        low_window = " ".join(["@MID_SUM"] * (2 * frame_width - 1))
        writer.emit(f"lookup {const.LOOKUP_CSA} {{")
        for parity in const.PARITIES:
            inputs = fea_class([cell_with_ab(parity, a_value, b_value) for a_value, b_value in pairs])
            above = const.PARITY_ABOVE[parity]

            def targets_for(low_above, high_above):
                """Return the CSA outputs for every (a, b) input given the two context values."""
                try:
                    return fea_class([cell_sum(parity, *reversed(divmod(low_above + a_value * b_value + high_above, 10)))
                                      for a_value, b_value in pairs])
                except Exception as error:
                    raise RuntimeError(f"targets_for({low_above}, {high_above}) failed: {error}") from error

            for low_above in const.DIGIT_VALUES:
                for high_above in const.DIGIT_VALUES:
                    writer.emit(f"    sub @S_{above}_LOW{low_above} @S_{above}_HIGH{high_above} {both_window} "
                                f"{inputs}' by {targets_for(low_above, high_above)};")
            for low_above in const.DIGIT_VALUES:
                writer.emit(f"    sub @S_{above}_LOW{low_above} {low_window} {inputs}' by {targets_for(low_above, 0)};")
            writer.emit(f"    sub {inputs}' by {targets_for(0, 0)};")
        writer.emit(f"}} {const.LOOKUP_CSA};")
    except Exception as error:
        raise RuntimeError(f"emit_csa({frame_width}) failed: {error}") from error


def emit_grid_carry(writer):
    """Emit GRID_CARRY (Type 8): last row, digit = low_k + high_{k-1} + carry_in."""
    try:
        sums = [(low, high) for low in const.DIGIT_VALUES for high in const.DIGIT_VALUES]
        inputs = fea_class([cell_sum(const.PARITY_LAST, low, high) for low, high in sums])
        writer.emit(f"lookup {const.LOOKUP_GRID_CARRY} {{")
        contexts = [(f"@T_C{carry}_H{high_right}", carry, high_right) for carry in (0, 1)
                    for high_right in const.DIGIT_VALUES] + [("", 0, 0)]
        for lookahead, carry_in, high_right in contexts:
            targets = []
            for low, high in sums:
                total = low + high_right + carry_in
                targets.append(cell_carried(total % 10, total // 10, high))
            suffix = f" {lookahead}" if lookahead else ""
            writer.emit(f"    rsub {inputs}'{suffix} by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_GRID_CARRY};")
    except Exception as error:
        raise RuntimeError(f"emit_grid_carry failed: {error}") from error


def emit_multiply_final(writer, frame_width):
    """Emit FINAL: hide the grid, rods read the last row (2W+1 back), blank leading zeros."""
    try:
        carried = [cell_carried(digit, carry, high) for digit in const.DIGIT_VALUES for carry in (0, 1)
                   for high in const.DIGIT_VALUES]
        leftovers = [glyph for glyph in multiply_glyph_order(frame_width)
                     if glyph.startswith(("s.", "fa.", "fb.", "cell."))]
        operand_glyphs = writer.class_members["A_TAG"] + writer.class_members["B_TAG"] + \
            writer.class_members["OP_TAG"] + [const.EQUAL_TAGGED]
        blank_window = " ".join(["@MID_ROD"] * (2 * frame_width - 1))
        full_window = " ".join(["@MID_ROD"] * (2 * frame_width))
        writer.emit(f"lookup {const.LOOKUP_FINAL} {{")
        writer.emit(f"    sub {fea_class(operand_glyphs)}' by {fea_class([raw_of(glyph) for glyph in operand_glyphs])};")
        writer.emit(f"    sub {fea_class(carried)}' by {fea_class([hidden_digit(int(glyph.split('.')[1])) for glyph in carried])};")
        writer.emit(f"    sub {fea_class(leftovers)}' by {const.HIDDEN_CELL};")
        writer.emit(f"    sub @HID_0 {blank_window} [{const.GLYPH_EQUAL} {const.RESULT_BLANK}] {const.ROD_TIMES}' "
                    f"{const.ROD_TIMES} by {const.RESULT_BLANK};")
        for digit in const.DIGIT_VALUES:
            writer.emit(f"    sub @HID_{digit} {full_window} {const.ROD_TIMES}' by {names.result_digit(digit)};")
        writer.emit(f"}} {const.LOOKUP_FINAL};")
    except Exception as error:
        raise RuntimeError(f"emit_multiply_final({frame_width}) failed: {error}") from error


def generate_multiply_fea(frame_width):
    """Return the feature file text of the multiplication font for frame width `frame_width`."""
    try:
        if frame_width < 2:
            raise ValueError("frame width must be at least 2")
        writer = FeaWriter()
        for script_tag, language_tag in const.LANGUAGE_SYSTEMS:
            writer.emit(f"languagesystem {script_tag} {language_tag};")
        define_multiply_classes(writer, frame_width)
        writer.emit("table GDEF {")
        writer.emit(f"    GlyphClassDef {fea_class(multiply_glyph_order(frame_width))}, , , ;")
        writer.emit("} GDEF;")
        emit_multiply_insertions(writer, frame_width)
        emit_multiply_tag(writer, frame_width)
        emit_multiply_confirm(writer)
        emit_fill_b(writer)
        emit_fill_a(writer, frame_width)
        emit_csa(writer, frame_width)
        emit_grid_carry(writer)
        emit_multiply_final(writer, frame_width)
        sources = [names.result_digit(digit) for digit in const.DIGIT_VALUES] + [const.RESULT_BLANK]
        targets = [names.bead_digit(digit) for digit in const.DIGIT_VALUES] + [names.bead_digit(0)]
        writer.emit(f"lookup {const.LOOKUP_BEADS} {{")
        writer.emit(f"    sub {fea_class(sources)} by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_BEADS};")
        for feature_tag in const.COMPUTE_FEATURE_TAGS:
            writer.emit(f"feature {feature_tag} {{")
            for lookup_name in const.MULTIPLY_LOOKUP_ORDER:
                writer.emit(f"    lookup {lookup_name};")
            writer.emit(f"}} {feature_tag};")
        writer.emit(f"feature {const.BEAD_FEATURE_TAG} {{ lookup {const.LOOKUP_BEADS}; }} {const.BEAD_FEATURE_TAG};")
        return writer.text()
    except Exception as error:
        raise RuntimeError(f"generate_multiply_fea({frame_width}) failed: {error}") from error
