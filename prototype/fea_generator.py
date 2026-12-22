"""Generate the GlyphCalc GSUB program as OpenType feature-file (.fea) text.

Pipeline (all lookups registered, in this order, under both ``calt`` and ``rlig``):

1. TAG (GSUB 8, right-to-left): find ``<digits><op><digits>=`` structures. ``=`` followed
   by a digit is a guard (left as is). B digits, the operator and A digits are tagged;
   the leading A digit decides validity from its (original) predecessor.
2. CONFIRM (GSUB 6, left-to-right): a tagged glyph is confirmed only if its predecessor
   (already rewritten in this pass) is confirmed; otherwise it reverts to the raw glyph.
   B digits learn the operator (subtraction uses nine's complement digits) and so does
   ``=``.
3. PASS_j / CLEAN_j for j = 1..N (GSUB 6 + GSUB 1): one column per pass. The rightmost
   unconsumed A digit starts a carrier t that travels right through consumed A digits,
   the operator and unconsumed B digits; the rightmost unconsumed B digit turns it into a
   column sum s = t + b; s travels through consumed B digits to ``=``, which inserts the
   new result digit right after itself (GSUB 2 nested) using the carry stored in the
   previously inserted digit. Exhausted operands contribute 0 (or 9 for subtraction).
   CLEAN_j strips the carrier states.
4. PASS_{N+1}: final carry column (no operand digits consumed).
5. OVERFLOW_RTL / OVERFLOW_LTR: operands longer than N leave unconsumed digits; then the
   whole expression is reverted to raw glyphs and the inserted digits are blanked.
6. SIGN / COMPLEMENT: subtraction is A + (10^K - 1 - B) + 1; a top carry of 0 means
   negative; the digits are ten's-complemented right-to-left.
7. LEADING: leading zeros become zero-width blanks; for a negative result the last
   leading zero becomes the minus sign.
8. FINAL: map internal glyphs to their final display glyphs.
"""

import constants
import glyph_names as names

INDENT = "    "


