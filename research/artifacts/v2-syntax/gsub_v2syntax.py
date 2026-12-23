"""GSUB generator of the v2-syntax prototype (research/v2-syntax.md section 4).

x and / are v1 (D19) unchanged; + and - are replaced by ONE engine that handles decimals, a negative
first operand and chains of up to M operands:

    0 GLUE          Type 6   (v1, D26)
    1 TAG           Type 8   guards; operands tagged by index t from the right (xT/xI), points (only
                             with 1..F digits after them), operators (oT{t}), leading sign (sgT)
    2 CONFIRM       Type 6   left boundary of the leftmost element, term sign of every digit (from the
                             operator on its left), hyphen guard; reverts cascade to the right
    3 PAD_OPERANDS  Type 6   (decimals) each operator / '=' pads the operand on its left to exactly F
                             fraction glyphs (+ a virtual point for an integer operand) via nested
                             Type 2 lookups: every operand then ends at the same column
    4 PAD           Type 2   x / padding (v1) and the rods: '=' sgnSlot stopC slotC x R
    5 COPY_A        Type 6   x / (v1)
    6.. FETCH_t     Type 8   one pass per operand index t = 1..M, IgnoreLigatures: rod k reads glyph k
                             of operand t at the constant distance R+t+2 (operands 1..t-1 are hidden
                             ligatures), adds its signed digit to the rod, then hides operand t
      NORMALIZE     Type 8   column sums -> signed digits -9..9 with carries (truncated division);
                             trailing (pad-only) and leading (never read) rods become MARK blanks
      LOCAL         Type 6   IgnoreMarks: sign = first non-zero signed digit (v1 subtraction logic)
      RIPPLE        Type 8   IgnoreMarks: magnitude with borrow (v1), point passes the borrow
      REMAINDER     (v1)
      ZEROS         Type 6   IgnoreMarks: '-' into the sign slot, blank leading zeros (MARK), keep the
                             zero before the point, normalise to hidden finals
      SEAL / REVEAL          IgnoreMarks, otherwise v1/D36 (fail-closed, D33)
      CLOSURE       Type 3   (v1, D34)
"""

import gsub_program as base
import glyph_inventory as inventory
import inventory_v2syntax as names_v2
from syntax_constants import constants

glyph_list = base.glyph_list
repeat_class = base.repeat_class
DIGITS = inventory.DIGIT_VALUES
INDENT = base.INDENT
FLAG_IGNORE_MARKS = "IgnoreMarks"
LOOKUP_PAD_OPERANDS = "PAD_OPERANDS"
LOOKUP_NORMALIZE = "NORMALIZE"
FETCH_PREFIX = "FETCH_"


def fetch_lookup_name(operand_index):
    """Return the FETCH lookup name of operand index t.

    Args:
        operand_index: t.
    """
    try:
        return f"{FETCH_PREFIX}{operand_index}"
    except Exception as error:
        raise RuntimeError(f"fetch_lookup_name failed: {error}") from error


def top_level_lookups(params):
    """Return the top-level lookup names in pipeline order.

    Args:
        params: SyntaxParams.
    """
    try:
        names = [constants.LOOKUP_GLUE, constants.LOOKUP_TAG, constants.LOOKUP_CONFIRM]
        if params.fraction_digits:
            names.append(LOOKUP_PAD_OPERANDS)
        names += [constants.LOOKUP_PAD, constants.LOOKUP_COPY_A]
        names += [fetch_lookup_name(index) for index in range(1, params.chain_operands + 1)]
        names += [LOOKUP_NORMALIZE, constants.LOOKUP_LOCAL, constants.LOOKUP_RIPPLE, constants.LOOKUP_REMAINDER,
                  constants.LOOKUP_ZEROS, constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL, constants.LOOKUP_CLOSURE]
        return names
    except Exception as error:
        raise RuntimeError(f"top_level_lookups failed: {error}") from error


def operand_tag_glyphs(params, operand_index):
    """Return the TAG glyphs of operand t, value-major: xT{t}_0..9 then (decimals) xI{t}_0..9.

    Args:
        params: SyntaxParams.
        operand_index: t.
    """
    try:
        glyphs = [names_v2.tag_digit(operand_index, value) for value in DIGITS]
        if params.fraction_digits:
            glyphs += [names_v2.tag_integer_digit(operand_index, value) for value in DIGITS]
        return glyphs
    except Exception as error:
        raise RuntimeError(f"operand_tag_glyphs failed: {error}") from error


def confirmed_digits(operand_index, term_signs=names_v2.TERM_SIGNS):
    """Return the confirmed digit glyphs of operand t for the given term signs.

    Args:
        operand_index: t.
        term_signs: iterable of SIGN_* letters.
    """
    try:
        return [names_v2.confirmed_digit(operand_index, term_sign, value)
                for term_sign in term_signs for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"confirmed_digits failed: {error}") from error


def operand_glyphs(params, operand_index):
    """Return every confirmed / padded glyph of operand t (what FETCH_t reads and then hides).

    Args:
        params: SyntaxParams.
        operand_index: t.
    """
    try:
        glyphs = confirmed_digits(operand_index)
        if params.fraction_digits:
            glyphs += [names_v2.confirmed_point(operand_index, term_sign) for term_sign in names_v2.TERM_SIGNS]
            glyphs += [names_v2.pad_glyph(operand_index), names_v2.virtual_point(operand_index)]
        return glyphs
    except Exception as error:
        raise RuntimeError(f"operand_glyphs failed: {error}") from error


def hidden_of(params, operand_index):
    """Return the hidden (ligature) glyph for each glyph of operand_glyphs(t), in the same order.

    Args:
        params: SyntaxParams.
        operand_index: t.
    """
    try:
        hidden = [names_v2.hidden_digit(value) for _sign in names_v2.TERM_SIGNS for value in DIGITS]
        if params.fraction_digits:
            hidden += [names_v2.GLYPH_HIDDEN_POINT] * len(names_v2.TERM_SIGNS)
            hidden += [names_v2.GLYPH_HIDDEN_PAD, names_v2.GLYPH_HIDDEN_PAD]
        return hidden
    except Exception as error:
        raise RuntimeError(f"hidden_of failed: {error}") from error


def frame_glyphs(params):
    """Return the frame glyphs every FETCH window may cross: '=', sign slot, stop and value rods.

    Args:
        params: SyntaxParams.
    """
    try:
        glyphs = [names_v2.GLYPH_EQ_CHAIN, names_v2.GLYPH_SIGN_SLOT, names_v2.GLYPH_STOP_ROD,
                  names_v2.GLYPH_STOP_EXHAUSTED, names_v2.GLYPH_OVERFLOW_ROD, names_v2.GLYPH_VALUE_SLOT,
                  names_v2.GLYPH_NEVER_EXHAUSTED]
        if params.fraction_digits:
            glyphs += [names_v2.GLYPH_POINT_LIVE, names_v2.GLYPH_POINT_EXHAUSTED]
        glyphs += [names_v2.real_rod(value, flag) for value in range(-params.accumulator_limit, params.accumulator_limit + 1)
                   for flag in names_v2.ROD_FLAGS]
        return glyphs
    except Exception as error:
        raise RuntimeError(f"frame_glyphs failed: {error}") from error


