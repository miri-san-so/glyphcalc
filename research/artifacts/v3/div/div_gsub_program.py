"""Generate the GlyphCalc GSUB program (OpenType feature-file text), v2 (decision D36) with the
multi-digit multiplication grid (decision D43, research/v2-multiply.md).

Engine: + and - use fixed result rods read at constant distances (research/05 §4.1: B is hidden
from FETCH_A through the GDEF ligature class, so no padding and no position tags are needed and
the width W costs no glyphs); x and / keep the padded fixed frame of research/06 (decision D19).
Syntax (no spaces inside an expression):

    A+B=  A-B=  A\u2212B=        A, B: 1..W digits      result inserted after '=' (may be negative)
    A*B=  A\u00d7B=              A: 1..N digits, B: 1..N digits (soroban grid, all Type 8)
    A/d=  A\u00f7d=              quotient, then 'r' + remainder when it is not 0; 'E' when d = 0

Pipeline (top-level lookups, executed in this order, each one pass over the line). All of them
are registered under the rlig feature only (decision D25).

    0 GLUE       Type 6, L->R  identity match on every adjacent pair of covered glyphs, so HarfBuzz
                               marks them unsafe-to-break and Chrome reshapes the whole expression
                               while the user types (decision D26)
    1 TAG        Type 8, R->L  guard '=' followed by a digit, by '=', or by spaces (any number) and a digit;
                               tag '=', the right operand, the operator and the A digits (x and /:
                               with their position from the right; + and -: no position)
    2 CONFIRM    Type 6, L->R  check the left boundary of A (loose or strict, see below); revert
                               malformed chains to the raw glyphs (the revert cascades through the
                               whole expression); record the operator in the B digits and in '='
    3 PAD        Type 2        x, /: left-pad A to exactly N digits with zero-width zeros; /: insert
                               N result slots; x: insert a row of N+1 cells after every B digit
                               and the top rod + 2N product rods after '='; + and -: insert the top
                               rod and W rods
    4 COPY_A     Type 6, L->R  /: every slot reads its A digit from a fixed backtrack distance
    5 FETCH_B    Type 8, R->L  + and -: rod k reads b_k at distance W+2 (W+1 glyphs between);
                               once B is exhausted every rod to the left is too; the top rod
                               reading a B digit means B is too long (overflow)
    6 FETCH_A    Type 8, R->L  + and -, IgnoreLigatures (B hidden): rod k reads a_k at distance W+3
                               and forms the column sum / difference; exhaustion as in FETCH_B
   7a MUL_FILL_A0 Type 8, view x: the cells of row 0 (next to '=') read a_{k'} at view distance N+2
                               (view = IgnoreLigatures IgnoreMarks: B digits and the other rows
                               are hidden)
   7b MUL_FILL_A  Type 8, R->L x: every other row reads a_{k'} from the row to its right (distance N+2)
   7c MUL_CSA     Type 8, R->L x: carry-save accumulation, least significant row first; a cell
                               reads low (distance N+1) and high (distance N+2) of the previous row
   7d MUL_CARRY   Type 8, R->L x: carry ripple along the top row
   7e MUL_READ    Type 8, view x: product rod c reads column c at view distance 2N+2 (row tails for
                               the low columns, the top row for the others); the top rod reads a
                               cell only when B has more than N digits (overflow)
    7 LOCAL      Type 6, L->R  - : sign of the result (first non-zero column decides)
                               / : remainder transducer, one quotient digit per slot
    8 RIPPLE     Type 8, R->L  + carry, - borrow (one right-to-left pass each, merged)
    9 REMAINDER  Type 6 + 2    / : append 'r' and the remainder digit when it is not 0
   10 ZEROS      Type 6, L->R  blank leading result zeros; put '-' in front of a negative result;
                               normalise every result state to a hidden final glyph h{v}; an
                               overflowed + / - expression becomes all 'dead' (never sealed)
   11 SEAL       Type 6        last forward pass: '=' of a finished expression becomes eqDone, every
                               hidden result glyph after it is sealed, and the LAST one becomes
                               visible (so the end is only marked if the whole result was sealed)
   12 REVEAL     Type 8, R->L  a sealed glyph whose right neighbour is visible becomes visible
   13 CLOSURE    Type 3        zero -> alternates [zero, every other glyph]; rlig selects alternate
                               0, so it is a no-op when shaping. It exists for subsetters:
                               hb-subset's GSUB closure is bounded in depth and otherwise drops
                               ~400 deep pipeline glyphs, which silently loses long results

Abort safety (decision D33): every computed glyph is empty and zero-width until SEAL. HarfBuzz
stops forward lookups after a budget abort but still runs Type 8 lookups, so REVEAL still runs;
it only uncovers glyphs to the left of a visible END glyph, which only SEAL (the last forward
pass) writes, and only after it has sealed that expression's whole result from its '='. SEAL can
only have started if every earlier forward pass finished, and if it is cut off in the middle of
an expression that expression has no END. An aborted expression therefore shows no result, never
a wrong one ("fail-closed"); CoreText's growth cap (D29) skips SEAL as well and fails the same way.

Left boundary of A (RT1-1, RT1-2):
    loose   A is invalid after any covered glyph except a space; a space counts as a boundary
            unless a digit precedes it (`1 000+1=` is not an expression). Start of run is valid.
    strict  A is valid only after a space (not preceded by a digit) or an '=' sentinel in the
            same run (`=129+871=`). Start of run is invalid, so a run split inside A can only
            make the result disappear.

Layout safety (D19): each operator has its own slot glyph, and the wildcards of every long read
only match glyphs that can occur inside a validated expression of that operator, so a read can
never cross into a neighbouring expression or pick up another operator's state. For + and - this
is what makes the top-rod overflow test sound: when an operand is shorter than W, the operator
glyph lies inside the read window and is not in the FETCH_B wildcard class.
"""

import bead_glyphs
import constants
import div_constants
import div_glyph_inventory as inventory

DIGITS = inventory.DIGIT_VALUES
NONZERO = inventory.NONZERO_DIGITS
SLOT = inventory.GLYPH_SLOT
PAD_A = inventory.GLYPH_PAD_A
BLANK = inventory.GLYPH_BLANK
STOP = inventory.GLYPH_STOP
OVERFLOW = inventory.GLYPH_OVERFLOW
ADD = constants.OPERATOR_ADD
SUB = constants.OPERATOR_SUB
ADDSUB = (ADD, SUB)
MUL = constants.OPERATOR_MUL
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


def fetched_b_family(operator_key):
    """Return the FETCH_B output glyphs of one operator: b0..b9 then 'B exhausted'.

    Args:
        operator_key: OPERATOR_ADD or OPERATOR_SUB.
    """
    try:
        prefix = inventory.FETCHED_B_PREFIX[operator_key]
        return inventory.family(prefix) + [prefix + inventory.EXHAUSTED_SUFFIX]
    except Exception as error:
        raise RuntimeError(f"fetched_b_family({operator_key}) failed: {error}") from error


def column_value(operator_key, a_value, b_value):
    """Return the column state glyph of + (sum s{a+b}) or - (difference sd{a-b}).

    Args:
        operator_key: OPERATOR_ADD or OPERATOR_SUB.
        a_value: digit of A in this column (0 when A is exhausted).
        b_value: digit of B in this column (0 when B is exhausted).
    """
    try:
        if operator_key == ADD:
            return f"s{a_value + b_value}"
        return inventory.difference_glyph(a_value - b_value)
    except Exception as error:
        raise RuntimeError(f"column_value failed: {error}") from error


def a_exhausted_glyph(operator_key, b_value):
    """Return the FETCH_A state for a rod whose A digit is exhausted (keeps the B digit).

    Args:
        operator_key: OPERATOR_ADD or OPERATOR_SUB.
        b_value: digit of B in this column (0 when B is exhausted).
    """
    try:
        return f"{inventory.A_EXHAUSTED_PREFIX[operator_key]}{b_value}"
    except Exception as error:
        raise RuntimeError(f"a_exhausted_glyph failed: {error}") from error


def sum_states():
    """Return (glyph names, column sums) of every + column state RIPPLE reads (s{t}, sx{b})."""
    try:
        names = [f"s{total}" for total in range(inventory.MAX_ADD_SUM + 1)]
        values = list(range(inventory.MAX_ADD_SUM + 1))
        names += [a_exhausted_glyph(ADD, value) for value in DIGITS]
        values += list(DIGITS)
        return names, values
    except Exception as error:
        raise RuntimeError(f"sum_states failed: {error}") from error


def difference_states():
    """Return (glyph names, column differences) of every - column state LOCAL reads (sd, dx)."""
    try:
        names = [inventory.difference_glyph(value) for value in inventory.signed_range()]
        values = list(inventory.signed_range())
        names += [a_exhausted_glyph(SUB, value) for value in DIGITS]
        values += [-value for value in DIGITS]
        return names, values
    except Exception as error:
        raise RuntimeError(f"difference_states failed: {error}") from error


