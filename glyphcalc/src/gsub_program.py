"""Generate the GlyphCalc v1 GSUB program (OpenType feature-file text) for N-digit operands.

Engine: the "fixed-frame" design of research/06 (decision D19), unified for four operators in
one font. Syntax (no spaces inside an expression):

    A+B=  A-B=  A\u2212B=        A, B: 1..N digits      result inserted after '=' (may be negative)
    A*d=  A\u00d7d=              A: 1..N digits, d: one digit
    A/d=  A\u00f7d=              quotient, then 'r' + remainder when it is not 0; 'E' when d = 0

Pipeline (top-level lookups, executed in this order, each one pass over the line). All of them
are registered under the rlig feature only (decision D25).

    0 GLUE       Type 6, L->R  identity match on every adjacent pair of covered glyphs, so HarfBuzz
                               marks them unsafe-to-break and Chrome reshapes the whole expression
                               while the user types (decision D26)
    1 TAG        Type 8, R->L  guard '=' followed by a digit, by '=', or by 1..K spaces and a digit;
                               tag '=', the right operand, the operator and the A digits with their
                               position from the right
    2 CONFIRM    Type 6, L->R  check the left boundary of A (loose or strict, see below); revert
                               malformed chains to the raw glyphs (the revert cascades through the
                               whole expression); record the operator in the B digits and in '='
    3 PAD        Type 2        left-pad A and B to exactly N digits with zero-width zeros and insert
                               the typed result slots after '=' (so every distance is constant)
    4 COPY_A     Type 6, L->R  every slot reads its A digit from a fixed backtrack distance
    5 COPY_B     Type 6, L->R  + and - slots read their B digit (fixed distance): sum / difference
    6 LOCAL      Type 6, L->R  - : sign of the result (first non-zero column decides)
                               x : broadcast the multiplier digit along the slots
                               / : remainder transducer, one quotient digit per slot
    7 RIPPLE     Type 8, R->L  + carry, - borrow, x carry (one right-to-left pass each, merged)
    8 REMAINDER  Type 6 + 2    / : append 'r' and the remainder digit when it is not 0
    9 ZEROS      Type 6, L->R  blank leading result zeros; put '-' in front of a negative result;
                               normalise every result state to a hidden final glyph h{v}
   10 SEAL       Type 1        '=' of every finished expression becomes eqDone (last forward pass)
   11 REVEAL     Type 8, R->L  hidden final glyphs at distance 1..N+2 after eqDone become visible
   12 CLOSURE    Type 3        zero -> alternates [zero, every other glyph]; rlig selects alternate
                               0, so it is a no-op when shaping. It exists for subsetters:
                               hb-subset's GSUB closure is bounded in depth and otherwise drops
                               ~400 deep pipeline glyphs, which silently loses long results

Abort safety (decision D33): every computed glyph is empty and zero-width until REVEAL. HarfBuzz
stops forward lookups after a budget abort but still runs Type 8 lookups, so REVEAL still runs;
it only reveals digits next to an eqDone, and SEAL (forward) can only have run if every earlier
forward pass finished. An aborted expression therefore shows no result, never a wrong one
("fail-closed"); CoreText's growth cap (D29) skips SEAL as well and fails the same way.

Left boundary of A (RT1-1, RT1-2):
    loose   A is invalid after any covered glyph except a space; a space counts as a boundary
            unless a digit precedes it (`1 000+1=` is not an expression). Start of run is valid.
    strict  A is valid only after a space (not preceded by a digit) or an '=' sentinel in the
            same run (`=129+871=`). Start of run is invalid, so a run split inside A can only
            make the result disappear.

Layout safety (D19): each operator has its own slot glyph, and the wildcards of every long read
only match glyphs that can occur inside a validated expression of that operator, so a read can
never cross into a neighbouring expression or pick up another operator's state.
"""

import constants
import glyph_inventory as inventory

DIGITS = inventory.DIGIT_VALUES
NONZERO = inventory.NONZERO_DIGITS
SLOT = inventory.GLYPH_SLOT
PAD_A = inventory.GLYPH_PAD_A
PAD_B = inventory.GLYPH_PAD_B
BLANK = inventory.GLYPH_BLANK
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


def repeat_class(class_name, count):
    """Return ``count`` copies of ``@class_name`` separated by spaces (a wildcard run).

    Args:
        class_name: class name without the @.
        count: number of copies.
    """
    try:
        return " ".join([f"@{class_name}"] * count)
    except Exception as error:
        raise RuntimeError(f"repeat_class({class_name}) failed: {error}") from error