class FeaWriter:
    """Accumulates feature-file text and statistics about the generated rules."""

    def __init__(self):
        """Create an empty writer."""
        try:
            self.lines = []
            self.class_members = {}
            self.top_level_lookups = []
            self.rule_counts = {}
            self.padding_glyphs = 0
        except Exception as error:
            raise RuntimeError(f"FeaWriter init failed: {error}") from error

    def emit(self, text=""):
        """Append one line of feature text.

        Args:
            text: line content without trailing newline.
        """
        try:
            self.lines.append(text)
        except Exception as error:
            raise RuntimeError(f"emit failed: {error}") from error

    def define_class(self, class_name, glyph_list):
        """Define a named glyph class (@class_name) once.

        Args:
            class_name: class name without '@'.
            glyph_list: ordered list of glyph names (must be unique).
        """
        try:
            if len(set(glyph_list)) != len(glyph_list):
                raise ValueError(f"class {class_name} has duplicate glyphs")
            if class_name in self.class_members:
                if self.class_members[class_name] != list(glyph_list):
                    raise ValueError(f"class {class_name} redefined differently")
                return "@" + class_name
            self.class_members[class_name] = list(glyph_list)
            self.emit(f"@{class_name} = [{' '.join(glyph_list)}];")
            return "@" + class_name
        except Exception as error:
            raise RuntimeError(f"define_class({class_name}) failed: {error}") from error

    def single_lookup(self, lookup_name, mapping):
        """Emit a standalone GSUB type 1 lookup from a dict source->target.

        Args:
            lookup_name: lookup label.
            mapping: dict of glyph name -> glyph name.
        """
        try:
            self.emit(f"lookup {lookup_name} {{")
            for source_glyph, target_glyph in mapping.items():
                self.emit(f"{INDENT}sub {source_glyph} by {target_glyph};")
            self.emit(f"}} {lookup_name};")
            self.rule_counts[lookup_name] = len(mapping)
            return lookup_name
        except Exception as error:
            raise RuntimeError(f"single_lookup({lookup_name}) failed: {error}") from error

    def multiple_lookup(self, lookup_name, mapping):
        """Emit a standalone GSUB type 2 lookup from a dict source->list of targets.

        Args:
            lookup_name: lookup label.
            mapping: dict of glyph name -> list of glyph names.
        """
        try:
            self.emit(f"lookup {lookup_name} {{")
            for source_glyph, target_glyphs in mapping.items():
                self.emit(f"{INDENT}sub {source_glyph} by {' '.join(target_glyphs)};")
            self.emit(f"}} {lookup_name};")
            self.rule_counts[lookup_name] = len(mapping)
            return lookup_name
        except Exception as error:
            raise RuntimeError(f"multiple_lookup({lookup_name}) failed: {error}") from error

    def chain_lookup(self, lookup_name, rules, top_level=True):
        """Emit a GSUB type 6 lookup.

        Args:
            lookup_name: lookup label.
            rules: list of (backtrack, input, nested_lookup, lookahead) where backtrack and
                lookahead are lists of class references / glyph names (in reading order)
                and input is a single class reference or glyph name.
            top_level: register the lookup in the feature list.
        """
        try:
            self.emit(f"lookup {lookup_name} {{")
            for backtrack, input_item, nested_lookup, lookahead in rules:
                parts = list(backtrack) + [f"{input_item}' lookup {nested_lookup}"] + list(lookahead)
                self.emit(f"{INDENT}sub {' '.join(parts)};")
            self.emit(f"}} {lookup_name};")
            self.rule_counts[lookup_name] = len(rules)
            if top_level:
                self.top_level_lookups.append(lookup_name)
            return lookup_name
        except Exception as error:
            raise RuntimeError(f"chain_lookup({lookup_name}) failed: {error}") from error

    def reverse_lookup(self, lookup_name, rules, top_level=True):
        """Emit a GSUB type 8 (reverse chaining single substitution) lookup.

        Args:
            lookup_name: lookup label.
            rules: list of (backtrack, input, lookahead, replacement) with the same
                conventions as chain_lookup; replacement is a class/glyph matching input.
            top_level: register the lookup in the feature list.
        """
        try:
            self.emit(f"lookup {lookup_name} {{")
            for backtrack, input_item, lookahead, replacement in rules:
                parts = list(backtrack) + [f"{input_item}'"] + list(lookahead)
                self.emit(f"{INDENT}rsub {' '.join(parts)} by {replacement};")
            self.emit(f"}} {lookup_name};")
            self.rule_counts[lookup_name] = len(rules)
            if top_level:
                self.top_level_lookups.append(lookup_name)
            return lookup_name
        except Exception as error:
            raise RuntimeError(f"reverse_lookup({lookup_name}) failed: {error}") from error

    def plain_top_level_single(self, lookup_name, mapping):
        """Emit a GSUB type 1 lookup and register it in the feature list.

        Args:
            lookup_name: lookup label.
            mapping: dict of glyph name -> glyph name.
        """
        try:
            self.single_lookup(lookup_name, mapping)
            self.top_level_lookups.append(lookup_name)
            return lookup_name
        except Exception as error:
            raise RuntimeError(f"plain_top_level_single({lookup_name}) failed: {error}") from error

    def text(self):
        """Return the accumulated feature text."""
        try:
            return "\n".join(self.lines) + "\n"
        except Exception as error:
            raise RuntimeError(f"text failed: {error}") from error


def insert_lookup_name(total):
    """Return the nested lookup name that inserts result digit total%10 with carry total//10.

    Args:
        total: column total 0..19 (sum plus carry-in).
    """
    try:
        return f"INS_{total % constants.RADIX}_{total // constants.RADIX}"
    except Exception as error:
        raise RuntimeError(f"insert_lookup_name({total}) failed: {error}") from error