def value_rod_inputs(params, operand_index):
    """Return the value-rod states that can exist before FETCH_t (accumulator within 9(t-1)).

    Args:
        params: SyntaxParams.
        operand_index: t.
    """
    try:
        limit = (constants.RADIX - 1) * (operand_index - 1)
        states = [names_v2.GLYPH_VALUE_SLOT, names_v2.GLYPH_NEVER_EXHAUSTED]
        values = [0, 0]
        for value in range(-limit, limit + 1):
            for flag in names_v2.ROD_FLAGS:
                states.append(names_v2.real_rod(value, flag))
                values.append(value)
        return states, values
    except Exception as error:
        raise RuntimeError(f"value_rod_inputs failed: {error}") from error


def emit_classes_v2(writer, params):
    """Emit the classes of the new + / - engine and the extended shared classes.

    Args:
        writer: FeaWriter (gsub_program.FeaWriter).
        params: SyntaxParams.
    """
    try:
        operand_indices = range(1, params.chain_operands + 1)
        operator_indices = range(1, params.chain_operands)
        all_tags = []
        for operand_index in operand_indices:
            writer.define_class(f"XANY_{operand_index}", operand_tag_glyphs(params, operand_index))
            writer.define_class(f"XT_{operand_index}", [names_v2.tag_digit(operand_index, value) for value in DIGITS])
            if params.fraction_digits:
                writer.define_class(f"XI_{operand_index}",
                                    [names_v2.tag_integer_digit(operand_index, value) for value in DIGITS])
            all_tags += operand_tag_glyphs(params, operand_index)
            for term_sign in names_v2.TERM_SIGNS:
                writer.define_class(f"CD_{operand_index}{term_sign}", confirmed_digits(operand_index, (term_sign,)))
            writer.define_class(f"CD_{operand_index}", confirmed_digits(operand_index))
            if params.fraction_digits:
                writer.define_class(f"CP_{operand_index}", [names_v2.confirmed_point(operand_index, term_sign)
                                                            for term_sign in names_v2.TERM_SIGNS])
            writer.define_class(f"OPERAND_{operand_index}", operand_glyphs(params, operand_index))
        writer.define_class("XANY_ALL", all_tags)
        for operand_index in operator_indices:
            writer.define_class(f"OT_{operand_index}", [names_v2.tag_operator(operand_index, raw)
                                                        for raw in names_v2.ADDITIVE_RAW_OPERATORS])
            writer.define_class(f"OV_{operand_index}", [names_v2.confirmed_operator(operand_index, raw)
                                                        for raw in names_v2.ADDITIVE_RAW_OPERATORS])
        writer.define_class("ADDOP_RAW", list(names_v2.ADDITIVE_RAW_OPERATORS))
        writer.define_class("SIGN_RAW", list(names_v2.SIGN_RAW_GLYPHS))
        signs_tagged = [names_v2.tag_sign(raw) for raw in names_v2.SIGN_RAW_GLYPHS] if params.negative_first else []
        signs_confirmed = [names_v2.confirmed_sign(raw) for raw in names_v2.SIGN_RAW_GLYPHS] if params.negative_first else []
        if params.negative_first:
            writer.define_class("SGT", signs_tagged)
            writer.define_class("SGV", signs_confirmed)
        # Leftmost elements: a sign or a digit of an operand t >= 2.
        firstable, firstable_raw, firstable_confirmed = [], [], []
        for raw in (names_v2.SIGN_RAW_GLYPHS if params.negative_first else ()):
            firstable.append(names_v2.tag_sign(raw))
            firstable_raw.append(raw)
            firstable_confirmed.append(names_v2.confirmed_sign(raw))
        for operand_index in range(2, params.chain_operands + 1):
            tags = operand_tag_glyphs(params, operand_index)
            firstable += tags
            firstable_raw += [constants.DIGIT_NAMES[index % constants.RADIX] for index in range(len(tags))]
            firstable_confirmed += [names_v2.confirmed_digit(operand_index, names_v2.SIGN_PLUS, index % constants.RADIX)
                                    for index in range(len(tags))]
        writer.define_class("FIRSTABLE", firstable)
        writer.define_class("FIRSTABLE_RAW", firstable_raw)
        writer.define_class("FIRSTABLE_OK", firstable_confirmed)
        # Every new tag reverted: digits -> raw digits, points -> period, operators / signs -> raw.
        tag_glyphs, tag_raw = [], []
        for operand_index in operand_indices:
            tags = operand_tag_glyphs(params, operand_index)
            tag_glyphs += tags
            tag_raw += [constants.DIGIT_NAMES[index % constants.RADIX] for index in range(len(tags))]
            if params.fraction_digits:
                tag_glyphs.append(names_v2.tag_point(operand_index))
                tag_raw.append(constants.GLYPH_PERIOD)
        for operand_index in operator_indices:
            for raw in names_v2.ADDITIVE_RAW_OPERATORS:
                tag_glyphs.append(names_v2.tag_operator(operand_index, raw))
                tag_raw.append(raw)
        for raw in (names_v2.SIGN_RAW_GLYPHS if params.negative_first else ()):
            tag_glyphs.append(names_v2.tag_sign(raw))
            tag_raw.append(raw)
        writer.define_class("ADD_TAGS", tag_glyphs)
        writer.define_class("ADD_TAGS_RAW", tag_raw)

        # Guard classes (TAG). Tagged digits of either engine count as digits right after '='.
        writer.define_class("DIGIT_LIKE2", ["@RAW_DIGIT", "@FW_DIGIT", "@ALL_AT", "@AO", "@DT", "@XANY_ALL"])
        guard_digits = ["@RAW_DIGIT", "@FW_DIGIT", "@AO", "@DT", "@XANY_1"]
        writer.define_class("GUARD_AFTER_SPACES2", guard_digits)
        writer.define_class("SIGNLIKE", [constants.GLYPH_HYPHEN, constants.GLYPH_MINUS, constants.GLYPH_PERIOD]
                            + signs_tagged)
        writer.define_class("SIGNPLAIN", [constants.GLYPH_HYPHEN, constants.GLYPH_MINUS] + signs_tagged)
        writer.define_class("SIGN_OR_POINT_RAW", [constants.GLYPH_HYPHEN, constants.GLYPH_MINUS, constants.GLYPH_PERIOD])
        confirmed_all = [glyph for operand_index in operand_indices for glyph in operand_glyphs(params, operand_index)]
        operators_all = [names_v2.confirmed_operator(operand_index, raw) for operand_index in operator_indices
                         for raw in names_v2.ADDITIVE_RAW_OPERATORS]
        writer.define_class("DIGIT_ANY2", ["@DIGIT_ANY", "@XANY_ALL"] + confirmed_digits_all(params))
        writer.define_class("BAD2", ["@BAD_PREDECESSOR", names_v2.GLYPH_EQ_CHAIN] + operators_all + confirmed_all
                            + signs_confirmed)

        # FETCH wildcards: frame + operators 1..t-1 + operand t (two contiguous ID ranges).
        for operand_index in operand_indices:
            operators_right = [names_v2.confirmed_operator(index, raw) for index in range(1, operand_index)
                               for raw in names_v2.ADDITIVE_RAW_OPERATORS]
            writer.define_class(f"WILD_{operand_index}", frame_glyphs(params) + operators_right
                                + operand_glyphs(params, operand_index))
        exhausted = [names_v2.GLYPH_NEVER_EXHAUSTED, names_v2.GLYPH_STOP_EXHAUSTED] + [
            names_v2.real_rod(value, names_v2.FLAG_EXHAUSTED)
            for value in range(-params.accumulator_limit, params.accumulator_limit + 1)]
        if params.fraction_digits:
            exhausted.append(names_v2.GLYPH_POINT_EXHAUSTED)
        writer.define_class("ROD_EXHAUSTED", exhausted)

        # NORMALIZE / LOCAL / RIPPLE / ZEROS classes.
        carries = range(-params.carry_limit, params.carry_limit + 1)
        normalized_all, normalized_values = [], []
        for digit in inventory.signed_range():
            for carry in carries:
                normalized_all.append(names_v2.normalized_rod(digit, carry))
                normalized_values.append(digit)
        writer.define_class("NE_ALL", normalized_all)
        for carry in carries:
            members = [names_v2.normalized_rod(digit, carry) for digit in inventory.signed_range()]
            if params.fraction_digits:
                members.append(names_v2.point_carry(carry))
            writer.define_class(f"CARRY_{names_v2.signed_name(carry)}", members)
        if params.fraction_digits:
            writer.define_class("PTC_ALL", [names_v2.point_carry(carry) for carry in carries])
        writer.define_class("RN_ANY", [f"rn{value}_{borrow}" for value in DIGITS for borrow in range(2)])
        writer.define_class("RS_ANY", [f"rs{value}_{borrow}" for value in DIGITS for borrow in range(2)])
        negative_markers = ["@RN_ANY", names_v2.GLYPH_NEGATIVE_ZERO]
        if params.fraction_digits:
            negative_markers += [names_v2.point_rippled("M", borrow) for borrow in range(2)]
        writer.define_class("NEGATIVE_RIGHT", negative_markers)
        borrow_one = ["@RSN_BORROW1"]
        if params.fraction_digits:
            borrow_one += [names_v2.point_rippled(letter, 1) for letter in names_v2.POINT_SIGNS]
        writer.define_class("BORROW1_V2", borrow_one)
        writer.define_class("ZERO_RES", ["@RSN_ZERO", names_v2.GLYPH_NEGATIVE_ZERO])
        writer.define_class("DIGIT_RES", ["@RSN_ANY", names_v2.GLYPH_NEGATIVE_ZERO])
        point_rippled_all = [names_v2.point_rippled(letter, borrow) for letter in names_v2.POINT_SIGNS
                             for borrow in range(2)] if params.fraction_digits else []
        point_intermediate = ([names_v2.point_signed(letter) for letter in names_v2.POINT_SIGNS] + ["@PTC_ALL"]
                              if params.fraction_digits else [])
        signed_all = [inventory.signed_difference_glyph(value, sign) for sign in inventory.SIGNS
                      for value in inventory.signed_range()]
        # Everything a value rod of an overflowed expression can hold when ZEROS kills it (LOCAL and
        # RIPPLE never start there: the left neighbour of its first rod is the overflow rod).
        writer.define_class("CHAIN_RESULT_STATES", ["@RSN_ANY", names_v2.GLYPH_NEGATIVE_ZERO, "@NE_ALL",
                                                    inventory.GLYPH_SIGN_UNDECIDED] + signed_all
                            + point_rippled_all + point_intermediate)
        writer.define_class("SG_P_V2", ["@SG_P"] + ([names_v2.point_signed("P")] if params.fraction_digits else []))
        writer.define_class("SG_M_V2", ["@SG_M"] + ([names_v2.point_signed("M")] if params.fraction_digits else []))
        undecided_left = [names_v2.GLYPH_SIGN_SLOT, inventory.GLYPH_SIGN_UNDECIDED]
        if params.fraction_digits:
            undecided_left.append(names_v2.point_signed("U"))
        writer.define_class("UNDECIDED_LEFT", undecided_left)

        # SEAL / REVEAL classes extended with the point and '=' of chains.
        hidden_final = list(inventory.HIDDEN_TO_VISIBLE)
        sealed_final = list(inventory.HIDDEN_TO_SEALED.values())
        visible_final = [visible for visible, _raw, _text in inventory.HIDDEN_TO_VISIBLE.values()]
        if params.fraction_digits:
            hidden_final.append(names_v2.GLYPH_HIDDEN_POINT_FINAL)
            sealed_final.append(names_v2.GLYPH_SEALED_POINT)
            visible_final.append(names_v2.GLYPH_VISIBLE_POINT)
        writer.define_class("EQ_SEALABLE2", [names_v2.GLYPH_EQ_CHAIN, "@EQM", "@EQD"])
        writer.define_class("SEALABLE2", hidden_final + [inventory.GLYPH_BLANK])
        writer.define_class("SEALED_OF_SEALABLE2", sealed_final + [inventory.GLYPH_BLANK_SEALED])
        writer.define_class("END_OF_SEALABLE2", visible_final + [inventory.GLYPH_BLANK_SEALED])
        writer.define_class("SEAL_LEFT2", [inventory.GLYPH_EQ_DONE, "@SEALED_OF_SEALABLE2"])
        writer.define_class("SEALED_DIGIT2", sealed_final)
        writer.define_class("VISIBLE_FINAL2", visible_final)
    except Exception as error:
        raise RuntimeError(f"emit_classes_v2 failed: {error}") from error


