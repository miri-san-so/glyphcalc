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
   Tiered rods (v3 prototype, research/artifacts/v3/tiers): PAD gives every + / - expression only
   the short tier (top rod + W1 rods); FETCH_B / FETCH_A below use W = W1. A short-tier top rod
   that reads a digit becomes ovfA1 / ovfS1 (not an overflow yet), and FETCH_A turns the '=' to its
   left into eqAL / eqSL. Then:
   6a EXPAND     Type 2        eqAL -> eqAL stopAL slotA x (W2-W1-1): column c sits at '=' + (W2+2-c)
                               for every c; columns 1..W1 keep their FETCH_A states, column W1+1
                               is the old top rod (ovfA1)
   6b FETCH_B_L  Type 8, R->L  as FETCH_B with W = W2, for slotA and ovfA1; the long top rod
                               stopAL reading a B digit is the real overflow (ovfA)
   6c FETCH_A_L  Type 8, R->L  as FETCH_A with W = W2 (IgnoreLigatures); column W1+1 continues the
                               A-exhaustion chain of the short tier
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
import tiers_constants
import tiers_glyph_inventory as inventory

DIGITS = inventory.DIGIT_VALUES
NONZERO = inventory.NONZERO_DIGITS
SLOT = inventory.GLYPH_SLOT
PAD_A = inventory.GLYPH_PAD_A
BLANK = inventory.GLYPH_BLANK
STOP = inventory.GLYPH_STOP
OVERFLOW = inventory.GLYPH_OVERFLOW
OVERFLOW_TIER1 = inventory.GLYPH_OVERFLOW_TIER1
EQ_LONG = inventory.GLYPH_EQ_LONG
STOP_LONG = inventory.GLYPH_STOP_LONG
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