def define_glyph_classes(writer):
    """Define every glyph class used by the GSUB program and return a dict of references.

    Args:
        writer: FeaWriter.
    """
    try:
        digits = list(names.digit_range())
        refs = {}
        raw_digits = [names.digit_name(digit_value) for digit_value in digits]
        refs["DIGIT"] = writer.define_class("DIGIT", raw_digits)
        refs["OP_RAW"] = writer.define_class(
            "OP_RAW", [constants.OPERATOR_RAW_GLYPH[operator] for operator in constants.OPERATORS])
        refs["BAD"] = writer.define_class("BAD", list(constants.BAD_PREDECESSOR_GLYPHS))
        refs["RAW_DIGIT_OR_OP"] = writer.define_class(
            "RAW_DIGIT_OR_OP", raw_digits + [constants.OPERATOR_RAW_GLYPH[operator] for operator in constants.OPERATORS])
        tag_b = [names.tag_b(digit_value) for digit_value in digits]
        tag_a = [names.tag_a(digit_value) for digit_value in digits]
        tag_a_start = [names.tag_a_start(digit_value) for digit_value in digits]
        tag_op = [names.tag_op(operator) for operator in constants.OPERATORS]
        refs["TAG_B"] = writer.define_class("TAG_B", tag_b)
        refs["TAG_A"] = writer.define_class("TAG_A", tag_a)
        refs["TAG_AS"] = writer.define_class("TAG_AS", tag_a_start)
        refs["TAG_OP"] = writer.define_class("TAG_OP", tag_op)
        refs["TAG_B_OR_EQ"] = writer.define_class("TAG_B_OR_EQ", [constants.PREFIX_TAG_EQ] + tag_b)
        refs["TAG_A_OR_OP"] = writer.define_class("TAG_A_OR_OP", tag_a + tag_op)
        refs["DIGIT_LIKE"] = writer.define_class("DIGIT_LIKE", raw_digits + tag_b + tag_a + tag_a_start)
        refs["AU"] = writer.define_class("AU", [names.a_unprocessed(digit_value) for digit_value in digits])
        refs["AD"] = writer.define_class("AD", [names.a_done(digit_value) for digit_value in digits])
        refs["OP"] = writer.define_class("OP", [names.op_confirmed(operator) for operator in constants.OPERATORS])
        refs["AD_OR_OP"] = writer.define_class(
            "AD_OR_OP", writer.class_members["AD"] + writer.class_members["OP"])
        for sign_flag in constants.SIGN_FLAGS:
            refs[f"BU_{sign_flag}"] = writer.define_class(
                f"BU_{sign_flag}", [names.b_unprocessed(digit_value, sign_flag) for digit_value in digits])
        refs["BU"] = writer.define_class(
            "BU", [names.b_unprocessed(digit_value, sign_flag) for sign_flag in constants.SIGN_FLAGS for digit_value in digits])
        refs["BD"] = writer.define_class(
            "BD", [names.b_done(digit_value, sign_flag) for sign_flag in constants.SIGN_FLAGS for digit_value in digits])
        refs["EQ"] = writer.define_class("EQ", [names.eq_confirmed(operator) for operator in constants.OPERATORS])
        refs["BD_OR_EQ"] = writer.define_class("BD_OR_EQ", writer.class_members["BD"] + writer.class_members["EQ"])
        refs["INTO_B_plus"] = writer.define_class(
            "INTO_B_plus", [names.op_confirmed(constants.OPERATOR_PLUS)] + writer.class_members[f"BU_{constants.SIGN_FLAG_POSITIVE}"])
        refs["INTO_B_minus"] = writer.define_class(
            "INTO_B_minus", [names.op_confirmed(constants.OPERATOR_MINUS)] + writer.class_members[f"BU_{constants.SIGN_FLAG_NEGATIVE}"])
        for carried_value in digits:
            refs[f"ADC_{carried_value}"] = writer.define_class(
                f"ADC_{carried_value}", [names.a_carrier(digit_value, carried_value) for digit_value in digits])
            refs[f"OPC_{carried_value}"] = writer.define_class(
                f"OPC_{carried_value}", [names.op_carrier(operator, carried_value) for operator in constants.OPERATORS])
            refs[f"BUC_{carried_value}"] = writer.define_class(
                f"BUC_{carried_value}",
                [names.b_carrier(digit_value, sign_flag, carried_value)
                 for sign_flag in constants.SIGN_FLAGS for digit_value in digits])
        for column_sum in names.sum_range():
            refs[f"BDC_{column_sum}"] = writer.define_class(
                f"BDC_{column_sum}",
                [names.b_sum_carrier(digit_value, sign_flag, column_sum)
                 for sign_flag in constants.SIGN_FLAGS for digit_value in digits])
        for carry_out in (0, 1):
            refs[f"R_{carry_out}"] = writer.define_class(
                f"R_{carry_out}", [names.result_digit(digit_value, carry_out) for digit_value in digits])
        refs["R"] = writer.define_class("R", writer.class_members["R_0"] + writer.class_members["R_1"])
        refs["RN"] = writer.define_class("RN", [names.result_negative(digit_value) for digit_value in digits])
        refs["RD"] = writer.define_class("RD", [names.result_complement(digit_value) for digit_value in digits])
        refs["RD_NONZERO"] = writer.define_class(
            "RD_NONZERO", [names.result_complement(digit_value) for digit_value in digits if digit_value != 0])
        refs["ZERO_RESULT"] = writer.define_class(
            "ZERO_RESULT",
            [names.result_digit(0, 0), names.result_digit(0, 1), names.result_complement(0),
             constants.GLYPH_RESULT_ZERO_RUN])
        refs["RESULT_ANY"] = writer.define_class(
            "RESULT_ANY", writer.class_members["R"] + writer.class_members["RD"] + [constants.GLYPH_RESULT_ZERO_RUN])
        refs["LEAD_BACK"] = writer.define_class(
            "LEAD_BACK", writer.class_members["EQ"] + [constants.GLYPH_BLANK])
        refs["EQ_OR_BLANK_RAW"] = writer.define_class(
            "EQ_OR_BLANK_RAW", [constants.GLYPH_EQUAL, constants.GLYPH_BLANK])
        refs["EXPR_BODY"] = writer.define_class(
            "EXPR_BODY", writer.class_members["AD"] + writer.class_members["OP"]
            + writer.class_members["BD"] + writer.class_members["EQ"])
        # Replacement classes for reverse-chaining rules (order matches the input class).
        refs["AU_AS_RAW"] = "[" + " ".join(raw_digits) + "]"
        writer.emit("")
        return refs
    except Exception as error:
        raise RuntimeError(f"define_glyph_classes failed: {error}") from error