def emit_classes(writer, max_digits, boundary_mode, div_digits):
    """Emit every named glyph class used by the lookups.

    Args:
        writer: FeaWriter.
        max_digits: N (x and / operand width; + and - have no per-width classes).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        div_digits: K, maximum digits of the divisor (v3 division grid).
    """
    try:
        add_ops = operator_raw_glyphs(constants.OPERATOR_ADD)
        sub_ops = operator_raw_glyphs(constants.OPERATOR_SUB)
        mul_ops = operator_raw_glyphs(constants.OPERATOR_MUL)
        div_ops = operator_raw_glyphs(constants.OPERATOR_DIV)
        all_ops = list(constants.ALL_OPERATOR_GLYPHS)
        writer.define_class("RAW_DIGIT", constants.DIGIT_NAMES)
        emit_mul_classes(writer)
        emit_div_classes(writer, max_digits, div_digits)

        # Operand tags. A of x and / carries its position (it is padded to N); A of + and - (aP)
        # and B of + and - (bT) carry none (D36).
        for position in range(1, max_digits + 1):
            writer.define_class(f"AT_{position}", inventory.positioned("aT", position))
        writer.define_class("ALL_AT", inventory.all_positioned("aT", max_digits))
        writer.define_class("AF_ALL", inventory.all_positioned("aF", max_digits))
        for prefix in ("aO", "aP", "aV", "bT", "baV", "bsV"):
            writer.define_class(prefix.upper(), inventory.family(prefix))
        writer.define_class("A_TAGS", ["@ALL_AT", "@AP"])
        writer.define_class("A_VALID", ["@AV", "@AF_ALL"])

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
        writer.define_class("EQD", [div_constants.GLYPH_EQ_DIV_ZERO, div_constants.GLYPH_EQ_DIV])

        # Guard and boundary classes.
        writer.define_class("GLUE_ALL", covered_glyphs())
        writer.define_class("FW_DIGIT", constants.FULLWIDTH_DIGIT_NAMES)
        writer.define_class("DIGIT_LIKE", ["@RAW_DIGIT", "@FW_DIGIT", "@ALL_AT", "@AP", "@AO", "@BT", "@DT_ALL"])
        # '=' + spaces + one of these stays untouched; an A tag there (the start of another valid
        # expression, e.g. "1+1= 2+2=") lets the '=' compute.
        writer.define_class("GUARD_AFTER_SPACES", ["@RAW_DIGIT", "@FW_DIGIT", "@AO", "@BT", "@DT_ALL"])
        writer.define_class("SIGN_POINT", list(constants.SIGN_POINT_GLYPHS))
        writer.define_class("DIGIT_ANY", ["@DIGIT_LIKE", "@AV", "@AF_ALL", "@BAV", "@BSV", "@DV", "@BX_ALL",
                                          "@DF_ALL", "@DFZ", div_constants.GLYPH_B_ZERO_SO_FAR])
        writer.define_class("EQUAL_ANY", [constants.GLYPH_EQUAL, inventory.GLYPH_EQ_TAG_ADDSUB,
                                          inventory.GLYPH_EQ_TAG_DIV])
        writer.define_class("BAD_PREDECESSOR", bad_predecessors(boundary_mode) + [
            "@OPV_ALL", inventory.GLYPH_EQ_ADD, inventory.GLYPH_EQ_SUB, constants.GLYPH_EQ_MUL, "@EQD",
        ])

        # + and - rods (D36): FETCH_B outputs, FETCH_A column states.
        for operator_key in ADDSUB:
            tag = operator_key.upper()
            writer.define_class(f"FB_{tag}", fetched_b_family(operator_key))
            writer.define_class(f"FB_{tag}_EXHAUSTED", [fetched_b_family(operator_key)[-1]])
            writer.define_class(f"AX_{tag}", [a_exhausted_glyph(operator_key, value) for value in DIGITS]
                               + [inventory.BOTH_EXHAUSTED[operator_key]])
        writer.define_class("S_READ", [f"s{total}" for total in range(inventory.MAX_ADD_SUM + 1)])
        writer.define_class("SD_READ", [inventory.difference_glyph(value) for value in inventory.signed_range()])

        # Back-end state classes.
        writer.define_class("S_ALL", sum_states()[0])
        writer.define_class("SD_ALL", difference_states()[0])
        for sign in inventory.SIGNS:
            writer.define_class(f"SG_{sign}", [
                inventory.signed_difference_glyph(value, sign) for value in inventory.signed_range()
            ])

        # Result classes.
        writer.define_class("RA_ANY", [f"ra{value}_{carry}" for value in DIGITS for carry in range(2)])
        writer.define_class("RA_CARRY1", [f"ra{value}_1" for value in DIGITS])
        writer.define_class("RA_ZERO", ["ra0_0", "ra0_1"])
        writer.define_class("RSN_ANY", [f"{prefix}{value}_{borrow}" for prefix in ("rs", "rn")
                                        for value in DIGITS for borrow in range(2)])
        writer.define_class("RSN_BORROW1", [f"{prefix}{value}_1" for prefix in ("rs", "rn") for value in DIGITS])
        writer.define_class("RSN_ZERO", ["rs0_0", "rs0_1", "rn0_0", "rn0_1"])
        writer.define_class("RN_NONZERO", [f"rn{value}_{borrow}" for value in NONZERO for borrow in range(2)])

        # Overflowed + / - expressions: every rod state ZEROS may meet after the top rod.
        writer.define_class("OVERFLOW_ANY", [OVERFLOW[ADD], OVERFLOW[SUB], constants.GLYPH_OVERFLOW_MUL])
        signed_all = [inventory.signed_difference_glyph(value, sign) for sign in inventory.SIGNS
                      for value in inventory.signed_range()]
        writer.define_class("ADDSUB_STATES", ["@RA_ANY", "@RSN_ANY", "@S_ALL", "@SD_ALL",
                                              inventory.GLYPH_SIGN_UNDECIDED] + signed_all
                            + list(inventory.BOTH_EXHAUSTED.values()) + ["@XR_ALL"])

        # Back end: hidden final glyphs, sealed '=', sealed and visible result (D36 chain).
        sealable = list(inventory.HIDDEN_TO_VISIBLE)
        writer.define_class("EQ_SEALABLE", [inventory.GLYPH_EQ_ADD, inventory.GLYPH_EQ_SUB, constants.GLYPH_EQ_MUL, "@EQD"])
        writer.define_class("HIDDEN_FINAL", list(inventory.HIDDEN_TO_VISIBLE))
        writer.define_class("VISIBLE_FINAL", [visible for visible, _raw, _text in inventory.HIDDEN_TO_VISIBLE.values()])
        writer.define_class("SEALABLE", sealable)
        writer.define_class("SEALED_OF_SEALABLE", list(inventory.HIDDEN_TO_SEALED.values()))
        writer.define_class("END_OF_SEALABLE", [visible for visible, _raw, _text in inventory.HIDDEN_TO_VISIBLE.values()])
        writer.define_class("SEAL_LEFT", [inventory.GLYPH_EQ_DONE, "@SEALED_OF_SEALABLE"])
        writer.define_class("SEALED_DIGIT", list(inventory.HIDDEN_TO_SEALED.values()))

        # Wildcards for the long fixed-distance reads of + and - (D36). Each one lists only glyphs
        # that can sit between a rod and its digit inside a validated expression of that
        # operator (layout safety, D19), plus a few harmless neighbours so that every class is one
        # contiguous glyph-ID range (glyph_inventory layout block). FETCH_B is Type 8, so its
        # backtrack sees rods that this pass has not reached yet (slot / stop glyphs).
        writer.define_class("WILD_FETCH_B_ADD", ["@BAV", SLOT[ADD], STOP[ADD], "@FB_ADD", OVERFLOW[ADD],
                                                 inventory.GLYPH_EQ_ADD])
        writer.define_class("WILD_FETCH_B_SUB", [inventory.GLYPH_EQ_SUB, OVERFLOW[SUB], "@FB_SUB", STOP[SUB],
                                                 SLOT[SUB], "@BSV"])
        writer.define_class("WILD_FETCH_A_ADD", [STOP[ADD], "@FB_ADD", OVERFLOW[ADD], inventory.GLYPH_EQ_ADD,
                                                 "@OPV_ADD", PAD_A, "@AV"])
        writer.define_class("WILD_FETCH_A_SUB", ["@AV", "@OPV_SUB", inventory.GLYPH_EQ_SUB, OVERFLOW[SUB],
                                                 "@FB_SUB", STOP[SUB]])
    except Exception as error:
        raise RuntimeError(f"emit_classes failed: {error}") from error