class FeaWriter:
    """Accumulates feature-file lines and remembers lookup names and rule counts."""

    def __init__(self):
        """Create an empty writer."""
        try:
            self.lines = []
            self.rule_counts = {}
            self.current_lookup = None
        except Exception as error:
            raise RuntimeError(f"FeaWriter init failed: {error}") from error

    def line(self, text):
        """Append one raw line.

        Args:
            text: feature-file text.
        """
        try:
            self.lines.append(text)
        except Exception as error:
            raise RuntimeError(f"line failed: {error}") from error

    def define_class(self, class_name, members):
        """Append a named glyph class definition.

        Args:
            class_name: class name without the @.
            members: glyph names or @class references.
        """
        try:
            self.lines.append(f"@{class_name} = {glyph_list(members)};")
        except Exception as error:
            raise RuntimeError(f"define_class({class_name}) failed: {error}") from error

    def begin_lookup(self, lookup_name):
        """Open a named lookup block.

        Args:
            lookup_name: lookup name.
        """
        try:
            self.current_lookup = lookup_name
            self.rule_counts[lookup_name] = 0
            self.lines.append(f"lookup {lookup_name} {{")
        except Exception as error:
            raise RuntimeError(f"begin_lookup({lookup_name}) failed: {error}") from error

    def rule(self, text):
        """Append one rule to the open lookup.

        Args:
            text: rule text without the trailing semicolon.
        """
        try:
            self.lines.append(f"{INDENT}{text};")
            self.rule_counts[self.current_lookup] += 1
        except Exception as error:
            raise RuntimeError(f"rule failed in {self.current_lookup}: {error}") from error

    def end_lookup(self):
        """Close the open lookup block."""
        try:
            self.lines.append(f"}} {self.current_lookup};")
            self.current_lookup = None
        except Exception as error:
            raise RuntimeError(f"end_lookup failed: {error}") from error

    def text(self):
        """Return the accumulated feature-file text."""
        try:
            return "\n".join(self.lines) + "\n"
        except Exception as error:
            raise RuntimeError(f"text failed: {error}") from error


def operator_raw_glyphs(*operator_keys):
    """Return the raw operator glyph names of the given operator families, in a stable order.

    Args:
        operator_keys: OPERATOR_* keys.
    """
    try:
        return [glyph for key in operator_keys for glyph in constants.OPERATOR_GLYPHS[key]]
    except Exception as error:
        raise RuntimeError(f"operator_raw_glyphs failed: {error}") from error


def covered_glyphs():
    """Return every cmap-mapped glyph name once, in a stable order (the GLUE alphabet)."""
    try:
        ordered = []
        for glyph_name in constants.CMAP_ENTRIES.values():
            if glyph_name not in ordered:
                ordered.append(glyph_name)
        return ordered
    except Exception as error:
        raise RuntimeError(f"covered_glyphs failed: {error}") from error


def bad_predecessors(boundary_mode):
    """Return the raw glyphs that invalidate an operand A directly after them.

    Args:
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT ('=' is the strict sentinel).
    """
    try:
        raw_glyphs = list(constants.BAD_PREDECESSOR_RAW_GLYPHS)
        if boundary_mode == constants.BOUNDARY_STRICT:
            raw_glyphs.remove(constants.GLYPH_EQUAL)
        return raw_glyphs
    except Exception as error:
        raise RuntimeError(f"bad_predecessors({boundary_mode}) failed: {error}") from error