def confirmed_digits_all(params):
    """Return every confirmed digit glyph of every operand index.

    Args:
        params: SyntaxParams.
    """
    try:
        return [glyph for operand_index in range(1, params.chain_operands + 1)
                for glyph in confirmed_digits(operand_index)]
    except Exception as error:
        raise RuntimeError(f"confirmed_digits_all failed: {error}") from error


def operand_right_end(operand_index):
    """Return the TAG-pass glyph (class) that sits right of operand t: the '=' tag or operator t-1.

    Args:
        operand_index: t.
    """
    try:
        return inventory.GLYPH_EQ_TAG_ADDSUB if operand_index == 1 else f"@OT_{operand_index - 1}"
    except Exception as error:
        raise RuntimeError(f"operand_right_end failed: {error}") from error


def emit_tag_v2(writer, params):
    """Emit TAG (Type 8, right to left): guards, '=' tags, operands by index, points, operators, sign.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        equal = constants.GLYPH_EQUAL
        writer.begin_lookup(constants.LOOKUP_TAG)
        writer.rule(f"rsub {equal}' @DIGIT_LIKE2 by {equal}")
        writer.rule(f"rsub {equal}' @EQUAL_ANY by {equal}")
        if params.sign_guard:
            writer.rule(f"rsub {equal}' @SIGNLIKE @DIGIT_LIKE2 by {equal}")
            writer.rule(f"rsub {equal}' @SIGNPLAIN {constants.GLYPH_PERIOD} @DIGIT_LIKE2 by {equal}")
        for space_count in range(1, constants.MAX_GUARD_SPACES + 1):
            spaces = " ".join([constants.GLYPH_SPACE] * space_count)
            writer.rule(f"rsub {equal}' {spaces} @GUARD_AFTER_SPACES2 by {equal}")
            if params.sign_guard:
                writer.rule(f"rsub {equal}' {spaces} @SIGN_OR_POINT_RAW @DIGIT_LIKE2 by {equal}")
                writer.rule(f"rsub {equal}' {spaces} @SIGN_RAW {constants.GLYPH_PERIOD} @DIGIT_LIKE2 by {equal}")
        writer.rule(f"rsub @RAW_DIGIT @OP_RAW_MUL @RAW_DIGIT {equal}' by {inventory.GLYPH_EQ_TAG_MUL}")
        writer.rule(f"rsub @RAW_DIGIT @OP_RAW_DIV @RAW_DIGIT {equal}' by {inventory.GLYPH_EQ_TAG_DIV}")
        writer.rule(f"rsub @RAW_DIGIT {equal}' by {inventory.GLYPH_EQ_TAG_ADDSUB}")
        eq_tags_muldiv = glyph_list([inventory.GLYPH_EQ_TAG_MUL, inventory.GLYPH_EQ_TAG_DIV])
        writer.rule(f"rsub @OP_RAW_MULDIV @RAW_DIGIT' {eq_tags_muldiv} by @DT")
        for operand_index in range(1, params.chain_operands + 1):
            right_end = operand_right_end(operand_index)
            writer.rule(f"rsub @RAW_DIGIT' [{right_end} @XT_{operand_index}] by @XT_{operand_index}")
            if params.fraction_digits:
                for fraction_length in range(1, params.fraction_digits + 1):
                    run = repeat_class(f"XT_{operand_index}", fraction_length)
                    writer.rule(f"rsub @RAW_DIGIT {constants.GLYPH_PERIOD}' {run} {right_end} "
                                f"by {names_v2.tag_point(operand_index)}")
                writer.rule(f"rsub @RAW_DIGIT' [{names_v2.tag_point(operand_index)} @XI_{operand_index}] "
                            f"by @XI_{operand_index}")
            if operand_index < params.chain_operands:
                writer.rule(f"rsub @RAW_DIGIT @ADDOP_RAW' @XANY_{operand_index} by @OT_{operand_index}")
        if params.negative_first and params.chain_operands >= 2:
            leftmost = " ".join(f"@XANY_{index}" for index in range(2, params.chain_operands + 1))
            writer.rule(f"rsub @SIGN_RAW' [{leftmost}] by @SGT")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_MULDIV' @DT by @OPT_MULDIV")
        writer.rule("rsub @RAW_DIGIT' @OPT_MULDIV by @AT_1")
        for position in range(1, params.mul_digits):
            writer.rule(f"rsub @RAW_DIGIT' @AT_{position} by @AT_{position + 1}")
        writer.rule(f"rsub @RAW_DIGIT' @AT_{params.mul_digits} by @AO")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_tag_v2 failed: {error}") from error


def emit_confirm_v2(writer, params):
    """Emit CONFIRM (Type 6, left to right) for both engines.

    Order: continuations of an already confirmed chain first (their left neighbour proves they are
    not the leftmost element), then the operators and '=', then the leftmost-element boundary
    rules, then every leftover tag reverts (which reverts the rest of the chain in cascade).

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        raw_digits = glyph_list(constants.DIGIT_NAMES)
        writer.begin_lookup(constants.LOOKUP_CONFIRM)
        writer.rule(f"sub @AO' by {raw_digits}")
        for operand_index in range(1, params.chain_operands + 1):
            tag_count = len(operand_tag_glyphs(params, operand_index))
            for term_sign in names_v2.TERM_SIGNS:
                outputs = glyph_list([names_v2.confirmed_digit(operand_index, term_sign, index % constants.RADIX)
                                      for index in range(tag_count)])
                left = [f"@CD_{operand_index}{term_sign}"]
                if params.fraction_digits:
                    left.append(names_v2.confirmed_point(operand_index, term_sign))
                writer.rule(f"sub {glyph_list(left)} @XANY_{operand_index}' by {outputs}")
            if operand_index < params.chain_operands:
                for raw in names_v2.ADDITIVE_RAW_OPERATORS:
                    term_sign = names_v2.OPERATOR_TERM_SIGN[raw]
                    outputs = glyph_list([names_v2.confirmed_digit(operand_index, term_sign, index % constants.RADIX)
                                          for index in range(tag_count)])
                    writer.rule(f"sub {names_v2.confirmed_operator(operand_index, raw)} @XANY_{operand_index}' by {outputs}")
            if params.negative_first and operand_index >= 2:
                outputs = glyph_list([names_v2.confirmed_digit(operand_index, names_v2.SIGN_MINUS, index % constants.RADIX)
                                      for index in range(tag_count)])
                writer.rule(f"sub @SGV @XANY_{operand_index}' by {outputs}")
            if params.fraction_digits:
                for term_sign in names_v2.TERM_SIGNS:
                    writer.rule(f"sub @CD_{operand_index}{term_sign} {names_v2.tag_point(operand_index)}' "
                                f"by {names_v2.confirmed_point(operand_index, term_sign)}")
        for operand_index in range(1, params.chain_operands):
            left_operand = operand_index + 1
            if params.hyphen_guard:
                writer.rule(f"sub @CD_{left_operand}{names_v2.SIGN_HYPHEN} "
                            f"{names_v2.tag_operator(operand_index, constants.GLYPH_HYPHEN)}' by {constants.GLYPH_HYPHEN}")
            writer.rule(f"sub @CD_{left_operand} @OT_{operand_index}' by @OV_{operand_index}")
        writer.rule(f"sub @CD_1 {inventory.GLYPH_EQ_TAG_ADDSUB}' by {names_v2.GLYPH_EQ_CHAIN}")
        writer.rule("sub @BAD2 @FIRSTABLE' by @FIRSTABLE_RAW")
        for space_count in range(1, constants.MAX_GUARD_SPACES + 1):
            spaces = " ".join([constants.GLYPH_SPACE] * space_count)
            writer.rule(f"sub @DIGIT_ANY2 {spaces} @FIRSTABLE' by @FIRSTABLE_RAW")
        if params.boundary_mode == constants.BOUNDARY_STRICT:
            sentinels = glyph_list([constants.GLYPH_SPACE, constants.GLYPH_EQUAL])
            writer.rule(f"sub {sentinels} @FIRSTABLE' by @FIRSTABLE_OK")
        else:
            writer.rule("sub @FIRSTABLE' by @FIRSTABLE_OK")
        writer.rule("sub @ADD_TAGS' by @ADD_TAGS_RAW")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQUAL}")
        # x and / (v1 rules, A tags with positions only).
        raw_per_tag = glyph_list(inventory.repeated_family("", params.mul_digits))
        valid_per_tag = glyph_list(inventory.repeated_family("aV", params.mul_digits))
        writer.rule(f"sub @BAD2 @ALL_AT' by {raw_per_tag}")
        for space_count in range(1, constants.MAX_GUARD_SPACES + 1):
            spaces = " ".join([constants.GLYPH_SPACE] * space_count)
            writer.rule(f"sub @DIGIT_ANY2 {spaces} @ALL_AT' by {raw_per_tag}")
        writer.rule(f"sub @A_VALID @ALL_AT' by {valid_per_tag}")
        if params.boundary_mode == constants.BOUNDARY_STRICT:
            sentinels = glyph_list([constants.GLYPH_SPACE, constants.GLYPH_EQUAL])
            writer.rule(f"sub {sentinels} @ALL_AT' by @AF_ALL")
            writer.rule(f"sub @ALL_AT' by {raw_per_tag}")
        else:
            writer.rule("sub @ALL_AT' by @AF_ALL")
        writer.rule("sub @RAW_DIGIT @OPT_MULDIV' by @OP_RAW_MULDIV")
        writer.rule("sub @OPT_MULDIV' by @OPV_MULDIV")
        writer.rule("sub @OPV_MULDIV @DT' by @DV")
        writer.rule(f"sub @DT' by {raw_digits}")
        for value in DIGITS:
            writer.rule(f"sub dV{value} {inventory.GLYPH_EQ_TAG_MUL}' by eqM{value}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_MUL}' by {constants.GLYPH_EQUAL}")
        for value in DIGITS:
            writer.rule(f"sub dV{value} {inventory.GLYPH_EQ_TAG_DIV}' by eqD{value}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_DIV}' by {constants.GLYPH_EQUAL}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_confirm_v2 failed: {error}") from error