def define_nested_lookups(writer):
    """Emit every nested (non-feature) lookup used by the chain rules.

    Args:
        writer: FeaWriter.
    """
    try:
        digits = list(names.digit_range())
        raw_op = constants.OPERATOR_RAW_GLYPH
        # CONFIRM helpers
        writer.single_lookup("MAP_AS_TO_AU", {
            names.tag_a_start(digit_value): names.a_unprocessed(digit_value) for digit_value in digits})
        writer.single_lookup("MAP_A_TO_AU", {
            names.tag_a(digit_value): names.a_unprocessed(digit_value) for digit_value in digits})
        writer.single_lookup("MAP_OP_CONFIRM", {
            names.tag_op(operator): names.op_confirmed(operator) for operator in constants.OPERATORS})
        for operator, sign_flag in zip(constants.OPERATORS, constants.SIGN_FLAGS):
            writer.single_lookup(f"MAP_B_{operator}", {
                names.tag_b(digit_value): names.b_unprocessed(digit_value, sign_flag) for digit_value in digits})
            writer.single_lookup(f"MAP_EQ_{operator}", {constants.PREFIX_TAG_EQ: names.eq_confirmed(operator)})
        tagged_to_raw = {}
        for digit_value in digits:
            tagged_to_raw[names.tag_a(digit_value)] = names.digit_name(digit_value)
            tagged_to_raw[names.tag_b(digit_value)] = names.digit_name(digit_value)
        for operator in constants.OPERATORS:
            tagged_to_raw[names.tag_op(operator)] = raw_op[operator]
        tagged_to_raw[constants.PREFIX_TAG_EQ] = constants.GLYPH_EQUAL
        writer.single_lookup("MAP_TAGGED_TO_RAW", tagged_to_raw)
        # Transport helpers
        writer.single_lookup("START", {
            names.a_unprocessed(digit_value): names.a_carrier(digit_value, digit_value) for digit_value in digits})
        for carried_value in digits:
            writer.single_lookup(f"CARRY_AD_{carried_value}", {
                names.a_done(digit_value): names.a_carrier(digit_value, carried_value) for digit_value in digits})
            writer.single_lookup(f"CARRY_OP_{carried_value}", {
                names.op_confirmed(operator): names.op_carrier(operator, carried_value)
                for operator in constants.OPERATORS})
            combine = {}
            carry_b = {}
            exhaust = {}
            for sign_flag in constants.SIGN_FLAGS:
                for digit_value in digits:
                    column_sum = carried_value + names.b_digit_value(digit_value, sign_flag)
                    combine[names.b_unprocessed(digit_value, sign_flag)] = names.b_sum_carrier(
                        digit_value, sign_flag, column_sum)
                    carry_b[names.b_unprocessed(digit_value, sign_flag)] = names.b_carrier(
                        digit_value, sign_flag, carried_value)
                    exhausted_value = carried_value + names.b_digit_value(0, sign_flag)
                    exhaust[names.b_done(digit_value, sign_flag)] = names.b_sum_carrier(
                        digit_value, sign_flag, exhausted_value)
            writer.single_lookup(f"COMBINE_{carried_value}", combine)
            writer.single_lookup(f"CARRY_BU_{carried_value}", carry_b)
            writer.single_lookup(f"EXHAUST_{carried_value}", exhaust)
        for column_sum in names.sum_range():
            writer.single_lookup(f"CARRY_BD_{column_sum}", {
                names.b_done(digit_value, sign_flag): names.b_sum_carrier(digit_value, sign_flag, column_sum)
                for sign_flag in constants.SIGN_FLAGS for digit_value in digits})
        for total in range(constants.MAX_DIGIT_SUM + 2):
            digit_value = total % constants.RADIX
            carry_out = total // constants.RADIX
            writer.multiple_lookup(insert_lookup_name(total), {
                names.eq_confirmed(operator): [names.eq_confirmed(operator), names.result_digit(digit_value, carry_out)]
                for operator in constants.OPERATORS})
        # Overflow / sign / leading-zero helpers
        to_raw = {}
        for digit_value in digits:
            to_raw[names.a_done(digit_value)] = names.digit_name(digit_value)
            for sign_flag in constants.SIGN_FLAGS:
                to_raw[names.b_done(digit_value, sign_flag)] = names.digit_name(digit_value)
        for operator in constants.OPERATORS:
            to_raw[names.op_confirmed(operator)] = raw_op[operator]
            to_raw[names.eq_confirmed(operator)] = constants.GLYPH_EQUAL
        writer.single_lookup("TO_RAW", to_raw)
        to_blank = {glyph: constants.GLYPH_BLANK for glyph in writer.class_members["RESULT_ANY"]}
        writer.single_lookup("TO_BLANK", to_blank)
        writer.single_lookup("TO_MINUS", {
            glyph: constants.GLYPH_RESULT_MINUS for glyph in writer.class_members["ZERO_RESULT"]})
        writer.single_lookup("TO_RN", {
            names.result_digit(digit_value, carry_out): names.result_negative(digit_value)
            for carry_out in (0, 1) for digit_value in digits})
        writer.emit("")
    except Exception as error:
        raise RuntimeError(f"define_nested_lookups failed: {error}") from error