def emit_tag(writer, max_digits, div_digits):
    """Emit TAG (Type 8, right to left). First matching rule wins at each glyph.

    Lookahead in a Type 8 pass sees glyphs already rewritten by this pass, so the position tag
    of each A digit of x and / is the tag of its right neighbour plus one. The digits of + and -
    get position-free tags (aP, bT): their width W costs no glyphs (D36). The '=' guard must therefore list
    every tagged digit form too (bug found in research/06: ``8/2=9/3=``).

    '=' directly followed by a digit or '=' is always guarded. '=' followed by spaces (any number, via the spG chain, D40) is
    guarded when the next glyph is a digit that is NOT an A tag: an A tag there means a valid
    expression starts after the spaces ("1+1= 2+2=" computes both), and such an A is always
    confirmed later (its left neighbour is a space, a valid boundary in both modes, and the
    glyph before the spaces is '=', not a digit). "2+2= 5" stays untouched.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K (v3 division: B of / carries its position 1..K).
    """
    try:
        writer.begin_lookup(constants.LOOKUP_TAG)
        writer.rule(f"rsub {constants.GLYPH_EQUAL}' @DIGIT_LIKE by {constants.GLYPH_EQUAL}")
        writer.rule(f"rsub {constants.GLYPH_EQUAL}' @EQUAL_ANY by {constants.GLYPH_EQUAL}")
        # A signed or decimal number after '=' is a written answer (D42): '=' stays untouched,
        # directly or across spaces. A signed number never starts a valid expression (a sign is a
        # bad predecessor of A), so even an A tag after the sign guards.
        writer.rule(f"rsub {constants.GLYPH_EQUAL}' @SIGN_POINT @DIGIT_LIKE by {constants.GLYPH_EQUAL}")
        writer.rule(f"rsub {constants.GLYPH_SPACE}' @SIGN_POINT @DIGIT_LIKE by {constants.GLYPH_SPACE_BEFORE_DIGIT}")
        # Space runs of any length (D40): every space with a guard digit to its right across spaces
        # becomes spG, so '=' only has to look at the glyph next to it.
        writer.rule(f"rsub {constants.GLYPH_SPACE}' @GUARD_AFTER_SPACES by {constants.GLYPH_SPACE_BEFORE_DIGIT}")
        writer.rule(f"rsub {constants.GLYPH_SPACE}' {constants.GLYPH_SPACE_BEFORE_DIGIT} "
                    f"by {constants.GLYPH_SPACE_BEFORE_DIGIT}")
        writer.rule(f"rsub {constants.GLYPH_EQUAL}' {constants.GLYPH_SPACE_BEFORE_DIGIT} by {constants.GLYPH_EQUAL}")
        # v3 division: '=' of A / B with 1..K digits of B (the operator is K+1 glyphs back at most).
        for b_length in range(1, div_digits + 1):
            b_digits = repeat_class("RAW_DIGIT", b_length)
            writer.rule(f"rsub @RAW_DIGIT @OP_RAW_DIV {b_digits} {constants.GLYPH_EQUAL}' by {inventory.GLYPH_EQ_TAG_DIV}")
        writer.rule(f"rsub @RAW_DIGIT {constants.GLYPH_EQUAL}' by {inventory.GLYPH_EQ_TAG_ADDSUB}")
        writer.rule(f"rsub @RAW_DIGIT' {inventory.GLYPH_EQ_TAG_DIV} by @DT_1")
        for position in range(1, div_digits):
            writer.rule(f"rsub @RAW_DIGIT' @DT_{position} by @DT_{position + 1}")
        writer.rule(f"rsub @RAW_DIGIT' {glyph_list([inventory.GLYPH_EQ_TAG_ADDSUB, '@BT'])} by @BT")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_ADDSUB' @BT by @OPT_ADDSUB")
        # x takes B of any length, position-free like + and - (the grid's top rod catches |B| > N).
        writer.rule("rsub @RAW_DIGIT @OP_RAW_MUL' @BT by @OPT_MUL")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_DIV' @DT_ALL by @OPT_DIV")
        # + and -: A digits carry no position (D36); a too-long operand is caught by the top rod.
        writer.rule("rsub @RAW_DIGIT' [@OPT_ADDSUB @AP] by @AP")
        writer.rule("rsub @RAW_DIGIT' @OPT_MULDIV by @AT_1")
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
        # @A_TAGS = position tags of x and / (N rounds of 10), then aP of + and - (one round).
        raw_per_tag = glyph_list(inventory.repeated_family("", max_digits + 1))
        valid_per_tag = glyph_list(inventory.repeated_family("aV", max_digits + 1))
        first_per_tag = glyph_list(["@AF_ALL", "@AV"])
        raw_digits = glyph_list(constants.DIGIT_NAMES)
        writer.begin_lookup(constants.LOOKUP_CONFIRM)
        writer.rule(f"sub @AO' by {raw_digits}")
        writer.rule(f"sub @BAD_PREDECESSOR @A_TAGS' by {raw_per_tag}")
        # Space runs of any length (D40): a space after a digit (or after such a space) becomes spD,
        # so an A tag only has to look at the glyph next to it. TAG's spG goes back to a space.
        space_raw = glyph_list([constants.GLYPH_SPACE, constants.GLYPH_SPACE_BEFORE_DIGIT])
        writer.rule(f"sub @DIGIT_ANY {space_raw}' by {constants.GLYPH_SPACE_AFTER_DIGIT}")
        writer.rule(f"sub {constants.GLYPH_SPACE_AFTER_DIGIT} {space_raw}' by {constants.GLYPH_SPACE_AFTER_DIGIT}")
        writer.rule(f"sub {constants.GLYPH_SPACE_BEFORE_DIGIT}' by {constants.GLYPH_SPACE}")
        writer.rule(f"sub {constants.GLYPH_SPACE_AFTER_DIGIT} @A_TAGS' by {raw_per_tag}")
        writer.rule(f"sub @A_VALID @A_TAGS' by {valid_per_tag}")
        if boundary_mode == constants.BOUNDARY_STRICT:
            sentinels = glyph_list([constants.GLYPH_SPACE, constants.GLYPH_EQUAL])
            writer.rule(f"sub {sentinels} @A_TAGS' by {first_per_tag}")
            writer.rule(f"sub @A_TAGS' by {raw_per_tag}")
        else:
            writer.rule(f"sub @A_TAGS' by {first_per_tag}")
        writer.rule("sub @RAW_DIGIT @OPT_ALL' by @OP_RAW_ALL")
        writer.rule("sub @OPT_ALL' by @OPV_ALL")
        writer.rule("sub [@OPV_ADD @BAV] @BT' by @BAV")
        writer.rule("sub [@OPV_SUB @BSV] @BT' by @BSV")
        # x: every B digit becomes the head of a grid row; its kind says where the row is
        # (T next to the operator, L next to '=', U both, M in between).
        writer.rule(f"sub @OPV_MUL @BT' {inventory.GLYPH_EQ_TAG_ADDSUB} by @BX_{constants.MUL_ROW_SINGLE}")
        writer.rule(f"sub @OPV_MUL @BT' by @BX_{constants.MUL_ROW_TOP}")
        writer.rule(f"sub @BX_ALL @BT' {inventory.GLYPH_EQ_TAG_ADDSUB} by @BX_{constants.MUL_ROW_LOW}")
        writer.rule(f"sub @BX_ALL @BT' by @BX_{constants.MUL_ROW_MIDDLE}")
        writer.rule(f"sub @BT' by {raw_digits}")
        # v3 division: the first B digit keeps its position (PAD pads B to K); a zero chain from
        # the left tells '=' whether B is 0.
        writer.rule("sub @OPV_DIV @DT_ZERO' by @DFZ")
        writer.rule("sub @OPV_DIV @DT_ALL' by @DF_ALL")
        zero_left = glyph_list(["@DFZ", div_constants.GLYPH_B_ZERO_SO_FAR])
        writer.rule(f"sub {zero_left} @DT_ZERO' by {div_constants.GLYPH_B_ZERO_SO_FAR}")
        confirmed_left = glyph_list(["@DFZ", div_constants.GLYPH_B_ZERO_SO_FAR, "@DF_ALL", "@DV"])
        writer.rule(f"sub {confirmed_left} @DT_ALL' by @DV_PER_TAG")
        writer.rule(f"sub @DT_ALL' by @RAW_PER_B_TAG")
        writer.rule(f"sub @BAV {inventory.GLYPH_EQ_TAG_ADDSUB}' by {inventory.GLYPH_EQ_ADD}")
        writer.rule(f"sub @BSV {inventory.GLYPH_EQ_TAG_ADDSUB}' by {inventory.GLYPH_EQ_SUB}")
        writer.rule(f"sub @BX_ALL {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQ_MUL}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQUAL}")
        writer.rule(f"sub {zero_left} {inventory.GLYPH_EQ_TAG_DIV}' by {div_constants.GLYPH_EQ_DIV_ZERO}")
        writer.rule(f"sub {glyph_list(['@DF_ALL', '@DV'])} {inventory.GLYPH_EQ_TAG_DIV}' by {div_constants.GLYPH_EQ_DIV}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_DIV}' by {constants.GLYPH_EQUAL}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_confirm failed: {error}") from error


def emit_pad(writer, max_digits, addsub_digits, div_digits):
    """Emit PAD (Type 2): x and / pad A to exactly N digits; / gets N typed result slots; every B
    digit of x gets its grid row of N+1 cells (b baked in) and '=' of x the top rod + 2N product
    rods; + and - get their top rod and W rods (no operand padding, D36).

    Grid row after B digit b_j (cells k' = N .. 0, left to right):
        L (j = 0, |B| >= 2)   xfR_0_b  xbLb{b} x (N-1)  xbLt{b}     top cell: a_N = 0, already filled
        M (0 < j < |B|-1)     xbMb{b} x N  xbMt{b}
        T (j = |B|-1 >= 1)    xbT{b} x (N+1)
        U (|B| = 1)           xfP_0_b  xbU{b} x N

    Args:
        writer: FeaWriter.
        max_digits: N (x and /).
        addsub_digits: W (+ and -).
        div_digits: K (v3 division: B is padded to K; the operator gets N slots).
    """
    try:
        writer.begin_lookup(constants.LOOKUP_PAD)
        for position in range(1, max_digits + 1):
            padding_a = " ".join([PAD_A] * (max_digits - position))
            for value in DIGITS:
                writer.rule(f"sub aF{value}_{position} by {padding_a} aV{value}".replace("  ", " "))
        add_slots = " ".join([STOP[ADD]] + [SLOT[ADD]] * addsub_digits)
        sub_slots = " ".join([STOP[SUB]] + [SLOT[SUB]] * addsub_digits)
        writer.rule(f"sub {inventory.GLYPH_EQ_ADD} by {inventory.GLYPH_EQ_ADD} {add_slots}")
        writer.rule(f"sub {inventory.GLYPH_EQ_SUB} by {inventory.GLYPH_EQ_SUB} {sub_slots}")
        for value in DIGITS:
            for row_kind, row_cells in mul_grid_rows(max_digits, value).items():
                head = inventory.b_confirmed(row_kind, value)
                writer.rule(f"sub {head} by {head} {' '.join(row_cells)}")
        product_rods = " ".join([constants.GLYPH_TOP_ROD_MUL] + [constants.GLYPH_ROD_MUL] * (2 * max_digits))
        writer.rule(f"sub {constants.GLYPH_EQ_MUL} by {constants.GLYPH_EQ_MUL} {product_rods}")
        emit_div_pad_rules(writer, max_digits, div_digits)
        writer.rule(f"sub {div_constants.GLYPH_EQ_DIV_ZERO} by {div_constants.GLYPH_EQ_DIV_ZERO} {inventory.HIDDEN_ERROR}")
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
    except Exception as error:
        raise RuntimeError(f"emit_nested_lookups failed: {error}") from error


def emit_copy_a(writer, max_digits):
    """Emit COPY_A: every / slot reads its A digit from a constant backtrack distance.

    Distance (slot to A digit): / N+3. (+ and - use FETCH_B / FETCH_A since D36; x uses the grid.)

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        wildcard_counts = {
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


def emit_fetch_b(writer, addsub_digits):
    """Emit FETCH_B (Type 8, right to left): every + / - rod reads its B digit (D36).

    The rods are ``= stop r_W ... r_1``; rod r_k is W+1-k glyphs after '=' and b_k is k glyphs
    before it, so b_k is always W+2 glyphs back (W+1 wildcards between), whatever |A| and |B|.
    Once a rod finds no B digit (it read the operator), B is exhausted, and every rod to its
    left is told so by its processed right neighbour: it never reads further left, so no read
    leaves its own expression. The top rod (column W+1) only reads a B digit when B has more than
    W digits: overflow. When B is shorter, the operator lies inside its window and is not in the
    wildcard class, so the overflow rule cannot match a digit of an earlier expression.

    Args:
        writer: FeaWriter.
        addsub_digits: W.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_FETCH_B)
        for operator_key in ADDSUB:
            tag = operator_key.upper()
            confirmed_b = "baV" if operator_key == ADD else "bsV"
            wildcards = repeat_class(f"WILD_FETCH_B_{tag}", addsub_digits + 1)
            exhausted = fetched_b_family(operator_key)[-1]
            writer.rule(f"rsub {SLOT[operator_key]}' @FB_{tag}_EXHAUSTED by {exhausted}")
            for value in DIGITS:
                writer.rule(f"rsub {confirmed_b}{value} {wildcards} {SLOT[operator_key]}' "
                            f"by {fetched_b_family(operator_key)[value]}")
            writer.rule(f"rsub {SLOT[operator_key]}' by {exhausted}")
            writer.rule(f"rsub @{confirmed_b.upper()} {wildcards} {STOP[operator_key]}' by {OVERFLOW[operator_key]}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fetch_b failed: {error}") from error


