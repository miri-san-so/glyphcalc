"""Generate the OpenType feature file (.fea) for the fixed-frame ("abacus rods") calculator.

Pipeline (one GSUB lookup = one pass over the glyph run; the number of passes does
not depend on the frame width W):

    TAG      Type 8 (right-to-left): tag "=", B digits (value, position), the operator,
             A digits (value, position). Positions stop at W, so longer operands stay raw.
    CONFIRM  Type 6 (left-to-right): revert a tagged chain unless it starts after a
             space / start of text and is contiguous (A, op, B, =).
    RODS     Type 6 with a mark-filtering set (B digits skipped): "=" sees the operator
             directly and inserts W+1 rods of that operator (Type 2).
    READ_B   Type 6 (no flags): rod for column c reads b_c, which is always exactly
             W+2 glyphs back (W-c rods, "=", c B digits).
    READ_A   Type 6 with IgnoreMarks (B digits, op, "=" are GDEF marks): rod for column c
             reads a_c, which is always exactly W+1 glyphs back.
             merged variant: the same rule also reads the previous rod's sign mode, so
               subtraction decides the sign in the same pass (7 passes, ~46 long rules).
             split variant: READ_A only copies a_c; COMBINE (window 1) computes a +/- b
               and the sign mode (8 passes, 11 long rules -> much larger W possible).
    CARRY    Type 8 (right-to-left): ripple carry / borrow, propagate the sign flag left,
             turn the top rod into a minus sign for negative results.
    FINAL    Type 6 (left-to-right): blank leading zeros (zero width), map internal
             glyphs back to display glyphs (so no GDEF mark survives to positioning).
    BEADS    Type 1 under ss01: show result digits as soroban rods.
"""

import constants as const
import glyph_names as names


def fea_class(glyph_list):
    """Return an inline FEA glyph class `[a b c]` for a list of glyph names."""
    try:
        return "[" + " ".join(glyph_list) + "]"
    except Exception as error:
        raise RuntimeError(f"fea_class failed: {error}") from error


class FeaWriter:
    """Accumulates feature-file text and named glyph classes."""

    def __init__(self):
        """Create an empty writer."""
        try:
            self.lines = []
            self.class_members = {}
        except Exception as error:
            raise RuntimeError(f"FeaWriter.__init__ failed: {error}") from error

    def emit(self, text=""):
        """Append one line of feature-file text."""
        try:
            self.lines.append(text)
        except Exception as error:
            raise RuntimeError(f"FeaWriter.emit failed: {error}") from error

    def define_class(self, class_name, glyph_list):
        """Define a named glyph class `@class_name` and remember its members."""
        try:
            if not glyph_list:
                raise ValueError(f"class {class_name} is empty")
            self.class_members[class_name] = list(glyph_list)
            self.emit(f"@{class_name} = {fea_class(glyph_list)};")
        except Exception as error:
            raise RuntimeError(f"FeaWriter.define_class({class_name}) failed: {error}") from error

    def text(self):
        """Return the accumulated feature-file text."""
        try:
            return "\n".join(self.lines) + "\n"
        except Exception as error:
            raise RuntimeError(f"FeaWriter.text failed: {error}") from error


