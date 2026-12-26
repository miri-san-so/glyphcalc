"""Generate the GlyphCalc GSUB program (OpenType feature-file text), v2 (decision D36) with the
multi-digit multiplication grid (decision D43, research/v2-multiply.md) and the v2 syntax for
+ and - (decimals, a negative first operand, chains: decisions D-SYNTAX / D-CHAIN, research/v2-syntax.md).

Engine: + and - use fixed result rods read at constant distances (research/05 §4.1). Every chain
operand is padded to exactly F fraction glyphs (PAD_OPERANDS), so all points line up and rod k
reads glyph k of operand t at one distance; operand t is hidden after FETCH_t through the GDEF
ligature class, so the next pass reads operand t+1 at distance + 1. Digits carry their term sign,
so the rods hold signed column sums that NORMALIZE turns into signed digits with carries; LOCAL,
RIPPLE and ZEROS are the v1 subtraction back end. x and / keep the padded fixed frame of
research/06 (decision D19). Syntax (no spaces inside an expression):

    [s]n op n [op n [op n]] =      n: 1..W digits, then optionally '.' and 1..F digits (W = 160, F = 8)
                                   op: + - \u2212, s: - \u2212 (M = 4 operands at most)
                                   two consecutive ASCII '-' operators: no result (dates, phone numbers)
                                   result: exact, scale = the longest fraction, may be negative
    A*B=  A\u00d7B=              A: 1..N digits, B: 1..N digits (soroban grid, all Type 8)
    A/d=  A\u00f7d=              exact decimal quotient (D55): the integer quotient, then, when the
                                   remainder is not 0, '.' and the fraction digits, the repetend
                                   drawn with a bar (`10/3=3.3` with the last 3 barred); 'E' when d = 0.
                                   ss02 (display) shows the v2 remainder form instead (`17/5=3r2`)

Pipeline (top-level lookups, executed in this order, each one pass over the line). All of them
are registered under the rlig feature only (decision D25).

    0 GLUE       Type 6, L->R  identity match on every adjacent pair of covered glyphs, so HarfBuzz
                               marks them unsafe-to-break and Chrome reshapes the whole expression
                               while the user types (decision D26)
    1 TAG        Type 8, R->L  guard '=' followed by a digit, by '=', by [sign][point]digit, or by
                               spaces (any number) and such a number unless an expression starts
                               there; tag '=', the operands, points and operators of a chain (by
                               operand index t from the right; a point only with 1..F digits after
                               it), a leading sign, and the A digits of x and / (with their position)
    2 CONFIRM    Type 6, L->R  check the left boundary of the leftmost element (loose or strict, see
                               below); revert malformed chains to the raw glyphs (the revert
                               cascades through the whole expression); record the term sign in
                               every digit and point (hyphen guard: two ASCII '-' operators revert)
   2a PAD_OPERANDS Type 6 + 2  + and -: pad every operand to F fraction glyphs (a virtual point for
                               an integer), one nested call per operand
    3 PAD        Type 2        x, /: left-pad A to exactly N digits with zero-width zeros; /: insert
                               N result slots; x: insert a row of N+1 cells after every B digit
                               and the top rod + 2N product rods after '='; + and -: insert the sign
                               slot, the top rod and R = W+F+1 rods
    4 COPY_A     Type 6, L->R  /: every slot reads its A digit from a fixed backtrack distance
    5 FETCH_t    Type 8, R->L  + and -, t = 1..M, IgnoreLigatures (operands < t hidden): rod k reads
                               glyph k of operand t at distance R+t+2 and adds its signed value;
                               once operand t is exhausted every rod to the left is too; the top rod
                               reading a digit means an integer part is too long (overflow); then
                               operand t is hidden
   5b NORMALIZE  Type 8, R->L  + and -: column sums -> signed digit and carry; rods no operand
                               reached become the blank bq
   7a MUL_FILL_A0 Type 8, view x: the cells of row 0 (next to '=') read a_{k'} at view distance N+2
                               (view = IgnoreLigatures IgnoreMarks: B digits and the other rows
                               are hidden)
   7b MUL_FILL_A  Type 8, R->L x: every other row reads a_{k'} from the row to its right (distance N+2)
   7c MUL_CSA     Type 8, R->L x: row-ripple accumulation, least significant row first (v3.4,
                               research/mul-ripple.md): a cell reads the carry of its right neighbour
                               (distance 1, same row, already rewritten) and the digit of the previous
                               row (distance N+1), and holds its final digit and its carry out. A
                               `--mul-grid csa` build keeps v3.3's carry-save rule (low at N+1, high at
                               N+2) and then
   7d MUL_CARRY   Type 8, R->L x: (csa builds only) carry ripple along the top row
   7e MUL_READ    Type 8, view x: product rod c reads column c at view distance 2N+2 (row tails for
                               the low columns, the top row for the others); the top rod reads a
                               cell only when B has more than N digits (overflow)
    7 LOCAL      Type 6, L->R  + - : sign of the result (first non-zero column decides)
                               / : remainder transducer, one quotient digit per slot
    8 RIPPLE     Type 8, R->L  + - : magnitude with borrow (the point passes it on)
    9 REMAINDER  Type 6 + 2    / : append the division point (it carries the remainder r) and the
                               exact fraction of r/d, repetend barred, when r is not 0 (D55; one
                               multiple substitution per expression)
   10 ZEROS      Type 6, L->R  blank leading result zeros; put '-' in front of a negative result;
                               normalise every result state to a hidden final glyph h{v}; an
                               overflowed + / - expression becomes all 'dead' (never sealed)
  10a REMFORM_JOIN  Type 4    ss02 only (D55): hidden division point + fraction -> one hidden
                               ligature (still invisible: a ligature cut by a HarfBuzz >= 12 abort
                               leaves its first glyph replaced and the rest in place, so it must
                               not run on visible glyphs; the abort also stops SEAL)
  10b REMFORM_SPLIT Type 2    ss02 only: that ligature -> hRem + the remainder digit (v2 glyphs)
   11 SEAL       Type 6        last forward pass: '=' of a finished expression becomes eqDone, every
                               hidden result glyph after it is sealed, and the LAST one becomes
                               visible (so the end is only marked if the whole result was sealed)
   12 REVEAL     Type 8, R->L  a sealed glyph whose right neighbour is visible becomes visible; one
                               whose right neighbour is still hidden (SEAL was cut inside that
                               expression) becomes hidden again (D51)
  12a BEADS      Type 1        ss01 only (display, D39): visible result digits -> soroban rods
   13 CLOSURE    Type 3        zero -> alternates [zero, every other glyph]; rlig selects alternate
                               0, so it is a no-op when shaping. It exists for subsetters:
                               hb-subset's GSUB closure is bounded in depth and otherwise drops
                               ~400 deep pipeline glyphs, which silently loses long results

Tiered rods (v3 item 2.7 prototype, research/v3-tiers-v2.md; only with tier1_digits = W1, off by
default, and then the program is main's unchanged):

    3  PAD        + and -: the sign slot, the top rod and only R1 = W1+F+1 value rods (short tier)
    5  FETCH_t    as above with W = W1 (distance R1+t+2); the top rod reading a digit writes ovf1
                  (the expression needs the long tier); operand t is hidden as its own hd{t}* family
   5c EXPAND     Type 2: ovf1 -> topL vL x (R-R1); rod k is then at '=' + R+3-k, as in main
   5d UNHIDE     Type 1: hd{t}* -> the confirmed glyphs again (same look), every operand
   5e FETCH_tL   Type 8, IgnoreLigatures: main's FETCH_t on the long rod family only (columns
                  R1+1..R, topL = column R+1 reads the real overflow ovfC); re-hides operand t
   5b NORMALIZE  also normalises the long rod family; ZEROS kills, and LOCAL treats as undecided, an
                  ovf1 that EXPAND never replaced

Abort safety (decision D33, revised by D51): every computed glyph is empty and zero-width until
SEAL. HarfBuzz 12.0-15.1 stop forward lookups after a budget abort but still run Type 8 lookups, so
REVEAL still runs; it only uncovers glyphs to the left of a visible END glyph, which only SEAL (the
last forward pass) writes, and only after it has sealed that expression's whole result from its '='.
SEAL can only have started if every earlier forward pass finished, and if it is cut off in the
middle of an expression that expression has no END: REVEAL hides its sealed glyphs again, so it
shows no result. CoreText's growth cap (D29) skips SEAL as well and fails the same way.
HarfBuzz 15.2 and later stop EVERY lookup at an abort, Type 8 included, and mid-pass: SEAL or REVEAL
can stop at any glyph and nothing runs after it. So a sealed glyph is not empty: it draws a block
at digit width (D51), crossed by a white X since D54. Whatever glyph the abort hits, each expression shows its whole result,
nothing, or blocks followed by the true last digits of its result (`129+871=▮000`): never a number
that is not its result. A finished shaping never contains a block (REVEAL has uncovered or re-hidden
every sealed glyph). No GSUB construction can make the reveal itself atomic (see D51).

Left boundary of A, or of a chain's sign (RT1-1, RT1-2):
    loose   A is invalid after any covered glyph except a space; a space counts as a boundary
            unless a digit precedes it (`1 000+1=` is not an expression). Start of run is valid.
    strict  A is valid only after a space (not preceded by a digit) or an '=' sentinel in the
            same run (`=129+871=`). Start of run is invalid, so a run split inside A can only
            make the result disappear.

Layout safety (D19): each operator has its own slot glyph, and the wildcards of every long read
only match glyphs that can occur inside a validated expression of that operator, so a read can
never cross into a neighbouring expression or pick up another operator's state. For + and - this
is what makes the top-rod overflow test sound: when an integer part is shorter than W, a glyph of
another operand (or of '=') lies inside the read window and is not in the FETCH_t wildcard class.
"""

import bead_glyphs
import constants
import div_grid
import div_serial
import glyph_inventory as inventory
import mul_register

DIGITS = inventory.DIGIT_VALUES
NONZERO = inventory.NONZERO_DIGITS
SLOT = inventory.GLYPH_SLOT
PAD_A = inventory.GLYPH_PAD_A
BLANK = inventory.GLYPH_BLANK
MUL = constants.OPERATOR_MUL
INDENT = "    "
CLASS_REFERENCE = "@"


def division():
    """Return the division module of the build: div_serial (the v4 serial path, D68, `--div-path serial`) or
    div_grid (the K grid, `--div-path grid`). Both offer the same hooks."""
    try:
        return div_serial if constants.serial_path() else div_grid
    except Exception as error:
        raise RuntimeError(f"division failed: {error}") from error


def grid_equal_tags(div_digits):
    """Return the tagged '=' forms of the multi-digit division (EQUAL_ANY): the grid's kdEqT, or the serial path's
    kdEqT{b} for b = 2..20; none without it.

    Args:
        div_digits: K of a grid build, or None.
    """
    try:
        if not div_digits:
            return []
        return div_serial.equal_tag_forms() if constants.serial_path() else [constants.KDIV_GLYPH_EQ_TAG]
    except Exception as error:
        raise RuntimeError(f"grid_equal_tags failed: {error}") from error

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
            self.classes = {}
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
            self.classes[class_name] = list(members)
        except Exception as error:
            raise RuntimeError(f"define_class({class_name}) failed: {error}") from error

    def expand_class(self, class_name):
        """Return the glyph names of a class defined so far, with nested @class references expanded.

        Args:
            class_name: class name without the @.
        """
        try:
            glyphs = []
            for member in self.classes[class_name]:
                if member.startswith(CLASS_REFERENCE):
                    glyphs.extend(self.expand_class(member[len(CLASS_REFERENCE):]))
                else:
                    glyphs.append(member)
            return glyphs
        except Exception as error:
            raise RuntimeError(f"expand_class({class_name}) failed: {error}") from error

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