def tag_rules(refs):
    """Return the GSUB 8 rules of the TAG pass (order = priority).

    Args:
        refs: class reference dict from define_glyph_classes.
    """
    try:
        return [
            ([], constants.GLYPH_EQUAL, [refs["DIGIT_LIKE"]], constants.GLYPH_EQUAL),
            ([refs["DIGIT"]], constants.GLYPH_EQUAL, [], constants.PREFIX_TAG_EQ),
            ([], refs["DIGIT"], [refs["TAG_B_OR_EQ"]], refs["TAG_B"]),
            ([], refs["OP_RAW"], [refs["TAG_B"]], refs["TAG_OP"]),
            ([refs["DIGIT"]], refs["DIGIT"], [refs["TAG_A_OR_OP"]], refs["TAG_A"]),
            ([refs["BAD"]], refs["DIGIT"], [refs["TAG_A_OR_OP"]], refs["DIGIT"]),
            ([], refs["DIGIT"], [refs["TAG_A_OR_OP"]], refs["TAG_AS"]),
        ]
    except Exception as error:
        raise RuntimeError(f"tag_rules failed: {error}") from error


def confirm_rules(refs):
    """Return the GSUB 6 rules of the CONFIRM pass.

    Args:
        refs: class reference dict.
    """
    try:
        rules = [
            ([], refs["TAG_AS"], "MAP_AS_TO_AU", []),
            ([refs["AU"]], refs["TAG_A"], "MAP_A_TO_AU", []),
            ([], refs["TAG_A"], "MAP_TAGGED_TO_RAW", []),
            ([refs["AU"]], refs["TAG_OP"], "MAP_OP_CONFIRM", []),
            ([], refs["TAG_OP"], "MAP_TAGGED_TO_RAW", []),
        ]
        for operator in constants.OPERATORS:
            rules.append(([refs[f"INTO_B_{operator}"]], refs["TAG_B"], f"MAP_B_{operator}", []))
        rules.append(([], refs["TAG_B"], "MAP_TAGGED_TO_RAW", []))
        for operator, sign_flag in zip(constants.OPERATORS, constants.SIGN_FLAGS):
            rules.append(([refs[f"BU_{sign_flag}"]], constants.PREFIX_TAG_EQ, f"MAP_EQ_{operator}", []))
        rules.append(([], constants.PREFIX_TAG_EQ, "MAP_TAGGED_TO_RAW", []))
        return rules
    except Exception as error:
        raise RuntimeError(f"confirm_rules failed: {error}") from error