def define_classes(writer, frame_width, variant):
    """Define every named glyph class used by the lookups."""
    try:
        raw_digits = list(const.DIGIT_NAMES)
        a_tags = names.tagged_digits(const.OPERAND_A, frame_width)
        b_tags = names.tagged_digits(const.OPERAND_B, frame_width)
        op_tags = [names.tagged_operator(operator) for operator in const.OPERATORS]
        rods_with_b = [names.rod_with_b(operator, value) for operator in const.OPERATORS for value in const.DIGIT_VALUES]

        writer.define_class("RAW_DIGIT", raw_digits)
        writer.define_class("A_TAG", a_tags)
        writer.define_class("B_TAG", b_tags)
        writer.define_class("OP_TAG", op_tags)
        writer.define_class("DIGIT_ANY", raw_digits + a_tags + b_tags)
        for position in range(1, frame_width + 1):
            for operand in (const.OPERAND_A, const.OPERAND_B):
                writer.define_class(
                    f"{operand}_P{position}",
                    [names.tagged_digit(operand, value, position) for value in const.DIGIT_VALUES],
                )
        compact = variant == const.VARIANT_COMPACT
        b_minus_tags = names.tagged_digits(const.OPERAND_B_MINUS, frame_width) if compact else []
        if compact:
            writer.define_class("BM_TAG", b_minus_tags)
        for value in const.DIGIT_VALUES:
            writer.define_class(
                f"{const.OPERAND_A}_VAL{value}",
                [names.tagged_digit(const.OPERAND_A, value, position) for position in range(1, frame_width + 1)],
            )
            b_operands = (const.OPERAND_B, const.OPERAND_B_MINUS) if compact else (const.OPERAND_B,)
            writer.define_class(
                f"{const.OPERAND_B}_VAL{value}",
                [names.tagged_digit(operand, value, position)
                 for operand in b_operands for position in range(1, frame_width + 1)],
            )

        all_glyphs = names.all_glyph_order(frame_width, variant)
        a_tag_set = set(a_tags)
        blockers = [glyph for glyph in all_glyphs if glyph not in a_tag_set and glyph != const.GLYPH_SPACE]
        writer.define_class("BLOCKER", blockers)

        writer.define_class("ROD_ANY", [names.rod(operator) for operator in const.OPERATORS])
        writer.define_class("RB_ANY", rods_with_b)
        writer.define_class("MID_B", rods_with_b + [const.EQUAL_TAGGED] + b_tags + b_minus_tags)
        if compact:
            define_compact_classes(writer)
            return
        column_glyphs = [names.column(sign, value) for sign, value in names.column_values()]
        carried_glyphs = [names.carried(sign, carry, digit) for sign, carry, digit in names.carried_states()]
        writer.define_class("M_ANY", column_glyphs)
        writer.define_class("MID_A", column_glyphs + a_tags)
        if variant == const.VARIANT_SPLIT:
            rods_with_ab = [glyph for operator in const.OPERATORS for glyph in names.rods_with_ab(operator)]
            writer.define_class("MID_AS", rods_with_b + rods_with_ab + a_tags)
        for sign in (const.SIGN_POSITIVE, const.SIGN_NEGATIVE, const.SIGN_UNDECIDED):
            writer.define_class(
                f"M_{sign}",
                [names.column(sign_mode, value) for sign_mode, value in names.column_values() if sign_mode == sign],
            )
        for sign in (const.SIGN_POSITIVE, const.SIGN_NEGATIVE):
            for carry in const.CARRY_VALUES:
                writer.define_class(
                    f"D_{sign}_C{names.signed_suffix(carry)}",
                    [names.carried(sign, carry, digit) for digit in const.DIGIT_VALUES],
                )
            writer.define_class(
                f"D_{sign}", [names.carried(sign, carry, digit) for carry in const.CARRY_VALUES for digit in const.DIGIT_VALUES]
            )
        writer.define_class("D_ANY", carried_glyphs)
        writer.define_class("D_ZERO", [glyph for glyph in carried_glyphs if glyph.endswith(".0")])
    except Exception as error:
        raise RuntimeError(f"define_classes({frame_width}, {variant}) failed: {error}") from error


def define_compact_classes(writer):
    """Define the classes of the compact variant's COMPUTE and FINAL passes."""
    try:
        states = names.computed_states()
        writer.define_class("MID_K", writer.class_members["RB_ANY"] + writer.class_members["A_TAG"])
        writer.define_class("K_ANY", [names.computed(*state) for state in states])
        for carry in const.CARRY_VALUES:
            suffix = names.signed_suffix(carry)
            writer.define_class(f"K_C{suffix}", [names.computed(*state) for state in states if state[0] == carry])
            for zero_flag in (False, True):
                writer.define_class(
                    f"K_C{suffix}_Z{int(zero_flag)}",
                    [names.computed(*state) for state in states if state[0] == carry and state[1] == zero_flag],
                )
        for zero_flag in (False, True):
            writer.define_class(f"K_Z{int(zero_flag)}", [names.computed(*state) for state in states if state[1] == zero_flag])
        for digit in (0, 9):
            writer.define_class(f"K_D{digit}", [names.computed(*state) for state in states if state[2] == digit])
        writer.define_class("RES_N", [names.result_digit_negative(digit) for digit in const.DIGIT_VALUES])
    except Exception as error:
        raise RuntimeError(f"define_compact_classes failed: {error}") from error