def padding_lookup_name(operand_index, pad_count):
    """Return the nested Type 2 lookup that pads operand t with ``pad_count`` glyphs (or INT).

    Args:
        operand_index: t.
        pad_count: number of pads, or None for an integer operand (virtual point + F pads).
    """
    try:
        suffix = "INT" if pad_count is None else str(pad_count)
        return f"PADOP_{operand_index}_{suffix}"
    except Exception as error:
        raise RuntimeError(f"padding_lookup_name failed: {error}") from error


def emit_padding_nested(writer, params):
    """Emit the nested Type 2 lookups that insert fraction padding before an operator or '='.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        for operand_index in range(1, params.chain_operands + 1):
            if operand_index == 1:
                right_glyphs = [names_v2.GLYPH_EQ_CHAIN]
            else:
                right_glyphs = [names_v2.confirmed_operator(operand_index - 1, raw)
                                for raw in names_v2.ADDITIVE_RAW_OPERATORS]
            pad = names_v2.pad_glyph(operand_index)
            for pad_count in list(range(1, params.fraction_digits)) + [None]:
                writer.begin_lookup(padding_lookup_name(operand_index, pad_count))
                if pad_count is None:
                    inserted = [names_v2.virtual_point(operand_index)] + [pad] * params.fraction_digits
                else:
                    inserted = [pad] * pad_count
                for right_glyph in right_glyphs:
                    writer.rule(f"sub {right_glyph} by {' '.join(inserted)} {right_glyph}")
                writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_padding_nested failed: {error}") from error


def emit_pad_operands(writer, params):
    """Emit PAD_OPERANDS (Type 6): pad every operand to F fraction glyphs (decimals only).

    The operator (or '=') right of operand t looks back over at most F+1 glyphs: a point followed
    by j confirmed digits means a j-digit fraction (F-j pads); otherwise the operand is an integer
    (virtual point and F pads). TAG never tags a point with more than F digits after it.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        writer.begin_lookup(LOOKUP_PAD_OPERANDS)
        for operand_index in range(1, params.chain_operands + 1):
            right = names_v2.GLYPH_EQ_CHAIN if operand_index == 1 else f"@OV_{operand_index - 1}"
            for fraction_length in range(params.fraction_digits, 0, -1):
                run = repeat_class(f"CD_{operand_index}", fraction_length)
                context = f"@CP_{operand_index} {run} {right}'"
                pad_count = params.fraction_digits - fraction_length
                if pad_count == 0:
                    writer.rule(f"ignore sub {context}")
                else:
                    writer.rule(f"sub {context} lookup {padding_lookup_name(operand_index, pad_count)}")
            writer.rule(f"sub @CD_{operand_index} {right}' lookup {padding_lookup_name(operand_index, None)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_pad_operands failed: {error}") from error