def emit_classes(writer, max_digits, boundary_mode, glyph_order, tier1_digits=None, div_digits=None,
                 div_trim=False, copy_null=None):
    """Emit every named glyph class used by the lookups.

    Args:
        writer: FeaWriter.
        max_digits: N (x and / operand width; + and - have no per-width classes).
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        glyph_order: every glyph name of the font, in order (RT5-A1's catch-all classes).
        tier1_digits: W1 of the tiered rods (D56), or None (v2's single frame).
        div_digits: K of the multi-digit division grid (v3 item 2.1, D58), or None.
        div_trim: the v3-compact grid trims (research/v3-compact.md).
        copy_null: constants.COPY_NULL_CHOICES (speed-copy, research/speed-copy.md).
    """
    try:
        mul_ops = operator_raw_glyphs(constants.OPERATOR_MUL)
        div_ops = operator_raw_glyphs(constants.OPERATOR_DIV)
        muldiv_ops = mul_ops + div_ops
        writer.define_class("RAW_DIGIT", constants.DIGIT_NAMES)
        emit_mul_classes(writer)

        # Operand tags of x and / (A carries its position: it is padded to N).
        for position in range(1, max_digits + 1):
            writer.define_class(f"AT_{position}", inventory.positioned("aT", position))
        writer.define_class("ALL_AT", inventory.all_positioned("aT", max_digits))
        writer.define_class("AF_ALL", inventory.all_positioned("aF", max_digits))
        for prefix in ("aO", "aV", "dT", "dV", "da"):
            writer.define_class(prefix.upper(), inventory.family(prefix))
        writer.define_class("A_TAGS", ["@ALL_AT"])
        writer.define_class("A_VALID", ["@AV", "@AF_ALL"])

        # Operators of x and / and '='.
        writer.define_class("OP_RAW_MUL", mul_ops)
        writer.define_class("OP_RAW_DIV", div_ops)
        writer.define_class("OP_RAW_MULDIV", muldiv_ops)
        writer.define_class("OPT_MULDIV", [inventory.operator_tag(glyph) for glyph in muldiv_ops])
        writer.define_class("OPT_ALL", [inventory.operator_tag(glyph) for glyph in muldiv_ops])
        writer.define_class("OP_RAW_ALL", muldiv_ops)
        writer.define_class("OPV_ALL", [inventory.operator_confirmed(glyph) for glyph in muldiv_ops])
        writer.define_class("OPV_MUL", [inventory.operator_confirmed(glyph) for glyph in mul_ops])
        writer.define_class("OPV_DIV", [inventory.operator_confirmed(glyph) for glyph in div_ops])
        writer.define_class("OPV_MULDIV", ["@OPV_MUL", "@OPV_DIV"])
        grid_equal_forms = division().equal_forms() if div_digits else []
        writer.define_class("EQD", inventory.family("eqD") + grid_equal_forms)
        writer.define_class("EQD_NONZERO", inventory.family("eqD", NONZERO))

        # Back-end state classes (shared names with v1: sg, rs, rn, q).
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
        writer.define_class("RSN_ANY", [f"{prefix}{value}_{borrow}" for prefix in ("rs", "rn")
                                        for value in DIGITS for borrow in range(2)])
        writer.define_class("RN_ANY", [f"rn{value}_{borrow}" for value in DIGITS for borrow in range(2)])
        writer.define_class("RSN_BORROW1", [f"{prefix}{value}_1" for prefix in ("rs", "rn") for value in DIGITS])
        writer.define_class("RSN_ZERO", ["rs0_0", "rs0_1", "rn0_0", "rn0_1"])
        writer.define_class("RN_NONZERO", [f"rn{value}_{borrow}" for value in NONZERO for borrow in range(2)])

        # + - chains (D-SYNTAX, D-CHAIN).
        emit_chain_classes(writer, boundary_mode, tier1_digits)
        # v3 item 2.1: the multi-digit division grid (its B tags and digits join the guard classes).
        grid_tags, grid_digits, grid_operators = [], [], []
        if div_digits:
            division().emit_classes(writer, max_digits, div_digits, div_trim, copy_null)
            grid_tags, grid_digits, grid_operators = ["@KDT_ALL"], ["@KDV_ALL"], ["@KDOP"]

        # Guard and boundary classes.
        writer.define_class("GLUE_ALL", covered_glyphs())
        writer.define_class("FW_DIGIT", constants.FULLWIDTH_DIGIT_NAMES)
        # Digits of other notations (RT4-A9): never computed, but digit-like for every guard.
        # RT5-A2: the number forms (vulgar fractions, Roman numerals, infinity) are digit-like too.
        writer.define_class("FOREIGN_DIGIT", constants.FOREIGN_DIGIT_NAMES + constants.NUMBER_FORM_NAMES)
        writer.define_class("DIGIT_LIKE", ["@RAW_DIGIT", "@FW_DIGIT", "@FOREIGN_DIGIT", "@ALL_AT", "@AO", "@DT",
                                           "@XANY_ALL"] + grid_tags)
        # '=' + spaces + one of these stays untouched. The leftmost element of another expression
        # there (an A tag of x or /, a digit of a chain operand t >= 2, a chain's sign) lets the
        # '=' compute ("1+1= 2+2=", "2+2= -3+5="); operand 1 of a chain can never be leftmost.
        writer.define_class("GUARD_AFTER_SPACES", ["@RAW_DIGIT", "@FW_DIGIT", "@FOREIGN_DIGIT", "@AO", "@DT",
                                                   "@XANY_1"] + grid_tags)
        # D42 widened by RT4-A3: across spaces a raw sign, point, dash or currency sign and then a
        # digit is a written answer. A TAGGED sign there is the leftmost element of another chain
        # (D-SYNTAX: `2+2= -3+5=` computes both), so it is not in this class.
        writer.define_class("SIGN_POINT", list(constants.SIGN_POINT_GLYPHS))
        # RT4-A3: directly after '=', every visible glyph followed by a digit is a written answer.
        # A tagged sign there guards too: no expression starts right after '=' (loose: '=' is a bad
        # predecessor; strict: RT4-A8, '=' after a digit is no sentinel).
        writer.define_class("GUARD_VISIBLE", [glyph for glyph in covered_glyphs() if glyph != constants.GLYPH_SPACE]
                            + ["@SGT"])
        # RT5-A4: '=', one visible glyph, then a sign or point and a digit is a written answer too
        # (`7-9=(-2)`, `2+2=$-3+5=`, `7-9=–.5`). A tagged sign there starts no expression either.
        writer.define_class("GUARD_SECOND", ["@SIGN_POINT", "@SGT"])
        writer.define_class("GUARD_SIGN_ANY", ["@GUARD_SIGN_RAW", "@SGT"])
        writer.define_class("POINT_LIKE", list(constants.POINT_LIKE_GLYPHS))
        writer.define_class("DIGIT_ANY", ["@DIGIT_LIKE", "@AV", "@AF_ALL", "@DV", "@BX_ALL", "@CD_ALL"]
                            + grid_digits)
        # RT4-A1: a space run after one of these is never the left boundary of an expression (spD chain);
        # this also covers a chain's leading sign (`- 5+3=`, `10 - 3+2=`, `1 - -3+5=` do not compute).
        writer.define_class("SPACE_RUN_BLOCKER", ["@DIGIT_ANY"] + list(constants.SPACE_RUN_BLOCKER_GLYPHS))
        writer.define_class("TIMES_LETTER", list(constants.TIMES_LETTER_GLYPHS))
        # RT5-A1: what may stand before the space run in front of a chain's leading sign.
        space_states = [constants.GLYPH_SPACE] + list(constants.SPACE_STATE_GLYPHS)
        equal_forms = [constants.GLYPH_EQUAL, inventory.GLYPH_EQ_CHAIN, constants.GLYPH_EQ_MUL, "@EQD"]
        writer.define_class("WORD_LETTER", list(constants.WORD_LETTER_GLYPHS))
        # .notdef is in none of these classes: an uncovered default-ignorable (ZWSP, a .notdef glyph) must
        # stay transparent to the context match, and any other uncovered glyph matches no rule, so the
        # catch-all treats it as a hard boundary (a browser starts a new run there).
        writer.define_class("SIGN_HARD", space_states + equal_forms + list(constants.HARD_PUNCTUATION_GLYPHS))
        word_start = set([constants.NOTDEF] + space_states + list(constants.HARD_PUNCTUATION_GLYPHS)
                         + list(constants.WORD_LETTER_GLYPHS) + [constants.GLYPH_EQUAL, inventory.GLYPH_EQ_CHAIN,
                                                               constants.GLYPH_EQ_MUL] + inventory.family("eqD")
                         + grid_equal_forms)
        writer.define_class("NOT_WORD_START", [name for name in glyph_order if name not in word_start])
        writer.define_class("ANY_GLYPH", [name for name in glyph_order if name != constants.NOTDEF])
        writer.define_class("EQUAL_ANY", [constants.GLYPH_EQUAL, inventory.GLYPH_EQ_TAG_ADDSUB,
                                          inventory.GLYPH_EQ_TAG_DIV]
                            + (grid_equal_tags(div_digits)))
        writer.define_class("BAD_PREDECESSOR", bad_predecessors(boundary_mode) + [
            "@OPV_ALL", constants.GLYPH_EQ_MUL, "@EQD", "@CHAIN_CONFIRMED",
        ] + grid_operators)

        # Overflowed expressions: every result state ZEROS may meet after the overflow rod.
        overflow_any = [inventory.GLYPH_OVERFLOW_ROD, constants.GLYPH_OVERFLOW_MUL]
        if mul_register.is_register():
            overflow_any.remove(constants.GLYPH_OVERFLOW_MUL)   # v4 (D67): the register has no overflow rod
        if tier1_digits is not None:
            # Tiers: an ovf1 that EXPAND never replaced (research/v3-tiers-v2.md §3, second line of defence).
            overflow_any.append(inventory.GLYPH_TIER1_OVERFLOW)
        writer.define_class("OVERFLOW_ANY", overflow_any)
        writer.define_class("DEAD_CASCADE", ["@DIGIT_RES", "@POINT_RESULT", "@XR_ALL"])

        # Back end: hidden final glyphs, sealed '=', sealed and visible result (D36 chain).
        sealable_equals = [inventory.GLYPH_EQ_CHAIN, constants.GLYPH_EQ_MUL, "@EQD"]
        if mul_register.is_register():
            sealable_equals.insert(2, constants.GLYPH_EQ_MUL_DONE)   # v4 (D67): x's '=' once its register is final
        writer.define_class("EQ_SEALABLE", sealable_equals)
        hidden_finals, sealed_finals, visible_finals = final_glyph_families(div_digits)
        writer.define_class("HIDDEN_FINAL", hidden_finals)
        writer.define_class("VISIBLE_FINAL", visible_finals)
        writer.define_class("SEALABLE", hidden_finals)
        writer.define_class("SEALED_OF_SEALABLE", sealed_finals)
        writer.define_class("END_OF_SEALABLE", visible_finals)
        writer.define_class("SEAL_LEFT", [inventory.GLYPH_EQ_DONE, "@SEALED_OF_SEALABLE"])
        writer.define_class("SEALED_DIGIT", sealed_finals)
        writer.define_class("LAYOUT_DIV", [PAD_A, "@AV", "@OPV_DIV", "@DV", "@EQD_NONZERO",
                                           SLOT[constants.OPERATOR_DIV], "@DA"])
        if mul_register.is_register():
            mul_register.emit_classes(writer, max_digits)   # v4 (D67): the register's classes
    except Exception as error:
        raise RuntimeError(f"emit_classes failed: {error}") from error


def final_glyph_families(div_digits=None):
    """Return (hidden, sealed, visible) final result glyph lists, index-aligned (SEAL and REVEAL).

    The multi-digit division grid adds its empty result glyph (a leading zero of the remainder after
    'r', so the result stays one unbroken run of result glyphs), the barred digits 0 and 9 and the cut
    marker (display option (c), research/v3-div-v2.md).

    Args:
        div_digits: K of the multi-digit division grid, or None (main).
    """
    try:
        hidden = list(inventory.HIDDEN_TO_VISIBLE)
        sealed = [inventory.HIDDEN_TO_SEALED[name] for name in hidden]
        visible = [inventory.HIDDEN_TO_VISIBLE[name][0] for name in hidden]
        if div_digits:
            grid_hidden, grid_sealed, grid_visible = division().final_glyph_extras()
            hidden += grid_hidden
            sealed += grid_sealed
            visible += grid_visible
        return hidden, sealed, visible
    except Exception as error:
        raise RuntimeError(f"final_glyph_families({div_digits}) failed: {error}") from error


def emit_tag(writer, max_digits, div_digits=None):
    """Emit TAG (Type 8, right to left). First matching rule wins at each glyph.

    Lookahead in a Type 8 pass sees glyphs already rewritten by this pass, so the position tag
    of each A digit of x and / is the tag of its right neighbour plus one. A + - chain is tagged
    by operand index t counted from the right (t = 1 is the last operand; its digits are also B
    of x): digits right of any point xT{t}, the point ptT{t} (only when 1..F digits follow it), the
    integer digits left of it xI{t}, the operator oT{t} left of operand t, and a leading sign sgT
    (D-SYNTAX). The '=' guard must list every tagged digit form too (research/06: ``8/2=9/3=``).

    '=' directly followed by a digit, '=', a combining mark (RT4-A2), [sign]point digit, or ANY
    visible glyph and then a digit (RT4-A3, a tagged sign included) is always guarded. '=' followed
    by spaces (any number, via the spG chain, D40) is guarded when a raw digit (or an operand-1
    tag), or a raw sign / point / dash / currency sign and a digit, comes next: a tagged leftmost
    element there means a valid expression starts after the spaces ("1+1= 2+2=", "2+2= -3+5="
    compute both; only - and U+2212 are tagged as a chain's sign).

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K of the multi-digit division grid (B of 2..K digits is tagged too), or None.
    """
    try:
        equal = constants.GLYPH_EQUAL
        space = constants.GLYPH_SPACE
        space_guard = constants.GLYPH_SPACE_BEFORE_DIGIT
        space_sign = constants.GLYPH_SPACE_BEFORE_SIGN
        period = constants.GLYPH_PERIOD
        writer.begin_lookup(constants.LOOKUP_TAG)
        writer.rule(f"rsub {equal}' @DIGIT_LIKE by {equal}")
        writer.rule(f"rsub {equal}' @EQUAL_ANY by {equal}")
        # RT4-A2/A10: '=' followed by a combining mark ('=' + U+0338 is a decomposed U+2260;
        # CGJ, a strike-through) is not an '=' a reader sees: it stays untouched.
        writer.rule(f"rsub {equal}' {constants.GLYPH_COMBINING_MARK} by {equal}")
        # A signed or decimal number after '=' is a written answer (D42): '=' stays untouched,
        # directly or across spaces. RT4-A3 widens the direct case to ANY visible glyph then a
        # digit (`5+3=$9`, `2+2=,5`, `1+1=>2`, `3-5=–2`); D-SYNTAX adds [sign]point digit (`2+2=-.5`).
        writer.rule(f"rsub {equal}' @GUARD_VISIBLE @DIGIT_LIKE by {equal}")
        writer.rule(f"rsub {equal}' @GUARD_SIGN_RAW @POINT_LIKE @DIGIT_LIKE by {equal}")
        # RT5-A4: one visible glyph, then [sign] or [sign]point, then a digit (`7-9=(-2)`, `=(−.5)`).
        writer.rule(f"rsub {equal}' @GUARD_VISIBLE @GUARD_SECOND @DIGIT_LIKE by {equal}")
        writer.rule(f"rsub {equal}' @GUARD_VISIBLE @GUARD_SIGN_ANY @POINT_LIKE @DIGIT_LIKE by {equal}")
        writer.rule(f"rsub {space}' @SIGN_POINT @DIGIT_LIKE by {space_guard}")
        writer.rule(f"rsub {space}' @GUARD_SIGN_RAW @POINT_LIKE @DIGIT_LIKE by {space_guard}")
        # Space runs of any length (D40): every space with a guard digit to its right across spaces
        # becomes spG, so '=' only has to look at the glyph next to it.
        writer.rule(f"rsub {space}' @GUARD_AFTER_SPACES by {space_guard}")
        writer.rule(f"rsub {space}' {space_guard} by {space_guard}")
        # RT5-A1: every space of a run right before a tagged sign becomes spS; CONFIRM decides from
        # the glyph before the run whether the signed chain may start there.
        writer.rule(f"rsub {space}' @SGT by {space_sign}")
        writer.rule(f"rsub {space}' {space_sign} by {space_sign}")
        writer.rule(f"rsub {equal}' {space_guard} by {equal}")
        writer.rule(f"rsub @RAW_DIGIT @OP_RAW_DIV @RAW_DIGIT {equal}' by {inventory.GLYPH_EQ_TAG_DIV}")
        if div_digits:
            division().emit_tag_equal_rules(writer, div_digits)
        writer.rule(f"rsub @RAW_DIGIT {equal}' by {inventory.GLYPH_EQ_TAG_ADDSUB}")
        writer.rule(f"rsub @OP_RAW_DIV @RAW_DIGIT' {inventory.GLYPH_EQ_TAG_DIV} by @DT")
        if div_digits:
            division().emit_tag_digit_rules(writer, div_digits)
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
            right_end = (inventory.GLYPH_EQ_TAG_ADDSUB if operand_index == 1 else f"@OT_{operand_index - 1}")
            writer.rule(f"rsub @RAW_DIGIT' [{right_end} @XT_{operand_index}] by @XT_{operand_index}")
            for fraction_length in range(1, constants.DEFAULT_FRACTION_DIGITS + 1):
                run = repeat_class(f"XT_{operand_index}", fraction_length)
                writer.rule(f"rsub @RAW_DIGIT {period}' {run} {right_end} by {inventory.tag_point(operand_index)}")
            writer.rule(f"rsub @RAW_DIGIT' [{inventory.tag_point(operand_index)} @XI_{operand_index}] "
                        f"by @XI_{operand_index}")
            if operand_index < constants.DEFAULT_CHAIN_OPERANDS:
                writer.rule(f"rsub @RAW_DIGIT @ADDOP_RAW' @XANY_{operand_index} by @OT_{operand_index}")
            if operand_index == 1:
                # x takes an integer B of any length (D43; the grid's top rod catches |B| > N).
                writer.rule("rsub @RAW_DIGIT @OP_RAW_MUL' @XT_1 by @OPT_MUL")
        leftmost = " ".join(f"@XANY_{index}" for index in range(2, constants.DEFAULT_CHAIN_OPERANDS + 1))
        writer.rule(f"rsub @SIGN_RAW' [{leftmost}] by @SGT")
        writer.rule("rsub @RAW_DIGIT @OP_RAW_DIV' @DT by @OPT_DIV")
        if div_digits:
            division().emit_tag_operator_rule(writer)
        writer.rule("rsub @RAW_DIGIT' @OPT_MULDIV by @AT_1")
        for position in range(1, max_digits):
            writer.rule(f"rsub @RAW_DIGIT' @AT_{position} by @AT_{position + 1}")
        writer.rule(f"rsub @RAW_DIGIT' @AT_{max_digits} by @AO")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_tag failed: {error}") from error