def emit_gdef(writer, frame_width, variant):
    """Emit the GDEF table: B digits, tagged operator and tagged "=" are marks."""
    try:
        marks = names.mark_glyphs(frame_width, variant)
        mark_set = set(marks)
        bases = [glyph for glyph in names.all_glyph_order(frame_width, variant) if glyph not in mark_set]
        writer.emit("table GDEF {")
        writer.emit(f"    GlyphClassDef {fea_class(bases)}, , {fea_class(marks)}, ;")
        writer.emit("} GDEF;")
    except Exception as error:
        raise RuntimeError(f"emit_gdef({frame_width}) failed: {error}") from error


def emit_tag_lookup(writer, frame_width):
    """Emit TAG: right-to-left tagging of =, B digits, operator and A digits with positions."""
    try:
        writer.emit(f"lookup {const.LOOKUP_TAG} {{")
        # Guard: "=" directly followed by a digit is not an expression end (identity).
        writer.emit(f"    rsub {const.GLYPH_EQUAL}' @DIGIT_ANY by {const.GLYPH_EQUAL};")
        writer.emit(f"    rsub @RAW_DIGIT {const.GLYPH_EQUAL}' by {const.EQUAL_TAGGED};")
        writer.emit(f"    rsub @RAW_DIGIT' {const.EQUAL_TAGGED} by @{const.OPERAND_B}_P1;")
        for position in range(2, frame_width + 1):
            writer.emit(f"    rsub @RAW_DIGIT' @{const.OPERAND_B}_P{position - 1} by @{const.OPERAND_B}_P{position};")
        for operator in const.OPERATORS:
            writer.emit(
                f"    rsub @RAW_DIGIT {const.OPERATOR_RAW_GLYPH[operator]}' @B_TAG by {names.tagged_operator(operator)};"
            )
        writer.emit(f"    rsub @RAW_DIGIT' @OP_TAG by @{const.OPERAND_A}_P1;")
        for position in range(2, frame_width + 1):
            writer.emit(f"    rsub @RAW_DIGIT' @{const.OPERAND_A}_P{position - 1} by @{const.OPERAND_A}_P{position};")
        writer.emit(f"}} {const.LOOKUP_TAG};")
    except Exception as error:
        raise RuntimeError(f"emit_tag_lookup({frame_width}) failed: {error}") from error


def raw_targets(glyph_list):
    """Return the raw display glyph for every tagged/internal operand glyph in `glyph_list`."""
    try:
        targets = []
        for glyph in glyph_list:
            if glyph == const.EQUAL_TAGGED:
                targets.append(const.GLYPH_EQUAL)
            elif glyph.startswith("op."):
                operator = glyph.split(".", 1)[1]
                targets.append(const.OPERATOR_RAW_GLYPH[operator])
            else:
                value = int(glyph.split(".")[1])
                targets.append(const.DIGIT_NAMES[value])
        return targets
    except Exception as error:
        raise RuntimeError(f"raw_targets failed: {error}") from error


def emit_confirm_lookup(writer):
    """Emit CONFIRM: left-to-right validation; invalid chains are reverted to raw glyphs."""
    try:
        a_tags = writer.class_members["A_TAG"]
        b_tags = writer.class_members["B_TAG"]
        op_tags = writer.class_members["OP_TAG"]
        writer.emit(f"lookup {const.LOOKUP_CONFIRM} {{")
        writer.emit(f"    sub @BLOCKER @A_TAG' by {fea_class(raw_targets(a_tags))};")
        writer.emit("    ignore sub @A_TAG @OP_TAG';")
        writer.emit(f"    sub @OP_TAG' by {fea_class(raw_targets(op_tags))};")
        writer.emit("    ignore sub [@OP_TAG @B_TAG] @B_TAG';")
        writer.emit(f"    sub @B_TAG' by {fea_class(raw_targets(b_tags))};")
        writer.emit(f"    ignore sub @B_TAG {const.EQUAL_TAGGED}';")
        writer.emit(f"    sub {const.EQUAL_TAGGED}' by {const.GLYPH_EQUAL};")
        writer.emit(f"}} {const.LOOKUP_CONFIRM};")
    except Exception as error:
        raise RuntimeError(f"emit_confirm_lookup failed: {error}") from error


def emit_insert_lookups(writer, frame_width):
    """Emit the standalone Type 2 lookups that insert W+1 rods after a tagged "="."""
    try:
        for operator in const.OPERATORS:
            rods = " ".join([names.rod(operator)] * (frame_width + 1))
            writer.emit(f"lookup {const.LOOKUP_INSERT_TEMPLATE.format(operator=operator)} {{")
            writer.emit(f"    sub {const.EQUAL_TAGGED} by {const.EQUAL_TAGGED} {rods};")
            writer.emit(f"}} {const.LOOKUP_INSERT_TEMPLATE.format(operator=operator)};")
    except Exception as error:
        raise RuntimeError(f"emit_insert_lookups({frame_width}) failed: {error}") from error