def exhausted_eq_rules(refs):
    """Return the '=' rules used when no carrier arrives (both operands exhausted).

    Args:
        refs: class reference dict.
    """
    try:
        eq_plus = names.eq_confirmed(constants.OPERATOR_PLUS)
        eq_minus = names.eq_confirmed(constants.OPERATOR_MINUS)
        nine = constants.RADIX - 1
        rules = []
        for carry_in in (0, 1):
            rules.append(([], eq_plus, insert_lookup_name(0 + carry_in), [refs[f"R_{carry_in}"]]))
            rules.append(([], eq_minus, insert_lookup_name(nine + carry_in), [refs[f"R_{carry_in}"]]))
        rules.append(([], eq_plus, insert_lookup_name(0), []))
        rules.append(([], eq_minus, insert_lookup_name(nine + 1), []))
        return rules
    except Exception as error:
        raise RuntimeError(f"exhausted_eq_rules failed: {error}") from error


def transport_rules(refs):
    """Return the GSUB 6 rules of one column transport pass (order = priority).

    Args:
        refs: class reference dict.
    """
    try:
        digits = list(names.digit_range())
        eq_plus = names.eq_confirmed(constants.OPERATOR_PLUS)
        eq_minus = names.eq_confirmed(constants.OPERATOR_MINUS)
        rules = [([], refs["AU"], "START", [refs["AD_OR_OP"]])]
        for carried_value in digits:
            rules.append(([refs[f"ADC_{carried_value}"]], refs["AD"], f"CARRY_AD_{carried_value}", []))
        for carried_value in digits:
            rules.append(([refs[f"ADC_{carried_value}"]], refs["OP"], f"CARRY_OP_{carried_value}", []))
        # Carrier classes are kept disjoint per context position (OPC_t and BUC_t are
        # separate rules) so that feaLib can pack the whole pass into one GSUB 6 format 2
        # subtable instead of one format 3 subtable per rule.
        for carried_value in digits:
            for carrier_class in (f"OPC_{carried_value}", f"BUC_{carried_value}"):
                rules.append(([refs[carrier_class]], refs["BU"], f"COMBINE_{carried_value}", [refs["BD_OR_EQ"]]))
        rules.append(([], refs["BU"], "COMBINE_0", [refs["BD_OR_EQ"]]))
        for carried_value in digits:
            for carrier_class in (f"OPC_{carried_value}", f"BUC_{carried_value}"):
                rules.append(([refs[carrier_class]], refs["BU"], f"CARRY_BU_{carried_value}", []))
        for column_sum in names.sum_range():
            rules.append(([refs[f"BDC_{column_sum}"]], refs["BD"], f"CARRY_BD_{column_sum}", []))
        for carried_value in digits:
            rules.append(([refs[f"OPC_{carried_value}"]], refs["BD"], f"EXHAUST_{carried_value}", []))
        for column_sum in names.sum_range():
            for carry_in in (0, 1):
                for eq_glyph in (eq_plus, eq_minus):
                    rules.append(([refs[f"BDC_{column_sum}"]], eq_glyph,
                                  insert_lookup_name(column_sum + carry_in), [refs[f"R_{carry_in}"]]))
            rules.append(([refs[f"BDC_{column_sum}"]], eq_plus, insert_lookup_name(column_sum), []))
            rules.append(([refs[f"BDC_{column_sum}"]], eq_minus, insert_lookup_name(column_sum + 1), []))
        rules.extend(exhausted_eq_rules(refs))
        return rules
    except Exception as error:
        raise RuntimeError(f"transport_rules failed: {error}") from error