def emit_confirm(writer, max_digits, boundary_mode, div_digits=None):
    """Emit CONFIRM (Type 6, left to right): validate or revert every tagged glyph.

    Backtrack sees glyphs already rewritten by this pass, so one reverted glyph reverts the next
    one: a malformed chain is restored to raw glyphs in a single pass. A chain element is
    confirmed only when its left neighbour is (continuation), except the leftmost element, which
    must pass the left-boundary rule. Each digit records its term sign (P, N, or H for an ASCII
    hyphen operator: two hyphen operators in a row revert, D-SYNTAX's hyphen guard).

    Args:
        writer: FeaWriter.
        max_digits: N.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        div_digits: K of the multi-digit division grid, or None.
    """
    try:
        raw_per_tag = glyph_list(inventory.repeated_family("", max_digits))
        valid_per_tag = glyph_list(inventory.repeated_family("aV", max_digits))
        first_per_tag = "@AF_ALL"
        raw_digits = glyph_list(constants.DIGIT_NAMES)
        space_sign = constants.GLYPH_SPACE_BEFORE_SIGN
        space_raw = glyph_list([constants.GLYPH_SPACE, constants.GLYPH_SPACE_BEFORE_DIGIT, space_sign])
        space_after = constants.GLYPH_SPACE_AFTER_DIGIT
        strict = boundary_mode == constants.BOUNDARY_STRICT
        sentinels = glyph_list([constants.GLYPH_SPACE, constants.GLYPH_EQUAL])
        writer.begin_lookup(constants.LOOKUP_CONFIRM)
        writer.rule(f"sub @AO' by {raw_digits}")
        # Space runs of any length (D40): a space after a digit (or after such a space) becomes spD,
        # so a leftmost element only has to look at the glyph next to it. TAG's spG goes back to a space.
        # RT4-A1: an operator (or look-alike) starts the run too: `1 + 2*3=`, `- 5+3=` are no
        # expression; so does a letter x / X after a digit, an operator or such a run (`2 x 3+4=`).
        writer.rule(f"sub @SPACE_RUN_BLOCKER {space_raw}' by {space_after}")
        writer.rule(f"sub {glyph_list(['@SPACE_RUN_BLOCKER', space_after])} @TIMES_LETTER {space_raw}' by {space_after}")
        writer.rule(f"sub {space_after} {space_raw}' by {space_after}")
        # RT5-A5: '=' after a space run that follows a digit is a prose equality (`2+2 = 5+1=`): the
        # spaces after it block like spD, so the expression after it does not compute.
        writer.rule(f"sub {space_after} {constants.GLYPH_EQUAL} {space_raw}' by {space_after}")
        writer.rule(f"sub {constants.GLYPH_SPACE_BEFORE_DIGIT}' by {constants.GLYPH_SPACE}")
        # RT5-A1: a space run before a chain's leading sign is a boundary only after a hard boundary:
        # the run start, '=', clause punctuation, an uncovered glyph (.notdef), or a word of 2+ letters
        # whose own left neighbour (within WORD_LOOKBACK_LETTERS letters) starts a word.
        writer.rule(f"sub @SIGN_HARD {space_sign}' by {constants.GLYPH_SPACE}")
        for letter_count in range(2, constants.WORD_LOOKBACK_LETTERS + 1):
            writer.rule(f"sub @NOT_WORD_START {repeat_class('WORD_LETTER', letter_count)} {space_sign}' "
                        f"by {space_after}")
        writer.rule(f"sub @WORD_LETTER @WORD_LETTER {space_sign}' by {constants.GLYPH_SPACE}")
        writer.rule(f"sub @ANY_GLYPH {space_sign}' by {space_after}")
        writer.rule(f"sub {space_sign}' by {constants.GLYPH_SPACE}")
        # + - chains: continuations first (their left neighbour proves they are not leftmost).
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
            tag_count = len(operand_tag_glyphs(operand_index))
            for term_sign in inventory.TERM_SIGNS:
                outputs = glyph_list([inventory.confirmed_digit(operand_index, term_sign, index % constants.RADIX)
                                      for index in range(tag_count)])
                left = glyph_list([f"@CD_{operand_index}{term_sign}",
                                   inventory.confirmed_point(operand_index, term_sign)])
                writer.rule(f"sub {left} @XANY_{operand_index}' by {outputs}")
            if operand_index < constants.DEFAULT_CHAIN_OPERANDS:
                for raw in constants.ADDITIVE_OPERATOR_GLYPHS:
                    term_sign = inventory.OPERATOR_TERM_SIGN[raw]
                    outputs = glyph_list([inventory.confirmed_digit(operand_index, term_sign, index % constants.RADIX)
                                          for index in range(tag_count)])
                    writer.rule(f"sub {inventory.confirmed_operator(operand_index, raw)} @XANY_{operand_index}' "
                                f"by {outputs}")
            if operand_index >= 2:
                outputs = glyph_list([inventory.confirmed_digit(operand_index, inventory.TERM_MINUS,
                                                                index % constants.RADIX)
                                      for index in range(tag_count)])
                writer.rule(f"sub @SGV @XANY_{operand_index}' by {outputs}")
            for term_sign in inventory.TERM_SIGNS:
                writer.rule(f"sub @CD_{operand_index}{term_sign} {inventory.tag_point(operand_index)}' "
                            f"by {inventory.confirmed_point(operand_index, term_sign)}")
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS):
            left_operand = operand_index + 1
            writer.rule(f"sub @CD_{left_operand}{inventory.TERM_HYPHEN} "
                        f"{inventory.tag_operator(operand_index, constants.GLYPH_HYPHEN)}' by {constants.GLYPH_HYPHEN}")
            writer.rule(f"sub @CD_{left_operand} @OT_{operand_index}' by @OV_{operand_index}")
        # x: every B digit (an operand-1 tag right of a confirmed x) becomes the head of a grid
        # row; its kind says where the row is (T next to the operator, L next to '=', U both).
        writer.rule(f"sub @OPV_MUL @XT_1' {inventory.GLYPH_EQ_TAG_ADDSUB} by @BX_{constants.MUL_ROW_SINGLE}")
        writer.rule(f"sub @OPV_MUL @XT_1' by @BX_{constants.MUL_ROW_TOP}")
        writer.rule(f"sub @BX_ALL @XT_1' {inventory.GLYPH_EQ_TAG_ADDSUB} by @BX_{constants.MUL_ROW_LOW}")
        writer.rule(f"sub @BX_ALL @XT_1' by @BX_{constants.MUL_ROW_MIDDLE}")
        writer.rule(f"sub @CD_1 {inventory.GLYPH_EQ_TAG_ADDSUB}' by {inventory.GLYPH_EQ_CHAIN}")
        writer.rule(f"sub @BX_ALL {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQ_MUL}")
        # The leftmost chain element: a bad left neighbour or "digit then spaces" reverts it.
        writer.rule("sub @BAD_PREDECESSOR @FIRSTABLE' by @FIRSTABLE_RAW")
        writer.rule(f"sub {space_after} @FIRSTABLE' by @FIRSTABLE_RAW")
        if strict:
            # RT4-A8 for chains: '=' after a digit is no sentinel (` 2+2=-3+5=`, ` 1+1=2+2-1=`); RT5-A5:
            # nor is '=' after a space run that follows a digit (` 1+1 =2+3=`).
            writer.rule(f"sub @DIGIT_ANY {constants.GLYPH_EQUAL} @FIRSTABLE' by @FIRSTABLE_RAW")
            writer.rule(f"sub {space_after} {constants.GLYPH_EQUAL} @FIRSTABLE' by @FIRSTABLE_RAW")
            writer.rule(f"sub {sentinels} @FIRSTABLE' by @FIRSTABLE_OK")
        else:
            # RT5-B1: a leading sign needs a space inside the run before it. At the run start it may
            # follow a run split (Firefox at NBSP: `5 -1.5+2=`), so it does not start a chain.
            writer.rule(f"sub {constants.GLYPH_SPACE} @SGT' by @SGV")
            writer.rule("sub @SGT' by @SIGN_RAW")
            writer.rule("sub @FIRSTABLE' by @FIRSTABLE_OK")
        writer.rule("sub @CHAIN_TAGS' by @CHAIN_TAGS_RAW")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_ADDSUB}' by {constants.GLYPH_EQUAL}")
        # x and /: A carries its position (padded to N).
        writer.rule(f"sub @BAD_PREDECESSOR @A_TAGS' by {raw_per_tag}")
        writer.rule(f"sub {space_after} @A_TAGS' by {raw_per_tag}")
        writer.rule(f"sub @A_VALID @A_TAGS' by {valid_per_tag}")
        if strict:
            # RT4-A8: an '=' right after a digit ends an earlier equation (` 2+2=5+1=`,
            # ` 1+1=2+2=`, ` 8/2=9/3=`); it is not the start marker.
            writer.rule(f"sub @DIGIT_ANY {constants.GLYPH_EQUAL} @A_TAGS' by {raw_per_tag}")
            writer.rule(f"sub {space_after} {constants.GLYPH_EQUAL} @A_TAGS' by {raw_per_tag}")
            writer.rule(f"sub {sentinels} @A_TAGS' by {first_per_tag}")
            writer.rule(f"sub @A_TAGS' by {raw_per_tag}")
        else:
            writer.rule(f"sub @A_TAGS' by {first_per_tag}")
        writer.rule("sub @RAW_DIGIT @OPT_ALL' by @OP_RAW_ALL")
        if div_digits:
            division().emit_confirm_operator_rule(writer)
        writer.rule("sub @OPT_ALL' by @OPV_ALL")
        writer.rule("sub @OPV_MULDIV @DT' by @DV")
        writer.rule(f"sub @DT' by {raw_digits}")
        for value in DIGITS:
            writer.rule(f"sub dV{value} {inventory.GLYPH_EQ_TAG_DIV}' by eqD{value}")
        writer.rule(f"sub {inventory.GLYPH_EQ_TAG_DIV}' by {constants.GLYPH_EQUAL}")
        if div_digits:
            division().emit_confirm_rules(writer)
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_confirm failed: {error}") from error