def emit_confirm_compact(writer):
    """Emit CONFIRM for the compact variant: validate, re-tag subtraction B digits, insert rods.

    Because the pass runs left to right, B digits after a valid "-" become Bm digits,
    so the "=" learns the operator from its predecessor and inserts the matching rods
    in the same pass (no mark-filtering pass needed).
    """
    try:
        a_tags = writer.class_members["A_TAG"]
        b_tags = writer.class_members["B_TAG"]
        b_minus_tags = writer.class_members["BM_TAG"]
        op_tags = writer.class_members["OP_TAG"]
        minus_tag = names.tagged_operator(const.OPERATOR_MINUS)
        plus_tag = names.tagged_operator(const.OPERATOR_PLUS)
        writer.emit(f"lookup {const.LOOKUP_CONFIRM} {{")
        writer.emit(f"    sub @BLOCKER @A_TAG' by {fea_class(raw_targets(a_tags))};")
        writer.emit("    ignore sub @A_TAG @OP_TAG';")
        writer.emit(f"    sub @OP_TAG' by {fea_class(raw_targets(op_tags))};")
        writer.emit(f"    sub [{minus_tag} @BM_TAG] @B_TAG' by {fea_class(b_minus_tags)};")
        writer.emit(f"    ignore sub [{plus_tag} @B_TAG] @B_TAG';")
        writer.emit(f"    sub @B_TAG' by {fea_class(raw_targets(b_tags))};")
        for operator, tag_class in ((const.OPERATOR_MINUS, "@BM_TAG"), (const.OPERATOR_PLUS, "@B_TAG")):
            writer.emit(
                f"    sub {tag_class} {const.EQUAL_TAGGED}' lookup {const.LOOKUP_INSERT_TEMPLATE.format(operator=operator)};"
            )
        writer.emit(f"    sub {const.EQUAL_TAGGED}' by {const.GLYPH_EQUAL};")
        writer.emit(f"}} {const.LOOKUP_CONFIRM};")
    except Exception as error:
        raise RuntimeError(f"emit_confirm_compact failed: {error}") from error