def clean_mapping():
    """Return the carrier-stripping mapping applied after every transport pass."""
    try:
        mapping = {}
        for digit_value in names.digit_range():
            for carried_value in names.digit_range():
                mapping[names.a_carrier(digit_value, carried_value)] = names.a_done(digit_value)
                for sign_flag in constants.SIGN_FLAGS:
                    mapping[names.b_carrier(digit_value, sign_flag, carried_value)] = names.b_unprocessed(
                        digit_value, sign_flag)
            for sign_flag in constants.SIGN_FLAGS:
                for column_sum in names.sum_range():
                    mapping[names.b_sum_carrier(digit_value, sign_flag, column_sum)] = names.b_done(
                        digit_value, sign_flag)
        for operator in constants.OPERATORS:
            for carried_value in names.digit_range():
                mapping[names.op_carrier(operator, carried_value)] = names.op_confirmed(operator)
        return mapping
    except Exception as error:
        raise RuntimeError(f"clean_mapping failed: {error}") from error


def final_mapping():
    """Return the mapping from surviving internal glyphs to final display glyphs."""
    try:
        mapping = {}
        for digit_value in names.digit_range():
            for carry_out in (0, 1):
                mapping[names.result_digit(digit_value, carry_out)] = names.result_final(digit_value)
            mapping[names.result_complement(digit_value)] = names.result_final(digit_value)
            mapping[names.a_done(digit_value)] = names.digit_name(digit_value)
            for sign_flag in constants.SIGN_FLAGS:
                mapping[names.b_done(digit_value, sign_flag)] = names.digit_name(digit_value)
        mapping[constants.GLYPH_RESULT_ZERO_RUN] = names.result_final(0)
        mapping[constants.GLYPH_RESULT_MINUS] = constants.GLYPH_RESULT_FINAL_MINUS
        for operator in constants.OPERATORS:
            mapping[names.op_confirmed(operator)] = constants.OPERATOR_RAW_GLYPH[operator]
            mapping[names.eq_confirmed(operator)] = constants.GLYPH_EQUAL
        return mapping
    except Exception as error:
        raise RuntimeError(f"final_mapping failed: {error}") from error


def emit_sanitizer_padding(writer, padding_glyphs):
    """Emit an unreferenced GSUB 2 lookup whose only purpose is to enlarge the GSUB table.

    HarfBuzz bounds the work of its table sanitizer by a budget proportional to the
    table's byte size. Repeated transport passes are byte-identical, so fontTools stores
    them once and the GSUB table stays ~13 KB whatever N is, while the sanitizer still
    walks every pass. Past N ~ 160 the budget runs out and HarfBuzz drops the whole GSUB.
    A long multiple-substitution sequence costs many bytes but only one sanitizer
    operation, which raises the budget. The lookup is never referenced by a feature.

    Args:
        writer: FeaWriter.
        padding_glyphs: total number of glyph ids to emit (0 disables padding).
    """
    try:
        if padding_glyphs <= 0:
            return 0
        # OTS (Chrome/Firefox) rejects a sequence longer than the font's glyph count, so the
        # padding is split into many short sequences keyed by distinct source glyphs.
        sources = [spec.name for spec in names.build_inventory() if spec.name != constants.NOTDEF]
        remaining = padding_glyphs
        writer.emit(f"lookup {constants.LOOKUP_SANITIZER_PADDING} {{")
        # Every sequence must be different, otherwise fontTools stores it only once.
        for source_index, source_glyph in enumerate(sources):
            if remaining <= 0:
                break
            chunk = min(remaining, constants.PADDING_MAX_SEQUENCE)
            sequence = [sources[(source_index + position) % len(sources)] for position in range(chunk)]
            writer.emit(f"{INDENT}sub {source_glyph} by {' '.join(sequence)};")
            remaining -= chunk
        writer.emit(f"}} {constants.LOOKUP_SANITIZER_PADDING};")
        return padding_glyphs - max(remaining, 0)
    except Exception as error:
        raise RuntimeError(f"emit_sanitizer_padding failed: {error}") from error


def auto_padding_glyphs(max_digits):
    """Return a padding size (glyph ids) that keeps HarfBuzz's sanitizer budget sufficient.

    Measured: without padding, fonts work up to N = 160 (GSUB ~13.5 KB). We add about
    100 glyph ids (200 bytes) per pass beyond N = 100, a 2-3x safety margin.

    Args:
        max_digits: N.
    """
    try:
        return max(0, max_digits - constants.PADDING_FREE_MAX_DIGITS) * constants.PADDING_GLYPHS_PER_PASS
    except Exception as error:
        raise RuntimeError(f"auto_padding_glyphs failed: {error}") from error