def emit_classes(writer, max_digits, boundary_mode):
    """Emit every named glyph class used by the lookups.

    Args:
        writer: FeaWriter.
        max_digits: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        add_ops = operator_raw_glyphs(constants.OPERATOR_ADD)
        sub_ops = operator_raw_glyphs(constants.OPERATOR_SUB)
        mul_ops = operator_raw_glyphs(constants.OPERATOR_MUL)
        div_ops = operator_raw_glyphs(constants.OPERATOR_DIV)
        all_ops = list(constants.ALL_OPERATOR_GLYPHS)
        writer.define_class("RAW_DIGIT", constants.DIGIT_NAMES)

        # Operand tags.
        for position in range(1, max_digits + 1):
            writer.define_class(f"AT_{position}", inventory.positioned("aT", position))
            writer.define_class(f"BT_{position}", inventory.positioned("bT", position))
        writer.define_class("ALL_AT", inventory.all_positioned("aT", max_digits))
        writer.define_class("ALL_BT", inventory.all_positioned("bT", max_digits))
        writer.define_class("AF_ALL", inventory.all_positioned("aF", max_digits))
        writer.define_class("BAF_ALL", inventory.all_positioned("baF", max_digits))
        writer.define_class("BSF_ALL", inventory.all_positioned("bsF", max_digits))
        for prefix in ("aO", "aV", "bO", "baV", "bsV", "dT", "dV", "sa", "ta", "ma", "da"):
            writer.define_class(prefix.upper(), inventory.family(prefix))
        writer.define_class("A_VALID", ["@AV", "@AF_ALL"])
        writer.define_class("BA_VALID", ["@BAV", "@BAF_ALL"])
        writer.define_class("BS_VALID", ["@BSV", "@BSF_ALL"])

        # Operators and '='.
        writer.define_class("OP_RAW_ADDSUB", add_ops + sub_ops)
        writer.define_class("OP_RAW_MUL", mul_ops)
        writer.define_class("OP_RAW_DIV", div_ops)
        writer.define_class("OP_RAW_MULDIV", mul_ops + div_ops)
        writer.define_class("OP_RAW_ALL", all_ops)
        writer.define_class("OPT_ADDSUB", [inventory.operator_tag(glyph) for glyph in add_ops + sub_ops])
        writer.define_class("OPT_MULDIV", [inventory.operator_tag(glyph) for glyph in mul_ops + div_ops])
        writer.define_class("OPT_ALL", [inventory.operator_tag(glyph) for glyph in all_ops])
        writer.define_class("OPV_ALL", [inventory.operator_confirmed(glyph) for glyph in all_ops])
        writer.define_class("OPV_ADD", [inventory.operator_confirmed(glyph) for glyph in add_ops])
        writer.define_class("OPV_SUB", [inventory.operator_confirmed(glyph) for glyph in sub_ops])
        writer.define_class("OPV_MUL", [inventory.operator_confirmed(glyph) for glyph in mul_ops])
        writer.define_class("OPV_DIV", [inventory.operator_confirmed(glyph) for glyph in div_ops])
        writer.define_class("OPV_MULDIV", ["@OPV_MUL", "@OPV_DIV"])
        writer.define_class("EQM", inventory.family("eqM"))
        writer.define_class("EQD", inventory.family("eqD"))
        writer.define_class("EQD_NONZERO", inventory.family("eqD", NONZERO))

        # Guard and boundary classes.
        writer.define_class("GLUE_ALL", covered_glyphs())
        writer.define_class("FW_DIGIT", constants.FULLWIDTH_DIGIT_NAMES)
        writer.define_class("DIGIT_LIKE", ["@RAW_DIGIT", "@FW_DIGIT", "@ALL_AT", "@AO", "@ALL_BT", "@BO", "@DT"])
        # '=' + spaces + one of these stays untouched; an A tag there (the start of another valid
        # expression, e.g. "1+1= 2+2=") lets the '=' compute.
        writer.define_class("GUARD_AFTER_SPACES", ["@RAW_DIGIT", "@FW_DIGIT", "@AO", "@ALL_BT", "@BO", "@DT"])
        writer.define_class("DIGIT_ANY", [
            "@DIGIT_LIKE", "@AV", "@AF_ALL", "@BAV", "@BSV", "@BAF_ALL", "@BSF_ALL", "@DV",
        ])
        writer.define_class("EQUAL_ANY", [constants.GLYPH_EQUAL, inventory.GLYPH_EQ_TAG_ADDSUB,
                                          inventory.GLYPH_EQ_TAG_MUL, inventory.GLYPH_EQ_TAG_DIV])
        writer.define_class("BAD_PREDECESSOR", bad_predecessors(boundary_mode) + [
            "@OPV_ALL", inventory.GLYPH_EQ_ADD, inventory.GLYPH_EQ_SUB, "@EQM", "@EQD",
        ])

        # Back-end state classes.
        writer.define_class("S_ALL", [f"s{total}" for total in range(inventory.MAX_ADD_SUM + 1)])
        writer.define_class("SD_ALL", [inventory.difference_glyph(value) for value in inventory.signed_range()])
        for sign in inventory.SIGNS:
            writer.define_class(f"SG_{sign}", [
                inventory.signed_difference_glyph(value, sign) for value in inventory.signed_range()
            ])
        for multiplier in DIGITS:
            writer.define_class(f"SM_{multiplier}", [f"sm{value}_{multiplier}" for value in DIGITS])
        writer.define_class("MSRC", [SLOT[constants.OPERATOR_MUL], "@MA"])
        quotient_all = []
        quotient_zero = []
        for divisor in NONZERO:
            for remainder in range(divisor):
                state_glyphs = [inventory.quotient_glyph(divisor, remainder, digit) for digit in DIGITS]
                writer.define_class(f"Q_{divisor}_{remainder}", state_glyphs)
                quotient_all.extend(state_glyphs)
                quotient_zero.append(inventory.quotient_glyph(divisor, remainder, 0))
        writer.define_class("Q_ALL", quotient_all)
        writer.define_class("Q_ZERO", quotient_zero)

        # Result classes.
        writer.define_class("RA_ANY", [f"ra{value}_{carry}" for value in DIGITS for carry in range(2)])
        writer.define_class("RA_CARRY1", [f"ra{value}_1" for value in DIGITS])
        writer.define_class("RA_ZERO", ["ra0_0", "ra0_1"])
        writer.define_class("RSN_ANY", [f"{prefix}{value}_{borrow}" for prefix in ("rs", "rn")
                                        for value in DIGITS for borrow in range(2)])
        writer.define_class("RSN_BORROW1", [f"{prefix}{value}_1" for prefix in ("rs", "rn") for value in DIGITS])
        writer.define_class("RSN_ZERO", ["rs0_0", "rs0_1", "rn0_0", "rn0_1"])
        writer.define_class("RN_NONZERO", [f"rn{value}_{borrow}" for value in NONZERO for borrow in range(2)])
        writer.define_class("RM_ANY", [f"rm{value}_{carry}" for value in DIGITS
                                       for carry in range(inventory.MAX_MUL_CARRY + 1)])
        writer.define_class("RM_ZERO", [f"rm0_{carry}" for carry in range(inventory.MAX_MUL_CARRY + 1)])
        for carry in range(1, inventory.MAX_MUL_CARRY + 1):
            writer.define_class(f"RM_CARRY_{carry}", [f"rm{value}_{carry}" for value in DIGITS])

        # Back end: hidden final glyphs, sealed '=', visible result.
        writer.define_class("EQ_SEALABLE", [inventory.GLYPH_EQ_ADD, inventory.GLYPH_EQ_SUB, "@EQM", "@EQD"])
        writer.define_class("HIDDEN_FINAL", list(inventory.HIDDEN_TO_VISIBLE))
        writer.define_class("VISIBLE_FINAL", [visible for visible, _raw, _text in inventory.HIDDEN_TO_VISIBLE.values()])
        writer.define_class("HIDDEN_WILDCARD", ["@HIDDEN_FINAL", BLANK])

        # Wildcards for the long fixed-distance reads: only glyphs that can sit inside a
        # validated, padded expression of that operator (layout safety rule, D19).
        writer.define_class("LAYOUT_ADD", [
            PAD_A, PAD_B, "@AV", "@OPV_ADD", "@BAV", inventory.GLYPH_EQ_ADD, SLOT[constants.OPERATOR_ADD],
            "@SA", "@S_ALL",
        ])
        writer.define_class("LAYOUT_SUB", [
            PAD_A, PAD_B, "@AV", "@OPV_SUB", "@BSV", inventory.GLYPH_EQ_SUB, SLOT[constants.OPERATOR_SUB],
            "@TA", "@SD_ALL",
        ])
        writer.define_class("LAYOUT_MUL", [PAD_A, "@AV", "@OPV_MUL", "@DV", "@EQM", SLOT[constants.OPERATOR_MUL], "@MA"])
        writer.define_class("LAYOUT_DIV", [PAD_A, "@AV", "@OPV_DIV", "@DV", "@EQD_NONZERO",
                                           SLOT[constants.OPERATOR_DIV], "@DA"])
    except Exception as error:
        raise RuntimeError(f"emit_classes failed: {error}") from error


def emit_tag(writer, max_digits):
    """Emit TAG (Type 8, right to left). First matching rule wins at each glyph.

    Lookahead in a Type 8 pass sees glyphs already rewritten by this pass, so the position tag
    of each digit is the tag of its right neighbour plus one. The '=' guard must therefore list
    every tagged digit form too (bug found in research/06: ``8/2=9/3=``).

    '=' directly followed by a digit or '=' is always guarded. '=' followed by 1..K spaces is
    guarded when the next glyph is a digit that is NOT an A tag: an A tag there means a valid
    expression starts after the spaces ("1+1= 2+2=" computes both), and such an A is always
    confirmed later (its left neighbour is a space, a valid boundary in both modes, and the
    glyph before the spaces is '=', not a digit). "2+2= 5" stays untouched.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_TAG)
        writer.rule(f"rsub {constants.GLYPH_EQUAL}' @DIGIT_LIKE by {constants.GLYPH_EQUAL}")
        writer.rule(f"rsub {constants.GLYPH_EQUAL}' @EQUAL_ANY by {constants.GLYPH_EQUAL}")
        for space_count in range(1, constants.MAX_GUARD_SPACES + 1):
            spaces = " ".join([constants.GLYPH_SPACE] * space_count)
            writer.rule(f"rsub {constants.GLYPH_EQUAL}' {spaces} @GUARD_AFTER_SPACES by {constants.GLYPH_EQUAL}")
        writer.rule(f"rsub @RAW_DIGIT @OP_RAW_MUL @RAW_DIGIT {constants.GLYPH_EQUAL}' by {inventory.GLYPH_EQ_TAG_MUL}")
        writer.rule(f"rsub @RAW_DIGIT @OP_RAW_DIV @RAW_DIGIT {constants.GLYPH_EQUAL}' by {inventory.GLYPH_EQ_TAG_DIV}")
        writer.rule(f"rsub @RAW_DIGIT {constants.GLYPH_EQUAL}' by {inventory.GLYPH_EQ_TAG_ADDSUB}")
        eq_tags_muldiv = glyph_list([inventory.GLYPH_EQ_TAG_MUL, inventory.GLYPH_EQ_TAG_DIV])
        writer.rule(f"rsub @OP_RAW_MULDIV @RAW_DIGIT' {eq_tags_muldiv} by @DT")
        writer.rule(f"rsub @RAW_DIGIT' {inventory.GLYPH_EQ_TAG_ADDSUB} by @BT_1")
        for position in range(1, max_digits):
            writer.rule(f"rsub @RAW_DIGIT' @BT_{position} by @BT_{position + 1}")
        writer.rule(f"rsub @RAW_DIGIT' @BT_{max_digits} by @BO")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_ADDSUB' @ALL_BT by @OPT_ADDSUB")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_MULDIV' @DT by @OPT_MULDIV")
        writer.rule("rsub @RAW_DIGIT' @OPT_ALL by @AT_1")
        for position in range(1, max_digits):
            writer.rule(f"rsub @RAW_DIGIT' @AT_{position} by @AT_{position + 1}")
        writer.rule(f"rsub @RAW_DIGIT' @AT_{max_digits} by @AO")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_tag failed: {error}") from error