def emit_fetch_a(writer, addsub_digits):
    """Emit FETCH_A (Type 8, IgnoreLigatures): every + / - rod reads its A digit (D36).

    The confirmed B digits are GDEF ligatures, so this lookup does not see them: between a_k and
    rod r_k it sees a_{k-1}..a_1, the operator, '=' and the rods r_W+1..r_k+1, i.e. W+2 glyphs, so
    a_k is always W+3 back. The rod becomes the column sum s{a+b} (+) or difference sd{a-b} (-).
    A-exhaustion propagates leftwards exactly as in FETCH_B (the glyph just left of A, in this
    view, is never a confirmed A digit: TAG runs are maximal and B digits always precede '=').
    The top rod reads a digit only when A has more than W digits: overflow. A rod above both
    operands becomes sxx / dxx (D38), which RIPPLE blanks without a nested call.

    Args:
        writer: FeaWriter.
        addsub_digits: W.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_FETCH_A)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        for operator_key in ADDSUB:
            tag = operator_key.upper()
            wildcards = repeat_class(f"WILD_FETCH_A_{tag}", addsub_digits + 2)
            b_values = list(DIGITS) + [0]
            exhausted_outputs = glyph_list([a_exhausted_glyph(operator_key, value) for value in DIGITS]
                                           + [inventory.BOTH_EXHAUSTED[operator_key]])
            writer.rule(f"rsub @FB_{tag}' @AX_{tag} by {exhausted_outputs}")
            for a_value in DIGITS:
                outputs = glyph_list([column_value(operator_key, a_value, b_value) for b_value in b_values])
                writer.rule(f"rsub aV{a_value} {wildcards} @FB_{tag}' by {outputs}")
            writer.rule(f"rsub @FB_{tag}' by {exhausted_outputs}")
            read_class = "@S_READ" if operator_key == ADD else "@SD_READ"
            writer.rule(f"rsub @AV {wildcards} {STOP[operator_key]}' {read_class} by {OVERFLOW[operator_key]}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fetch_a failed: {error}") from error


def emit_local(writer):
    """Emit LOCAL (Type 6, left to right): sign for -, division.

    Args:
        writer: FeaWriter.
    """
    try:
        signed = list(inventory.signed_range())
        _names, state_values = difference_states()
        from_undecided = []
        for value in state_values:
            if value == 0:
                from_undecided.append(inventory.GLYPH_SIGN_UNDECIDED)
            else:
                sign = inventory.SIGN_POSITIVE if value > 0 else inventory.SIGN_NEGATIVE
                from_undecided.append(inventory.signed_difference_glyph(value, sign))
        # A column above both operands (dxx) is equal so far: it stays as it is (no nested call,
        # D38) and counts as undecided for the column to its right.
        undecided_left = glyph_list([STOP[SUB], inventory.BOTH_EXHAUSTED[SUB], inventory.GLYPH_SIGN_UNDECIDED])
        writer.begin_lookup(constants.LOOKUP_LOCAL)
        writer.rule(f"sub {undecided_left} @SD_ALL' by {glyph_list(from_undecided)}")
        for sign in inventory.SIGNS:
            outputs = [inventory.signed_difference_glyph(value, sign) for value in state_values]
            writer.rule(f"sub @SG_{sign} @SD_ALL' by {glyph_list(outputs)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_local failed: {error}") from error


def emit_ripple(writer):
    """Emit RIPPLE (Type 8, right to left): carry for +, borrow for -.

    Type 8 lookahead sees the already rewritten right neighbour, i.e. the carry/borrow out of the
    column to the right.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_RIPPLE)
        # Addition: s{t} + carry-in -> ra{digit}_{carry out}.
        _names, totals = sum_states()
        with_carry = [f"ra{(total + 1) % 10}_{(total + 1) // 10}" for total in totals]
        without_carry = [f"ra{total % 10}_{total // 10}" for total in totals]
        writer.rule(f"rsub @S_ALL' @RA_CARRY1 by {glyph_list(with_carry)}")
        writer.rule(f"rsub @S_ALL' by {glyph_list(without_carry)}")
        # Rods above both operands (and the top rod) become the leading blank right here unless a
        # carry arrives (D38): a Type 8 rewrite is no nested call, so a leading blank costs no
        # HarfBuzz 2.x ops, and ZEROS / SEAL never touch it.
        for top_glyph in (STOP[ADD], inventory.BOTH_EXHAUSTED[ADD]):
            writer.rule(f"rsub {top_glyph}' @RA_CARRY1 by ra1_0")
            writer.rule(f"rsub {top_glyph}' by {BLANK}")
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
        writer.rule(f"rsub {STOP[SUB]}' by {BLANK}")
        writer.rule(f"rsub {inventory.BOTH_EXHAUSTED[SUB]}' by {BLANK}")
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
        # A too-long + / - operand (D36): the top rod and every rod after it become 'dead', which
        # SEAL never seals, so the expression shows no result (as v1's revert did).
        writer.rule(f"sub @OVERFLOW_ANY' by {inventory.GLYPH_DEAD}")
        writer.rule(f"sub {inventory.GLYPH_DEAD} @ADDSUB_STATES' by {inventory.GLYPH_DEAD}")
        writer.rule(f"sub {glyph_list([inventory.GLYPH_EQ_ADD, BLANK])} @RA_ZERO' @RA_ANY by {BLANK}")
        sub_left = glyph_list([inventory.GLYPH_EQ_SUB, BLANK])
        writer.rule(f"sub {sub_left} @RSN_ZERO' @RN_NONZERO by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {sub_left} @RSN_ZERO' @RSN_ANY by {BLANK}")
        # The most significant digit column is nonzero: the minus goes on the blank rod before it
        # (there always is one: the top rod, column W+1, never holds a digit).
        writer.rule(f"sub {BLANK}' @RN_NONZERO by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {glyph_list([constants.GLYPH_EQ_MUL, BLANK])} {inventory.rod_digit(0)}' @XR_ALL by {BLANK}")
        emit_div_zero_rules(writer)
        add_targets = [hidden_digit(value) for value in DIGITS for _carry in range(2)]
        writer.rule(f"sub @RA_ANY' by {glyph_list(add_targets)}")
        sub_targets = [hidden_digit(value) for _prefix in ("rs", "rn") for value in DIGITS for _borrow in range(2)]
        writer.rule(f"sub @RSN_ANY' by {glyph_list(sub_targets)}")
        writer.rule(f"sub @XR_ALL' by {glyph_list([hidden_digit(value) for value in DIGITS])}")
        writer.rule(f"sub @QR_ALL' by {glyph_list([hidden_digit(value) for value in DIGITS])}")
        remainder_targets = [hidden_digit(value) for value in DIGITS for _flag in (0, 1)]
        writer.rule(f"sub @RR_ALL' by {glyph_list(remainder_targets)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_zeros failed: {error}") from error


# ---------------------------------------------------------------------------
# v2 multiplication: the LSB-first soroban grid (research/v2-multiply.md)
# ---------------------------------------------------------------------------
def mul_b_digits():
    """Return every confirmed B digit of x (row heads; GDEF LIGATURE so both grid views skip them)."""
    try:
        return [inventory.b_confirmed(row_kind, value) for row_kind in constants.MUL_ROW_KINDS for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"mul_b_digits failed: {error}") from error


def mul_mark_cells():
    """Return the grid cells in the GDEF MARK class (hidden from FILL_A0 and READ).

    Blank cells of the middle and top rows are hidden from FILL_A0 (only row 0 reads A); the
    carry-save body cells of the non-top rows are hidden from READ (only the tails and the top
    row carry product digits).
    """
    try:
        marks = [inventory.blank_cell(blank_kind, value) for blank_kind in constants.MUL_BLANKS_READING_ROW
                 for value in DIGITS]
        marks += [inventory.sum_cell(constants.MUL_CELL_BODY, low, high) for low in DIGITS for high in DIGITS]
        return marks
    except Exception as error:
        raise RuntimeError(f"mul_mark_cells failed: {error}") from error


def mul_grid_rows(max_digits, b_value):
    """Return {row kind: list of N+1 cell glyphs} inserted after a B digit of value ``b_value``.

    Cells run k' = N (left) .. 0 (right). k' = N never holds an A digit (A has at most N digits),
    so in the rows that read A directly (L, U) it is inserted already filled with a = 0; this
    keeps every read of A inside A's padding.

    Args:
        max_digits: N.
        b_value: the multiplier digit of the row.
    """
    try:
        blank = inventory.blank_cell
        return {
            constants.MUL_ROW_LOW: ([inventory.filled_cell(constants.MUL_CELL_BODY, 0, b_value)]
                                    + [blank(constants.MUL_BLANK_LOW_BODY, b_value)] * (max_digits - 1)
                                    + [blank(constants.MUL_BLANK_LOW_TAIL, b_value)]),
            constants.MUL_ROW_MIDDLE: ([blank(constants.MUL_BLANK_MIDDLE_BODY, b_value)] * max_digits
                                       + [blank(constants.MUL_BLANK_MIDDLE_TAIL, b_value)]),
            constants.MUL_ROW_TOP: [blank(constants.MUL_BLANK_TOP, b_value)] * (max_digits + 1),
            constants.MUL_ROW_SINGLE: ([inventory.filled_cell(constants.MUL_CELL_TOP, 0, b_value)]
                                       + [blank(constants.MUL_BLANK_SINGLE, b_value)] * max_digits),
        }
    except Exception as error:
        raise RuntimeError(f"mul_grid_rows({max_digits}, {b_value}) failed: {error}") from error


def filled_targets(blank_kinds, a_value):
    """Return the filled cells for every blank of ``blank_kinds`` (kind-major, b-minor order).

    Args:
        blank_kinds: tuple of blank kinds (the input class order).
        a_value: the A digit read for these cells.
    """
    try:
        return [inventory.filled_cell(constants.MUL_BLANK_TO_CELL[blank_kind], a_value, b_value)
                for blank_kind in blank_kinds for b_value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"filled_targets failed: {error}") from error


def filled_inputs():
    """Return every filled cell as (glyph, cell kind, a, b), in the order of class @XF_ALL."""
    try:
        return [(inventory.filled_cell(cell_kind, a_value, b_value), cell_kind, a_value, b_value)
                for cell_kind in constants.MUL_CELL_KINDS for a_value in DIGITS for b_value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"filled_inputs failed: {error}") from error