def emit_pad_v2(writer, params):
    """Emit PAD (Type 2): x and / padding and slots (v1), and the + / - rods after '='.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_PAD)
        max_digits = params.mul_digits
        for position in range(1, max_digits + 1):
            padding_a = " ".join([inventory.GLYPH_PAD_A] * (max_digits - position))
            for value in DIGITS:
                writer.rule(f"sub aF{value}_{position} by {padding_a} aV{value}".replace("  ", " "))
        rods = " ".join([names_v2.GLYPH_SIGN_SLOT, names_v2.GLYPH_STOP_ROD] + [names_v2.GLYPH_VALUE_SLOT] * params.rod_count)
        writer.rule(f"sub {names_v2.GLYPH_EQ_CHAIN} by {names_v2.GLYPH_EQ_CHAIN} {rods}")
        mul_slots = " ".join([inventory.GLYPH_SLOT[constants.OPERATOR_MUL]] * (max_digits + 1))
        div_slots = " ".join([inventory.GLYPH_SLOT[constants.OPERATOR_DIV]] * max_digits)
        for value in DIGITS:
            writer.rule(f"sub eqM{value} by eqM{value} {mul_slots}")
        for divisor in inventory.NONZERO_DIGITS:
            writer.rule(f"sub eqD{divisor} by eqD{divisor} {div_slots}")
        writer.rule(f"sub eqD0 by eqD0 {inventory.HIDDEN_ERROR}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_pad_v2 failed: {error}") from error


def fetch_distance(params, operand_index):
    """Return the constant distance from a rod to the glyph it reads in FETCH_t.

    Between glyph k of operand t and rod k lie: k-1 lower glyphs of operand t, t visible glyphs
    (operators t-1..1 and '='; operands 1..t-1 are hidden), the sign slot, the stop rod and R-k
    value rods: R+t+1 glyphs, so the distance is R+t+2. The stop rod is column R+1.

    Args:
        params: SyntaxParams.
        operand_index: t.
    """
    try:
        return params.rod_count + operand_index + 2
    except Exception as error:
        raise RuntimeError(f"fetch_distance failed: {error}") from error


def emit_fetch(writer, params, operand_index):
    """Emit FETCH_t (Type 8, IgnoreLigatures): rods read operand t, then operand t is hidden.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
        operand_index: t.
    """
    try:
        wildcards = repeat_class(f"WILD_{operand_index}", fetch_distance(params, operand_index) - 1)
        inputs, values = value_rod_inputs(params, operand_index)
        exhausted_outputs = [names_v2.GLYPH_NEVER_EXHAUSTED if state in (names_v2.GLYPH_VALUE_SLOT, names_v2.GLYPH_NEVER_EXHAUSTED)
                             else names_v2.real_rod(value, names_v2.FLAG_EXHAUSTED)
                             for state, value in zip(inputs, values)]
        live_outputs = [names_v2.GLYPH_VALUE_SLOT if state in (names_v2.GLYPH_VALUE_SLOT, names_v2.GLYPH_NEVER_EXHAUSTED)
                        else names_v2.real_rod(value, names_v2.FLAG_LIVE)
                        for state, value in zip(inputs, values)]
        inputs_class = glyph_list(inputs)
        point_rods = glyph_list([names_v2.GLYPH_POINT_LIVE, names_v2.GLYPH_POINT_EXHAUSTED])
        stop_rods = glyph_list([names_v2.GLYPH_STOP_ROD, names_v2.GLYPH_STOP_EXHAUSTED])
        writer.begin_lookup(fetch_lookup_name(operand_index))
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        # 1. Exhaustion chain: the processed right neighbour found nothing in this pass.
        writer.rule(f"rsub {inputs_class}' @ROD_EXHAUSTED by {glyph_list(exhausted_outputs)}")
        if params.fraction_digits:
            writer.rule(f"rsub {point_rods}' @ROD_EXHAUSTED by {names_v2.GLYPH_POINT_EXHAUSTED}")
        writer.rule(f"rsub {stop_rods}' @ROD_EXHAUSTED by {names_v2.GLYPH_STOP_EXHAUSTED}")
        if params.fraction_digits:
            # 2. Padding (live, value unchanged, not real) and 3. the point column come first:
            # they are the most frequent reads of a decimal frame, and every rule that fails costs a
            # full window walk (HarfBuzz matches the backtrack nearest-first, the target is last).
            writer.rule(f"rsub {names_v2.pad_glyph(operand_index)} {wildcards} {inputs_class}' by {glyph_list(live_outputs)}")
            point_sources = glyph_list([f"@CP_{operand_index}", names_v2.virtual_point(operand_index)])
            writer.rule(f"rsub {point_sources} {wildcards} {glyph_list([names_v2.GLYPH_VALUE_SLOT, names_v2.GLYPH_POINT_LIVE, names_v2.GLYPH_POINT_EXHAUSTED])}' "
                        f"by {names_v2.GLYPH_POINT_LIVE}")
        # 4. Real digits, grouped by signed value: the rod adds the value and is live and real.
        for delta in inventory.signed_range():
            targets = []
            for term_sign in names_v2.TERM_SIGNS:
                if names_v2.TERM_SIGN_VALUE[term_sign] * abs(delta) == delta or delta == 0:
                    targets.append(names_v2.confirmed_digit(operand_index, term_sign, abs(delta)))
            outputs = [names_v2.real_rod(value + delta, names_v2.FLAG_LIVE) for value in values]
            writer.rule(f"rsub {glyph_list(sorted(set(targets)))} {wildcards} {inputs_class}' by {glyph_list(outputs)}")
        # 5. The stop rod (column R+1) reads a digit only when an integer part is too long.
        writer.rule(f"rsub @CD_{operand_index} {wildcards} {stop_rods}' by {names_v2.GLYPH_OVERFLOW_ROD}")
        # 6. Nothing found: exhausted for this pass.
        writer.rule(f"rsub {inputs_class}' by {glyph_list(exhausted_outputs)}")
        if params.fraction_digits:
            writer.rule(f"rsub {point_rods}' by {names_v2.GLYPH_POINT_EXHAUSTED}")
        writer.rule(f"rsub {stop_rods}' by {names_v2.GLYPH_STOP_EXHAUSTED}")
        # 7. Hide operand t (processed after every rod of its expression in this right-to-left pass).
        writer.rule(f"rsub @OPERAND_{operand_index}' by {glyph_list(hidden_of(params, operand_index))}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fetch(t={operand_index}) failed: {error}") from error


def emit_normalize(writer, params):
    """Emit NORMALIZE (Type 8): column sums -> signed digits with carries; blank rods -> MARKS.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        carries = [carry for carry in range(-params.carry_limit, params.carry_limit + 1) if carry != 0]
        real_states, real_values = [], []
        for value in range(-params.accumulator_limit, params.accumulator_limit + 1):
            for flag in names_v2.ROD_FLAGS:
                real_states.append(names_v2.real_rod(value, flag))
                real_values.append(value)
        never = glyph_list([names_v2.GLYPH_VALUE_SLOT, names_v2.GLYPH_NEVER_EXHAUSTED])
        stop_rods = glyph_list([names_v2.GLYPH_STOP_ROD, names_v2.GLYPH_STOP_EXHAUSTED])
        point_rods = glyph_list([names_v2.GLYPH_POINT_LIVE, names_v2.GLYPH_POINT_EXHAUSTED])
        writer.begin_lookup(LOOKUP_NORMALIZE)
        for carry in carries:
            outputs = [names_v2.normalized_rod(*names_v2.truncated_division(value + carry)) for value in real_values]
            writer.rule(f"rsub {glyph_list(real_states)}' @CARRY_{names_v2.signed_name(carry)} by {glyph_list(outputs)}")
        outputs = [names_v2.normalized_rod(*names_v2.truncated_division(value)) for value in real_values]
        writer.rule(f"rsub {glyph_list(real_states)}' by {glyph_list(outputs)}")
        for carry in carries:
            writer.rule(f"rsub {never}' @CARRY_{names_v2.signed_name(carry)} by {names_v2.normalized_rod(carry, 0)}")
            writer.rule(f"rsub {stop_rods}' @CARRY_{names_v2.signed_name(carry)} by {names_v2.normalized_rod(carry, 0)}")
        writer.rule(f"rsub {never}' [@CARRY_0 {names_v2.GLYPH_LEADING}] by {names_v2.GLYPH_LEADING}")
        writer.rule(f"rsub {never}' by {names_v2.GLYPH_TRAILING}")
        writer.rule(f"rsub {stop_rods}' by {names_v2.GLYPH_LEADING}")
        if params.fraction_digits:
            writer.rule(f"rsub {point_rods}' {names_v2.GLYPH_TRAILING} by {names_v2.GLYPH_TRAILING}")
            for carry in range(-params.carry_limit, params.carry_limit + 1):
                writer.rule(f"rsub {point_rods}' @CARRY_{names_v2.signed_name(carry)} by {names_v2.point_carry(carry)}")
            writer.rule(f"rsub {point_rods}' by {names_v2.GLYPH_TRAILING}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_normalize failed: {error}") from error