def emit_confirm(writer, max_digits, boundary_mode):
    """Emit CONFIRM (Type 6, left to right): validate or revert every tagged glyph.

    Backtrack sees glyphs already rewritten by this pass, so one reverted glyph reverts the next
    one: a malformed chain is restored to raw glyphs in a single pass.

    Args:
        writer: FeaWriter.
        max_digits: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        raw_per_position = glyph_list(inventory.repeated_family("", max_digits))
        raw_digits = glyph_list(constants.DIGIT_NAMES)
        writer.begin_lookup(constants.LOOKUP_CONFIRM)
        writer.rule(f"sub @AO' by {raw_digits}")
        writer.rule(f"sub @BO' by {raw_digits}")
        writer.rule(f"sub @BAD_PREDECESSOR @ALL_AT' by {raw_per_position}")
        for space_count in range(1, constants.MAX_GUARD_SPACES + 1):
            spaces = " ".join([constants.GLYPH_SPACE] * space_count)
            writer.rule(f"sub @DIGIT_ANY {spaces} @ALL_AT' by {raw_per_position}")
        writer.rule(f"sub @A_VALID @ALL_AT' by {glyph_list(inventory.repeated_family('aV', max_digits))}")
        if boundary_mode == constants.BOUNDARY_STRICT:
            sentinels = glyph_list([constants.GLYPH_SPACE, constants.GLYPH_EQUAL])
            writer.rule(f"sub {sentinels} @ALL_AT' by @AF_ALL")
            writer.rule(f"sub @ALL_AT' by {raw_per_position}")
        else:
            writer.rule("sub @ALL_AT' by @AF_ALL")
        writer.rule("sub @RAW_DIGIT @OPT_ALL' by @OP_RAW_ALL")
        writer.rule("sub @OPT_ALL' by @OPV_ALL")
        writer.rule("sub @OPV_ADD @ALL_BT' by @BAF_ALL")
        writer.rule("sub @OPV_SUB @ALL_BT' by @BSF_ALL")
        writer.rule(f"sub @BA_VALID @ALL_BT' by {glyph_list(inventory.repeated_family('baV', max_digits))}")
        writer.rule(f"sub @BS_VALID @ALL_BT' by {glyph_list(inventory.repeated_family('bsV', max_digits))}")
        writer.rule(f"sub @ALL_BT' by {raw_per_position}")
        writer.rule("sub @OPV_MULDIV @DT' by @DV")
        writer.rule(f"sub @DT' by {raw_digits}")
        writer.rule(f"sub @BA_VALID {inventory.GLYPH_EQ_TAG_ADDSUB}' by {inventory.GLYPH_EQ_ADD}")
        writer.rule(f"sub @BS_VALID {inventory.GLYPH_EQ_TAG_ADDSUB}' by {inventory.GLYPH_EQ_SUB}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQUAL}")
        for value in DIGITS:
            writer.rule(f"sub dV{value} {inventory.GLYPH_EQ_TAG_MUL}' by eqM{value}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_MUL}' by {constants.GLYPH_EQUAL}")
        for value in DIGITS:
            writer.rule(f"sub dV{value} {inventory.GLYPH_EQ_TAG_DIV}' by eqD{value}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_DIV}' by {constants.GLYPH_EQUAL}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_confirm failed: {error}") from error


def emit_pad(writer, max_digits):
    """Emit PAD (Type 2): pad operands to exactly N digits and insert the typed result slots.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_PAD)
        for position in range(1, max_digits + 1):
            padding_a = " ".join([PAD_A] * (max_digits - position))
            padding_b = " ".join([PAD_B] * (max_digits - position))
            for value in DIGITS:
                writer.rule(f"sub aF{value}_{position} by {padding_a} aV{value}".replace("  ", " "))
                writer.rule(f"sub baF{value}_{position} by {padding_b} baV{value}".replace("  ", " "))
                writer.rule(f"sub bsF{value}_{position} by {padding_b} bsV{value}".replace("  ", " "))
        add_slots = " ".join([SLOT[constants.OPERATOR_ADD]] * (max_digits + 1))
        sub_slots = " ".join([SLOT[constants.OPERATOR_SUB]] * (max_digits + 1))
        mul_slots = " ".join([SLOT[constants.OPERATOR_MUL]] * (max_digits + 1))
        div_slots = " ".join([SLOT[constants.OPERATOR_DIV]] * max_digits)
        writer.rule(f"sub {inventory.GLYPH_EQ_ADD} by {inventory.GLYPH_EQ_ADD} {add_slots}")
        writer.rule(f"sub {inventory.GLYPH_EQ_SUB} by {inventory.GLYPH_EQ_SUB} {sub_slots}")
        for value in DIGITS:
            writer.rule(f"sub eqM{value} by eqM{value} {mul_slots}")
        for divisor in NONZERO:
            writer.rule(f"sub eqD{divisor} by eqD{divisor} {div_slots}")
        writer.rule(f"sub eqD0 by eqD0 {inventory.HIDDEN_ERROR}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_pad failed: {error}") from error