def emit_mul_classes(writer):
    """Emit the glyph classes of the multiplication grid.

    Args:
        writer: FeaWriter.
    """
    try:
        mul_ops = operator_raw_glyphs(MUL)
        div_ops = operator_raw_glyphs(constants.OPERATOR_DIV)
        writer.define_class("OPT_MUL", [inventory.operator_tag(glyph) for glyph in mul_ops])
        writer.define_class("OPT_DIV", [inventory.operator_tag(glyph) for glyph in div_ops])
        for row_kind in constants.MUL_ROW_KINDS:
            writer.define_class(f"BX_{row_kind}", inventory.family(f"{constants.MUL_PREFIX_B_CONFIRMED}{row_kind}"))
        writer.define_class("BX_ALL", mul_b_digits())
        writer.define_class("BLANK_A_READ", [inventory.blank_cell(kind, value)
                                             for kind in constants.MUL_BLANKS_READING_A for value in DIGITS])
        writer.define_class("BLANK_ROW_READ", [inventory.blank_cell(kind, value)
                                               for kind in constants.MUL_BLANKS_READING_ROW for value in DIGITS])
        writer.define_class("XF_ALL", [glyph for glyph, _kind, _a, _b in filled_inputs()])
        sums = {kind: [inventory.sum_cell(kind, low, high) for low in DIGITS for high in DIGITS]
                for kind in constants.MUL_CELL_KINDS}
        writer.define_class("XS_ALL", sums[constants.MUL_CELL_BODY] + sums[constants.MUL_CELL_TAIL]
                            + sums[constants.MUL_CELL_TOP])
        writer.define_class("XS_TOP", sums[constants.MUL_CELL_TOP])
        carried = [inventory.carried_cell(digit, carry, high) for digit in DIGITS for carry in range(2)
                   for high in DIGITS]
        writer.define_class("XC_ALL", carried)
        writer.define_class("XR_ALL", [inventory.rod_digit(value) for value in DIGITS])
        confirmed_ops = [inventory.operator_confirmed(glyph) for glyph in mul_ops]
        a_digits = inventory.family("aV")
        # Wildcards: everything that can sit between a reader and its source (D19 layout safety:
        # only glyphs of a validated x expression); each is one or two contiguous glyph-ID ranges.
        writer.define_class("WILD_FILL_A0", confirmed_ops + list(writer_class_members_blanks())
                            + ["@XF_ALL", PAD_A] + a_digits)
        writer.define_class("WILD_FILL_A", ["@XF_ALL", "@BX_ALL"])
        writer.define_class("WILD_CSA", ["@BX_ALL", "@XS_ALL"])
        writer.define_class("WILD_READ", sums[constants.MUL_CELL_TAIL] + sums[constants.MUL_CELL_TOP]
                            + ["@XC_ALL", constants.GLYPH_EQ_MUL, constants.GLYPH_TOP_ROD_MUL,
                               constants.GLYPH_ROD_MUL] + confirmed_ops + [PAD_A] + a_digits)
        non_top_kinds = (constants.MUL_CELL_BODY, constants.MUL_CELL_TAIL)
        for value in DIGITS:
            writer.define_class(f"XF_A{value}", [inventory.filled_cell(kind, value, b_value)
                                                 for kind in non_top_kinds for b_value in DIGITS])
            low_sources = [inventory.sum_cell(kind, value, high) for kind in non_top_kinds for high in DIGITS]
            if value == 0:
                # k' = N reads the cell left of the previous row's top cell: its row head (low 0).
                low_sources += ["@BX_L", "@BX_M"]
            writer.define_class(f"LOW_SRC_{value}", low_sources)
            writer.define_class(f"HIGH_SRC_{value}", [inventory.sum_cell(kind, low, value)
                                                      for kind in non_top_kinds for low in DIGITS])
            writer.define_class(f"READ_SRC_{value}",
                                [inventory.sum_cell(constants.MUL_CELL_TAIL, value, high) for high in DIGITS]
                                + [inventory.carried_cell(value, carry, high) for carry in range(2) for high in DIGITS])
        for carry in range(2):
            for high in DIGITS:
                writer.define_class(f"XC_C{carry}_H{high}", [inventory.carried_cell(digit, carry, high)
                                                            for digit in DIGITS])
        writer.define_class("READ_SRC_ZERO", confirmed_ops + [PAD_A] + a_digits)
        writer.define_class("READ_SRC_CELL", sums[constants.MUL_CELL_TAIL] + ["@XC_ALL"])
    except Exception as error:
        raise RuntimeError(f"emit_mul_classes failed: {error}") from error


def writer_class_members_blanks():
    """Return every blank grid cell (both GDEF groups), in glyph order."""
    try:
        return [inventory.blank_cell(kind, value)
                for kind in constants.MUL_BLANKS_READING_A + constants.MUL_BLANKS_READING_ROW for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"writer_class_members_blanks failed: {error}") from error