def emit_local_v2(writer, params):
    """Emit LOCAL (Type 6, IgnoreMarks): the sign of + / - results; x and / as in v1.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        normalized, values = [], []
        for digit in inventory.signed_range():
            for carry in range(-params.carry_limit, params.carry_limit + 1):
                normalized.append(names_v2.normalized_rod(digit, carry))
                values.append(digit)
        from_undecided = []
        for value in values:
            if value == 0:
                from_undecided.append(inventory.GLYPH_SIGN_UNDECIDED)
            else:
                sign = inventory.SIGN_POSITIVE if value > 0 else inventory.SIGN_NEGATIVE
                from_undecided.append(inventory.signed_difference_glyph(value, sign))
        writer.begin_lookup(constants.LOOKUP_LOCAL)
        writer.line(f"{INDENT}lookupflag {FLAG_IGNORE_MARKS};")
        writer.rule(f"sub @UNDECIDED_LEFT @NE_ALL' by {glyph_list(from_undecided)}")
        for sign, sign_class in ((inventory.SIGN_POSITIVE, "SG_P_V2"), (inventory.SIGN_NEGATIVE, "SG_M_V2")):
            outputs = [inventory.signed_difference_glyph(value, sign) for value in values]
            writer.rule(f"sub @{sign_class} @NE_ALL' by {glyph_list(outputs)}")
        if params.fraction_digits:
            writer.rule(f"sub @UNDECIDED_LEFT @PTC_ALL' by {names_v2.point_signed('U')}")
            writer.rule(f"sub @SG_P_V2 @PTC_ALL' by {names_v2.point_signed('P')}")
            writer.rule(f"sub @SG_M_V2 @PTC_ALL' by {names_v2.point_signed('M')}")
        for multiplier in DIGITS:
            writer.rule(f"sub eqM{multiplier} @MSRC' lookup MB_{multiplier}")
            writer.rule(f"sub @SM_{multiplier} @MSRC' lookup MB_{multiplier}")
        for divisor in inventory.NONZERO_DIGITS:
            writer.rule(f"sub eqD{divisor} @DA' lookup DIV_{divisor}_0")
            for remainder in range(divisor):
                writer.rule(f"sub @Q_{divisor}_{remainder} @DA' lookup DIV_{divisor}_{remainder}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_local_v2 failed: {error}") from error


def emit_ripple_v2(writer, params):
    """Emit RIPPLE (Type 8, IgnoreMarks): magnitude with borrow for + / -, carry for x (v1).

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_RIPPLE)
        writer.line(f"{INDENT}lookupflag {FLAG_IGNORE_MARKS};")
        for sign, result_prefix in ((inventory.SIGN_POSITIVE, "rs"), (inventory.SIGN_NEGATIVE, "rn")):
            for borrow_in in (1, 0):
                outputs = []
                for value in inventory.signed_range():
                    magnitude_part = (value if sign == inventory.SIGN_POSITIVE else -value) - borrow_in
                    outputs.append(f"{result_prefix}{magnitude_part % 10}_{1 if magnitude_part < 0 else 0}")
                lookahead = " @BORROW1_V2" if borrow_in else ""
                writer.rule(f"rsub @SG_{sign}'{lookahead} by {glyph_list(outputs)}")
        if params.fraction_digits:
            for letter in ("P", "M"):
                writer.rule(f"rsub {names_v2.point_signed(letter)}' @BORROW1_V2 by {names_v2.point_rippled(letter, 1)}")
                writer.rule(f"rsub {names_v2.point_signed(letter)}' by {names_v2.point_rippled(letter, 0)}")
            undecided = names_v2.point_signed("U")
            rn_one = glyph_list([f"rn{value}_1" for value in DIGITS])
            rn_zero = glyph_list([f"rn{value}_0" for value in DIGITS] + [names_v2.GLYPH_NEGATIVE_ZERO])
            rs_one = glyph_list([f"rs{value}_1" for value in DIGITS])
            writer.rule(f"rsub {undecided}' {rn_one} by {names_v2.point_rippled('M', 1)}")
            writer.rule(f"rsub {undecided}' {rn_zero} by {names_v2.point_rippled('M', 0)}")
            writer.rule(f"rsub {undecided}' {rs_one} by {names_v2.point_rippled('P', 1)}")
            writer.rule(f"rsub {undecided}' by {names_v2.point_rippled('U', 0)}")
        writer.rule(f"rsub {inventory.GLYPH_SIGN_UNDECIDED}' @NEGATIVE_RIGHT by {names_v2.GLYPH_NEGATIVE_ZERO}")
        writer.rule(f"rsub {inventory.GLYPH_SIGN_UNDECIDED}' by rs0_0")
        for carry in range(1, inventory.MAX_MUL_CARRY + 1):
            for multiplier in DIGITS:
                outputs = [f"rm{(value * multiplier + carry) % 10}_{(value * multiplier + carry) // 10}" for value in DIGITS]
                writer.rule(f"rsub @SM_{multiplier}' @RM_CARRY_{carry} by {glyph_list(outputs)}")
        for multiplier in DIGITS:
            outputs = [f"rm{(value * multiplier) % 10}_{(value * multiplier) // 10}" for value in DIGITS]
            writer.rule(f"rsub @SM_{multiplier}' by {glyph_list(outputs)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_ripple_v2 failed: {error}") from error