def source_digit(prefix, value, padding_glyph):
    """Return the backtrack element that reads digit ``value`` (zero also matches the padding).

    Args:
        prefix: confirmed digit prefix (aV, baV, bsV).
        value: digit 0..9.
        padding_glyph: the zero-width padding glyph that counts as 0.
    """
    try:
        return glyph_list([f"{prefix}0", padding_glyph]) if value == 0 else f"{prefix}{value}"
    except Exception as error:
        raise RuntimeError(f"source_digit failed: {error}") from error


def emit_nested_lookups(writer):
    """Emit the nested (not feature-referenced) lookups called from chain rules.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_GLUE_IDENTITY)
        writer.rule("sub @GLUE_ALL by @GLUE_ALL")
        writer.end_lookup()
        for addend in DIGITS:
            writer.begin_lookup(f"ADD_{addend}")
            for value in DIGITS:
                writer.rule(f"sub sa{value} by s{value + addend}")
            writer.end_lookup()
        for subtrahend in DIGITS:
            writer.begin_lookup(f"SUB_{subtrahend}")
            for value in DIGITS:
                writer.rule(f"sub ta{value} by {inventory.difference_glyph(value - subtrahend)}")
            writer.end_lookup()
        for multiplier in DIGITS:
            writer.begin_lookup(f"MB_{multiplier}")
            for value in DIGITS:
                writer.rule(f"sub ma{value} by sm{value}_{multiplier}")
            writer.rule(f"sub {SLOT[constants.OPERATOR_MUL]} by sm0_{multiplier}")
            writer.end_lookup()
        for divisor in NONZERO:
            for remainder in range(divisor):
                writer.begin_lookup(f"DIV_{divisor}_{remainder}")
                for value in DIGITS:
                    partial = constants.RADIX * remainder + value
                    writer.rule(f"sub da{value} by "
                                f"{inventory.quotient_glyph(divisor, partial % divisor, partial // divisor)}")
                writer.end_lookup()
        writer.begin_lookup(constants.LOOKUP_REMAINDER_INSERT)
        for divisor in NONZERO:
            for remainder in range(1, divisor):
                for digit in DIGITS:
                    state = inventory.quotient_glyph(divisor, remainder, digit)
                    writer.rule(f"sub {state} by {state} {inventory.HIDDEN_REMAINDER} "
                                f"{inventory.HIDDEN_PREFIX}{remainder}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_nested_lookups failed: {error}") from error


def emit_copy_a(writer, max_digits):
    """Emit COPY_A: every slot reads its A digit from a constant backtrack distance.

    Distances (slot to A digit): + and - 2N+3, x N+4, / N+3.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        wildcard_counts = {
            constants.OPERATOR_ADD: (2 * max_digits + 2, "LAYOUT_ADD", "sa"),
            constants.OPERATOR_SUB: (2 * max_digits + 2, "LAYOUT_SUB", "ta"),
            constants.OPERATOR_MUL: (max_digits + 3, "LAYOUT_MUL", "ma"),
            constants.OPERATOR_DIV: (max_digits + 2, "LAYOUT_DIV", "da"),
        }
        writer.begin_lookup(constants.LOOKUP_COPY_A)
        for operator_key, (wildcard_count, layout_class, copied_prefix) in wildcard_counts.items():
            wildcards = repeat_class(layout_class, wildcard_count)
            for value in DIGITS:
                writer.rule(f"sub {source_digit('aV', value, PAD_A)} {wildcards} {SLOT[operator_key]}' "
                            f"by {copied_prefix}{value}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_copy_a failed: {error}") from error