def emit_compute_compact(writer, frame_width):
    """Emit COMPUTE (compact): Type 8 right-to-left, IgnoreMarks.

    Rod c reads a_c exactly W+1 non-mark glyphs back (unprocessed rods and A digits),
    b_c from its own glyph (rb.op.b) and the carry/borrow + lower-zero flag from its
    already-processed right neighbour (lookahead), and becomes k.c{carry}.z{flag}.{digit}.
    """
    try:
        middle = " ".join(["@MID_K"] * frame_width)
        contexts_by_operator = {
            const.OPERATOR_PLUS: [("@K_C0", 0, False), ("@K_C1", 1, False)],
            const.OPERATOR_MINUS: [("@K_C0_Z0", 0, False), ("@K_C0_Z1", 0, True),
                                   ("@K_Cn1_Z0", -1, False), ("@K_Cn1_Z1", -1, True)],
        }
        writer.emit(f"lookup {const.LOOKUP_COMPUTE} {{")
        writer.emit("    lookupflag IgnoreMarks;")
        for backtrack_kind in ("digit", "none"):
            a_values = const.DIGIT_VALUES if backtrack_kind == "digit" else (0,)
            for operator in const.OPERATORS:
                inputs = [names.rod_with_b(operator, value) for value in const.DIGIT_VALUES]
                sign = 1 if operator == const.OPERATOR_PLUS else -1
                for a_value in a_values:
                    backtrack = f"@{const.OPERAND_A}_VAL{a_value} {middle} " if backtrack_kind == "digit" else ""
                    contexts = contexts_by_operator[operator] + [("", 0, True)]
                    for lookahead, carry_in, lower_zero in contexts:
                        targets = []
                        for b_value in const.DIGIT_VALUES:
                            total = a_value + sign * b_value + carry_in
                            digit = total % 10
                            targets.append(names.computed(total // 10, lower_zero and digit == 0, digit))
                        suffix = f" {lookahead}" if lookahead else ""
                        writer.emit(f"    rsub {backtrack}{fea_class(inputs)}'{suffix} by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_COMPUTE};")
    except Exception as error:
        raise RuntimeError(f"emit_compute_compact({frame_width}) failed: {error}") from error


def emit_final_compact(writer):
    """Emit FINAL (compact): sign from the top rod, ten's complement in negative mode, blanks."""
    try:
        states = names.computed_states()
        k_glyphs = [names.computed(*state) for state in states]
        complement_lower_zero = [names.result_digit_negative((10 - state[2]) % 10) for state in states]
        complement_lower_nonzero = [names.result_digit_negative(9 - state[2]) for state in states]
        positive = [names.result_digit(state[2]) for state in states]
        negative_lead = f"[{const.RESULT_MINUS} {const.RESULT_BLANK_NEGATIVE}]"
        negative_any = f"[{const.RESULT_MINUS} {const.RESULT_BLANK_NEGATIVE} @RES_N]"
        operand_glyphs = (
            writer.class_members["A_TAG"] + writer.class_members["B_TAG"] + writer.class_members["BM_TAG"]
            + writer.class_members["OP_TAG"] + [const.EQUAL_TAGGED]
        )
        writer.emit(f"lookup {const.LOOKUP_FINAL} {{")
        writer.emit(f"    sub {const.GLYPH_EQUAL} @K_Cn1' by {const.RESULT_MINUS};")
        writer.emit(f"    sub {negative_lead} @K_D0' @K_Z1 by {const.RESULT_BLANK_NEGATIVE};")
        writer.emit(f"    sub {negative_lead} @K_D9' @K_Z0 by {const.RESULT_BLANK_NEGATIVE};")
        writer.emit(f"    sub {negative_any} @K_ANY' @K_Z1 by {fea_class(complement_lower_zero)};")
        writer.emit(f"    sub {negative_any} @K_ANY' @K_Z0 by {fea_class(complement_lower_nonzero)};")
        writer.emit(f"    sub {negative_any} @K_ANY' by {fea_class(complement_lower_zero)};")
        writer.emit(f"    sub [{const.GLYPH_EQUAL} {const.RESULT_BLANK}] @K_D0' @K_ANY by {const.RESULT_BLANK};")
        writer.emit(f"    sub @K_ANY' by {fea_class(positive)};")
        writer.emit(f"    sub {fea_class(operand_glyphs)}' by {fea_class(raw_targets(operand_glyphs))};")
        writer.emit(f"}} {const.LOOKUP_FINAL};")
        if len(k_glyphs) != len(positive):
            raise ValueError("K glyph and target lists differ in length")
    except Exception as error:
        raise RuntimeError(f"emit_final_compact failed: {error}") from error


def emit_rod_lookups(writer, frame_width):
    """Emit the Type 2 rod insertions and RODS, which picks the operator past the B marks."""
    try:
        for operator in const.OPERATORS:
            rods = " ".join([names.rod(operator)] * (frame_width + 1))
            writer.emit(f"lookup {const.LOOKUP_INSERT_TEMPLATE.format(operator=operator)} {{")
            writer.emit(f"    sub {const.EQUAL_TAGGED} by {const.EQUAL_TAGGED} {rods};")
            writer.emit(f"}} {const.LOOKUP_INSERT_TEMPLATE.format(operator=operator)};")
        writer.emit(f"lookup {const.LOOKUP_RODS} {{")
        writer.emit(f"    lookupflag UseMarkFilteringSet [@OP_TAG {const.EQUAL_TAGGED}];")
        for operator in const.OPERATORS:
            writer.emit(
                f"    sub {names.tagged_operator(operator)} {const.EQUAL_TAGGED}' "
                f"lookup {const.LOOKUP_INSERT_TEMPLATE.format(operator=operator)};"
            )
        writer.emit(f"}} {const.LOOKUP_RODS};")
    except Exception as error:
        raise RuntimeError(f"emit_rod_lookups({frame_width}) failed: {error}") from error


def emit_read_b_lookup(writer, frame_width):
    """Emit READ_B: rod c reads b_c at the constant backtrack distance W+2."""
    try:
        middle = " ".join(["@MID_B"] * (frame_width + 1))
        rods = [names.rod(operator) for operator in const.OPERATORS]
        writer.emit(f"lookup {const.LOOKUP_READ_B} {{")
        for value in const.DIGIT_VALUES:
            targets = [names.rod_with_b(operator, value) for operator in const.OPERATORS]
            writer.emit(f"    sub @{const.OPERAND_B}_VAL{value} {middle} {fea_class(rods)}' by {fea_class(targets)};")
        fallback = [names.rod_with_b(operator, 0) for operator in const.OPERATORS]
        writer.emit(f"    sub {fea_class(rods)}' by {fea_class(fallback)};")
        writer.emit(f"}} {const.LOOKUP_READ_B};")
    except Exception as error:
        raise RuntimeError(f"emit_read_b_lookup({frame_width}) failed: {error}") from error


def minus_column_output(previous_sign, column_value):
    """Return the column glyph for a subtraction column value given the previous rod's sign mode.

    The first non-zero column (from the left) decides the sign; in negative mode the
    stored value is negated so that the carry pass always computes a magnitude.
    """
    try:
        if previous_sign == const.SIGN_UNDECIDED:
            if column_value > 0:
                return names.column(const.SIGN_POSITIVE, column_value)
            if column_value < 0:
                return names.column(const.SIGN_NEGATIVE, -column_value)
            return names.column(const.SIGN_UNDECIDED, 0)
        if previous_sign == const.SIGN_POSITIVE:
            return names.column(const.SIGN_POSITIVE, column_value)
        return names.column(const.SIGN_NEGATIVE, -column_value)
    except Exception as error:
        raise RuntimeError(f"minus_column_output({previous_sign}, {column_value}) failed: {error}") from error


def emit_read_a_merged(writer, frame_width):
    """Emit READ_A (merged variant): rod c reads a_c (W+1 back, marks ignored) and the previous rod.

    One class-to-class rule per (a value, previous sign mode): the input class is the ten
    rb glyphs of an operator, so b is carried by the input glyph itself.
    """
    try:
        middle = " ".join(["@MID_A"] * (frame_width - 1))
        rb_plus = [names.rod_with_b(const.OPERATOR_PLUS, value) for value in const.DIGIT_VALUES]
        rb_minus = [names.rod_with_b(const.OPERATOR_MINUS, value) for value in const.DIGIT_VALUES]
        writer.emit(f"lookup {const.LOOKUP_READ_A} {{")
        writer.emit("    lookupflag IgnoreMarks;")
        # Top rod (column W): its non-mark predecessor is a_0; it has no digits of its own.
        writer.emit(f"    sub @A_TAG {rb_plus[0]}' by {names.column(const.SIGN_POSITIVE, 0)};")
        writer.emit(f"    sub @A_TAG {rb_minus[0]}' by {names.column(const.SIGN_UNDECIDED, 0)};")
        for a_value in const.DIGIT_VALUES:
            prefix = f"@{const.OPERAND_A}_VAL{a_value} {middle}".rstrip()
            targets = [names.column(const.SIGN_POSITIVE, a_value + b_value) for b_value in const.DIGIT_VALUES]
            writer.emit(f"    sub {prefix} @M_ANY {fea_class(rb_plus)}' by {fea_class(targets)};")
            for previous_sign in (const.SIGN_UNDECIDED, const.SIGN_POSITIVE, const.SIGN_NEGATIVE):
                targets = [minus_column_output(previous_sign, a_value - b_value) for b_value in const.DIGIT_VALUES]
                writer.emit(f"    sub {prefix} @M_{previous_sign} {fea_class(rb_minus)}' by {fea_class(targets)};")
        # Fallback: column beyond the length of A, so a = 0.
        targets = [names.column(const.SIGN_POSITIVE, b_value) for b_value in const.DIGIT_VALUES]
        writer.emit(f"    sub @M_ANY {fea_class(rb_plus)}' by {fea_class(targets)};")
        for previous_sign in (const.SIGN_UNDECIDED, const.SIGN_POSITIVE, const.SIGN_NEGATIVE):
            targets = [minus_column_output(previous_sign, -b_value) for b_value in const.DIGIT_VALUES]
            writer.emit(f"    sub @M_{previous_sign} {fea_class(rb_minus)}' by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_READ_A};")
    except Exception as error:
        raise RuntimeError(f"emit_read_a_merged({frame_width}) failed: {error}") from error


def emit_read_a_split(writer, frame_width):
    """Emit READ_A (split variant): rod c only copies a_c (W+1 back, marks ignored) into its state."""
    try:
        middle = " ".join(["@MID_AS"] * frame_width)
        rods_with_b = writer.class_members["RB_ANY"]
        writer.emit(f"lookup {const.LOOKUP_READ_A} {{")
        writer.emit("    lookupflag IgnoreMarks;")
        for a_value in const.DIGIT_VALUES:
            targets = [
                names.rod_with_ab(rod_name.split(".")[1], a_value, int(rod_name.split(".")[2]))
                for rod_name in rods_with_b
            ]
            writer.emit(f"    sub @{const.OPERAND_A}_VAL{a_value} {middle} @RB_ANY' by {fea_class(targets)};")
        targets = [names.rod_with_ab(rod_name.split(".")[1], 0, int(rod_name.split(".")[2])) for rod_name in rods_with_b]
        writer.emit(f"    sub @RB_ANY' by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_READ_A};")
    except Exception as error:
        raise RuntimeError(f"emit_read_a_split({frame_width}) failed: {error}") from error


def emit_combine_lookup(writer):
    """Emit COMBINE (split variant): s = a +/- b and the sign mode from the previous rod (window 1)."""
    try:
        rab_plus = names.rods_with_ab(const.OPERATOR_PLUS)
        rab_minus = names.rods_with_ab(const.OPERATOR_MINUS)
        pairs = [(a_value, b_value) for a_value in const.DIGIT_VALUES for b_value in const.DIGIT_VALUES]
        writer.emit(f"lookup {const.LOOKUP_COMBINE} {{")
        previous_classes = {
            const.SIGN_UNDECIDED: f"[{const.EQUAL_TAGGED} @M_{const.SIGN_UNDECIDED}]",
            const.SIGN_POSITIVE: f"@M_{const.SIGN_POSITIVE}",
            const.SIGN_NEGATIVE: f"@M_{const.SIGN_NEGATIVE}",
        }
        for previous_sign, previous_class in previous_classes.items():
            targets = [minus_column_output(previous_sign, a_value - b_value) for a_value, b_value in pairs]
            writer.emit(f"    sub {previous_class} {fea_class(rab_minus)}' by {fea_class(targets)};")
        targets = [names.column(const.SIGN_POSITIVE, a_value + b_value) for a_value, b_value in pairs]
        writer.emit(f"    sub {fea_class(rab_plus)}' by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_COMBINE};")
    except Exception as error:
        raise RuntimeError(f"emit_combine_lookup failed: {error}") from error


def carry_target(column_sign, column_value, carry_in, neighbour_sign):
    """Return the carried glyph for a rod given the carry coming from its right neighbour."""
    try:
        total = column_value + carry_in
        sign = neighbour_sign if column_sign == const.SIGN_UNDECIDED else column_sign
        return names.carried(sign, total // 10, total % 10)
    except Exception as error:
        raise RuntimeError(f"carry_target({column_sign}, {column_value}, {carry_in}) failed: {error}") from error


def emit_carry_lookup(writer):
    """Emit CARRY: right-to-left carry/borrow ripple and minus sign on the top rod."""
    try:
        column_pairs = names.column_values()
        inputs = [names.column(sign, value) for sign, value in column_pairs]
        negative_lookahead = fea_class(["@D_" + const.SIGN_NEGATIVE])
        writer.emit(f"lookup {const.LOOKUP_CARRY} {{")
        writer.emit(
            f"    rsub {const.EQUAL_TAGGED} {names.column(const.SIGN_UNDECIDED, 0)}' "
            f"{negative_lookahead} by {const.RESULT_MINUS};"
        )
        for neighbour_sign in (const.SIGN_POSITIVE, const.SIGN_NEGATIVE):
            for carry_in in const.CARRY_VALUES:
                targets = [carry_target(sign, value, carry_in, neighbour_sign) for sign, value in column_pairs]
                lookahead = f"@D_{neighbour_sign}_C{names.signed_suffix(carry_in)}"
                writer.emit(f"    rsub {fea_class(inputs)}' {lookahead} by {fea_class(targets)};")
        targets = [carry_target(sign, value, 0, const.SIGN_POSITIVE) for sign, value in column_pairs]
        writer.emit(f"    rsub {fea_class(inputs)}' by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_CARRY};")
    except Exception as error:
        raise RuntimeError(f"emit_carry_lookup failed: {error}") from error


def emit_final_lookup(writer):
    """Emit FINAL: blank leading zeros and map every internal glyph to a display glyph."""
    try:
        carried_glyphs = writer.class_members["D_ANY"]
        result_targets = [names.result_digit(int(glyph.rsplit(".", 1)[1])) for glyph in carried_glyphs]
        operand_glyphs = (
            writer.class_members["A_TAG"]
            + writer.class_members["B_TAG"]
            + writer.class_members["OP_TAG"]
            + [const.EQUAL_TAGGED]
        )
        leading = fea_class([const.GLYPH_EQUAL, const.RESULT_BLANK, const.RESULT_MINUS])
        writer.emit(f"lookup {const.LOOKUP_FINAL} {{")
        writer.emit(f"    sub {leading} @D_ZERO' @D_ANY by {const.RESULT_BLANK};")
        writer.emit(f"    sub @D_ANY' by {fea_class(result_targets)};")
        writer.emit(f"    sub {fea_class(operand_glyphs)}' by {fea_class(raw_targets(operand_glyphs))};")
        writer.emit(f"}} {const.LOOKUP_FINAL};")
    except Exception as error:
        raise RuntimeError(f"emit_final_lookup failed: {error}") from error


def emit_bead_lookup(writer, variant):
    """Emit BEADS (ss01): show result digits and leading blanks as soroban rods."""
    try:
        sources = [names.result_digit(digit) for digit in const.DIGIT_VALUES] + [const.RESULT_BLANK]
        targets = [names.bead_digit(digit) for digit in const.DIGIT_VALUES] + [names.bead_digit(0)]
        if variant == const.VARIANT_COMPACT:
            sources += [names.result_digit_negative(digit) for digit in const.DIGIT_VALUES] + [const.RESULT_BLANK_NEGATIVE]
            targets += [names.bead_digit(digit) for digit in const.DIGIT_VALUES] + [names.bead_digit(0)]
        writer.emit(f"lookup {const.LOOKUP_BEADS} {{")
        writer.emit(f"    sub {fea_class(sources)} by {fea_class(targets)};")
        writer.emit(f"}} {const.LOOKUP_BEADS};")
    except Exception as error:
        raise RuntimeError(f"emit_bead_lookup failed: {error}") from error


def emit_features(writer, variant):
    """Register the compute lookups under calt and rlig, and BEADS under ss01."""
    try:
        for feature_tag in const.COMPUTE_FEATURE_TAGS:
            writer.emit(f"feature {feature_tag} {{")
            for lookup_name in const.LOOKUP_ORDER_BY_VARIANT[variant]:
                writer.emit(f"    lookup {lookup_name};")
            writer.emit(f"}} {feature_tag};")
        writer.emit(f"feature {const.BEAD_FEATURE_TAG} {{")
        writer.emit(f"    lookup {const.LOOKUP_BEADS};")
        writer.emit(f"}} {const.BEAD_FEATURE_TAG};")
    except Exception as error:
        raise RuntimeError(f"emit_features failed: {error}") from error


def generate_fea(frame_width, variant=const.DEFAULT_VARIANT):
    """Return the complete feature file text for frame width `frame_width` (W >= 2) and a variant."""
    try:
        if frame_width < 2:
            raise ValueError("frame width must be at least 2")
        if variant not in const.VARIANTS:
            raise ValueError(f"unknown variant {variant}")
        writer = FeaWriter()
        for script_tag, language_tag in const.LANGUAGE_SYSTEMS:
            writer.emit(f"languagesystem {script_tag} {language_tag};")
        define_classes(writer, frame_width, variant)
        emit_gdef(writer, frame_width, variant)
        if variant == const.VARIANT_COMPACT:
            emit_insert_lookups(writer, frame_width)
            emit_tag_lookup(writer, frame_width)
            emit_confirm_compact(writer)
            emit_read_b_lookup(writer, frame_width)
            emit_compute_compact(writer, frame_width)
            emit_final_compact(writer)
            emit_bead_lookup(writer, variant)
            emit_features(writer, variant)
            return writer.text()
        emit_tag_lookup(writer, frame_width)
        emit_confirm_lookup(writer)
        emit_rod_lookups(writer, frame_width)
        emit_read_b_lookup(writer, frame_width)
        if variant == const.VARIANT_MERGED:
            emit_read_a_merged(writer, frame_width)
        else:
            emit_read_a_split(writer, frame_width)
            emit_combine_lookup(writer)
        emit_carry_lookup(writer)
        emit_final_lookup(writer)
        emit_bead_lookup(writer, variant)
        emit_features(writer, variant)
        return writer.text()
    except Exception as error:
        raise RuntimeError(f"generate_fea({frame_width}, {variant}) failed: {error}") from error