def emit_zeros_v2(writer, params):
    """Emit ZEROS (Type 6, IgnoreMarks): overflow, sign slot, leading zeros, hidden finals.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        blank_mark = names_v2.GLYPH_BLANK_MARK
        writer.begin_lookup(constants.LOOKUP_ZEROS)
        writer.line(f"{INDENT}lookupflag {FLAG_IGNORE_MARKS};")
        writer.rule(f"sub {names_v2.GLYPH_SIGN_SLOT}' {names_v2.GLYPH_OVERFLOW_ROD} by {inventory.GLYPH_DEAD}")
        writer.rule(f"sub {names_v2.GLYPH_OVERFLOW_ROD}' by {inventory.GLYPH_DEAD}")
        writer.rule(f"sub {inventory.GLYPH_DEAD} @CHAIN_RESULT_STATES' by {inventory.GLYPH_DEAD}")
        writer.rule(f"sub {names_v2.GLYPH_SIGN_SLOT}' @NEGATIVE_RIGHT by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {names_v2.GLYPH_SIGN_SLOT}' by {blank_mark}")
        left = glyph_list([names_v2.GLYPH_EQ_CHAIN, inventory.HIDDEN_MINUS])
        writer.rule(f"sub {left} @ZERO_RES' @DIGIT_RES by {blank_mark}")
        writer.rule(f"sub {glyph_list(['@EQM', inventory.GLYPH_BLANK])} @RM_ZERO' @RM_ANY by {inventory.GLYPH_BLANK}")
        writer.rule(f"sub {glyph_list(['@EQD_NONZERO', inventory.GLYPH_BLANK])} @Q_ZERO' @Q_ALL by {inventory.GLYPH_BLANK}")
        sub_targets = [base.hidden_digit(value) for _prefix in ("rs", "rn") for value in DIGITS for _borrow in range(2)]
        writer.rule(f"sub @RSN_ANY' by {glyph_list(sub_targets)}")
        writer.rule(f"sub {names_v2.GLYPH_NEGATIVE_ZERO}' by {base.hidden_digit(0)}")
        if params.fraction_digits:
            point_states = [names_v2.point_rippled(letter, borrow) for letter in names_v2.POINT_SIGNS for borrow in range(2)]
            writer.rule(f"sub {glyph_list(point_states)}' by {names_v2.GLYPH_HIDDEN_POINT_FINAL}")
        mul_targets = [base.hidden_digit(value) for value in DIGITS for _carry in range(inventory.MAX_MUL_CARRY + 1)]
        writer.rule(f"sub @RM_ANY' by {glyph_list(mul_targets)}")
        div_targets = [base.hidden_digit(digit) for divisor in inventory.NONZERO_DIGITS
                       for _remainder in range(divisor) for digit in DIGITS]
        writer.rule(f"sub @Q_ALL' by {glyph_list(div_targets)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_zeros_v2 failed: {error}") from error


def emit_seal_reveal_v2(writer, params):
    """Emit SEAL (Type 6) and REVEAL (Type 8), both IgnoreMarks (D33/D36 fail-closed chain).

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_SEAL)
        writer.line(f"{INDENT}lookupflag {FLAG_IGNORE_MARKS};")
        writer.rule(f"sub @EQ_SEALABLE2' by {inventory.GLYPH_EQ_DONE}")
        writer.rule("sub @SEAL_LEFT2 @SEALABLE2' @SEALABLE2 by @SEALED_OF_SEALABLE2")
        writer.rule("sub @SEAL_LEFT2 @SEALABLE2' by @END_OF_SEALABLE2")
        writer.end_lookup()
        visible = [visible_name for visible_name, _raw, _text in inventory.HIDDEN_TO_VISIBLE.values()]
        if params.fraction_digits:
            visible.append(names_v2.GLYPH_VISIBLE_POINT)
        writer.begin_lookup(constants.LOOKUP_REVEAL)
        writer.line(f"{INDENT}lookupflag {FLAG_IGNORE_MARKS};")
        writer.rule(f"rsub @SEALED_DIGIT2' @VISIBLE_FINAL2 by {glyph_list(visible)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_seal_reveal_v2 failed: {error}") from error