def emit_copy_b(writer, max_digits):
    """Emit COPY_B: + and - slots read their B digit (distance N+2) and combine it with A.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_COPY_B)
        add_wildcards = repeat_class("LAYOUT_ADD", max_digits + 1)
        sub_wildcards = repeat_class("LAYOUT_SUB", max_digits + 1)
        for value in DIGITS:
            writer.rule(f"sub {source_digit('baV', value, PAD_B)} {add_wildcards} @SA' lookup ADD_{value}")
        for value in DIGITS:
            writer.rule(f"sub {source_digit('bsV', value, PAD_B)} {sub_wildcards} @TA' lookup SUB_{value}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_copy_b failed: {error}") from error


def emit_local(writer):
    """Emit LOCAL (Type 6, left to right): sign for -, multiplier broadcast for x, division.

    Args:
        writer: FeaWriter.
    """
    try:
        signed = list(inventory.signed_range())
        from_undecided = []
        for value in signed:
            if value == 0:
                from_undecided.append(inventory.GLYPH_SIGN_UNDECIDED)
            else:
                sign = inventory.SIGN_POSITIVE if value > 0 else inventory.SIGN_NEGATIVE
                from_undecided.append(inventory.signed_difference_glyph(value, sign))
        undecided_left = glyph_list([SLOT[constants.OPERATOR_SUB], inventory.GLYPH_SIGN_UNDECIDED])
        writer.begin_lookup(constants.LOOKUP_LOCAL)
        writer.rule(f"sub {undecided_left} @SD_ALL' by {glyph_list(from_undecided)}")
        for sign in inventory.SIGNS:
            outputs = [inventory.signed_difference_glyph(value, sign) for value in signed]
            writer.rule(f"sub @SG_{sign} @SD_ALL' by {glyph_list(outputs)}")
        for multiplier in DIGITS:
            writer.rule(f"sub eqM{multiplier} @MSRC' lookup MB_{multiplier}")
            writer.rule(f"sub @SM_{multiplier} @MSRC' lookup MB_{multiplier}")
        for divisor in NONZERO:
            writer.rule(f"sub eqD{divisor} @DA' lookup DIV_{divisor}_0")
            for remainder in range(divisor):
                writer.rule(f"sub @Q_{divisor}_{remainder} @DA' lookup DIV_{divisor}_{remainder}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_local failed: {error}") from error


def emit_ripple(writer):
    """Emit RIPPLE (Type 8, right to left): carry for + and x, borrow for -.

    Type 8 lookahead sees the already rewritten right neighbour, i.e. the carry/borrow out of the
    column to the right.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_RIPPLE)
        # Addition: s{t} + carry-in -> ra{digit}_{carry out}.
        with_carry = [f"ra{(total + 1) % 10}_{(total + 1) // 10}" for total in range(inventory.MAX_ADD_SUM + 1)]
        without_carry = [f"ra{total % 10}_{total // 10}" for total in range(inventory.MAX_ADD_SUM + 1)]
        writer.rule(f"rsub @S_ALL' @RA_CARRY1 by {glyph_list(with_carry)}")
        writer.rule(f"rsub @S_ALL' by {glyph_list(without_carry)}")
        writer.rule(f"rsub {SLOT[constants.OPERATOR_ADD]}' @RA_CARRY1 by ra1_0")
        writer.rule(f"rsub {SLOT[constants.OPERATOR_ADD]}' by ra0_0")
        # Subtraction: magnitude |A-B| digit by digit with borrow; the sign picks rs (A>B) or rn (A<B).
        for sign, result_prefix in ((inventory.SIGN_POSITIVE, "rs"), (inventory.SIGN_NEGATIVE, "rn")):
            for borrow_in in (1, 0):
                outputs = []
                for value in inventory.signed_range():
                    magnitude_part = (value if sign == inventory.SIGN_POSITIVE else -value) - borrow_in
                    outputs.append(f"{result_prefix}{magnitude_part % 10}_{1 if magnitude_part < 0 else 0}")
                lookahead = " @RSN_BORROW1" if borrow_in else ""
                writer.rule(f"rsub @SG_{sign}'{lookahead} by {glyph_list(outputs)}")
        writer.rule(f"rsub {inventory.GLYPH_SIGN_UNDECIDED}' by rs0_0")
        writer.rule(f"rsub {SLOT[constants.OPERATOR_SUB]}' by rs0_0")
        # Multiplication: v*d + carry-in -> rm{digit}_{carry out}.
        for carry in range(1, inventory.MAX_MUL_CARRY + 1):
            for multiplier in DIGITS:
                outputs = [f"rm{(value * multiplier + carry) % 10}_{(value * multiplier + carry) // 10}"
                           for value in DIGITS]
                writer.rule(f"rsub @SM_{multiplier}' @RM_CARRY_{carry} by {glyph_list(outputs)}")
        for multiplier in DIGITS:
            outputs = [f"rm{(value * multiplier) % 10}_{(value * multiplier) // 10}" for value in DIGITS]
            writer.rule(f"rsub @SM_{multiplier}' by {glyph_list(outputs)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_ripple failed: {error}") from error