def generate_fea(max_digits, padding_glyphs=None):
    """Generate the complete feature file for operands of up to max_digits digits.

    Args:
        max_digits: N, the maximum operand length; N + 1 transport passes are emitted.
        padding_glyphs: sanitizer padding size in glyph ids (None = automatic).

    Returns:
        (fea_text, writer) where writer carries rule statistics.
    """
    try:
        if max_digits < 1:
            raise ValueError("max_digits must be >= 1")
        writer = FeaWriter()
        writer.emit(f"# GlyphCalc GSUB program, generated for N = {max_digits}")
        for script_tag, language_tag in constants.LANGUAGE_SYSTEMS:
            writer.emit(f"languagesystem {script_tag} {language_tag};")
        writer.emit("")
        refs = define_glyph_classes(writer)
        define_nested_lookups(writer)

        if padding_glyphs is None:
            padding_glyphs = auto_padding_glyphs(max_digits)
        writer.padding_glyphs = emit_sanitizer_padding(writer, padding_glyphs)
        writer.emit("# ---- feature lookups (applied in this order) ----")
        writer.reverse_lookup(constants.LOOKUP_TAG, tag_rules(refs))
        writer.chain_lookup(constants.LOOKUP_CONFIRM, confirm_rules(refs))
        pass_rules = transport_rules(refs)
        clean = clean_mapping()
        for pass_index in range(1, max_digits + 1):
            writer.chain_lookup(constants.LOOKUP_PASS_TEMPLATE.format(index=pass_index), pass_rules)
            writer.plain_top_level_single(constants.LOOKUP_CLEAN_TEMPLATE.format(index=pass_index), clean)
        writer.chain_lookup(constants.LOOKUP_PASS_TEMPLATE.format(index=max_digits + 1), exhausted_eq_rules(refs))

        writer.reverse_lookup(constants.LOOKUP_OVERFLOW_LEFT, [
            ([], refs["AU"], [], refs["AU_AS_RAW"]),
            ([], refs[f"BU_{constants.SIGN_FLAG_POSITIVE}"], [], refs["AU_AS_RAW"]),
            ([], refs[f"BU_{constants.SIGN_FLAG_NEGATIVE}"], [], refs["AU_AS_RAW"]),
            ([], refs["AD"], [refs["RAW_DIGIT_OR_OP"]], refs["AU_AS_RAW"]),
            ([], refs["OP"], [refs["RAW_DIGIT_OR_OP"]], refs["OP_RAW"]),
        ])
        writer.chain_lookup(constants.LOOKUP_OVERFLOW_RIGHT, [
            ([refs["RAW_DIGIT_OR_OP"]], refs["EXPR_BODY"], "TO_RAW", []),
            ([refs["EQ_OR_BLANK_RAW"]], refs["R"], "TO_BLANK", []),
        ])
        writer.chain_lookup(constants.LOOKUP_SIGN, [
            ([names.eq_confirmed(constants.OPERATOR_MINUS)], refs["R_0"], "TO_RN", []),
            ([refs["RN"]], refs["R"], "TO_RN", []),
        ])
        nines = "[" + " ".join(names.result_complement(constants.RADIX - 1 - digit_value)
                               for digit_value in names.digit_range()) + "]"
        tens = "[" + " ".join(
            [constants.GLYPH_RESULT_ZERO_RUN]
            + [names.result_complement(constants.RADIX - digit_value) for digit_value in range(1, constants.RADIX)]) + "]"
        writer.reverse_lookup(constants.LOOKUP_COMPLEMENT, [
            ([], refs["RN"], [refs["RD"]], nines),
            ([], refs["RN"], [], tens),
        ])
        writer.chain_lookup(constants.LOOKUP_LEADING, [
            ([refs["LEAD_BACK"]], refs["ZERO_RESULT"], "TO_MINUS", [refs["RD_NONZERO"]]),
            ([refs["LEAD_BACK"]], refs["ZERO_RESULT"], "TO_BLANK", [refs["RESULT_ANY"]]),
        ])
        writer.plain_top_level_single(constants.LOOKUP_FINAL, final_mapping())

        writer.emit("")
        for feature_tag in constants.FEATURE_TAGS:
            writer.emit(f"feature {feature_tag} {{")
            for lookup_name in writer.top_level_lookups:
                writer.emit(f"{INDENT}lookup {lookup_name};")
            writer.emit(f"}} {feature_tag};")
        return writer.text(), writer
    except Exception as error:
        raise RuntimeError(f"generate_fea(N={max_digits}) failed: {error}") from error