def emit_pad(writer, max_digits, addsub_digits, div_digits=None):
    """Emit PAD (Type 2): / pads A to exactly N digits and gets N typed result slots; every B
    digit of x gets its grid row of N+1 cells (b baked in) and '=' of x the top rod + 2N product
    rods; the '=' of a + - chain gets the sign slot, the top rod and R = W + F + 1 value rods.

    Grid row after B digit b_j (cells k' = N .. 0, left to right):
        L (j = 0, |B| >= 2)   xfR_0_b  xbLb{b} x (N-1)  xbLt{b}     top cell: a_N = 0, already filled
        M (0 < j < |B|-1)     xbMb{b} x N  xbMt{b}
        T (j = |B|-1 >= 1)    xbT{b} x (N+1)
        U (|B| = 1)           xfP_0_b  xbU{b} x N

    Args:
        writer: FeaWriter.
        max_digits: N (x and /).
        addsub_digits: W (integer digits of + and -).
        div_digits: K of the multi-digit division grid, or None.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_PAD)
        for position in range(1, max_digits + 1):
            padding_a = " ".join([PAD_A] * (max_digits - position))
            for value in DIGITS:
                writer.rule(f"sub aF{value}_{position} by {padding_a} aV{value}".replace("  ", " "))
        rods = " ".join([inventory.GLYPH_SIGN_SLOT, inventory.GLYPH_STOP_ROD]
                        + [inventory.GLYPH_VALUE_SLOT] * rod_count(addsub_digits))
        writer.rule(f"sub {inventory.GLYPH_EQ_CHAIN} by {inventory.GLYPH_EQ_CHAIN} {rods}")
        div_slots = " ".join([SLOT[constants.OPERATOR_DIV]] * max_digits)
        if mul_register.is_register():
            # v4 (D67): no grid rows; '=' of x gets the register (2N+1 cells and its END).
            writer.rule(f"sub {constants.GLYPH_EQ_MUL} by {' '.join(mul_register.pad_tail(max_digits))}")
        else:
            for value in DIGITS:
                for row_kind, row_cells in mul_grid_rows(max_digits, value).items():
                    head = inventory.b_confirmed(row_kind, value)
                    writer.rule(f"sub {head} by {head} {' '.join(row_cells)}")
            product_rods = " ".join([constants.GLYPH_TOP_ROD_MUL] + [constants.GLYPH_ROD_MUL] * (2 * max_digits))
            writer.rule(f"sub {constants.GLYPH_EQ_MUL} by {constants.GLYPH_EQ_MUL} {product_rods}")
        for divisor in NONZERO:
            writer.rule(f"sub eqD{divisor} by eqD{divisor} {div_slots}")
        writer.rule(f"sub eqD0 by eqD0 {inventory.HIDDEN_ERROR}")
        if div_digits:
            division().emit_pad_rules(writer, max_digits, div_digits)
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_pad failed: {error}") from error


def source_digit(prefix, value, padding_glyph):
    """Return the backtrack element that reads digit ``value`` (zero also matches the padding).

    Args:
        prefix: confirmed digit prefix (aV).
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
        # D55: the last quotient glyph gets the division point (carrying r) and the exact fraction of r/d,
        # repetend barred, in ONE multiple substitution: no shaping can hold part of a fraction.
        writer.begin_lookup(constants.LOOKUP_REMAINDER_INSERT)
        for divisor in NONZERO:
            for remainder in range(1, divisor):
                fraction = " ".join(inventory.fraction_glyphs(inventory.HIDDEN_PREFIX, divisor, remainder))
                for digit in DIGITS:
                    state = inventory.quotient_glyph(divisor, remainder, digit)
                    writer.rule(f"sub {state} by {state} {fraction}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_nested_lookups failed: {error}") from error


def emit_copy_a(writer, max_digits):
    """Emit COPY_A: every / slot reads its A digit from a constant backtrack distance.

    Distance (slot to A digit): / N+3. (+ and - use FETCH_1..FETCH_M, D-CHAIN; x uses the grid.)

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


def emit_local(writer):
    """Emit LOCAL (Type 6, left to right): sign of a chain result, division.

    The sign of the result is the sign of the first non-zero signed digit from the left (v1
    subtraction logic); the point passes the decided sign on. Blank rods (bq) and undecided
    columns count as undecided. Only digit columns match, so the nested calls are O(digits).

    Args:
        writer: FeaWriter.
    """
    try:
        normalized, values = [], []
        for digit in inventory.signed_range():
            for carry in carry_range():
                normalized.append(inventory.normalized_rod(digit, carry))
                values.append(digit)
        from_undecided = []
        for value in values:
            if value == 0:
                from_undecided.append(inventory.GLYPH_SIGN_UNDECIDED)
            else:
                sign = inventory.SIGN_POSITIVE if value > 0 else inventory.SIGN_NEGATIVE
                from_undecided.append(inventory.signed_difference_glyph(value, sign))
        writer.begin_lookup(constants.LOOKUP_LOCAL)
        writer.rule(f"sub @UNDECIDED_LEFT @NE_ALL' by {glyph_list(from_undecided)}")
        for sign, left_class in ((inventory.SIGN_POSITIVE, "SIGN_PLUS_LEFT"), (inventory.SIGN_NEGATIVE, "SIGN_MINUS_LEFT")):
            outputs = [inventory.signed_difference_glyph(value, sign) for value in values]
            writer.rule(f"sub @{left_class} @NE_ALL' by {glyph_list(outputs)}")
        writer.rule(f"sub @UNDECIDED_LEFT @PTC_ALL' by {inventory.point_signed(inventory.POINT_UNDECIDED)}")
        writer.rule(f"sub @SIGN_PLUS_LEFT @PTC_ALL' by {inventory.point_signed(inventory.SIGN_POSITIVE)}")
        writer.rule(f"sub @SIGN_MINUS_LEFT @PTC_ALL' by {inventory.point_signed(inventory.SIGN_NEGATIVE)}")
        for divisor in NONZERO:
            writer.rule(f"sub eqD{divisor} @DA' lookup DIV_{divisor}_0")
            for remainder in range(divisor):
                writer.rule(f"sub @Q_{divisor}_{remainder} @DA' lookup DIV_{divisor}_{remainder}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_local failed: {error}") from error


def emit_ripple(writer):
    """Emit RIPPLE (Type 8, right to left): magnitude with borrow for a chain result.

    Type 8 lookahead sees the already rewritten right neighbour, i.e. the borrow out of the
    column to the right. The point passes the borrow and, while undecided, learns the sign from
    its right neighbour; leading undecided zero columns become rnz when the result is negative.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_RIPPLE)
        for sign, result_prefix in ((inventory.SIGN_POSITIVE, "rs"), (inventory.SIGN_NEGATIVE, "rn")):
            for borrow_in in (1, 0):
                outputs = []
                for value in inventory.signed_range():
                    magnitude_part = (value if sign == inventory.SIGN_POSITIVE else -value) - borrow_in
                    outputs.append(f"{result_prefix}{magnitude_part % 10}_{1 if magnitude_part < 0 else 0}")
                lookahead = " @BORROW_IN" if borrow_in else ""
                writer.rule(f"rsub @SG_{sign}'{lookahead} by {glyph_list(outputs)}")
        for letter in (inventory.SIGN_POSITIVE, inventory.SIGN_NEGATIVE):
            writer.rule(f"rsub {inventory.point_signed(letter)}' @BORROW_IN by {inventory.point_rippled(letter, 1)}")
            writer.rule(f"rsub {inventory.point_signed(letter)}' by {inventory.point_rippled(letter, 0)}")
        undecided = inventory.point_signed(inventory.POINT_UNDECIDED)
        rn_one = glyph_list([f"rn{value}_1" for value in DIGITS])
        rn_zero = glyph_list([f"rn{value}_0" for value in DIGITS] + [inventory.GLYPH_NEGATIVE_ZERO])
        rs_one = glyph_list([f"rs{value}_1" for value in DIGITS])
        writer.rule(f"rsub {undecided}' {rn_one} by {inventory.point_rippled(inventory.SIGN_NEGATIVE, 1)}")
        writer.rule(f"rsub {undecided}' {rn_zero} by {inventory.point_rippled(inventory.SIGN_NEGATIVE, 0)}")
        writer.rule(f"rsub {undecided}' {rs_one} by {inventory.point_rippled(inventory.SIGN_POSITIVE, 1)}")
        writer.rule(f"rsub {undecided}' by {inventory.point_rippled(inventory.POINT_UNDECIDED, 0)}")
        writer.rule(f"rsub {inventory.GLYPH_SIGN_UNDECIDED}' @NEGATIVE_RIGHT by {inventory.GLYPH_NEGATIVE_ZERO}")
        writer.rule(f"rsub {inventory.GLYPH_SIGN_UNDECIDED}' by rs0_0")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_ripple failed: {error}") from error