def emit_classes(writer, max_digits, boundary_mode):
    """Emit every named glyph class used by the lookups.

    Args:
        writer: FeaWriter.
        max_digits: N (x and / operand width; + and - have no per-width classes).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
    """
    try:
        add_ops = operator_raw_glyphs(constants.OPERATOR_ADD)
        sub_ops = operator_raw_glyphs(constants.OPERATOR_SUB)
        mul_ops = operator_raw_glyphs(constants.OPERATOR_MUL)
        div_ops = operator_raw_glyphs(constants.OPERATOR_DIV)
        all_ops = list(constants.ALL_OPERATOR_GLYPHS)
        writer.define_class("RAW_DIGIT", constants.DIGIT_NAMES)
        emit_mul_classes(writer)

        # Operand tags. A of x and / carries its position (it is padded to N); A of + and - (aP)
        # and B of + and - (bT) carry none (D36).
        for position in range(1, max_digits + 1):
            writer.define_class(f"AT_{position}", inventory.positioned("aT", position))
        writer.define_class("ALL_AT", inventory.all_positioned("aT", max_digits))
        writer.define_class("AF_ALL", inventory.all_positioned("aF", max_digits))
        for prefix in ("aO", "aP", "aV", "bT", "baV", "bsV", "dT", "dV", "da"):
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
        writer.define_class("EQD", inventory.family("eqD"))
        writer.define_class("EQD_NONZERO", inventory.family("eqD", NONZERO))

        # Guard and boundary classes.
        writer.define_class("GLUE_ALL", covered_glyphs())
        writer.define_class("FW_DIGIT", constants.FULLWIDTH_DIGIT_NAMES)
        writer.define_class("DIGIT_LIKE", ["@RAW_DIGIT", "@FW_DIGIT", "@ALL_AT", "@AP", "@AO", "@BT", "@DT"])
        # '=' + spaces + one of these stays untouched; an A tag there (the start of another valid
        # expression, e.g. "1+1= 2+2=") lets the '=' compute.
        writer.define_class("GUARD_AFTER_SPACES", ["@RAW_DIGIT", "@FW_DIGIT", "@AO", "@BT", "@DT"])
        writer.define_class("SIGN_POINT", list(constants.SIGN_POINT_GLYPHS))
        writer.define_class("DIGIT_ANY", ["@DIGIT_LIKE", "@AV", "@AF_ALL", "@BAV", "@BSV", "@DV", "@BX_ALL"])
        writer.define_class("EQUAL_ANY", [constants.GLYPH_EQUAL, inventory.GLYPH_EQ_TAG_ADDSUB,
                                          inventory.GLYPH_EQ_TAG_DIV])
        writer.define_class("BAD_PREDECESSOR", bad_predecessors(boundary_mode) + [
            "@OPV_ALL", inventory.GLYPH_EQ_ADD, inventory.GLYPH_EQ_SUB, constants.GLYPH_EQ_MUL, "@EQD",
            EQ_LONG[ADD], EQ_LONG[SUB],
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

        # Overflowed + / - expressions: every rod state ZEROS may meet after the top rod.
        writer.define_class("OVERFLOW_ANY", [OVERFLOW[ADD], OVERFLOW[SUB], constants.GLYPH_OVERFLOW_MUL])
        signed_all = [inventory.signed_difference_glyph(value, sign) for sign in inventory.SIGNS
                      for value in inventory.signed_range()]
        writer.define_class("ADDSUB_STATES", ["@RA_ANY", "@RSN_ANY", "@S_ALL", "@SD_ALL",
                                              inventory.GLYPH_SIGN_UNDECIDED] + signed_all
                            + list(inventory.BOTH_EXHAUSTED.values()) + ["@XR_ALL"])

        # Back end: hidden final glyphs, sealed '=', sealed and visible result (D36 chain).
        sealable = list(inventory.HIDDEN_TO_VISIBLE)
        writer.define_class("EQ_SEALABLE", [inventory.GLYPH_EQ_ADD, inventory.GLYPH_EQ_SUB, constants.GLYPH_EQ_MUL, "@EQD",
                                            EQ_LONG[ADD], EQ_LONG[SUB]])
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
        # Tiered rods: the short reads also see ovfA1 / ovfS1 (FETCH_A runs after FETCH_B wrote it);
        # the long reads (suffix _L) see eqAL / eqSL and stopAL / stopSL. Each class is still one
        # contiguous glyph-ID range (tiers_glyph_inventory layout block).
        writer.define_class("WILD_FETCH_B_ADD", ["@BAV", SLOT[ADD], STOP[ADD], "@FB_ADD", OVERFLOW[ADD],
                                                 OVERFLOW_TIER1[ADD], inventory.GLYPH_EQ_ADD])
        writer.define_class("WILD_FETCH_B_SUB", [inventory.GLYPH_EQ_SUB, OVERFLOW_TIER1[SUB], OVERFLOW[SUB], "@FB_SUB",
                                                 STOP[SUB], SLOT[SUB], "@BSV"])
        writer.define_class("WILD_FETCH_A_ADD", [STOP[ADD], "@FB_ADD", OVERFLOW[ADD], OVERFLOW_TIER1[ADD],
                                                 inventory.GLYPH_EQ_ADD, "@OPV_ADD", PAD_A, "@AV"])
        writer.define_class("WILD_FETCH_A_SUB", ["@AV", "@OPV_SUB", inventory.GLYPH_EQ_SUB, OVERFLOW_TIER1[SUB],
                                                 OVERFLOW[SUB], "@FB_SUB", STOP[SUB]])
        long_suffix = tiers_constants.WILDCARD_SUFFIX_LONG
        writer.define_class(f"WILD_FETCH_B_ADD{long_suffix}", [EQ_LONG[ADD], STOP_LONG[ADD], "@WILD_FETCH_B_ADD"])
        writer.define_class(f"WILD_FETCH_B_SUB{long_suffix}", ["@WILD_FETCH_B_SUB", STOP_LONG[SUB], EQ_LONG[SUB]])
        writer.define_class(f"WILD_FETCH_A_ADD{long_suffix}", [EQ_LONG[ADD], STOP_LONG[ADD], "@BAV", SLOT[ADD],
                                                               "@WILD_FETCH_A_ADD"])
        writer.define_class(f"WILD_FETCH_A_SUB{long_suffix}", ["@WILD_FETCH_A_SUB", SLOT[SUB], "@BSV",
                                                               STOP_LONG[SUB], EQ_LONG[SUB]])
        writer.define_class("LAYOUT_DIV", [PAD_A, "@AV", "@OPV_DIV", "@DV", "@EQD_NONZERO",
                                           SLOT[constants.OPERATOR_DIV], "@DA"])
    except Exception as error:
        raise RuntimeError(f"emit_classes failed: {error}") from error


def emit_tag(writer, max_digits):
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
        writer.rule(f"rsub @RAW_DIGIT @OP_RAW_DIV @RAW_DIGIT {constants.GLYPH_EQUAL}' by {inventory.GLYPH_EQ_TAG_DIV}")
        writer.rule(f"rsub @RAW_DIGIT {constants.GLYPH_EQUAL}' by {inventory.GLYPH_EQ_TAG_ADDSUB}")
        writer.rule(f"rsub @OP_RAW_DIV @RAW_DIGIT' {inventory.GLYPH_EQ_TAG_DIV} by @DT")
        writer.rule(f"rsub @RAW_DIGIT' {glyph_list([inventory.GLYPH_EQ_TAG_ADDSUB, '@BT'])} by @BT")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_ADDSUB' @BT by @OPT_ADDSUB")
        # x takes B of any length, position-free like + and - (the grid's top rod catches |B| > N).
        writer.rule("rsub @RAW_DIGIT @OP_RAW_MUL' @BT by @OPT_MUL")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_DIV' @DT by @OPT_DIV")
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
        writer.rule("sub @OPV_MULDIV @DT' by @DV")
        writer.rule(f"sub @DT' by {raw_digits}")
        writer.rule(f"sub @BAV {inventory.GLYPH_EQ_TAG_ADDSUB}' by {inventory.GLYPH_EQ_ADD}")
        writer.rule(f"sub @BSV {inventory.GLYPH_EQ_TAG_ADDSUB}' by {inventory.GLYPH_EQ_SUB}")
        writer.rule(f"sub @BX_ALL {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQ_MUL}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQUAL}")
        for value in DIGITS:
            writer.rule(f"sub dV{value} {inventory.GLYPH_EQ_TAG_DIV}' by eqD{value}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_DIV}' by {constants.GLYPH_EQUAL}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_confirm failed: {error}") from error


def emit_pad(writer, max_digits, addsub_digits):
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
    """
    try:
        writer.begin_lookup(constants.LOOKUP_PAD)
        for position in range(1, max_digits + 1):
            padding_a = " ".join([PAD_A] * (max_digits - position))
            for value in DIGITS:
                writer.rule(f"sub aF{value}_{position} by {padding_a} aV{value}".replace("  ", " "))
        add_slots = " ".join([STOP[ADD]] + [SLOT[ADD]] * addsub_digits)
        sub_slots = " ".join([STOP[SUB]] + [SLOT[SUB]] * addsub_digits)
        div_slots = " ".join([SLOT[constants.OPERATOR_DIV]] * max_digits)
        writer.rule(f"sub {inventory.GLYPH_EQ_ADD} by {inventory.GLYPH_EQ_ADD} {add_slots}")
        writer.rule(f"sub {inventory.GLYPH_EQ_SUB} by {inventory.GLYPH_EQ_SUB} {sub_slots}")
        for value in DIGITS:
            for row_kind, row_cells in mul_grid_rows(max_digits, value).items():
                head = inventory.b_confirmed(row_kind, value)
                writer.rule(f"sub {head} by {head} {' '.join(row_cells)}")
        product_rods = " ".join([constants.GLYPH_TOP_ROD_MUL] + [constants.GLYPH_ROD_MUL] * (2 * max_digits))
        writer.rule(f"sub {constants.GLYPH_EQ_MUL} by {constants.GLYPH_EQ_MUL} {product_rods}")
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


def emit_fetch_b(writer, addsub_digits, long_tier=False):
    """Emit FETCH_B (Type 8, right to left): every + / - rod reads its B digit (D36).

    Tiered rods: the short tier (long_tier False, W = W1) writes the tier-1 overflow ovfA1 / ovfS1
    on its top rod; the long tier (FETCH_B_L, W = W2) also reads with the old top rod ovfA1 as
    column W1+1 (its right neighbour holds a FETCH_A state, so it never takes the exhaustion
    chain and falls through to the digit rules) and its own top rod stopAL writes the real
    overflow ovfA, which ZEROS turns into 'dead'.

    The rods are ``= stop r_W ... r_1``; rod r_k is W+1-k glyphs after '=' and b_k is k glyphs
    before it, so b_k is always W+2 glyphs back (W+1 wildcards between), whatever |A| and |B|.
    Once a rod finds no B digit (it read the operator), B is exhausted, and every rod to its
    left is told so by its processed right neighbour: it never reads further left, so no read
    leaves its own expression. The top rod (column W+1) only reads a B digit when B has more than
    W digits: overflow. When B is shorter, the operator lies inside its window and is not in the
    wildcard class, so the overflow rule cannot match a digit of an earlier expression.

    Args:
        writer: FeaWriter.
        addsub_digits: W (W1 for the short tier, W2 for the long tier).
        long_tier: False for FETCH_B, True for FETCH_B_L.
    """
    try:
        suffix = tiers_constants.WILDCARD_SUFFIX_LONG if long_tier else ""
        writer.begin_lookup(tiers_constants.LOOKUP_FETCH_B_LONG if long_tier else constants.LOOKUP_FETCH_B)
        for operator_key in ADDSUB:
            tag = operator_key.upper()
            confirmed_b = "baV" if operator_key == ADD else "bsV"
            wildcards = repeat_class(f"WILD_FETCH_B_{tag}{suffix}", addsub_digits + 1)
            exhausted = fetched_b_family(operator_key)[-1]
            rods = glyph_list([SLOT[operator_key], OVERFLOW_TIER1[operator_key]]) if long_tier else SLOT[operator_key]
            top_rod = STOP_LONG[operator_key] if long_tier else STOP[operator_key]
            top_overflow = OVERFLOW[operator_key] if long_tier else OVERFLOW_TIER1[operator_key]
            writer.rule(f"rsub {rods}' @FB_{tag}_EXHAUSTED by {exhausted}")
            for value in DIGITS:
                writer.rule(f"rsub {confirmed_b}{value} {wildcards} {rods}' "
                            f"by {fetched_b_family(operator_key)[value]}")
            writer.rule(f"rsub {rods}' by {exhausted}")
            writer.rule(f"rsub @{confirmed_b.upper()} {wildcards} {top_rod}' by {top_overflow}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fetch_b failed: {error}") from error


def emit_fetch_a(writer, addsub_digits, long_tier=False):
    """Emit FETCH_A (Type 8, IgnoreLigatures): every + / - rod reads its A digit (D36).

    Tiered rods: the short tier (W = W1) writes the tier-1 overflow ovfA1 / ovfS1 on its top rod
    when A is longer than W1, and turns '=' into eqAL / eqSL when its top rod holds ovfA1 / ovfS1
    (written here or, when B is long, by FETCH_B): Type 8 reaches '=' after the top rod. The long
    tier (FETCH_A_L, W = W2) reads the columns W1+1 .. W2 that FETCH_B_L left in FB states; at
    column W1+1 the A-exhaustion chain reads column W1's FETCH_A state, which is still valid. Its
    top rod stopAL writes the real overflow ovfA / ovfS.

    The confirmed B digits are GDEF ligatures, so this lookup does not see them: between a_k and
    rod r_k it sees a_{k-1}..a_1, the operator, '=' and the rods r_W+1..r_k+1, i.e. W+2 glyphs, so
    a_k is always W+3 back. The rod becomes the column sum s{a+b} (+) or difference sd{a-b} (-).
    A-exhaustion propagates leftwards exactly as in FETCH_B (the glyph just left of A, in this
    view, is never a confirmed A digit: TAG runs are maximal and B digits always precede '=').
    The top rod reads a digit only when A has more than W digits: overflow. A rod above both
    operands becomes sxx / dxx (D38), which RIPPLE blanks without a nested call.

    Args:
        writer: FeaWriter.
        addsub_digits: W (W1 for the short tier, W2 for the long tier).
        long_tier: False for FETCH_A, True for FETCH_A_L.
    """
    try:
        suffix = tiers_constants.WILDCARD_SUFFIX_LONG if long_tier else ""
        writer.begin_lookup(tiers_constants.LOOKUP_FETCH_A_LONG if long_tier else constants.LOOKUP_FETCH_A)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        for operator_key in ADDSUB:
            tag = operator_key.upper()
            wildcards = repeat_class(f"WILD_FETCH_A_{tag}{suffix}", addsub_digits + 2)
            top_rod = STOP_LONG[operator_key] if long_tier else STOP[operator_key]
            top_overflow = OVERFLOW[operator_key] if long_tier else OVERFLOW_TIER1[operator_key]
            b_values = list(DIGITS) + [0]
            exhausted_outputs = glyph_list([a_exhausted_glyph(operator_key, value) for value in DIGITS]
                                           + [inventory.BOTH_EXHAUSTED[operator_key]])
            writer.rule(f"rsub @FB_{tag}' @AX_{tag} by {exhausted_outputs}")
            for a_value in DIGITS:
                outputs = glyph_list([column_value(operator_key, a_value, b_value) for b_value in b_values])
                writer.rule(f"rsub aV{a_value} {wildcards} @FB_{tag}' by {outputs}")
            writer.rule(f"rsub @FB_{tag}' by {exhausted_outputs}")
            read_class = "@S_READ" if operator_key == ADD else "@SD_READ"
            writer.rule(f"rsub @AV {wildcards} {top_rod}' {read_class} by {top_overflow}")
            if not long_tier:
                equal_glyph = inventory.GLYPH_EQ_ADD if operator_key == ADD else inventory.GLYPH_EQ_SUB
                writer.rule(f"rsub {equal_glyph}' {OVERFLOW_TIER1[operator_key]} by {EQ_LONG[operator_key]}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fetch_a failed: {error}") from error


def emit_expand(writer, tier1_digits, addsub_digits):
    """Emit EXPAND (Type 2, forward, right after FETCH_A): the long tier of a + / - expression.

    ``eqAL -> eqAL stopAL slotA x (W2-W1-1)``. Afterwards the layout is
    ``eqAL stopAL slot x (W2-W1-1) ovfA1 r_W1 .. r_1``: column c sits at '=' + (W2+2-c) for every c,
    so FETCH_B_L / FETCH_A_L read columns W1+1 .. W2+1 at the constant W2 distances, and columns
    1..W1 keep the FETCH_A states the short tier gave them (read at the W1 distances, which were
    right then). Only expressions with an operand longer than W1 ever reach this lookup's input.

    Args:
        writer: FeaWriter.
        tier1_digits: W1 (short tier).
        addsub_digits: W2 (long tier, the operand limit of + and -).
    """
    try:
        writer.begin_lookup(tiers_constants.LOOKUP_EXPAND)
        for operator_key in ADDSUB:
            inserted = " ".join([STOP_LONG[operator_key]] + [SLOT[operator_key]] * (addsub_digits - tier1_digits - 1))
            writer.rule(f"sub {EQ_LONG[operator_key]} by {EQ_LONG[operator_key]} {inserted}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_expand failed: {error}") from error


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
        undecided_left = glyph_list([STOP[SUB], STOP_LONG[SUB], inventory.BOTH_EXHAUSTED[SUB],
                                     inventory.GLYPH_SIGN_UNDECIDED])
        writer.begin_lookup(constants.LOOKUP_LOCAL)
        writer.rule(f"sub {undecided_left} @SD_ALL' by {glyph_list(from_undecided)}")
        for sign in inventory.SIGNS:
            outputs = [inventory.signed_difference_glyph(value, sign) for value in state_values]
            writer.rule(f"sub @SG_{sign} @SD_ALL' by {glyph_list(outputs)}")
        for divisor in NONZERO:
            writer.rule(f"sub eqD{divisor} @DA' lookup DIV_{divisor}_0")
            for remainder in range(divisor):
                writer.rule(f"sub @Q_{divisor}_{remainder} @DA' lookup DIV_{divisor}_{remainder}")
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
        for top_glyph in (STOP[ADD], STOP_LONG[ADD], inventory.BOTH_EXHAUSTED[ADD]):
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
        writer.rule(f"rsub {STOP_LONG[SUB]}' by {BLANK}")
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
        writer.rule(f"sub {glyph_list([inventory.GLYPH_EQ_ADD, EQ_LONG[ADD], BLANK])} @RA_ZERO' @RA_ANY by {BLANK}")
        sub_left = glyph_list([inventory.GLYPH_EQ_SUB, EQ_LONG[SUB], BLANK])
        writer.rule(f"sub {sub_left} @RSN_ZERO' @RN_NONZERO by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {sub_left} @RSN_ZERO' @RSN_ANY by {BLANK}")
        # The most significant digit column is nonzero: the minus goes on the blank rod before it
        # (there always is one: the top rod, column W+1, never holds a digit).
        writer.rule(f"sub {BLANK}' @RN_NONZERO by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {glyph_list([constants.GLYPH_EQ_MUL, BLANK])} {inventory.rod_digit(0)}' @XR_ALL by {BLANK}")
        writer.rule(f"sub {glyph_list(['@EQD_NONZERO', BLANK])} @Q_ZERO' @Q_ALL by {BLANK}")
        add_targets = [hidden_digit(value) for value in DIGITS for _carry in range(2)]
        writer.rule(f"sub @RA_ANY' by {glyph_list(add_targets)}")
        sub_targets = [hidden_digit(value) for _prefix in ("rs", "rn") for value in DIGITS for _borrow in range(2)]
        writer.rule(f"sub @RSN_ANY' by {glyph_list(sub_targets)}")
        writer.rule(f"sub @XR_ALL' by {glyph_list([hidden_digit(value) for value in DIGITS])}")
        div_targets = [hidden_digit(digit) for divisor in NONZERO for _remainder in range(divisor) for digit in DIGITS]
        writer.rule(f"sub @Q_ALL' by {glyph_list(div_targets)}")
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
        ligatures = inventory.family("baV") + inventory.family("bsV") + [BLANK] + mul_b_digits()
        marks = [constants.GLYPH_COMBINING_MARK] + mul_mark_cells()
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
            for lookup_name in tiers_constants.TOP_LEVEL_LOOKUPS:
                if lookup_name not in constants.DISPLAY_LOOKUPS:
                    writer.line(f"{INDENT}lookup {lookup_name};")
            writer.line(f"}} {feature_tag};")
        writer.line(f"feature {constants.BEAD_FEATURE_TAG} {{")
        for lookup_name in constants.DISPLAY_LOOKUPS:
            writer.line(f"{INDENT}lookup {lookup_name};")
        writer.line(f"}} {constants.BEAD_FEATURE_TAG};")
    except Exception as error:
        raise RuntimeError(f"emit_features failed: {error}") from error


def generate_fea(max_digits, boundary_mode=constants.BOUNDARY_LOOSE, addsub_digits=None, tier1_digits=None):
    """Return (feature-file text, FeaWriter) for the whole calculator.

    Args:
        max_digits: N, maximum digits per operand of x and /.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        addsub_digits: W2, maximum digits per operand of + and - (default DEFAULT_ADDSUB_DIGITS).
        tier1_digits: W1, rods of the short tier every + / - expression gets (default
            tiers_constants.DEFAULT_TIER1_DIGITS); 1 <= W1 < W2.
    """
    try:
        if boundary_mode not in constants.BOUNDARY_MODES:
            raise ValueError(f"unknown boundary mode {boundary_mode!r}")
        if addsub_digits is None:
            addsub_digits = constants.DEFAULT_ADDSUB_DIGITS
        if tier1_digits is None:
            tier1_digits = tiers_constants.DEFAULT_TIER1_DIGITS
        if not 1 <= tier1_digits < addsub_digits:
            raise ValueError(f"need 1 <= W1 < W2, got W1={tier1_digits} W2={addsub_digits}")
        writer = FeaWriter()
        for script_tag, language_tag in constants.LANGUAGE_SYSTEMS:
            writer.line(f"languagesystem {script_tag} {language_tag};")
        emit_classes(writer, max_digits, boundary_mode)
        emit_nested_lookups(writer)
        emit_glue(writer)
        emit_tag(writer, max_digits)
        emit_confirm(writer, max_digits, boundary_mode)
        emit_pad(writer, max_digits, tier1_digits)
        emit_copy_a(writer, max_digits)
        emit_fetch_b(writer, tier1_digits)
        emit_fetch_a(writer, tier1_digits)
        emit_expand(writer, tier1_digits, addsub_digits)
        emit_fetch_b(writer, addsub_digits, long_tier=True)
        emit_fetch_a(writer, addsub_digits, long_tier=True)
        emit_mul_fill_a0(writer, max_digits)
        emit_mul_fill_a(writer, max_digits)
        emit_mul_csa(writer, max_digits)
        emit_mul_carry(writer)
        emit_mul_read(writer, max_digits)
        emit_local(writer)
        emit_ripple(writer)
        emit_remainder(writer)
        emit_zeros(writer)
        emit_seal(writer)
        emit_reveal(writer)
        emit_beads(writer)
        glyph_order = [spec.name for spec in inventory.build_inventory(max_digits)]
        emit_closure(writer, glyph_order)
        emit_gdef(writer, glyph_order)
        emit_features(writer)
        return writer.text(), writer
    except Exception as error:
        raise RuntimeError(f"generate_fea(N={max_digits}) failed: {error}") from error