def emit_gdef_v2(writer, params, glyph_order):
    """Emit GDEF: hidden operand glyphs are LIGATURES (FETCH skips them), blank rods are MARKS.

    Args:
        writer: FeaWriter.
        params: SyntaxParams.
        glyph_order: every glyph name of the font.
    """
    try:
        ligatures = [names_v2.hidden_digit(value) for value in DIGITS]
        if params.fraction_digits:
            ligatures += [names_v2.GLYPH_HIDDEN_POINT, names_v2.GLYPH_HIDDEN_PAD]
        marks = [constants.GLYPH_COMBINING_MARK] + list(names_v2.MARK_GLYPHS)
        excluded = set(ligatures + marks + [constants.NOTDEF])
        bases = [name for name in glyph_order if name not in excluded]
        writer.define_class("GDEF_BASE", bases)
        writer.define_class("GDEF_LIGATURE", ligatures)
        writer.define_class("GDEF_MARK", marks)
        writer.line("table GDEF {")
        writer.line(f"{INDENT}GlyphClassDef @GDEF_BASE, @GDEF_LIGATURE, @GDEF_MARK, ;")
        writer.line("} GDEF;")
    except Exception as error:
        raise RuntimeError(f"emit_gdef_v2 failed: {error}") from error


def generate_fea_v2(params, glyph_order):
    """Return (feature-file text, FeaWriter, top-level lookup names) for one prototype font.

    Args:
        params: SyntaxParams.
        glyph_order: every glyph name of the font, in order (from build_inventory_v2).
    """
    try:
        writer = base.FeaWriter()
        for script_tag, language_tag in constants.LANGUAGE_SYSTEMS:
            writer.line(f"languagesystem {script_tag} {language_tag};")
        # v1 classes (x and / and the shared back end), then the new ones.
        base.emit_classes(writer, params.mul_digits, params.boundary_mode)
        emit_classes_v2(writer, params)
        base.emit_nested_lookups(writer)
        if params.fraction_digits:
            emit_padding_nested(writer, params)
        base.emit_glue(writer)
        emit_tag_v2(writer, params)
        emit_confirm_v2(writer, params)
        if params.fraction_digits:
            emit_pad_operands(writer, params)
        emit_pad_v2(writer, params)
        base.emit_copy_a(writer, params.mul_digits)
        for operand_index in range(1, params.chain_operands + 1):
            emit_fetch(writer, params, operand_index)
        emit_normalize(writer, params)
        emit_local_v2(writer, params)
        emit_ripple_v2(writer, params)
        base.emit_remainder(writer)
        emit_zeros_v2(writer, params)
        emit_seal_reveal_v2(writer, params)
        base.emit_closure(writer, glyph_order)
        emit_gdef_v2(writer, params, glyph_order)
        lookups = top_level_lookups(params)
        for feature_tag in constants.FEATURE_TAGS:
            writer.line(f"feature {feature_tag} {{")
            for lookup_name in lookups:
                writer.line(f"{INDENT}lookup {lookup_name};")
            writer.line(f"}} {feature_tag};")
        return writer.text(), writer, lookups
    except Exception as error:
        raise RuntimeError(f"generate_fea_v2 failed: {error}") from error