def emit_remainder(writer):
    """Emit REMAINDER: the last quotient glyph gets the division point and the exact decimal fraction
    of remainder / divisor appended when the remainder is not 0 (D55; v2 appended 'r' + remainder).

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


def emit_zeros(writer, div_digits=None):
    """Emit ZEROS: overflow, the result's '-', leading zeros, hidden final glyphs.

    Forward pass: backtrack sees glyphs already rewritten here (bq / h{v} / hMinus), lookahead
    still sees the RIPPLE states. The '-' of a negative chain result goes on the blank (or the
    leading zero) right before the first digit shown, as in D38: the sign slot guarantees there
    is one. A leading zero is blanked when another digit follows it (the zero before the point
    stays). Leading blanks never match a rule, so they cost no nested call (D38).

    Args:
        writer: FeaWriter.
        div_digits: K of the multi-digit division grid (its quotient and remainder), or None.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_ZEROS)
        # A too-long operand (D36): the overflow rod and every result glyph after it become
        # 'dead', which SEAL never seals, so the expression shows no result.
        writer.rule(f"sub @OVERFLOW_ANY' by {inventory.GLYPH_DEAD}")
        writer.rule(f"sub {inventory.GLYPH_DEAD} @DEAD_CASCADE' by {inventory.GLYPH_DEAD}")
        if mul_register.is_register():
            for rule_text in mul_register.zeros_rules():   # v4 (D67): an unfinished register's rod digits
                writer.rule(rule_text)
        writer.rule(f"sub {BLANK} @ZERO_RES' @RN_NONZERO by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {BLANK} @ZERO_RES' @ZERO_NEGATIVE @POINT_NEGATIVE by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {BLANK} @ZERO_RES' @DIGIT_RES by {BLANK}")
        writer.rule(f"sub {BLANK}' @RN_NONZERO by {inventory.HIDDEN_MINUS}")
        writer.rule(f"sub {BLANK}' @ZERO_NEGATIVE @POINT_NEGATIVE by {inventory.HIDDEN_MINUS}")
        # v4 (D67): the register's '=' is eqXV once every cell is final (MUL_REG_READ).
        mul_equal = constants.GLYPH_EQ_MUL_DONE if mul_register.is_register() else constants.GLYPH_EQ_MUL
        writer.rule(f"sub {glyph_list([mul_equal, BLANK])} {inventory.rod_digit(0)}' @XR_ALL by {BLANK}")
        writer.rule(f"sub {glyph_list(['@EQD_NONZERO', BLANK])} @Q_ZERO' @Q_ALL by {BLANK}")
        chain_targets = [hidden_digit(value) for _prefix in ("rs", "rn") for value in DIGITS for _borrow in range(2)]
        writer.rule(f"sub @RSN_ANY' by {glyph_list(chain_targets)}")
        writer.rule(f"sub {inventory.GLYPH_NEGATIVE_ZERO}' by {hidden_digit(0)}")
        writer.rule(f"sub @POINT_RESULT' by {inventory.HIDDEN_POINT}")
        writer.rule(f"sub @XR_ALL' by {glyph_list([hidden_digit(value) for value in DIGITS])}")
        div_targets = [hidden_digit(digit) for divisor in NONZERO for _remainder in range(divisor) for digit in DIGITS]
        writer.rule(f"sub @Q_ALL' by {glyph_list(div_targets)}")
        if div_digits:
            division().emit_zero_rules(writer)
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
        if mul_register.is_register():
            # v4 (D67): no grid classes; the register's own come from mul_register.emit_classes.
            writer.define_class("XR_ALL", [inventory.rod_digit(value) for value in DIGITS])
            return
        writer.define_class("BLANK_A_READ", [inventory.blank_cell(kind, value)
                                             for kind in constants.MUL_BLANKS_READING_A for value in DIGITS])
        writer.define_class("BLANK_ROW_READ", [inventory.blank_cell(kind, value)
                                               for kind in constants.MUL_BLANKS_READING_ROW for value in DIGITS])
        writer.define_class("XF_ALL", [glyph for glyph, _kind, _a, _b in filled_inputs()])
        sums = {kind: [inventory.sum_cell(kind, low, high) for low in DIGITS for high in DIGITS]
                for kind in constants.MUL_CELL_KINDS}
        writer.define_class("XS_ALL", sums[constants.MUL_CELL_BODY] + sums[constants.MUL_CELL_TAIL]
                            + sums[constants.MUL_CELL_TOP])
        ripple = is_ripple_grid()
        if not ripple:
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
        # ripple: the top row stays in xsP (no xc family), which is already in the class.
        top_row_states = [] if ripple else ["@XC_ALL"]
        writer.define_class("WILD_READ", sums[constants.MUL_CELL_TAIL] + sums[constants.MUL_CELL_TOP]
                            + top_row_states + [constants.GLYPH_EQ_MUL, constants.GLYPH_TOP_ROD_MUL,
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
            if ripple:
                # Every ripple cell holds its final digit as low: the tails and the top row read it directly.
                top_sources = [inventory.sum_cell(constants.MUL_CELL_TOP, value, high) for high in DIGITS]
            else:
                top_sources = [inventory.carried_cell(value, carry, high) for carry in range(2) for high in DIGITS]
            writer.define_class(f"READ_SRC_{value}",
                                [inventory.sum_cell(constants.MUL_CELL_TAIL, value, high) for high in DIGITS]
                                + top_sources)
        if ripple:
            for carry in DIGITS:
                writer.define_class(ripple_carry_class(carry), ripple_carry_sources(carry))
        else:
            for carry in range(2):
                for high in DIGITS:
                    writer.define_class(f"XC_C{carry}_H{high}", [inventory.carried_cell(digit, carry, high)
                                                                for digit in DIGITS])
        writer.define_class("READ_SRC_ZERO", confirmed_ops + [PAD_A] + a_digits)
        writer.define_class("READ_SRC_CELL", sums[constants.MUL_CELL_TAIL]
                            + (sums[constants.MUL_CELL_TOP] if ripple else ["@XC_ALL"]))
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


def is_ripple_grid():
    """Return True when this build's MUL_CSA is the v3.4 row-ripple grid (constants.MUL_GRID_STATE)."""
    try:
        return constants.MUL_GRID_STATE["mode"] == constants.MUL_GRID_RIPPLE
    except Exception as error:
        raise RuntimeError(f"is_ripple_grid failed: {error}") from error


def ripple_carry_class(carry):
    """Return the class name (no '@') of the glyphs that pass carry ``carry`` to their left neighbour.

    Args:
        carry: the carry digit 0..9.
    """
    try:
        return f"{constants.MUL_RIPPLE_CARRY_CLASS_PREFIX}{carry}"
    except Exception as error:
        raise RuntimeError(f"ripple_carry_class({carry}) failed: {error}") from error


def ripple_carry_sources(carry):
    """Return the members of the ripple carry class of ``carry``: every MUL_CSA output with that high digit.

    The right neighbour of a tail (k' = 0) is not a cell: the head of the previous row (bx L / M: the
    previous row of row j >= 1 is never the top row) or the '=' after row 0. Both carry 0 into the tail.

    Args:
        carry: the carry digit 0..9.
    """
    try:
        members = [inventory.sum_cell(kind, low, carry) for kind in constants.MUL_CELL_KINDS for low in DIGITS]
        if carry == 0:
            members += [f"@BX_{constants.MUL_ROW_LOW}", f"@BX_{constants.MUL_ROW_MIDDLE}", constants.GLYPH_EQ_MUL]
        return members
    except Exception as error:
        raise RuntimeError(f"ripple_carry_sources({carry}) failed: {error}") from error


def ripple_outputs(digit_previous, carry_in):
    """Return the ripple MUL_CSA output class for every filled input: s = digit + a*b + carry.

    s <= 9 + 81 + 9 = 99 (research/mul-ripple.md section 2), so (s mod 10, s div 10) is an xs pair: the
    cell's final digit and its carry out.

    Args:
        digit_previous: digit of cell (j-1, k'+1) of the previous row (0 if none).
        carry_in: carry of the right neighbour (j, k'-1) (0 for a tail).
    """
    try:
        outputs = []
        for _glyph, cell_kind, a_value, b_value in filled_inputs():
            total = digit_previous + a_value * b_value + carry_in
            if total >= constants.RADIX * constants.RADIX:
                raise ValueError(f"cell sum {total} does not fit one carry digit")
            outputs.append(inventory.sum_cell(cell_kind, total % constants.RADIX, total // constants.RADIX))
        return glyph_list(outputs)
    except Exception as error:
        raise RuntimeError(f"ripple_outputs({digit_previous}, {carry_in}) failed: {error}") from error


def default_ripple_keys():
    """Return the fixed default order of the ripple MUL_CSA rule keys: carry-major, digit-minor, the row0 last."""
    try:
        full_keys = [constants.MUL_KEY_FULL_TEMPLATE.format(carry=carry, digit=digit)
                     for carry in DIGITS for digit in DIGITS]
        return full_keys + [constants.MUL_KEY_ROW0_TEMPLATE.format(carry=carry) for carry in DIGITS]
    except Exception as error:
        raise RuntimeError(f"default_ripple_keys failed: {error}") from error


def ordered_ripple_keys(order=None):
    """Return the ripple MUL_CSA rule keys in subtable order, checked against the exclusivity constraint.

    The listed keys come first in their order, the others follow in the default order. The 100 full keys
    are pairwise exclusive (check_ripple_exclusivity), so their order is free; row0:c{C} overlaps every
    full:c{C}:d* and must follow all ten of them.

    Args:
        order: list of rule keys, most frequent first (a --mul-order file), or None for the default order.
    """
    try:
        defaults = default_ripple_keys()
        listed = list(order or [])
        unknown = [key for key in listed if key not in defaults]
        if unknown:
            raise ValueError(f"unknown MUL_CSA rule keys {unknown[:5]}")
        if len(set(listed)) != len(listed):
            raise ValueError("duplicate MUL_CSA rule keys in the order")
        keys = listed + [key for key in defaults if key not in listed]
        position = {key: index for index, key in enumerate(keys)}
        for carry in DIGITS:
            fallback = position[constants.MUL_KEY_ROW0_TEMPLATE.format(carry=carry)]
            last_full = max(position[constants.MUL_KEY_FULL_TEMPLATE.format(carry=carry, digit=digit)]
                            for digit in DIGITS)
            if fallback < last_full:
                raise ValueError(f"row0:c{carry} must follow every full:c{carry}:d* key")
        return keys
    except Exception as error:
        raise RuntimeError(f"ordered_ripple_keys failed: {error}") from error


def check_ripple_exclusivity(writer):
    """Raise unless the ripple carry classes and the previous-row digit classes are pairwise disjoint.

    Two full rules differ in the carry (lookahead position 1) or in the digit (position N+1): with
    disjoint classes at most one of them can match a cell, so their subtable order cannot change a result.

    Args:
        writer: FeaWriter (its classes are expanded to glyph names).
    """
    try:
        for prefix in (constants.MUL_RIPPLE_CARRY_CLASS_PREFIX, "LOW_SRC_"):
            seen = {}
            for value in DIGITS:
                for glyph in writer.expand_class(f"{prefix}{value}"):
                    if glyph in seen:
                        raise ValueError(f"{glyph} is in {prefix}{seen[glyph]} and {prefix}{value}")
                    seen[glyph] = value
    except Exception as error:
        raise RuntimeError(f"check_ripple_exclusivity failed: {error}") from error


def emit_mul_ripple(writer, max_digits):
    """Emit the ripple MUL_CSA (Type 8, right to left, v3.4, research/mul-ripple.md): row ripple.

    Cell (j, k') of column j + k': s = digit(j-1, k'+1) + a*b + carry(j, k'-1). The carry comes from the
    right neighbour in the same row, which this Type 8 pass has already rewritten, so it is the FIRST
    lookahead glyph: a rule with the wrong carry fails after one glyph test. The digit of the previous
    row (to the right, also rewritten) is N+1 glyphs on, as low was in the csa grid. full:c{C}:d{D} rules
    (100) cover every row j >= 1; the tail (k' = 0) sees the previous row's head (carry 0), the leftmost
    cell (k' = N) reads that head (digit 0). row0:c{C} (10, after their full block) cover the row with no
    previous row: its read lands on '=' or the product rods, which no digit class holds.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        check_ripple_exclusivity(writer)
        wildcards = repeat_class("WILD_CSA", max_digits - 1)
        between = f" {wildcards}" if wildcards else ""
        writer.begin_lookup(constants.LOOKUP_MUL_CSA)
        for key in ordered_ripple_keys(constants.MUL_GRID_STATE["order"]):
            kind, *values = key.split(constants.MUL_KEY_SEPARATOR)
            carry_in = int(values[0][1:])
            carry_class = f"@{ripple_carry_class(carry_in)}"
            if kind == constants.MUL_KEY_KIND_FULL:
                digit_previous = int(values[1][1:])
                writer.rule(f"rsub @XF_ALL' {carry_class}{between} @LOW_SRC_{digit_previous} "
                            f"by {ripple_outputs(digit_previous, carry_in)}")
            else:
                writer.rule(f"rsub @XF_ALL' {carry_class} by {ripple_outputs(0, carry_in)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_mul_ripple failed: {error}") from error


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
        if is_ripple_grid():
            emit_mul_ripple(writer, max_digits)
            return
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


def rod_count(addsub_digits, fraction_digits=constants.DEFAULT_FRACTION_DIGITS):
    """Return R, the number of value rods of a + - chain: integer digits, the point, the fraction.

    Args:
        addsub_digits: W, integer digits per + / - operand.
        fraction_digits: F.
    """
    try:
        return addsub_digits + fraction_digits + 1
    except Exception as error:
        raise RuntimeError(f"rod_count failed: {error}") from error


def operand_tag_glyphs(operand_index):
    """Return the TAG glyphs of operand t, value-major: xT{t}_0..9 then xI{t}_0..9.

    Args:
        operand_index: t.
    """
    try:
        return ([inventory.tag_digit(operand_index, value) for value in DIGITS]
                + [inventory.tag_integer_digit(operand_index, value) for value in DIGITS])
    except Exception as error:
        raise RuntimeError(f"operand_tag_glyphs failed: {error}") from error


def confirmed_digits(operand_index, term_signs=inventory.TERM_SIGNS):
    """Return the confirmed digit glyphs of operand t for the given term signs (sign-major).

    Args:
        operand_index: t.
        term_signs: iterable of TERM_* letters.
    """
    try:
        return [inventory.confirmed_digit(operand_index, term_sign, value)
                for term_sign in term_signs for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"confirmed_digits failed: {error}") from error


def operand_glyphs(operand_index):
    """Return every confirmed / padded glyph of operand t (what FETCH_t reads and then hides).

    Args:
        operand_index: t.
    """
    try:
        return (confirmed_digits(operand_index)
                + [inventory.confirmed_point(operand_index, term_sign) for term_sign in inventory.TERM_SIGNS]
                + [inventory.pad_glyph(operand_index), inventory.virtual_point(operand_index)])
    except Exception as error:
        raise RuntimeError(f"operand_glyphs failed: {error}") from error


def hidden_of_operand():
    """Return the hidden (GDEF ligature) glyph of each glyph of operand_glyphs(t), same order."""
    try:
        return ([inventory.hidden_operand_digit(value) for _sign in inventory.TERM_SIGNS for value in DIGITS]
                + [inventory.GLYPH_HIDDEN_POINT] * len(inventory.TERM_SIGNS)
                + [inventory.GLYPH_HIDDEN_PAD, inventory.GLYPH_HIDDEN_PAD])
    except Exception as error:
        raise RuntimeError(f"hidden_of_operand failed: {error}") from error


def chain_frame_glyphs(tier1_digits=None):
    """Return the frame glyphs every FETCH window may cross: '=', sign slot, top rod, value rods.

    Args:
        tier1_digits: W1 of the tiered-rod prototype, or None (main). With tiers the frame also holds
            ovf1 and the long tier (research/v3-tiers-v2.md §2.6): one class serves both tiers.
    """
    try:
        limit = inventory.accumulator_limit()
        frame = ([inventory.GLYPH_EQ_CHAIN, inventory.GLYPH_SIGN_SLOT, inventory.GLYPH_STOP_ROD,
                  inventory.GLYPH_STOP_EXHAUSTED, inventory.GLYPH_OVERFLOW_ROD, inventory.GLYPH_VALUE_SLOT,
                  inventory.GLYPH_NEVER_EXHAUSTED, inventory.GLYPH_POINT_LIVE, inventory.GLYPH_POINT_EXHAUSTED]
                 + [inventory.real_rod(value, flag) for value in range(-limit, limit + 1)
                    for flag in inventory.ROD_FLAGS])
        if tier1_digits is not None:
            frame += ([inventory.GLYPH_TIER1_OVERFLOW, inventory.GLYPH_LONG_TOP, inventory.GLYPH_LONG_TOP_EXHAUSTED,
                       inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_NEVER_EXHAUSTED]
                      + [inventory.long_rod(value, flag) for value in range(-limit, limit + 1)
                         for flag in inventory.ROD_FLAGS])
        return frame
    except Exception as error:
        raise RuntimeError(f"chain_frame_glyphs failed: {error}") from error


def value_rod_inputs(operand_index):
    """Return (states, values) of the value rods that can exist before FETCH_t (|sum| <= 9(t-1)).

    Args:
        operand_index: t.
    """
    try:
        limit = (constants.RADIX - 1) * (operand_index - 1)
        states = [inventory.GLYPH_VALUE_SLOT, inventory.GLYPH_NEVER_EXHAUSTED]
        values = [0, 0]
        for value in range(-limit, limit + 1):
            for flag in inventory.ROD_FLAGS:
                states.append(inventory.real_rod(value, flag))
                values.append(value)
        return states, values
    except Exception as error:
        raise RuntimeError(f"value_rod_inputs failed: {error}") from error


def long_rod_inputs(operand_index):
    """Return (states, values) of the long-tier rods that can exist before FETCH_tL (tiers only).

    Args:
        operand_index: t.
    """
    try:
        limit = (constants.RADIX - 1) * (operand_index - 1)
        states = [inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_NEVER_EXHAUSTED]
        values = [0, 0]
        for value in range(-limit, limit + 1):
            for flag in inventory.ROD_FLAGS:
                states.append(inventory.long_rod(value, flag))
                values.append(value)
        return states, values
    except Exception as error:
        raise RuntimeError(f"long_rod_inputs failed: {error}") from error


def long_rod_states():
    """Return (states, values) of every long-tier rod that has read a real digit (tiers only)."""
    try:
        limit = inventory.accumulator_limit()
        states, values = [], []
        for value in range(-limit, limit + 1):
            for flag in inventory.ROD_FLAGS:
                states.append(inventory.long_rod(value, flag))
                values.append(value)
        return states, values
    except Exception as error:
        raise RuntimeError(f"long_rod_states failed: {error}") from error


def tier_hidden_of_operand(operand_index):
    """Return the short-tier hidden glyph of each glyph of operand_glyphs(t), same order (tiers only).

    Args:
        operand_index: t.
    """
    try:
        hidden_point = inventory.tier_hidden_point(operand_index)
        hidden_pad = inventory.tier_hidden_pad(operand_index)
        return ([inventory.tier_hidden_digit(operand_index, inventory.TIER_HIDDEN_SIGN_OF[term_sign], value)
                 for term_sign in inventory.TERM_SIGNS for value in DIGITS]
                + [hidden_point] * len(inventory.TERM_SIGNS) + [hidden_pad, hidden_pad])
    except Exception as error:
        raise RuntimeError(f"tier_hidden_of_operand failed: {error}") from error


def tier_hidden_glyphs(operand_index):
    """Return (hidden, restored): the short-tier hidden family of operand t and what UNHIDE makes of it.

    Args:
        operand_index: t.
    """
    try:
        hidden, restored = [], []
        for term_sign in inventory.TIER_HIDDEN_SIGNS:
            for value in DIGITS:
                hidden.append(inventory.tier_hidden_digit(operand_index, term_sign, value))
                restored.append(inventory.confirmed_digit(operand_index, term_sign, value))
        hidden += [inventory.tier_hidden_point(operand_index), inventory.tier_hidden_pad(operand_index)]
        restored += [inventory.confirmed_point(operand_index, inventory.TERM_PLUS), inventory.pad_glyph(operand_index)]
        return hidden, restored
    except Exception as error:
        raise RuntimeError(f"tier_hidden_glyphs failed: {error}") from error


def real_rod_states():
    """Return (states, values) of every value rod that has read a real digit."""
    try:
        limit = inventory.accumulator_limit()
        states, values = [], []
        for value in range(-limit, limit + 1):
            for flag in inventory.ROD_FLAGS:
                states.append(inventory.real_rod(value, flag))
                values.append(value)
        return states, values
    except Exception as error:
        raise RuntimeError(f"real_rod_states failed: {error}") from error


def carry_range():
    """Return the carries -(M-1)..M-1 between two chain columns."""
    try:
        limit = inventory.carry_limit()
        return range(-limit, limit + 1)
    except Exception as error:
        raise RuntimeError(f"carry_range failed: {error}") from error


def emit_chain_classes(writer, boundary_mode, tier1_digits=None):
    """Emit the classes of the + - chain engine (D-SYNTAX grammar, D-CHAIN mechanism).

    Args:
        writer: FeaWriter.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT (unused: the boundary is in the rules).
        tier1_digits: W1 of the tiered-rod prototype, or None (main).
    """
    try:
        operand_indices = range(1, constants.DEFAULT_CHAIN_OPERANDS + 1)
        operator_indices = range(1, constants.DEFAULT_CHAIN_OPERANDS)
        all_tags = []
        for operand_index in operand_indices:
            writer.define_class(f"XANY_{operand_index}", operand_tag_glyphs(operand_index))
            writer.define_class(f"XT_{operand_index}", [inventory.tag_digit(operand_index, value) for value in DIGITS])
            writer.define_class(f"XI_{operand_index}", [inventory.tag_integer_digit(operand_index, value)
                                                        for value in DIGITS])
            all_tags += operand_tag_glyphs(operand_index)
            for term_sign in inventory.TERM_SIGNS:
                writer.define_class(f"CD_{operand_index}{term_sign}", confirmed_digits(operand_index, (term_sign,)))
            writer.define_class(f"CD_{operand_index}", confirmed_digits(operand_index))
            writer.define_class(f"CP_{operand_index}", [inventory.confirmed_point(operand_index, term_sign)
                                                        for term_sign in inventory.TERM_SIGNS])
            writer.define_class(f"OPERAND_{operand_index}", operand_glyphs(operand_index))
        writer.define_class("XANY_ALL", all_tags)
        for operand_index in operator_indices:
            writer.define_class(f"OT_{operand_index}", [inventory.tag_operator(operand_index, raw)
                                                        for raw in constants.ADDITIVE_OPERATOR_GLYPHS])
            writer.define_class(f"OV_{operand_index}", [inventory.confirmed_operator(operand_index, raw)
                                                        for raw in constants.ADDITIVE_OPERATOR_GLYPHS])
        writer.define_class("ADDOP_RAW", list(constants.ADDITIVE_OPERATOR_GLYPHS))
        writer.define_class("SIGN_RAW", list(constants.LEADING_SIGN_GLYPHS))
        writer.define_class("SGT", [inventory.tag_sign(raw) for raw in constants.LEADING_SIGN_GLYPHS])
        writer.define_class("SGV", [inventory.confirmed_sign(raw) for raw in constants.LEADING_SIGN_GLYPHS])
        writer.define_class("GUARD_SIGN_RAW", [constants.GLYPH_PLUS] + list(constants.LEADING_SIGN_GLYPHS))
        # The leftmost element of a chain: its sign, or a digit of an operand t >= 2 (operand 1
        # always has an operator or a sign on its left, so a chain has at least two operands).
        firstable, firstable_raw, firstable_ok = [], [], []
        for raw in constants.LEADING_SIGN_GLYPHS:
            firstable.append(inventory.tag_sign(raw))
            firstable_raw.append(raw)
            firstable_ok.append(inventory.confirmed_sign(raw))
        for operand_index in range(2, constants.DEFAULT_CHAIN_OPERANDS + 1):
            tags = operand_tag_glyphs(operand_index)
            firstable += tags
            firstable_raw += [constants.DIGIT_NAMES[index % constants.RADIX] for index in range(len(tags))]
            firstable_ok += [inventory.confirmed_digit(operand_index, inventory.TERM_PLUS, index % constants.RADIX)
                             for index in range(len(tags))]
        writer.define_class("FIRSTABLE", firstable)
        writer.define_class("FIRSTABLE_RAW", firstable_raw)
        writer.define_class("FIRSTABLE_OK", firstable_ok)
        # Every chain tag that is still unconfirmed reverts to what was typed.
        tag_glyphs, tag_raw = [], []
        for operand_index in operand_indices:
            tags = operand_tag_glyphs(operand_index)
            tag_glyphs += tags + [inventory.tag_point(operand_index)]
            tag_raw += [constants.DIGIT_NAMES[index % constants.RADIX] for index in range(len(tags))]
            tag_raw.append(constants.GLYPH_PERIOD)
        for operand_index in operator_indices:
            for raw in constants.ADDITIVE_OPERATOR_GLYPHS:
                tag_glyphs.append(inventory.tag_operator(operand_index, raw))
                tag_raw.append(raw)
        for raw in constants.LEADING_SIGN_GLYPHS:
            tag_glyphs.append(inventory.tag_sign(raw))
            tag_raw.append(raw)
        writer.define_class("CHAIN_TAGS", tag_glyphs)
        writer.define_class("CHAIN_TAGS_RAW", tag_raw)
        writer.define_class("CD_ALL", [glyph for operand_index in operand_indices
                                       for glyph in confirmed_digits(operand_index)])
        writer.define_class("CHAIN_CONFIRMED", ["@CD_ALL"] + [
            inventory.confirmed_point(operand_index, term_sign) for operand_index in operand_indices
            for term_sign in inventory.TERM_SIGNS] + [
            inventory.confirmed_operator(operand_index, raw) for operand_index in operator_indices
            for raw in constants.ADDITIVE_OPERATOR_GLYPHS] + ["@SGV", inventory.GLYPH_EQ_CHAIN])

        # FETCH wildcards: frame + operators 1..t-1 + operand t (two contiguous ID ranges).
        for operand_index in operand_indices:
            operators_right = [inventory.confirmed_operator(index, raw) for index in range(1, operand_index)
                               for raw in constants.ADDITIVE_OPERATOR_GLYPHS]
            writer.define_class(f"WILD_{operand_index}", chain_frame_glyphs(tier1_digits) + operators_right
                                + operand_glyphs(operand_index))
        limit = inventory.accumulator_limit()
        writer.define_class("ROD_EXHAUSTED", [inventory.GLYPH_NEVER_EXHAUSTED, inventory.GLYPH_STOP_EXHAUSTED,
                                              inventory.GLYPH_POINT_EXHAUSTED] + [
            inventory.real_rod(value, inventory.FLAG_EXHAUSTED) for value in range(-limit, limit + 1)])
        if tier1_digits is not None:
            # Long tier: only long states count as "exhausted in this pass", so the first long rod
            # (column R1+1, a short rod on its right) always attempts its read.
            writer.define_class("ROD_EXHAUSTED_L", [inventory.GLYPH_LONG_NEVER_EXHAUSTED] + [
                inventory.long_rod(value, inventory.FLAG_EXHAUSTED) for value in range(-limit, limit + 1)])

        # NORMALIZE / LOCAL / RIPPLE / ZEROS classes.
        normalized_all = [inventory.normalized_rod(digit, carry) for digit in inventory.signed_range()
                          for carry in carry_range()]
        writer.define_class("NE_ALL", normalized_all)
        for carry in carry_range():
            writer.define_class(f"CARRY_{inventory.signed_name(carry)}",
                                [inventory.normalized_rod(digit, carry) for digit in inventory.signed_range()]
                                + [inventory.point_carry(carry)])
        writer.define_class("PTC_ALL", [inventory.point_carry(carry) for carry in carry_range()])
        point_minus = [inventory.point_rippled(inventory.SIGN_NEGATIVE, borrow) for borrow in range(2)]
        writer.define_class("NEGATIVE_RIGHT", ["@RN_ANY", inventory.GLYPH_NEGATIVE_ZERO] + point_minus)
        writer.define_class("POINT_NEGATIVE", point_minus)
        writer.define_class("BORROW_IN", ["@RSN_BORROW1"] + [inventory.point_rippled(letter, 1)
                                                             for letter in inventory.POINT_SIGNS])
        writer.define_class("ZERO_RES", ["@RSN_ZERO", inventory.GLYPH_NEGATIVE_ZERO])
        writer.define_class("ZERO_NEGATIVE", ["rn0_0", "rn0_1", inventory.GLYPH_NEGATIVE_ZERO])
        writer.define_class("DIGIT_RES", ["@RSN_ANY", inventory.GLYPH_NEGATIVE_ZERO])
        writer.define_class("POINT_RESULT", [inventory.point_rippled(letter, borrow)
                                             for letter in inventory.POINT_SIGNS for borrow in range(2)])
        writer.define_class("SIGN_PLUS_LEFT", ["@SG_P", inventory.point_signed(inventory.SIGN_POSITIVE)])
        writer.define_class("SIGN_MINUS_LEFT", ["@SG_M", inventory.point_signed(inventory.SIGN_NEGATIVE)])
        undecided_left = [BLANK, inventory.GLYPH_SIGN_UNDECIDED, inventory.GLYPH_OVERFLOW_ROD,
                          inventory.point_signed(inventory.POINT_UNDECIDED)]
        if tier1_digits is not None:
            undecided_left.append(inventory.GLYPH_TIER1_OVERFLOW)
        writer.define_class("UNDECIDED_LEFT", undecided_left)
    except Exception as error:
        raise RuntimeError(f"emit_chain_classes failed: {error}") from error


def padding_lookup_name(operand_index, pad_count):
    """Return the nested Type 2 lookup that pads operand t with ``pad_count`` glyphs (or INT).

    Args:
        operand_index: t.
        pad_count: number of pads, or None for an integer operand (virtual point + F pads).
    """
    try:
        suffix = "INT" if pad_count is None else str(pad_count)
        return f"{constants.LOOKUP_PAD_OPERAND_PREFIX}{operand_index}_{suffix}"
    except Exception as error:
        raise RuntimeError(f"padding_lookup_name failed: {error}") from error


def emit_padding_nested(writer):
    """Emit the nested Type 2 lookups that insert fraction padding before an operator or '='.

    Args:
        writer: FeaWriter.
    """
    try:
        fraction_digits = constants.DEFAULT_FRACTION_DIGITS
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
            if operand_index == 1:
                right_glyphs = [inventory.GLYPH_EQ_CHAIN]
            else:
                right_glyphs = [inventory.confirmed_operator(operand_index - 1, raw)
                                for raw in constants.ADDITIVE_OPERATOR_GLYPHS]
            pad = inventory.pad_glyph(operand_index)
            for pad_count in list(range(1, fraction_digits)) + [None]:
                writer.begin_lookup(padding_lookup_name(operand_index, pad_count))
                if pad_count is None:
                    inserted = [inventory.virtual_point(operand_index)] + [pad] * fraction_digits
                else:
                    inserted = [pad] * pad_count
                for right_glyph in right_glyphs:
                    writer.rule(f"sub {right_glyph} by {' '.join(inserted)} {right_glyph}")
                writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_padding_nested failed: {error}") from error


def emit_pad_operands(writer, max_digits=constants.DEFAULT_MAX_DIGITS, div_trim=False):
    """Emit PAD_OPERANDS (Type 6): pad every chain operand to exactly F fraction glyphs (D-CHAIN).

    The operator (or '=') right of operand t looks back over at most F+1 glyphs: a point
    followed by j confirmed digits means a j-digit fraction (F-j pads); otherwise the operand is
    an integer (a virtual point and F pads). TAG never tags a point with more than F digits after
    it. Then every operand ends with its point in the same column, so each rod reads its digit
    at one constant distance. One nested call per operand (HarfBuzz 2.x ops, D38).

    v3-compact trim (``div_trim``): a last subtable calls KDIV_UNPAD_A on the first digit of a grid
    division's A, so PAD does not pad it (div_grid.emit_unpad_rules).

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_trim: the v3-compact grid trims.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_PAD_OPERANDS)
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
            right = inventory.GLYPH_EQ_CHAIN if operand_index == 1 else f"@OV_{operand_index - 1}"
            for fraction_length in range(constants.DEFAULT_FRACTION_DIGITS, 0, -1):
                run = repeat_class(f"CD_{operand_index}", fraction_length)
                context = f"@CP_{operand_index} {run} {right}'"
                pad_count = constants.DEFAULT_FRACTION_DIGITS - fraction_length
                if pad_count == 0:
                    writer.rule(f"ignore sub {context}")
                else:
                    writer.rule(f"sub {context} lookup {padding_lookup_name(operand_index, pad_count)}")
            writer.rule(f"sub @CD_{operand_index} {right}' lookup {padding_lookup_name(operand_index, None)}")
        if div_trim:
            division().emit_unpad_rules(writer, max_digits)
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_pad_operands failed: {error}") from error


def fetch_distance(addsub_digits, operand_index):
    """Return the constant distance from a rod to the glyph it reads in FETCH_t.

    Between glyph k of operand t (counted from its right end) and rod k lie: k-1 lower glyphs of
    operand t, t visible glyphs (operators t-1..1 and '='; operands 1..t-1 are hidden ligatures),
    the sign slot, the top rod and R-k value rods: R+t+1 glyphs, so the distance is R+t+2. The
    top rod is column R+1: it only reads a digit when an integer part has more than W digits.

    Args:
        addsub_digits: W.
        operand_index: t.
    """
    try:
        return rod_count(addsub_digits) + operand_index + 2
    except Exception as error:
        raise RuntimeError(f"fetch_distance failed: {error}") from error


def emit_fetch(writer, addsub_digits, operand_index, tier1_digits=None):
    """Emit FETCH_t (Type 8, IgnoreLigatures): the rods read operand t, then operand t is hidden.

    Rule order matters for speed only: a failing rule walks its whole wildcard window before it
    reaches the deciding glyph, so the frequent reads (exhaustion, padding, point) come first.
    The exhaustion chain (D36) keeps every read inside its own expression.

    Tiered rods (research/v3-tiers-v2.md §2.1): called with W = W1, this is the short tier. Its top rod
    (column R1+1) reading a digit writes ovf1 (EXPAND follows) instead of the overflow ovfC, and
    operand t is hidden into its own signed family hd{t}*, which UNHIDE can restore.

    Args:
        writer: FeaWriter.
        addsub_digits: W (W1 for the short tier).
        operand_index: t.
        tier1_digits: W1 of the tiered-rod prototype, or None (main).
    """
    try:
        wildcards = repeat_class(f"WILD_{operand_index}", fetch_distance(addsub_digits, operand_index) - 1)
        inputs, values = value_rod_inputs(operand_index)
        never_states = (inventory.GLYPH_VALUE_SLOT, inventory.GLYPH_NEVER_EXHAUSTED)
        exhausted_outputs = [inventory.GLYPH_NEVER_EXHAUSTED if state in never_states
                             else inventory.real_rod(value, inventory.FLAG_EXHAUSTED)
                             for state, value in zip(inputs, values)]
        live_outputs = [inventory.GLYPH_VALUE_SLOT if state in never_states
                        else inventory.real_rod(value, inventory.FLAG_LIVE)
                        for state, value in zip(inputs, values)]
        inputs_class = glyph_list(inputs)
        point_rods = glyph_list([inventory.GLYPH_POINT_LIVE, inventory.GLYPH_POINT_EXHAUSTED])
        stop_rods = glyph_list([inventory.GLYPH_STOP_ROD, inventory.GLYPH_STOP_EXHAUSTED])
        point_targets = glyph_list([inventory.GLYPH_VALUE_SLOT, inventory.GLYPH_POINT_LIVE,
                                    inventory.GLYPH_POINT_EXHAUSTED])
        writer.begin_lookup(f"{constants.LOOKUP_FETCH_PREFIX}{operand_index}")
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        # 1. Exhaustion: the processed right neighbour found nothing in this pass.
        writer.rule(f"rsub {inputs_class}' @ROD_EXHAUSTED by {glyph_list(exhausted_outputs)}")
        writer.rule(f"rsub {point_rods}' @ROD_EXHAUSTED by {inventory.GLYPH_POINT_EXHAUSTED}")
        writer.rule(f"rsub {stop_rods}' @ROD_EXHAUSTED by {inventory.GLYPH_STOP_EXHAUSTED}")
        # 2. Padding: live, value unchanged, not real. 3. The point column.
        writer.rule(f"rsub {inventory.pad_glyph(operand_index)} {wildcards} {inputs_class}' "
                    f"by {glyph_list(live_outputs)}")
        point_sources = glyph_list([f"@CP_{operand_index}", inventory.virtual_point(operand_index)])
        writer.rule(f"rsub {point_sources} {wildcards} {point_targets}' by {inventory.GLYPH_POINT_LIVE}")
        # 4. Real digits, grouped by signed value: the rod adds the value and is live and real.
        for delta in inventory.signed_range():
            sources = sorted({inventory.confirmed_digit(operand_index, term_sign, abs(delta))
                              for term_sign in inventory.TERM_SIGNS
                              if inventory.TERM_SIGN_VALUE[term_sign] * abs(delta) == delta or delta == 0})
            outputs = [inventory.real_rod(value + delta, inventory.FLAG_LIVE) for value in values]
            writer.rule(f"rsub {glyph_list(sources)} {wildcards} {inputs_class}' by {glyph_list(outputs)}")
        # 5. The top rod (column R+1) reads a digit only when an integer part is too long.
        top_overflow = inventory.GLYPH_OVERFLOW_ROD if tier1_digits is None else inventory.GLYPH_TIER1_OVERFLOW
        writer.rule(f"rsub @CD_{operand_index} {wildcards} {stop_rods}' by {top_overflow}")
        # 6. Nothing found: exhausted for this pass.
        writer.rule(f"rsub {inputs_class}' by {glyph_list(exhausted_outputs)}")
        writer.rule(f"rsub {point_rods}' by {inventory.GLYPH_POINT_EXHAUSTED}")
        writer.rule(f"rsub {stop_rods}' by {inventory.GLYPH_STOP_EXHAUSTED}")
        # 7. Hide operand t: it is processed after every rod of its expression in this pass.
        hidden = hidden_of_operand() if tier1_digits is None else tier_hidden_of_operand(operand_index)
        writer.rule(f"rsub @OPERAND_{operand_index}' by {glyph_list(hidden)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fetch(t={operand_index}) failed: {error}") from error


def emit_expand(writer, tier1_digits, addsub_digits):
    """Emit EXPAND (Type 2, top level, tiers only): an expression whose short top rod read a digit
    gets the rest of the 169-rod frame.

    ``ovf1 -> topL vL x (R - R1)``. Afterwards rod k sits at '=' + R + 3 - k for every k, as in main,
    so FETCH_tL reads columns R1+1 .. R+1 at main's distance R + t + 2; the low rods moved, but the
    short tier has finished them. No nested call (HarfBuzz 2.x's call budget, D38, is not touched).

    Args:
        writer: FeaWriter.
        tier1_digits: W1.
        addsub_digits: W.
    """
    try:
        slots = [inventory.GLYPH_LONG_SLOT] * (rod_count(addsub_digits) - rod_count(tier1_digits))
        writer.begin_lookup(constants.LOOKUP_EXPAND)
        writer.rule(f"sub {inventory.GLYPH_TIER1_OVERFLOW} by {' '.join([inventory.GLYPH_LONG_TOP] + slots)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_expand failed: {error}") from error


def emit_unhide(writer):
    """Emit UNHIDE (Type 1, no lookup flag, tiers only): every operand hidden by the short tier becomes
    readable again (hd{t}{s}_{v} -> cd{t}{s}_{v}, hpt{t} -> cp{t}P, hpad{t} -> pad{t}), so FETCH_tL
    sees operand t visible and operands < t hidden (it re-hides each one), main's FETCH_t geometry.
    Each pair draws the same, so nothing visible changes.

    Args:
        writer: FeaWriter.
    """
    try:
        hidden, restored = [], []
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
            operand_hidden, operand_restored = tier_hidden_glyphs(operand_index)
            hidden += operand_hidden
            restored += operand_restored
        writer.begin_lookup(constants.LOOKUP_UNHIDE)
        writer.rule(f"sub {glyph_list(hidden)} by {glyph_list(restored)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_unhide failed: {error}") from error


def emit_fetch_long(writer, addsub_digits, operand_index):
    """Emit FETCH_tL (Type 8, IgnoreLigatures, tiers only): the long rods read operand t, then operand
    t is hidden for good (main's dH / ptH / padH).

    Main's FETCH_t restricted to the long rod family: columns R1+1 .. R (integer columns only, so no
    padding or point rules) and the long top rod topL (column R+1), whose read is the real overflow
    ovfC. Exhaustion only counts long states, so the first long rod (a short rod on its right) always
    reads. In an expression that was not expanded this lookup only re-hides operand t.

    Args:
        writer: FeaWriter.
        addsub_digits: W.
        operand_index: t.
    """
    try:
        wildcards = repeat_class(f"WILD_{operand_index}", fetch_distance(addsub_digits, operand_index) - 1)
        inputs, values = long_rod_inputs(operand_index)
        never_states = (inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_NEVER_EXHAUSTED)
        exhausted_outputs = [inventory.GLYPH_LONG_NEVER_EXHAUSTED if state in never_states
                             else inventory.long_rod(value, inventory.FLAG_EXHAUSTED)
                             for state, value in zip(inputs, values)]
        inputs_class = glyph_list(inputs)
        top_rods = glyph_list([inventory.GLYPH_LONG_TOP, inventory.GLYPH_LONG_TOP_EXHAUSTED])
        writer.begin_lookup(f"{constants.LOOKUP_FETCH_PREFIX}{operand_index}{constants.LOOKUP_FETCH_LONG_SUFFIX}")
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        writer.rule(f"rsub {inputs_class}' @ROD_EXHAUSTED_L by {glyph_list(exhausted_outputs)}")
        writer.rule(f"rsub {top_rods}' @ROD_EXHAUSTED_L by {inventory.GLYPH_LONG_TOP_EXHAUSTED}")
        for delta in inventory.signed_range():
            sources = sorted({inventory.confirmed_digit(operand_index, term_sign, abs(delta))
                              for term_sign in inventory.TERM_SIGNS
                              if inventory.TERM_SIGN_VALUE[term_sign] * abs(delta) == delta or delta == 0})
            outputs = [inventory.long_rod(value + delta, inventory.FLAG_LIVE) for value in values]
            writer.rule(f"rsub {glyph_list(sources)} {wildcards} {inputs_class}' by {glyph_list(outputs)}")
        writer.rule(f"rsub @CD_{operand_index} {wildcards} {top_rods}' by {inventory.GLYPH_OVERFLOW_ROD}")
        writer.rule(f"rsub {inputs_class}' by {glyph_list(exhausted_outputs)}")
        writer.rule(f"rsub {top_rods}' by {inventory.GLYPH_LONG_TOP_EXHAUSTED}")
        writer.rule(f"rsub @OPERAND_{operand_index}' by {glyph_list(hidden_of_operand())}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_fetch_long(t={operand_index}) failed: {error}") from error


def emit_normalize(writer, tier1_digits=None):
    """Emit NORMALIZE (Type 8, right to left): column sums -> signed digits with carries.

    digit = x - 10 trunc(x/10) (|carry| <= M-1). Rods that no operand reached become the blank
    bq right here (a Type 8 rewrite, no nested call), so the forward passes after it only ever
    touch columns that hold digits (D38): leading rods, trailing fraction rods (only padding was
    there), the point when no operand has a fraction, and the sign slot. A final carry gives a
    digit to the first rod on the left (|carry| <= 3).

    Tiered rods (research/v3-tiers-v2.md §2.4): the long rod family normalises like the short one, so a
    carry crosses the tier boundary like any other column.

    Args:
        writer: FeaWriter.
        tier1_digits: W1 of the tiered-rod prototype, or None (main).
    """
    try:
        real_states, real_values = real_rod_states()
        never_states = [inventory.GLYPH_VALUE_SLOT, inventory.GLYPH_NEVER_EXHAUSTED]
        stop_states = [inventory.GLYPH_STOP_ROD, inventory.GLYPH_STOP_EXHAUSTED]
        if tier1_digits is not None:
            long_states, long_values = long_rod_states()
            real_states, real_values = real_states + long_states, real_values + long_values
            never_states += [inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_NEVER_EXHAUSTED]
            stop_states += [inventory.GLYPH_LONG_TOP, inventory.GLYPH_LONG_TOP_EXHAUSTED]
        never = glyph_list(never_states)
        stop_rods = glyph_list(stop_states)
        point_rods = glyph_list([inventory.GLYPH_POINT_LIVE, inventory.GLYPH_POINT_EXHAUSTED])
        nonzero_carries = [carry for carry in carry_range() if carry != 0]
        writer.begin_lookup(constants.LOOKUP_NORMALIZE)
        for carry in nonzero_carries:
            outputs = [inventory.normalized_rod(*inventory.truncated_division(value + carry)) for value in real_values]
            writer.rule(f"rsub {glyph_list(real_states)}' @CARRY_{inventory.signed_name(carry)} "
                        f"by {glyph_list(outputs)}")
        outputs = [inventory.normalized_rod(*inventory.truncated_division(value)) for value in real_values]
        writer.rule(f"rsub {glyph_list(real_states)}' by {glyph_list(outputs)}")
        for carry in nonzero_carries:
            carry_class = f"@CARRY_{inventory.signed_name(carry)}"
            writer.rule(f"rsub {never}' {carry_class} by {inventory.normalized_rod(carry, 0)}")
            writer.rule(f"rsub {stop_rods}' {carry_class} by {inventory.normalized_rod(carry, 0)}")
        writer.rule(f"rsub {never}' by {BLANK}")
        writer.rule(f"rsub {stop_rods}' by {BLANK}")
        writer.rule(f"rsub {point_rods}' {BLANK} by {BLANK}")
        for carry in carry_range():
            writer.rule(f"rsub {point_rods}' @CARRY_{inventory.signed_name(carry)} by {inventory.point_carry(carry)}")
        writer.rule(f"rsub {point_rods}' by {BLANK}")
        writer.rule(f"rsub {inventory.GLYPH_SIGN_SLOT}' by {BLANK}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_normalize failed: {error}") from error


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
    glyph, not per rod. The other ligatures (confirmed B digits of x, hidden chain operands) are
    always left of '='.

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


def emit_reveal(writer, div_digits=None):
    """Emit REVEAL (Type 8, right to left): a sealed glyph left of a visible one becomes visible.

    Type 8 lookahead sees the glyph this pass has just rewritten, so the uncovering ripples from
    the END (written by SEAL) leftwards through the whole result in one pass, at O(1) cost per
    glyph (v1 tried one rule per distance from '=', O(N^2) per glyph). Leading blanks are left
    of every digit, so the ripple never needs to cross them.

    Re-hide (D51): sealed glyphs draw a pending block. When SEAL was cut inside an expression (an
    abort on HarfBuzz 12.0-15.1, a refused nested call on <= 11.x), the last sealed glyph has a
    hidden, unsealed right neighbour; it becomes hidden again, and the ripple re-hides the rest, so
    those engines still show no result there, exactly as before D51. On >= 15.2 REVEAL never runs
    after such a cut, and the blocks stay: a pending result, not a wrong one.

    Args:
        writer: FeaWriter.
        div_digits: K of the multi-digit division grid (its empty result glyph), or None.
    """
    try:
        hidden, _sealed, visible = final_glyph_families(div_digits)
        writer.begin_lookup(constants.LOOKUP_REVEAL)
        writer.rule(f"rsub @SEALED_DIGIT' @VISIBLE_FINAL by {glyph_list(visible)}")
        writer.rule(f"rsub @SEALED_DIGIT' @HIDDEN_FINAL by {glyph_list(hidden)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_reveal failed: {error}") from error


def emit_reveal_eq(writer):
    """Emit REVEAL_EQ (Type 8, IgnoreLigatures, right after REVEAL; v3 item 2.8, D57: `=?` builds only).

    The sealed '=' draws `=?` and becomes the plain eqShown only when the glyph after it (the leading
    blanks bq are GDEF ligatures and are skipped) is a visible result glyph. REVEAL uncovers a result right
    to left from its END, and makes a sealed glyph visible only next to a visible one, so a visible leftmost
    glyph means the whole result is visible; SEAL wrote that END only after every computing pass finished
    for the expression (D33, D51). On HarfBuzz >= 15.2 an abort stops every pass, so this pass runs only
    after REVEAL finished the whole line: a plain '=' never stands next to blocks or a partial result.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_REVEAL_EQ)
        writer.line(f"{INDENT}lookupflag {constants.LOOKUP_FLAG_IGNORE_LIGATURES};")
        writer.rule(f"rsub {inventory.GLYPH_EQ_DONE}' @VISIBLE_FINAL by {constants.GLYPH_EQ_SHOWN}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_reveal_eq failed: {error}") from error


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


def emit_gdef(writer, glyph_order, tier1_digits=None, div_digits=None, div_trim=False):
    """Emit the GDEF glyph classes. LIGATURES: operand glyphs a FETCH pass has read (dH, ptH,
    padH: later FETCH passes do not see them, D-CHAIN), the blank bq (SEAL steps over it, D38) and the
    B row heads of x (D43). MARKS: the combining-mark glyph (what HarfBuzz synthesised for it from
    Unicode before the font had a GDEF) and the hidden grid cells of x. Every other glyph is a BASE.
    Ligature glyphs keep their advance (marks would be zeroed).

    Args:
        writer: FeaWriter.
        glyph_order: every glyph name of the font, in order.
        tier1_digits: W1 of the tiered rods, or None (v2's single frame). With tiers the short tier's
            per-operand hidden family hd{t}* is a ligature too.
        div_digits: K of the multi-digit division grid (its grid ligatures and marks), or None.
        div_trim: the v3-compact grid trims (row 1's c_0 glyphs are ligatures).
    """
    try:
        ligatures = ([inventory.hidden_operand_digit(value) for value in DIGITS]
                     + [inventory.GLYPH_HIDDEN_POINT, inventory.GLYPH_HIDDEN_PAD, BLANK] + mul_b_digits())
        if tier1_digits is not None:
            for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
                ligatures += tier_hidden_glyphs(operand_index)[0]
        if mul_register.is_register():
            # v4 (D67): the used-up B digits are ligatures and mZ a mark (the grid views skip both).
            ligatures += mul_register.gdef_ligatures()
            marks = [constants.GLYPH_COMBINING_MARK] + mul_register.gdef_marks()
        else:
            marks = [constants.GLYPH_COMBINING_MARK] + mul_mark_cells()
        if div_digits:
            ligatures += division().gdef_ligatures(div_digits, div_trim)
            marks += division().gdef_marks()
        excluded = set(ligatures + marks + [constants.NOTDEF])
        bases = [name for name in glyph_order if name not in excluded]
        writer.define_class("GDEF_BASE", bases)
        writer.define_class("GDEF_LIGATURE", ligatures)
        writer.define_class("GDEF_MARK", marks)
        writer.line("table GDEF {")
        writer.line(f"{INDENT}GlyphClassDef @GDEF_BASE, @GDEF_LIGATURE, @GDEF_MARK, ;")
        writer.line("} GDEF;")
    except Exception as error:
        raise RuntimeError(f"emit_gdef failed: {error}") from error


def emit_remainder_form(writer):
    """Emit REMFORM_JOIN (Type 4) and REMFORM_SPLIT (Type 2), after ZEROS and before SEAL, under ss02 only
    (D55).

    JOIN replaces the hidden division point (it carries the remainder r) and the hidden fraction digits of
    one division result by one hidden ligature; SPLIT expands it into the v2 glyphs hRem and h{r}, which
    SEAL and REVEAL then show as 'r' and r (and BEADS, under ss01, draws r as a rod). Both run while the
    result is still hidden (zero advance, nothing drawn), because a ligature is not atomic under a
    HarfBuzz >= 12 budget abort: the pass is reset, but the ligature glyph written in place of the first
    component stays while the other components are not removed. Before SEAL that leftover is invisible,
    and an abort there also stops SEAL (every later forward pass), so the expression shows nothing. With
    ss02 off they never run.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_REMAINDER_FORM_JOIN)
        for (divisor, remainder) in inventory.DIVISION_FRACTIONS:
            fraction = " ".join(inventory.fraction_glyphs(inventory.HIDDEN_PREFIX, divisor, remainder))
            writer.rule(f"sub {fraction} by {inventory.remainder_form_glyph(remainder)}")
        writer.end_lookup()
        writer.begin_lookup(constants.LOOKUP_REMAINDER_FORM_SPLIT)
        for remainder in inventory.DIVISION_REMAINDERS:
            writer.rule(f"sub {inventory.remainder_form_glyph(remainder)} by {inventory.HIDDEN_REMAINDER} "
                        f"{hidden_digit(remainder)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_remainder_form failed: {error}") from error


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


def emit_caps(writer):
    """Emit CAPS_LOWER and CAPS_UPPER (Type 1, display only; RT4-C C-2).

    CAPS_LOWER maps the lowercase Latin letters to the capital glyphs (registered under smcp and
    pcap); CAPS_UPPER maps the capitals to themselves (c2sc and c2pc). Their only job is to exist:
    a font that has these features is shaped by the browser in one run, while a font without them
    gets synthesized small caps, which shapes every letter as a separate scaled run and so splits
    `0x10+1=` before the digits. Both lookups touch letters only and run after every computing
    lookup, so they cannot change what an expression computes.

    Args:
        writer: FeaWriter.
    """
    try:
        lowercase = [constants.CMAP_ENTRIES[code] for code in constants.LATIN_LOWERCASE_RANGE]
        capitals = [constants.CMAP_ENTRIES[code - constants.LATIN_CASE_OFFSET] for code in constants.LATIN_LOWERCASE_RANGE]
        writer.begin_lookup(constants.LOOKUP_CAPS_LOWER)
        writer.rule(f"sub {glyph_list(lowercase)} by {glyph_list(capitals)}")
        writer.end_lookup()
        writer.begin_lookup(constants.LOOKUP_CAPS_UPPER)
        writer.rule(f"sub {glyph_list(capitals)} by {glyph_list(capitals)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_caps failed: {error}") from error


def emit_features(writer, tier1_digits=None, qmark=False, div_digits=None, copy_null=None):
    """Register every computing lookup under rlig only (decision D25), and the display-only
    lookups under their display features only: BEADS under ss01 (D39), CAPS_LOWER under smcp and
    pcap, CAPS_UPPER under c2sc and c2pc (RT4-C C-2).

    Args:
        writer: FeaWriter.
        tier1_digits: W1 of the tiered rods, or None (v2's single frame).
        qmark: truthy (the `=?` drawing) for a `=?` build (REVEAL_EQ joins rlig after REVEAL).
        div_digits: K of the multi-digit division grid (adds its grid lookups, and KDIV_FORM under ss02),
            or None.
        copy_null: constants.COPY_NULL_CHOICES (speed-copy): KDIV_NULLS joins rlig before KDIV_COPY unless v32.
    """
    try:
        for feature_tag in constants.FEATURE_TAGS:
            writer.line(f"feature {feature_tag} {{")
            for lookup_name in constants.top_level_lookups(tier1_digits, qmark, div_digits, copy_null):
                if lookup_name not in constants.display_lookups(div_digits):
                    writer.line(f"{INDENT}lookup {lookup_name};")
            writer.line(f"}} {feature_tag};")
        for feature_tag, lookup_names in constants.display_features(div_digits):
            writer.line(f"feature {feature_tag} {{")
            for lookup_name in lookup_names:
                writer.line(f"{INDENT}lookup {lookup_name};")
            writer.line(f"}} {feature_tag};")
    except Exception as error:
        raise RuntimeError(f"emit_features failed: {error}") from error


def generate_fea(max_digits, boundary_mode=constants.BOUNDARY_LOOSE, addsub_digits=None,
                 tier1_digits=constants.DEFAULT_TIER1_DIGITS, qmark=constants.DEFAULT_QMARK_STYLE,
                 div_digits=constants.DEFAULT_DIV_DIGITS, div_trim=constants.DEFAULT_DIV_TRIM,
                 grid_order=constants.DEFAULT_GRID_ORDER, copy_null=constants.DEFAULT_COPY_NULL):
    """Return (feature-file text, FeaWriter) for the whole calculator.

    Args:
        max_digits: N, maximum digits per operand of x and /.
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        addsub_digits: W, maximum integer digits per operand of + and - (default DEFAULT_ADDSUB_DIGITS).
        tier1_digits: W1 of the tiered rods (research/v3-tiers-v2.md, D56), 1 <= W1 < W, or None
            for v2's single frame.
        qmark: the `=?` drawing (v3 item 2.8, D57, default stacked:D): add REVEAL_EQ and the `=?` glyphs
            (research/v3-qmark-v2.md); None or False for v2.1's '='.
        div_digits: K, maximum digits of a divisor (v3 item 2.1, D58, research/v3-div-v2.md, default 2); None:
            one-digit division only.
        div_trim: the v3-compact grid trims (research/v3-compact.md); needs div_digits.
        grid_order: constants.GRID_ORDER_CHOICES, the order of KDIV_CASCADE's exclusive subtables (research/grid-b.md).
        copy_null: constants.COPY_NULL_CHOICES, how the grid's null slots are made (research/speed-copy.md);
            only a trimmed grid build uses it.
    """
    try:
        if boundary_mode not in constants.BOUNDARY_MODES:
            raise ValueError(f"unknown boundary mode {boundary_mode!r}")
        if not (div_digits and div_trim):
            copy_null = constants.COPY_NULL_V32
        if addsub_digits is None:
            addsub_digits = constants.DEFAULT_ADDSUB_DIGITS
        if tier1_digits is not None and not 1 <= tier1_digits < addsub_digits:
            raise ValueError(f"need 1 <= W1 < W, got W1={tier1_digits} W={addsub_digits}")
        short_digits = addsub_digits if tier1_digits is None else tier1_digits
        writer = FeaWriter()
        for script_tag, language_tag in constants.LANGUAGE_SYSTEMS:
            writer.line(f"languagesystem {script_tag} {language_tag};")
        glyph_order = [spec.name for spec in inventory.build_inventory(max_digits, tier1_digits=tier1_digits,
                                                                       qmark=qmark, div_digits=div_digits,
                                                                       div_trim=div_trim)]
        emit_classes(writer, max_digits, boundary_mode, glyph_order, tier1_digits, div_digits, div_trim, copy_null)
        emit_nested_lookups(writer)
        emit_padding_nested(writer)
        if div_trim:
            division().emit_unpad_nested(writer, max_digits)
        if div_digits and division().uses_null_pass(copy_null, div_trim):
            division().emit_null_slot_nested(writer, max_digits)
        emit_glue(writer)
        emit_tag(writer, max_digits, div_digits)
        emit_confirm(writer, max_digits, boundary_mode, div_digits)
        if div_digits:
            division().emit_form(writer)
        emit_pad_operands(writer, max_digits, div_trim)
        emit_pad(writer, max_digits, short_digits, div_digits)
        emit_copy_a(writer, max_digits)
        for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
            emit_fetch(writer, short_digits, operand_index, tier1_digits)
        if tier1_digits is not None:
            emit_expand(writer, tier1_digits, addsub_digits)
            emit_unhide(writer)
            for operand_index in range(1, constants.DEFAULT_CHAIN_OPERANDS + 1):
                emit_fetch_long(writer, addsub_digits, operand_index)
        emit_normalize(writer, tier1_digits)
        if mul_register.is_register():
            mul_register.emit_lookups(writer, max_digits)   # v4 (D67): the running-total register
        else:
            emit_mul_fill_a0(writer, max_digits)
            emit_mul_fill_a(writer, max_digits)
            emit_mul_csa(writer, max_digits)
            if not is_ripple_grid():
                emit_mul_carry(writer)   # v3.3's csa grid only: the ripple grid resolves its top row in MUL_CSA
            emit_mul_read(writer, max_digits)
        if div_digits:
            division().emit_grid_lookups(writer, max_digits, div_digits, div_trim, grid_order, copy_null)
        emit_local(writer)
        emit_ripple(writer)
        emit_remainder(writer)
        emit_zeros(writer, div_digits)
        emit_remainder_form(writer)
        emit_seal(writer)
        emit_reveal(writer, div_digits)
        if qmark:
            emit_reveal_eq(writer)
        emit_beads(writer)
        emit_caps(writer)
        emit_closure(writer, glyph_order)
        emit_gdef(writer, glyph_order, tier1_digits, div_digits, div_trim)
        emit_features(writer, tier1_digits, qmark, div_digits, copy_null)
        return writer.text(), writer
    except Exception as error:
        raise RuntimeError(f"generate_fea(N={max_digits}) failed: {error}") from error