def emit_remainder(writer):
    """Emit REMAINDER: the last quotient glyph gets 'r' + remainder appended when it is not 0.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_REMAINDER)
        writer.rule("ignore sub @Q_ALL' @Q_ALL")
        writer.rule(f"sub @Q_ALL' lookup {constants.LOOKUP_REMAINDER_INSERT}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_remainder failed: {error}") from error


def hidden_digit(value):
    """Return the hidden final glyph name of a result digit.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{inventory.HIDDEN_PREFIX}{value}"
    except Exception as error:
        raise RuntimeError(f"hidden_digit({value}) failed: {error}") from error


def emit_zeros(writer):
    """Emit ZEROS: blank leading zeros (never the last digit); '-' before a negative result;
    then normalise every remaining result state to its hidden final glyph h{digit}.

    Forward pass: backtrack sees glyphs already rewritten here (bq / h{v}), lookahead still sees
    the RIPPLE states, so the zero rules keep working while the normalisation runs.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_ZEROS)
        writer.rule(f"sub {glyph_list([inventory.GLYPH_EQ_ADD, BLANK])} @RA_ZERO' @RA_ANY by {BLANK}")
        sub_left = glyph_list([inventory.GLYPH_EQ_SUB, BLANK])
        writer.rule(f"sub {sub_left} @RSN_ZERO' @RN_NONZERO by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {sub_left} @RSN_ZERO' @RSN_ANY by {BLANK}")
        writer.rule(f"sub {glyph_list(['@EQM', BLANK])} @RM_ZERO' @RM_ANY by {BLANK}")
        writer.rule(f"sub {glyph_list(['@EQD_NONZERO', BLANK])} @Q_ZERO' @Q_ALL by {BLANK}")
        add_targets = [hidden_digit(value) for value in DIGITS for _carry in range(2)]
        writer.rule(f"sub @RA_ANY' by {glyph_list(add_targets)}")
        sub_targets = [hidden_digit(value) for _prefix in ("rs", "rn") for value in DIGITS for _borrow in range(2)]
        writer.rule(f"sub @RSN_ANY' by {glyph_list(sub_targets)}")
        mul_targets = [hidden_digit(value) for value in DIGITS for _carry in range(inventory.MAX_MUL_CARRY + 1)]
        writer.rule(f"sub @RM_ANY' by {glyph_list(mul_targets)}")
        div_targets = [hidden_digit(digit) for divisor in NONZERO for _remainder in range(divisor) for digit in DIGITS]
        writer.rule(f"sub @Q_ALL' by {glyph_list(div_targets)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_zeros failed: {error}") from error


def emit_glue(writer):
    """Emit GLUE: the first lookup; an identity match on every adjacent pair of covered glyphs.

    Every successful context match marks its span unsafe-to-break, so Chrome's reusing shaper
    reshapes the whole neighbourhood of an edit (decision D26). Spaces are glued too: the
    boundary rules of RT1 read across them (`1 000+1=`, `2+2= 5`, strict ` 12+3=`).

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_GLUE)
        writer.rule(f"sub @GLUE_ALL @GLUE_ALL' lookup {constants.LOOKUP_GLUE_IDENTITY}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_glue failed: {error}") from error