def emit_mul_fill_a0(writer, max_digits):
    """Emit MUL_FILL_A0 (Type 8, view IgnoreLigatures IgnoreMarks): row 0 reads A.

    In the view the B digits (ligatures) and the blank cells of every other row (marks) are
    hidden, so cell k' of row 0 (or of the single row) sees ``a_{N-1} .. a_0 op c_N .. c_{k'}``:
    a_{k'} (padding counts as 0) is always N+2 glyphs back.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        wildcards = repeat_class("WILD_FILL_A0", max_digits + 1)
        writer.begin_lookup(constants.LOOKUP_MUL_FILL_A0)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_GRID_VIEW};")
        for a_value in DIGITS:
            outputs = glyph_list(filled_targets(constants.MUL_BLANKS_READING_A, a_value))
            writer.rule(f"rsub {source_digit('aV', a_value, PAD_A)} {wildcards} @BLANK_A_READ' by {outputs}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_mul_fill_a0 failed: {error}") from error


def emit_mul_fill_a(writer, max_digits):
    """Emit MUL_FILL_A (Type 8, right to left): every other row reads a_{k'} from the row to its
    right (rows run b_{q-1} .. b_0 left to right, so the row on the right is the previous row).

    The stride is N+2 (head + N+1 cells), so cell (j, k') reads cell (j-1, k') at lookahead
    distance N+2; a Type 8 lookahead sees that row already filled in this pass.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        wildcards = repeat_class("WILD_FILL_A", max_digits + 1)
        writer.begin_lookup(constants.LOOKUP_MUL_FILL_A)
        for a_value in DIGITS:
            outputs = glyph_list(filled_targets(constants.MUL_BLANKS_READING_ROW, a_value))
            writer.rule(f"rsub @BLANK_ROW_READ' {wildcards} @XF_A{a_value} by {outputs}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_mul_fill_a failed: {error}") from error


def csa_outputs(low_previous, high_previous):
    """Return the CSA output class for every filled input, given the previous row's two values.

    Cell (j, k') of column k'+j: s = low(j-1, k'+1) + a*b + high(j-1, k') <= 99, stored as the
    carry-save pair (s mod 10, s div 10) in the same cell kind.

    Args:
        low_previous: low digit of the same column in the previous row (0 if none).
        high_previous: high digit of the column below in the previous row (0 if none).
    """
    try:
        outputs = []
        for _glyph, cell_kind, a_value, b_value in filled_inputs():
            total = low_previous + a_value * b_value + high_previous
            outputs.append(inventory.sum_cell(cell_kind, total % constants.RADIX, total // constants.RADIX))
        return glyph_list(outputs)
    except Exception as error:
        raise RuntimeError(f"csa_outputs({low_previous}, {high_previous}) failed: {error}") from error


def emit_mul_csa(writer, max_digits):
    """Emit MUL_CSA (Type 8, right to left): carry-save accumulation, least significant row first.

    Raster-scan lemma (research/05 §6.3) mirrored for Type 8: the previous row is to the right
    and already rewritten. low comes from (j-1, k'+1) at distance N+1, high from (j-1, k') at
    N+2. Rows with no previous row (row 0, the single row) take the fallback rule: their
    lookahead lands on the product rods, which are not CSA states. The low digit of every tail
    (k' = 0) is final: later rows start one column higher.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        wildcards = repeat_class("WILD_CSA", max_digits)
        writer.begin_lookup(constants.LOOKUP_MUL_CSA)
        for low_previous in DIGITS:
            for high_previous in DIGITS:
                writer.rule(f"rsub @XF_ALL' {wildcards} @LOW_SRC_{low_previous} @HIGH_SRC_{high_previous} "
                            f"by {csa_outputs(low_previous, high_previous)}")
        writer.rule(f"rsub @XF_ALL' by {csa_outputs(0, 0)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_mul_csa failed: {error}") from error


def emit_mul_carry(writer):
    """Emit MUL_CARRY (Type 8, right to left): resolve the top row's carry-save pairs.

    digit = low_k' + high_{k'-1} + carry_{k'-1}; the right neighbour is already rewritten. The
    lowest top cell's right neighbour is a row head or '=' (fallback: nothing comes in).

    Args:
        writer: FeaWriter.
    """
    try:
        top_states = [(low, high) for low in DIGITS for high in DIGITS]
        writer.begin_lookup(constants.LOOKUP_MUL_CARRY)
        contexts = [(f" @XC_C{carry}_H{high}", carry, high) for carry in range(2) for high in DIGITS] + [("", 0, 0)]
        for lookahead, carry_in, high_in in contexts:
            outputs = []
            for low, high in top_states:
                total = low + high_in + carry_in
                outputs.append(inventory.carried_cell(total % constants.RADIX, total // constants.RADIX, high))
            writer.rule(f"rsub @XS_TOP'{lookahead} by {glyph_list(outputs)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_mul_carry failed: {error}") from error


def emit_mul_read(writer, max_digits):
    """Emit MUL_READ (Type 8, view IgnoreLigatures IgnoreMarks): product rods read their column.

    In the view only A, the operator, the top row (N+1 cells), the row tails (one per lower
    row), '=' and the rods are visible: ``A op T_N .. T_0 t_{q-2} .. t_0 = top r_{2N-1} .. r_0``.
    Column c is then always c+1 glyphs left of '=' and rod c is 2N+1-c glyphs right of it:
    distance 2N+2 for every c. Columns above the top row read the operator or A: 0. The top rod
    (column 2N) reads a grid cell only when B has more than N digits: overflow.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        wildcards = repeat_class("WILD_READ", 2 * max_digits + 1)
        rod = constants.GLYPH_ROD_MUL
        top_rod = constants.GLYPH_TOP_ROD_MUL
        writer.begin_lookup(constants.LOOKUP_MUL_READ)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_GRID_VIEW};")
        for value in DIGITS:
            writer.rule(f"rsub @READ_SRC_{value} {wildcards} {rod}' by {inventory.rod_digit(value)}")
        writer.rule(f"rsub @READ_SRC_ZERO {wildcards} {rod}' by {inventory.rod_digit(0)}")
        writer.rule(f"rsub @READ_SRC_ZERO {wildcards} {top_rod}' by {inventory.rod_digit(0)}")
        writer.rule(f"rsub @READ_SRC_CELL {wildcards} {top_rod}' by {constants.GLYPH_OVERFLOW_MUL}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_mul_read failed: {error}") from error


# ---------------------------------------------------------------------------
# v3 division: A / B with B of 1..K digits, a grid of Type 8 passes (research/v3-research.md)
# ---------------------------------------------------------------------------
# Layout after DIV_EXPAND (left to right; slot t reads A position t, so the most significant
# phase is the rightmost block and every Type 8 pass meets the phases in their order):
#
#   A(N, padded)  op  [block t=1 (last phase)] .. [block t=|A| (first phase)]  null..null
#   B(K, padded, GDEF ligatures)  eqD1  qrod_N .. qrod_1  rTop  rrod x K
#
# block (one phase, dividend digit a):
#   [row 5: c_{K+1} .. c_0] hb4 [row 4] hb3 [row 3] hb2 [row 2] hb1 [row 1] dvd{a}
# Rows 1..4 are non-restoring trial rows (+-8B, +-4B, +-2B, +-B; row 1 always subtracts), row 5
# adds B back when row 4 left a negative remainder. Values are ten's complement over K+2
# digits; a row is negative when its top digit is >= 5. Head hb_r records row r's sign and the
# partial quotient; head 4 holds the phase's quotient digit.
def div_value_of_tag(operation):
    """Return the sign multiplier of an operation (sub -1, add +1, idle 0).

    Args:
        operation: OP_SUB, OP_ADD or OP_IDLE.
    """
    try:
        return {div_constants.OP_SUB: -1, div_constants.OP_ADD: 1, div_constants.OP_IDLE: 0}[operation]
    except Exception as error:
        raise RuntimeError(f"div_value_of_tag({operation}) failed: {error}") from error


def div_tag_name(operation, carry):
    """Return the class-name suffix of an (operation, carry) tag, e.g. Sm3, A2, I0.

    Args:
        operation: OP_SUB, OP_ADD or OP_IDLE.
        carry: signed carry.
    """
    try:
        return f"{operation}m{-carry}" if carry < 0 else f"{operation}{carry}"
    except Exception as error:
        raise RuntimeError(f"div_tag_name failed: {error}") from error


def div_cells(row_kind, div_digits):
    """Return the K+2 blank cells of one row, c_{K+1} .. c_0 (the top two always have b = 0).

    Args:
        row_kind: a ROW_KINDS entry.
        div_digits: K.
    """
    try:
        top = f"{div_constants.PREFIX_BLANK_TOP}{row_kind}"
        body = f"{div_constants.PREFIX_BLANK}{row_kind}"
        return [top, top] + [body] * div_digits
    except Exception as error:
        raise RuntimeError(f"div_cells({row_kind}) failed: {error}") from error


def div_block(dividend, div_digits, final_block):
    """Return the glyph sequence of one phase block.

    Args:
        dividend: the phase's dividend digit.
        div_digits: K.
        final_block: True for the last phase (slot t = 1), whose correction row is the final row.
    """
    try:
        correction_kind = div_constants.ROW_FINAL if final_block else div_constants.ROW_CORRECTION
        sequence = div_cells(correction_kind, div_digits)
        for head_kind in reversed(div_constants.HEAD_KINDS):
            sequence += [f"{div_constants.PREFIX_HEAD_BLANK}{head_kind}"] + div_cells(head_kind, div_digits)
        sequence.append(f"{div_constants.PREFIX_DIVIDEND}{dividend}")
        return sequence
    except Exception as error:
        raise RuntimeError(f"div_block({dividend}) failed: {error}") from error


def div_ligatures():
    """Return the division glyphs in the GDEF LIGATURE class (hidden from QREAD and RREAD).

    B digits and padding, the grid cells of every non-final row, the heads of rows 1..3 and the
    dividend glyphs are ligatures; head 4 (the quotient holder) and the final row are bases; the
    null slot is a mark (hidden from FILL_B only).
    """
    try:
        names = [div_constants.GLYPH_B_PAD, div_constants.GLYPH_B_ZERO_SO_FAR]
        names += [f"{div_constants.PREFIX_B_CONFIRMED}{value}" for value in DIGITS]
        for row_kind in div_constants.ROW_KINDS:
            if row_kind == div_constants.ROW_FINAL:
                continue
            names += [f"{div_constants.PREFIX_BLANK}{row_kind}", f"{div_constants.PREFIX_BLANK_TOP}{row_kind}"]
            names += [f"{div_constants.PREFIX_FILLED}{row_kind}_{value}" for value in DIGITS]
        for head_kind in div_constants.HEAD_KINDS[:-1]:
            names.append(f"{div_constants.PREFIX_HEAD_BLANK}{head_kind}")
            names += [inventory.head_glyph(head_kind, partial, sign)
                      for partial, sign in inventory.head_states(head_kind)]
        names += [f"{div_constants.PREFIX_DIVIDEND}{value}" for value in DIGITS]
        names += [inventory.out_glyph(digit, operation, carry) for digit in DIGITS
                  for operation, carry in inventory.op_carry_tags()]
        return names
    except Exception as error:
        raise RuntimeError(f"div_ligatures failed: {error}") from error


def emit_div_classes(writer, max_digits, div_digits):
    """Emit the glyph classes of the division grid.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K.
    """
    try:
        positions = range(1, div_digits + 1)
        tag = div_constants.PREFIX_B_TAG
        first = div_constants.PREFIX_B_FIRST
        confirmed = div_constants.PREFIX_B_CONFIRMED
        for position in positions:
            writer.define_class(f"DT_{position}", [f"{tag}{value}_{position}" for value in DIGITS])
        writer.define_class("DT_ALL", [f"{tag}{value}_{position}" for position in positions for value in DIGITS])
        writer.define_class("DF_ALL", [f"{first}{value}_{position}" for position in positions for value in DIGITS])
        writer.define_class("DT_ZERO", [f"{tag}0_{position}" for position in positions])
        writer.define_class("DFZ", [f"{div_constants.PREFIX_B_FIRST_ZERO}{position}" for position in positions])
        writer.define_class("DV", [f"{confirmed}{value}" for value in DIGITS])
        writer.define_class("DV_PER_TAG", [f"{confirmed}{value}" for _position in positions for value in DIGITS])
        writer.define_class("RAW_PER_B_TAG", [constants.DIGIT_NAMES[value] for _position in positions for value in DIGITS])
        slots = [f"{div_constants.PREFIX_SLOT}{index}" for index in range(1, max_digits + 1)]
        div_confirmed_ops = [inventory.operator_confirmed(glyph) for glyph in operator_raw_glyphs(constants.OPERATOR_DIV)]
        writer.define_class("WILD_DCOPY", [PAD_A] + inventory.family("aV") + div_confirmed_ops + slots)
        # FILL_B.
        row_kinds = div_constants.ROW_KINDS
        writer.define_class("VB_ALL", [f"{div_constants.PREFIX_BLANK}{kind}" for kind in row_kinds])
        writer.define_class("VBT_ALL", [f"{div_constants.PREFIX_BLANK_TOP}{kind}" for kind in row_kinds])
        filled_all = [f"{div_constants.PREFIX_FILLED}{kind}_{value}" for kind in row_kinds for value in DIGITS]
        writer.define_class("VF_ALL", filled_all)
        dividends = [f"{div_constants.PREFIX_DIVIDEND}{value}" for value in DIGITS]
        heads_blank = [f"{div_constants.PREFIX_HEAD_BLANK}{kind}" for kind in div_constants.HEAD_KINDS]
        for value in DIGITS:
            writer.define_class(f"VF_B{value}", [f"{div_constants.PREFIX_FILLED}{kind}_{value}" for kind in row_kinds])
            sources = [f"{confirmed}{value}"]
            if value == 0:
                sources += [div_constants.GLYPH_B_PAD, div_constants.GLYPH_B_ZERO_SO_FAR]
            writer.define_class(f"B_SRC{value}", sources)
        writer.define_class("WILD_FILLB", heads_blank + ["@VF_ALL"] + dividends)
        writer.define_class("WILD_FILLB_B", ["@VF_ALL"] + dividends + [div_constants.GLYPH_B_PAD, "@DV",
                                                                       div_constants.GLYPH_B_ZERO_SO_FAR])
        # CASCADE.
        for kind in row_kinds:
            writer.define_class(f"VF_ROW{kind}", [f"{div_constants.PREFIX_FILLED}{kind}_{value}" for value in DIGITS])
        writer.define_class("VF_234", [f"@VF_ROW{kind}" for kind in ("2", "3", "4")])
        writer.define_class("VF_5F", ["@VF_ROW5", f"@VF_ROW{div_constants.ROW_FINAL}"])
        writer.define_class("VF_2345F", ["@VF_234", "@VF_5F"])
        outputs = [inventory.out_glyph(digit, operation, carry) for digit in DIGITS
                   for operation, carry in inventory.op_carry_tags()]
        final_outputs = [inventory.out_glyph(digit, operation, carry, final_row=True) for digit in DIGITS
                         for operation, carry in inventory.op_carry_tags(final_row=True)]
        final_tags = inventory.op_carry_tags(final_row=True)
        for operation, carry in inventory.op_carry_tags():
            members = [inventory.out_glyph(digit, operation, carry) for digit in DIGITS]
            if (operation, carry) in final_tags:
                members += [inventory.out_glyph(digit, operation, carry, final_row=True) for digit in DIGITS]
            writer.define_class(f"OPC_{div_tag_name(operation, carry)}", members)
        for digit in DIGITS:
            writer.define_class(f"DIG_{digit}", [inventory.out_glyph(digit, operation, carry)
                                                 for operation, carry in inventory.op_carry_tags()])
            writer.define_class(f"FIN_DIG_{digit}", [inventory.out_glyph(digit, operation, carry, final_row=True)
                                                     for operation, carry in final_tags])
        writer.define_class("DIV_NEG", [glyph for glyph in outputs if int(glyph[len(div_constants.PREFIX_OUT)]) >= 5])
        writer.define_class("DIV_NONNEG", [glyph for glyph in outputs if int(glyph[len(div_constants.PREFIX_OUT)]) < 5])
        head_states_all = []
        for head_kind in div_constants.HEAD_KINDS:
            for sign in (0, 1):
                writer.define_class(f"H{head_kind}_S{sign}", [
                    inventory.head_glyph(head_kind, partial, state_sign)
                    for partial, state_sign in inventory.head_states(head_kind) if state_sign == sign])
            head_states_all += [inventory.head_glyph(head_kind, partial, sign)
                                for partial, sign in inventory.head_states(head_kind)]
        writer.define_class("WILD_CASC", dividends + outputs + head_states_all + final_outputs)
        # QREAD / RREAD.
        last_head = div_constants.HEAD_KINDS[-1]
        for value in range(constants.RADIX):
            writer.define_class(f"H4_Q{value}", [inventory.head_glyph(last_head, partial, sign)
                                                 for partial, sign in inventory.head_states(last_head)
                                                 if partial - sign == value])
        quotient_rods = [f"{div_constants.PREFIX_QUOTIENT_ROD}{position}" for position in range(max_digits, 0, -1)]
        holders = [inventory.head_glyph(last_head, partial, sign) for partial, sign in inventory.head_states(last_head)]
        writer.define_class("WILD_QREAD", holders + [div_constants.GLYPH_NULL, div_constants.GLYPH_EQ_DIV] + quotient_rods)
        quotient_digits = [f"{div_constants.PREFIX_QUOTIENT_DIGIT}{value}" for value in DIGITS]
        writer.define_class("QR_ALL", quotient_digits)
        writer.define_class("QR_ZERO", [quotient_digits[0]])
        writer.define_class("WILD_RREAD", final_outputs + holders + [div_constants.GLYPH_NULL, div_constants.GLYPH_EQ_DIV]
                            + quotient_rods + quotient_digits + [div_constants.GLYPH_REMAINDER_TOP,
                                                                 div_constants.GLYPH_REMAINDER_ROD])
        remainder_prefix = div_constants.PREFIX_REMAINDER_DIGIT
        writer.define_class("RR_ALL", [f"{remainder_prefix}{value}{flag}" for value in DIGITS
                                       for flag in (div_constants.FLAG_NONZERO, div_constants.FLAG_ZERO)])
        writer.define_class("RR_N", [f"{remainder_prefix}{value}{div_constants.FLAG_NONZERO}" for value in DIGITS])
        writer.define_class("RR_ZERO", [f"{remainder_prefix}0{flag}"
                                        for flag in (div_constants.FLAG_NONZERO, div_constants.FLAG_ZERO)])
    except Exception as error:
        raise RuntimeError(f"emit_div_classes failed: {error}") from error


def emit_div_pad_rules(writer, max_digits, div_digits):
    """Emit the PAD rules of the division grid: B padded to K, N slots after the operator, and the
    quotient rods, 'r' placeholder and K remainder rods after '='.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K.
    """
    try:
        for position in range(1, div_digits + 1):
            padding = " ".join([div_constants.GLYPH_B_PAD] * (div_digits - position))
            for value in DIGITS:
                rule = f"sub {div_constants.PREFIX_B_FIRST}{value}_{position} by {padding} {div_constants.PREFIX_B_CONFIRMED}{value}"
                writer.rule(rule.replace("  ", " "))
            rule = f"sub {div_constants.PREFIX_B_FIRST_ZERO}{position} by {padding} {div_constants.GLYPH_B_ZERO_SO_FAR}"
            writer.rule(rule.replace("  ", " "))
        slots = " ".join(f"{div_constants.PREFIX_SLOT}{index}" for index in range(1, max_digits + 1))
        for raw_glyph in operator_raw_glyphs(constants.OPERATOR_DIV):
            confirmed_op = inventory.operator_confirmed(raw_glyph)
            writer.rule(f"sub {confirmed_op} by {confirmed_op} {slots}")
        rods = [f"{div_constants.PREFIX_QUOTIENT_ROD}{position}" for position in range(max_digits, 0, -1)]
        rods += [div_constants.GLYPH_REMAINDER_TOP] + [div_constants.GLYPH_REMAINDER_ROD] * div_digits
        writer.rule(f"sub {div_constants.GLYPH_EQ_DIV} by {div_constants.GLYPH_EQ_DIV} {' '.join(rods)}")
    except Exception as error:
        raise RuntimeError(f"emit_div_pad_rules failed: {error}") from error


def emit_div_copy(writer, max_digits):
    """Emit COPY_A (Type 8): slot t after the operator reads A position t at distance 2t.

    A is padded to exactly N digits, so position t is the t-th glyph left of the operator and
    slot t the t-th glyph right of it. Padding becomes a null slot (no phase); slot 1 (the last
    phase) gets its own copied glyph so that its block's correction row is the final row.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_COPY_A)
        for slot_index in range(1, max_digits + 1):
            slot = f"{div_constants.PREFIX_SLOT}{slot_index}"
            wildcards = repeat_class("WILD_DCOPY", 2 * slot_index - 1)
            prefix = div_constants.PREFIX_COPIED_LAST if slot_index == 1 else div_constants.PREFIX_COPIED
            writer.rule(f"rsub {PAD_A} {wildcards} {slot}' by {div_constants.GLYPH_NULL}")
            for value in DIGITS:
                writer.rule(f"rsub aV{value} {wildcards} {slot}' by {prefix}{value}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_div_copy failed: {error}") from error


def emit_div_expand(writer, div_digits):
    """Emit DIV_EXPAND (Type 2): every copied slot becomes its phase block.

    Args:
        writer: FeaWriter.
        div_digits: K.
    """
    try:
        writer.begin_lookup(div_constants.LOOKUP_DIV_EXPAND)
        for value in DIGITS:
            for prefix, final_block in ((div_constants.PREFIX_COPIED, False), (div_constants.PREFIX_COPIED_LAST, True)):
                block = " ".join(div_block(value, div_digits, final_block))
                writer.rule(f"sub {prefix}{value} by {block}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_div_expand failed: {error}") from error


def emit_div_fill_b(writer, div_digits):
    """Emit DIV_FILL_B (Type 8, IgnoreMarks): every cell gets its divisor digit b_j.

    The first phase's row 1 reads B at distance K+1 (null slots are marks and hidden); every other
    row copies b from the same column of the row to its right at the row stride K+3. The top two
    cells of every row have b = 0 (B < 10^K).

    Args:
        writer: FeaWriter.
        div_digits: K.
    """
    try:
        stride = div_digits + 3
        writer.begin_lookup(div_constants.LOOKUP_DIV_FILL_B)
        writer.line(f"{INDENT}lookupflag {div_constants.LOOKUP_FLAG_IGNORE_MARKS};")
        top_outputs = glyph_list([f"{div_constants.PREFIX_FILLED}{kind}_0" for kind in div_constants.ROW_KINDS])
        writer.rule(f"rsub @VBT_ALL' by {top_outputs}")
        copy_wildcards = repeat_class("WILD_FILLB", stride - 1)
        read_wildcards = repeat_class("WILD_FILLB_B", div_digits)
        for value in DIGITS:
            writer.rule(f"rsub @VB_ALL' {copy_wildcards} @VF_B{value} by @VF_B{value}")
        for value in DIGITS:
            writer.rule(f"rsub @VB_ALL' {read_wildcards} @B_SRC{value} by @VF_B{value}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_div_fill_b failed: {error}") from error


def div_cell_outputs(input_kinds, x_value, operation, carry_in):
    """Return the CASCADE output class for the filled cells of ``input_kinds`` (kind-major, b-minor).

    t = x + op * w * b + carry_in; the cell keeps t mod 10 and passes (op, floor(t / 10)) left.
    Combinations that cannot occur (e.g. a final-row cell in a subtracting row) map to a harmless
    idle glyph.

    Args:
        input_kinds: row kinds of the input class, in class order.
        x_value: the previous row's digit in this column.
        operation: OP_SUB, OP_ADD or OP_IDLE.
        carry_in: signed carry from the right neighbour.
    """
    try:
        outputs = []
        for kind in input_kinds:
            final_row = kind == div_constants.ROW_FINAL
            allowed = inventory.op_carry_tags(final_row=final_row)
            for b_value in DIGITS:
                total = x_value + div_value_of_tag(operation) * div_constants.ROW_WEIGHT[kind] * b_value + carry_in
                digit = total % constants.RADIX
                carry_out = (total - digit) // constants.RADIX
                if (operation, carry_out) not in allowed:
                    outputs.append(inventory.out_glyph(digit, div_constants.OP_IDLE, 0, final_row=final_row))
                    continue
                outputs.append(inventory.out_glyph(digit, operation, carry_out, final_row=final_row))
        return glyph_list(outputs)
    except Exception as error:
        raise RuntimeError(f"div_cell_outputs failed: {error}") from error


def emit_div_cascade(writer, div_digits):
    """Emit DIV_CASCADE (Type 8): every row of every phase, and every row head, in one pass.

    Type 8 meets the blocks first phase first, the rows of a block in order, and the cells of a
    row least significant first, so every value a cell needs is already computed (raster-scan
    lemma, research/05 §6.3, mirrored): its right neighbour's (op, carry) at distance 1, the
    previous row's digit at distance K+3 (the row stride), or for row 1 the previous phase's
    remainder one column lower at K+4 (x 10 + the dividend digit, which sits right of c_0).

    Args:
        writer: FeaWriter.
        div_digits: K.
    """
    try:
        sub_tags = [tag for tag in inventory.op_carry_tags() if tag[0] == div_constants.OP_SUB]
        kinds_234 = ("2", "3", "4")
        kinds_5f = (div_constants.ROW_CORRECTION, div_constants.ROW_FINAL)
        kinds_2345f = kinds_234 + kinds_5f
        same_row_wildcards = repeat_class("WILD_CASC", div_digits + 1)
        shifted_wildcards = repeat_class("WILD_CASC", div_digits + 2)
        writer.begin_lookup(div_constants.LOOKUP_DIV_CASCADE)
        # Row 1, c_0: the dividend digit is the right neighbour; row 1 always subtracts 8B.
        for value in DIGITS:
            writer.rule(f"rsub @VF_ROW1' {div_constants.PREFIX_DIVIDEND}{value} "
                        f"by {div_cell_outputs(('1',), value, div_constants.OP_SUB, 0)}")
        # Row 1, c_j: the previous phase's remainder digit c_{j-1}; the first phase reads 0.
        for operation, carry in sub_tags:
            neighbour = f"@OPC_{div_tag_name(operation, carry)}"
            for value in DIGITS:
                writer.rule(f"rsub @VF_ROW1' {neighbour} {shifted_wildcards} @DIG_{value} "
                            f"by {div_cell_outputs(('1',), value, operation, carry)}")
            writer.rule(f"rsub @VF_ROW1' {neighbour} by {div_cell_outputs(('1',), 0, operation, carry)}")
        # Rows 2..4, c_0: the head of the row to the right gives the sign, hence the operation.
        for kind in kinds_234:
            previous_head = div_constants.HEAD_KINDS[int(kind) - 2]
            for sign in (0, 1):
                operation = div_constants.OP_ADD if sign else div_constants.OP_SUB
                for value in DIGITS:
                    writer.rule(f"rsub @VF_ROW{kind}' @H{previous_head}_S{sign} {same_row_wildcards} @DIG_{value} "
                                f"by {div_cell_outputs((kind,), value, operation, 0)}")
        # Row 5 (and the final row), c_0: add B back if row 4 is negative, else idle.
        for sign in (0, 1):
            operation = div_constants.OP_ADD if sign else div_constants.OP_IDLE
            for value in DIGITS:
                writer.rule(f"rsub @VF_5F' @H4_S{sign} {same_row_wildcards} @DIG_{value} "
                            f"by {div_cell_outputs(kinds_5f, value, operation, 0)}")
        # Rows 2..5 and final, c_j: the right neighbour's (op, carry) and the previous row's digit.
        for operation, carry in inventory.op_carry_tags():
            neighbour = f"@OPC_{div_tag_name(operation, carry)}"
            for value in DIGITS:
                writer.rule(f"rsub @VF_2345F' {neighbour} {same_row_wildcards} @DIG_{value} "
                            f"by {div_cell_outputs(kinds_2345f, value, operation, carry)}")
        # Heads: row r's sign (top digit >= 5) and the partial quotient.
        first_head = div_constants.HEAD_KINDS[0]
        first_weight = div_constants.TRIAL_WEIGHTS[0]
        blank_first = f"{div_constants.PREFIX_HEAD_BLANK}{first_head}"
        writer.rule(f"rsub {blank_first}' @DIV_NEG by {inventory.head_glyph(first_head, first_weight, 1)}")
        writer.rule(f"rsub {blank_first}' @DIV_NONNEG by {inventory.head_glyph(first_head, first_weight, 0)}")
        for head_index in range(1, len(div_constants.HEAD_KINDS)):
            head_kind = div_constants.HEAD_KINDS[head_index]
            previous_kind = div_constants.HEAD_KINDS[head_index - 1]
            weight = div_constants.TRIAL_WEIGHTS[head_index]
            blank_head = f"{div_constants.PREFIX_HEAD_BLANK}{head_kind}"
            for partial, sign in inventory.head_states(previous_kind):
                new_partial = partial - weight if sign else partial + weight
                previous_glyph = inventory.head_glyph(previous_kind, partial, sign)
                for row_sign, sign_class in ((1, "@DIV_NEG"), (0, "@DIV_NONNEG")):
                    writer.rule(f"rsub {blank_head}' {sign_class} {same_row_wildcards} {previous_glyph} "
                                f"by {inventory.head_glyph(head_kind, new_partial, row_sign)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_div_cascade failed: {error}") from error


def emit_div_qread(writer, max_digits):
    """Emit DIV_QREAD (Type 8, IgnoreLigatures): quotient rod p reads the holder of phase slot p.

    In this view only the operator, the final row, the N holders / null slots, '=', the rods are
    visible; holder p is N-p+1 glyphs left of '=' and rod p is N-p+1 glyphs right of it.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        writer.begin_lookup(div_constants.LOOKUP_DIV_QREAD)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        for position in range(1, max_digits + 1):
            distance = 2 * (max_digits - position + 1)
            wildcards = repeat_class("WILD_QREAD", distance - 1)
            rod = f"{div_constants.PREFIX_QUOTIENT_ROD}{position}"
            writer.rule(f"rsub {div_constants.GLYPH_NULL} {wildcards} {rod}' by {div_constants.PREFIX_QUOTIENT_DIGIT}0")
            for value in DIGITS:
                writer.rule(f"rsub @H4_Q{value} {wildcards} {rod}' by {div_constants.PREFIX_QUOTIENT_DIGIT}{value}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_div_qread failed: {error}") from error


def emit_div_rread(writer, max_digits, div_digits):
    """Emit DIV_RREAD (Type 8, IgnoreLigatures): remainder rod j reads the final row's c_j.

    Distance 2N+K+2 for every j. Each rod also records whether a nonzero remainder digit is at
    or right of it (its right neighbour, already rewritten), so ZEROS can blank a zero remainder.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K.
    """
    try:
        wildcards = repeat_class("WILD_RREAD", 2 * max_digits + div_digits + 1)
        rod = div_constants.GLYPH_REMAINDER_ROD
        prefix = div_constants.PREFIX_REMAINDER_DIGIT
        writer.begin_lookup(div_constants.LOOKUP_DIV_RREAD)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        for value in DIGITS:
            writer.rule(f"rsub @FIN_DIG_{value} {wildcards} {rod}' @RR_N by {prefix}{value}{div_constants.FLAG_NONZERO}")
        for value in DIGITS:
            flag = div_constants.FLAG_NONZERO if value else div_constants.FLAG_ZERO
            writer.rule(f"rsub @FIN_DIG_{value} {wildcards} {rod}' by {prefix}{value}{flag}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_div_rread failed: {error}") from error


def emit_div_zero_rules(writer):
    """Emit the ZEROS rules of the division result: leading quotient zeros become blanks; 'r' and
    the remainder disappear when the remainder is 0; leading remainder zeros become empty result
    glyphs (hNull), so the sealed result stays one unbroken chain for REVEAL.

    Args:
        writer: FeaWriter.
    """
    try:
        eq_or_blank = glyph_list([div_constants.GLYPH_EQ_DIV, BLANK])
        writer.rule(f"sub {eq_or_blank} @QR_ZERO' @QR_ALL by {BLANK}")
        writer.rule(f"sub {div_constants.GLYPH_REMAINDER_TOP}' @RR_N by {inventory.HIDDEN_REMAINDER}")
        writer.rule(f"sub {div_constants.GLYPH_REMAINDER_TOP}' by {BLANK}")
        after_r = glyph_list([inventory.HIDDEN_REMAINDER, div_constants.HIDDEN_NULL])
        writer.rule(f"sub {after_r} @RR_ZERO' by {div_constants.HIDDEN_NULL}")
        writer.rule(f"sub {BLANK} @RR_ALL' by {BLANK}")
    except Exception as error:
        raise RuntimeError(f"emit_div_zero_rules failed: {error}") from error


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
    """Emit SEAL (Type 6, the last forward pass): seal every finished result from its '='.

    '=' of every finished expression becomes eqDone; walking right, every hidden result glyph
    whose left neighbour is already sealed becomes sealed, and the last one (no hidden result
    glyph after it) becomes visible: it is the END from which REVEAL uncovers the rest. A forward
    pass reaches the END only after sealing everything before it, so an abort inside SEAL leaves
    that expression without an END (decision D36; D33 fail-closed). Leading blanks are GDEF
    ligatures and IgnoreLigatures steps over them (D38): the walk costs one nested call per result
    glyph, not per rod. The only other ligatures, confirmed B digits, are always left of '='.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_SEAL)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        writer.rule(f"sub @EQ_SEALABLE' by {inventory.GLYPH_EQ_DONE}")
        writer.rule("sub @SEAL_LEFT @SEALABLE' @SEALABLE by @SEALED_OF_SEALABLE")
        writer.rule("sub @SEAL_LEFT @SEALABLE' by @END_OF_SEALABLE")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_seal failed: {error}") from error


def emit_reveal(writer):
    """Emit REVEAL (Type 8, right to left): a sealed glyph left of a visible one becomes visible.

    Type 8 lookahead sees the glyph this pass has just rewritten, so the uncovering ripples from
    the END (written by SEAL) leftwards through the whole result in one pass, at O(1) cost per
    glyph (v1 tried one rule per distance from '=', O(N^2) per glyph). Leading blanks are left
    of every digit, so the ripple never needs to cross them.

    Args:
        writer: FeaWriter.
    """
    try:
        visible = [visible_name for visible_name, _raw, _text in inventory.HIDDEN_TO_VISIBLE.values()]
        writer.begin_lookup(constants.LOOKUP_REVEAL)
        writer.rule(f"rsub @SEALED_DIGIT' @VISIBLE_FINAL by {glyph_list(visible)}")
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


def emit_gdef(writer, glyph_order):
    """Emit the GDEF glyph classes (D36): confirmed B digits of + and - are LIGATURES, so FETCH_A
    (IgnoreLigatures) does not see them; so is the leading blank bq, which SEAL (IgnoreLigatures)
    steps over (D38; bq only exists after FETCH_A); the combining-mark glyph is a MARK (what HarfBuzz
    synthesised for it from Unicode before the font had a GDEF); every other glyph is a BASE.
    Ligature glyphs keep their advance (marks would be zeroed), and no other lookup sets a flag.

    Args:
        writer: FeaWriter.
        glyph_order: every glyph name of the font, in order.
    """
    try:
        ligatures = inventory.family("baV") + inventory.family("bsV") + [BLANK] + mul_b_digits() + div_ligatures()
        marks = [constants.GLYPH_COMBINING_MARK] + mul_mark_cells() + [div_constants.GLYPH_NULL]
        bases = [name for name in glyph_order if name not in ligatures + marks + [constants.NOTDEF]]
        writer.define_class("GDEF_BASE", bases)
        writer.define_class("GDEF_LIGATURE", ligatures)
        writer.define_class("GDEF_MARK", marks)
        writer.line("table GDEF {")
        writer.line(f"{INDENT}GlyphClassDef @GDEF_BASE, @GDEF_LIGATURE, @GDEF_MARK, ;")
        writer.line("} GDEF;")
    except Exception as error:
        raise RuntimeError(f"emit_gdef failed: {error}") from error


def emit_beads(writer):
    """Emit BEADS (Type 1, after REVEAL, under ss01 only): visible result digits become soroban rods.

    Display only (D39): it reads nothing but the finished, visible result digits, so it cannot
    change what a result says, and with ss01 off it never runs.

    Args:
        writer: FeaWriter.
    """
    try:
        visible_digits = [inventory.HIDDEN_TO_VISIBLE[hidden_digit(value)][0] for value in DIGITS]
        beads = [bead_glyphs.bead_glyph_name(value) for value in DIGITS]
        writer.begin_lookup(constants.LOOKUP_BEADS)
        writer.rule(f"sub {glyph_list(visible_digits)} by {glyph_list(beads)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_beads failed: {error}") from error


def emit_features(writer):
    """Register every computing lookup under rlig only (decision D25), and the display-only
    BEADS lookup under ss01 only (D39).

    Args:
        writer: FeaWriter.
    """
    try:
        for feature_tag in constants.FEATURE_TAGS:
            writer.line(f"feature {feature_tag} {{")
            for lookup_name in div_constants.TOP_LEVEL_LOOKUPS:
                if lookup_name not in constants.DISPLAY_LOOKUPS:
                    writer.line(f"{INDENT}lookup {lookup_name};")
            writer.line(f"}} {feature_tag};")
        writer.line(f"feature {constants.BEAD_FEATURE_TAG} {{")
        for lookup_name in constants.DISPLAY_LOOKUPS:
            writer.line(f"{INDENT}lookup {lookup_name};")
        writer.line(f"}} {constants.BEAD_FEATURE_TAG};")
    except Exception as error:
        raise RuntimeError(f"emit_features failed: {error}") from error


def generate_fea(max_digits, boundary_mode=constants.BOUNDARY_LOOSE, addsub_digits=None,
                 div_digits=div_constants.DEFAULT_DIV_DIGITS):
    """Return (feature-file text, FeaWriter) for the whole calculator.

    Args:
        max_digits: N, maximum digits per operand of x and /.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        addsub_digits: W, maximum digits per operand of + and - (default DEFAULT_ADDSUB_DIGITS).
        div_digits: K, maximum digits of the divisor of / (v3 division grid).
    """
    try:
        if boundary_mode not in constants.BOUNDARY_MODES:
            raise ValueError(f"unknown boundary mode {boundary_mode!r}")
        if addsub_digits is None:
            addsub_digits = constants.DEFAULT_ADDSUB_DIGITS
        writer = FeaWriter()
        for script_tag, language_tag in constants.LANGUAGE_SYSTEMS:
            writer.line(f"languagesystem {script_tag} {language_tag};")
        emit_classes(writer, max_digits, boundary_mode, div_digits)
        emit_nested_lookups(writer)
        emit_glue(writer)
        emit_tag(writer, max_digits, div_digits)
        emit_confirm(writer, max_digits, boundary_mode)
        emit_pad(writer, max_digits, addsub_digits, div_digits)
        emit_div_copy(writer, max_digits)
        emit_fetch_b(writer, addsub_digits)
        emit_fetch_a(writer, addsub_digits)
        emit_mul_fill_a0(writer, max_digits)
        emit_mul_fill_a(writer, max_digits)
        emit_mul_csa(writer, max_digits)
        emit_mul_carry(writer)
        emit_mul_read(writer, max_digits)
        emit_div_expand(writer, div_digits)
        emit_div_fill_b(writer, div_digits)
        emit_div_cascade(writer, div_digits)
        emit_div_qread(writer, max_digits)
        emit_div_rread(writer, max_digits, div_digits)
        emit_local(writer)
        emit_ripple(writer)
        emit_zeros(writer)
        emit_seal(writer)
        emit_reveal(writer)
        emit_beads(writer)
        glyph_order = [spec.name for spec in inventory.build_inventory(max_digits, div_digits)]
        emit_closure(writer, glyph_order)
        emit_gdef(writer, glyph_order)
        emit_features(writer)
        return writer.text(), writer
    except Exception as error:
        raise RuntimeError(f"generate_fea(N={max_digits}) failed: {error}") from error