def emit_seal(writer):
    """Emit SEAL (Type 1, the last forward pass): '=' of every finished expression -> eqDone.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_SEAL)
        writer.rule(f"sub @EQ_SEALABLE by {inventory.GLYPH_EQ_DONE}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_seal failed: {error}") from error


def emit_reveal(writer, max_digits):
    """Emit REVEAL (Type 8): a hidden final glyph k places after eqDone becomes visible.

    Type 8 backtrack sees glyphs this pass has not reached yet, i.e. the hidden glyphs to the
    left, so one rule per distance k = 1..N+2 (the longest result is N quotient digits, 'r' and
    the remainder digit) reveals the whole result. Without a sealed '=' nothing is revealed.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_REVEAL)
        for distance in range(1, max_digits + 3):
            wildcards = repeat_class("HIDDEN_WILDCARD", distance - 1)
            context = f"{inventory.GLYPH_EQ_DONE} {wildcards}".strip()
            writer.rule(f"rsub {context} @HIDDEN_FINAL' by @VISIBLE_FINAL")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_reveal failed: {error}") from error


def emit_closure(writer, glyph_order):
    """Emit CLOSURE (Type 3): the anchor glyph's alternates are itself, then every other glyph.

    Args:
        writer: FeaWriter.
        glyph_order: every glyph name of the font, in order.
    """
    try:
        anchor = constants.CLOSURE_ANCHOR_GLYPH
        others = [name for name in glyph_order if name not in (constants.NOTDEF, anchor)]
        writer.begin_lookup(constants.LOOKUP_CLOSURE)
        writer.rule(f"sub {anchor} from [{anchor} {' '.join(others)}]")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_closure failed: {error}") from error


def emit_features(writer):
    """Register every top-level lookup under rlig only (decision D25).

    Args:
        writer: FeaWriter.
    """
    try:
        for feature_tag in constants.FEATURE_TAGS:
            writer.line(f"feature {feature_tag} {{")
            for lookup_name in constants.TOP_LEVEL_LOOKUPS:
                writer.line(f"{INDENT}lookup {lookup_name};")
            writer.line(f"}} {feature_tag};")
    except Exception as error:
        raise RuntimeError(f"emit_features failed: {error}") from error


def generate_fea(max_digits, boundary_mode=constants.BOUNDARY_LOOSE):
    """Return (feature-file text, FeaWriter) for the whole calculator.

    Args:
        max_digits: N, maximum digits per operand.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        if boundary_mode not in constants.BOUNDARY_MODES:
            raise ValueError(f"unknown boundary mode {boundary_mode!r}")
        writer = FeaWriter()
        for script_tag, language_tag in constants.LANGUAGE_SYSTEMS:
            writer.line(f"languagesystem {script_tag} {language_tag};")
        emit_classes(writer, max_digits, boundary_mode)
        emit_nested_lookups(writer)
        emit_glue(writer)
        emit_tag(writer, max_digits)
        emit_confirm(writer, max_digits, boundary_mode)
        emit_pad(writer, max_digits)
        emit_copy_a(writer, max_digits)
        emit_copy_b(writer, max_digits)
        emit_local(writer)
        emit_ripple(writer)
        emit_remainder(writer)
        emit_zeros(writer)
        emit_seal(writer)
        emit_reveal(writer, max_digits)
        emit_closure(writer, [spec.name for spec in inventory.build_inventory(max_digits)])
        emit_features(writer)
        return writer.text(), writer
    except Exception as error:
        raise RuntimeError(f"generate_fea(N={max_digits}) failed: {error}") from error
