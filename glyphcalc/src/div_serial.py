"""v4 serial long division (research/v4-div-serial.md, D68, v4 work in progress): A / B for a typed divisor of
2..20 digits, on one long-division register instead of the K grid (div_grid.py). A one-digit B keeps D55.

Only a build with ``build_font.py --div-path serial`` (the default) calls this module; ``--div-path grid`` builds
v4-merge80's grid. The module offers the same hooks as div_grid (classes, TAG/CONFIRM/PAD rules, KDIV_FORM, GDEF,
inventory), so gsub_program.py picks one of the two modules and calls it the same way.

Display (decisions.md): a typed divisor of 2..3 digits shows v3.4's result (the exact decimal with the repetend
barred, or 8 cut digits and the marker); 4..20 digits show the exact decimal when it ends within 8 digits, else 8
truncated digits and the marker, without bars; a remainder of 0 shows the integer; B = 0 shows E; under ss02
`q r rem` (or `q`). More than 20 typed divisor digits are no expression for TAG.

Pipeline (top-level passes, all gated: each advances the completion token kstk right after '='):

    TAG / CONFIRM   '=' after a digit, '/', b = 2..20 digits becomes kdEqT{b}, then kdEq{b} (kdEq0 for B = 0)
    KDIV_FORM       ss02: kdEq{b} -> kdEqR{b}
    PAD             kdEq{b} -> kdEq{b} kstk0 ksX x 21 [queue of 28 places with its marks] ksEnd
    KS_LOADB        Type 8: raw cell X_k reads divisor digit 21 - k (the operator gives the leading 0; the cells
                    beyond it read nothing)
    KS_LOADA        Type 8: integer queue glyph j reads dividend digit 20 - j
    KS_DELX         the raw cells that read nothing go: the register is |B| + 1 cells wide
    KS_NLOAD        every loaded cell becomes a register cell
    per place p = 1..28: KS_SLIDE{p} (forward, nested KS_SHIFT / KS_TOPS / KS_TOPU / KS_READY: the register moves
                    one glyph right: its top cell becomes quotient slot p, the queue head joins at the bottom), then 4 trial subtractions 5B, 2B, 2B, B
                    (KS_RIPPLE{p}_{i}: Type 8 borrow ripple; KS_COMMIT{p}_{i}: the slot gains the weight and the
                    trial commits when the top cell does not borrow)
    KS_SNAP{j}      after place 20 + j (plain, 2..3 digits): phase j's holders copy the remainder r_j
    KS_LZ, KS_FIN   the remainder's leading zeros; the end glyph learns whether the remainder is 0
    KS_EQ0..8       v3.4's comparisons on the snapshots: r_j = 0, r_j = r_{j-s}
    KS_DECIDE       the first event (pre, evZ, ev{p}, post), left to right
    KS_STATUS       each fraction slot gets its status (hidden, plain, barred, cut)
    KS_SHOW         every slot, point, marker, 'r' and remainder cell becomes a hidden final glyph
    KS_DELM         the machine goes; the token goes only at its final value, so SEAL (which needs '='
                    next to the result) seals nothing unless every gated pass ran

Layout after PAD (left to right; marks are invisible to the walk, which runs IgnoreMarks):

    A op B  kdEq{b} kstk0  X_1 .. X_21  Q_1 .. Q_20 Z_1 .. Z_8  ksEnd           (plain; ss02: Z x 8 then Q x 20)

Position p (1-based, counted after KS_DELX) is the glyph that becomes quotient slot p: X_{20-b+p} for p <= b + 1,
else queue glyph p - b - 1. A mark spawned right after position p stays next to slot p:
    plain, b = 2..3: phase group j after position 20 + j: [kdSb (c2: 0 for b = 2) holders c1 c0]
    plain, b = 4..20: ksP after position 20, ksM after position 28
    ss02: ksR after position 28

After the walk: kdEq{b} kstk  slot_1 .. slot_28 (with the marks)  remainder cells (b + 1)  ksEnd
"""

import re

import constants
import div_grid
import glyph_inventory as inventory

DIGITS = tuple(range(constants.RADIX))
NONZERO = tuple(range(1, constants.RADIX))
INDENT = "    "
NULL_OUTPUT = "NULL"
SEEN_STATES = (0, 1)
BORROW_STATES = (0, 1)
CLASS = constants.SERIAL_CLASS_PREFIX
MODE_PLAIN = "plain"
MODE_REMAINDER = "remainder"
FLAG_IGNORE_MARKS = "IgnoreMarks"
FLAG_IGNORE_MARKS_LIGATURES = "IgnoreMarks IgnoreLigatures"


# ---------------------------------------------------------------------------
# Helpers and glyph names
# ---------------------------------------------------------------------------
def glyph_list(names):
    """Format glyph names as an inline feature-file class ``[a b c]``.

    Args:
        names: iterable of glyph names or @class references.
    """
    try:
        return "[" + " ".join(names) + "]"
    except Exception as error:
        raise RuntimeError(f"glyph_list failed: {error}") from error


def class_ref(name):
    """Return the @reference of a serial class.

    Args:
        name: the class name without the serial prefix.
    """
    try:
        return f"@{CLASS}{name}"
    except Exception as error:
        raise RuntimeError(f"class_ref({name}) failed: {error}") from error


def repeat_ref(name, count):
    """Return ``count`` copies of a serial class reference separated by spaces.

    Args:
        name: the class name without the serial prefix.
        count: number of copies.
    """
    try:
        return " ".join([class_ref(name)] * count)
    except Exception as error:
        raise RuntimeError(f"repeat_ref({name}) failed: {error}") from error


def define(writer, name, members):
    """Define a serial glyph class and return its @reference.

    Args:
        writer: FeaWriter.
        name: the class name without the serial prefix.
        members: glyph names or @class references.
    """
    try:
        writer.define_class(f"{CLASS}{name}", list(members))
        return class_ref(name)
    except Exception as error:
        raise RuntimeError(f"define({name}) failed: {error}") from error


def divisor_widths():
    """Return every typed divisor length of the serial path: 2..20."""
    try:
        return tuple(range(constants.KDIV_MIN_DIVISOR_DIGITS, constants.SERIAL_MAX_DIVISOR_DIGITS + 1))
    except Exception as error:
        raise RuntimeError(f"divisor_widths failed: {error}") from error


def short_width(width):
    """Return True for a typed divisor length with v3.4's display (repetend bars): 2..3.

    Args:
        width: typed divisor digits.
    """
    try:
        return width <= constants.SERIAL_SHORT_DIVISOR_DIGITS
    except Exception as error:
        raise RuntimeError(f"short_width({width}) failed: {error}") from error


def b_tag(value):
    """Return the tagged B digit glyph.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.SERIAL_PREFIX_B_TAG}{value}"
    except Exception as error:
        raise RuntimeError(f"b_tag({value}) failed: {error}") from error


def b_first(value):
    """Return the confirmed first B digit (nonzero).

    Args:
        value: digit 1..9.
    """
    try:
        return f"{constants.KDIV_PREFIX_B_FIRST}{value}"
    except Exception as error:
        raise RuntimeError(f"b_first({value}) failed: {error}") from error


def b_confirmed(value):
    """Return a confirmed B digit after the first.

    Args:
        value: digit 0..9.
    """
    try:
        return f"{constants.KDIV_PREFIX_B_CONFIRMED}{value}"
    except Exception as error:
        raise RuntimeError(f"b_confirmed({value}) failed: {error}") from error


def b_digit_glyphs():
    """Return every confirmed B digit glyph (first nonzero, first zero, zero so far, confirmed)."""
    try:
        return ([b_first(value) for value in NONZERO] + [constants.KDIV_PREFIX_B_FIRST_ZERO,
                                                         constants.KDIV_GLYPH_B_ZERO_SO_FAR]
                + [b_confirmed(value) for value in DIGITS])
    except Exception as error:
        raise RuntimeError(f"b_digit_glyphs failed: {error}") from error


def b_value_glyphs(value):
    """Return the confirmed B digit glyphs that stand for one value.

    Args:
        value: digit 0..9.
    """
    try:
        if value == 0:
            return [b_confirmed(0), constants.KDIV_GLYPH_B_ZERO_SO_FAR, constants.KDIV_PREFIX_B_FIRST_ZERO]
        return [b_confirmed(value), b_first(value)]
    except Exception as error:
        raise RuntimeError(f"b_value_glyphs({value}) failed: {error}") from error


def eq_tag(width):
    """Return the tagged '=' of a divisor of ``width`` typed digits.

    Args:
        width: 2..20.
    """
    try:
        return f"{constants.SERIAL_PREFIX_EQ_TAG}{width}"
    except Exception as error:
        raise RuntimeError(f"eq_tag({width}) failed: {error}") from error


def eq_plain(width):
    """Return the confirmed plain '=' of a divisor of ``width`` typed digits.

    Args:
        width: 2..20.
    """
    try:
        return f"{constants.SERIAL_PREFIX_EQ}{width}"
    except Exception as error:
        raise RuntimeError(f"eq_plain({width}) failed: {error}") from error


def eq_remainder(width):
    """Return the confirmed ss02 '=' of a divisor of ``width`` typed digits.

    Args:
        width: 2..20.
    """
    try:
        return f"{constants.SERIAL_PREFIX_EQ_REMAINDER}{width}"
    except Exception as error:
        raise RuntimeError(f"eq_remainder({width}) failed: {error}") from error


def equal_tag_forms():
    """Return the tagged '=' glyphs (EQUAL_ANY: CONFIRM reverts them like the other '=' tags)."""
    try:
        return [eq_tag(width) for width in divisor_widths()]
    except Exception as error:
        raise RuntimeError(f"equal_tag_forms failed: {error}") from error


def equal_forms():
    """Return the confirmed '=' forms (EQD: SEAL seals them; a `=?` build draws them as `=?`)."""
    try:
        return ([eq_plain(width) for width in divisor_widths()] + [constants.KDIV_GLYPH_EQ_ZERO]
                + [eq_remainder(width) for width in divisor_widths()])
    except Exception as error:
        raise RuntimeError(f"equal_forms failed: {error}") from error


def cell(own_b, right_b, value):
    """Return a register cell (own divisor digit, the right neighbour's divisor digit, value).

    Args:
        own_b: b_i.
        right_b: b_{i-1}.
        value: the cell's digit.
    """
    try:
        return f"{constants.SERIAL_PREFIX_CELL}{own_b}{right_b}{value}"
    except Exception as error:
        raise RuntimeError(f"cell failed: {error}") from error


def trial(borrow, own_b, right_b, value):
    """Return a trial cell (borrow in, b, n, value before the trial).

    Args:
        borrow: 0 or 1.
        own_b: b_i.
        right_b: b_{i-1}.
        value: the cell's digit before the trial.
    """
    try:
        return f"{constants.SERIAL_PREFIX_TRIAL}{borrow}{own_b}{right_b}{value}"
    except Exception as error:
        raise RuntimeError(f"trial failed: {error}") from error


def slot_state(digit, seen):
    """Return a quotient slot (digit, a nonzero digit to its left).

    Args:
        digit: 0..9.
        seen: 0 or 1.
    """
    try:
        return f"{constants.SERIAL_PREFIX_QUOTIENT}{digit}{seen}"
    except Exception as error:
        raise RuntimeError(f"slot_state failed: {error}") from error


def holder(width, phase, position):
    """Return an unfilled snapshot holder.

    Args:
        width: typed divisor length 2 or 3.
        phase: 0..8.
        position: remainder digit 0..width-1.
    """
    try:
        return f"{constants.SERIAL_PREFIX_HOLDER}{width}_{phase}_{position}"
    except Exception as error:
        raise RuntimeError(f"holder failed: {error}") from error


def token(index):
    """Return the completion token glyph of a count.

    Args:
        index: 0..token_count() - 1.
    """
    try:
        return f"{constants.SERIAL_PREFIX_TOKEN}{index}"
    except Exception as error:
        raise RuntimeError(f"token({index}) failed: {error}") from error


def token_count():
    """Return the number of token glyphs: one per gated pass plus the start value."""
    try:
        return len(constants.serial_lookups()) + 1
    except Exception as error:
        raise RuntimeError(f"token_count failed: {error}") from error


def ready(name):
    """Return the ready form of a queue glyph (the queue head).

    Args:
        name: a queue glyph.
    """
    try:
        return name + constants.SERIAL_READY_SUFFIX
    except Exception as error:
        raise RuntimeError(f"ready({name}) failed: {error}") from error


def loaded_a(value):
    """Return the queue glyph that read dividend digit ``value``.

    Args:
        value: 1..9.
    """
    try:
        return f"{constants.SERIAL_PREFIX_LOADED_A}{value}"
    except Exception as error:
        raise RuntimeError(f"loaded_a({value}) failed: {error}") from error


def loaded_b(value):
    """Return the raw cell that read divisor digit ``value``.

    Args:
        value: 0..9.
    """
    try:
        return f"{constants.SERIAL_PREFIX_LOADED_B}{value}"
    except Exception as error:
        raise RuntimeError(f"loaded_b({value}) failed: {error}") from error


def rem_seen(value):
    """Return the remainder cell at or after the first nonzero remainder digit.

    Args:
        value: 0..9.
    """
    try:
        return f"{constants.SERIAL_PREFIX_REM_SEEN}{value}"
    except Exception as error:
        raise RuntimeError(f"rem_seen({value}) failed: {error}") from error


def fraction_digit(value):
    """Return the shown fraction digit of a 4..20-digit divisor before KS_DELM.

    Args:
        value: 0..9.
    """
    try:
        return f"{constants.SERIAL_PREFIX_FRACTION}{value}"
    except Exception as error:
        raise RuntimeError(f"fraction_digit({value}) failed: {error}") from error


def hidden_digit(value):
    """Return the hidden final digit glyph (h{v}).

    Args:
        value: 0..9.
    """
    try:
        return f"{inventory.HIDDEN_PREFIX}{value}"
    except Exception as error:
        raise RuntimeError(f"hidden_digit({value}) failed: {error}") from error


def multiple_digit(weight, own_b, right_b):
    """Return digit i of weight x B from the local divisor digits (carry-free for 5, 2 and 1).

    Args:
        weight: 5, 2 or 1.
        own_b: b_i.
        right_b: b_{i-1} (the less significant neighbour).
    """
    try:
        if weight == 5:
            return 5 * (own_b % 2) + right_b // 2
        if weight == 2:
            return (2 * own_b) % 10 + (1 if right_b >= 5 else 0)
        return own_b
    except Exception as error:
        raise RuntimeError(f"multiple_digit failed: {error}") from error


def all_cells():
    """Return every register cell state (b, n, r) in a fixed order."""
    try:
        return [(own_b, right_b, value) for own_b in DIGITS for right_b in DIGITS for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"all_cells failed: {error}") from error


def all_trials():
    """Return every trial state (k, b, n, r) in a fixed order."""
    try:
        return [(borrow, own_b, right_b, value) for borrow in BORROW_STATES for own_b in DIGITS
                for right_b in DIGITS for value in DIGITS]
    except Exception as error:
        raise RuntimeError(f"all_trials failed: {error}") from error


def borrow_out(weight, state):
    """Return 1 when the trial cell borrows from its left neighbour.

    Args:
        weight: 5, 2 or 1.
        state: (k, b, n, r).
    """
    try:
        borrow, own_b, right_b, value = state
        return 1 if value < multiple_digit(weight, own_b, right_b) + borrow else 0
    except Exception as error:
        raise RuntimeError(f"borrow_out failed: {error}") from error


def queue_plain_glyphs():
    """Return the queue glyphs in their plain form: the slot, the loaded slots, the zero slot."""
    try:
        return [constants.SERIAL_GLYPH_SLOT] + [loaded_a(value) for value in NONZERO] + [constants.SERIAL_GLYPH_ZERO_SLOT]
    except Exception as error:
        raise RuntimeError(f"queue_plain_glyphs failed: {error}") from error


def slot_glyphs():
    """Return every quotient slot state, digit-major."""
    try:
        return [slot_state(digit, seen) for digit in DIGITS for seen in SEEN_STATES]
    except Exception as error:
        raise RuntimeError(f"slot_glyphs failed: {error}") from error


def holder_glyphs():
    """Return every unfilled snapshot holder."""
    try:
        return [holder(width, phase, position) for width in constants.SERIAL_SNAPSHOT_WIDTHS
                for phase in range(constants.SERIAL_FRACTION_PLACES + 1) for position in range(width - 1, -1, -1)]
    except Exception as error:
        raise RuntimeError(f"holder_glyphs failed: {error}") from error


def comparison_cells():
    """Return the remainder cells of the comparison view: kdc{v}_{e}, value-major."""
    try:
        return [div_grid.remainder_cell(value, equal) for value in DIGITS for equal in (0, 1)]
    except Exception as error:
        raise RuntimeError(f"comparison_cells failed: {error}") from error


def summary_glyphs():
    """Return the summary cell states: blank, then v3.4's kdSn, kdSz, kdS1..8."""
    try:
        return ([constants.SERIAL_GLYPH_SUMMARY_BLANK]
                + [div_grid.summary_glyph(state) for state in div_grid.summary_states()])
    except Exception as error:
        raise RuntimeError(f"summary_glyphs failed: {error}") from error


def decision_glyphs():
    """Return the decision states (v3.4's kdDpre, kdDevZ, kdDev1..8, kdDpost)."""
    try:
        return [div_grid.decision_glyph(state) for state in div_grid.decision_states()]
    except Exception as error:
        raise RuntimeError(f"decision_glyphs failed: {error}") from error


def status_glyphs():
    """Return the fraction slots after KS_STATUS: kdfd{v}{status}, value-major."""
    try:
        return [div_grid.fraction_holder(value, status) for value in DIGITS for status in constants.KDIV_STATUSES]
    except Exception as error:
        raise RuntimeError(f"status_glyphs failed: {error}") from error


def end_glyphs():
    """Return the end glyph states: plain (spawned, remainder 0, not 0) then ss02 (the same)."""
    try:
        return [constants.SERIAL_GLYPH_END, constants.SERIAL_GLYPH_END_ZERO, constants.SERIAL_GLYPH_END_NONZERO,
                constants.SERIAL_GLYPH_END_REMAINDER, constants.SERIAL_GLYPH_END_REMAINDER_ZERO,
                constants.SERIAL_GLYPH_END_REMAINDER_NONZERO]
    except Exception as error:
        raise RuntimeError(f"end_glyphs failed: {error}") from error


def machine_glyphs():
    """Return every glyph of the serial machine (blank, zero advance), in glyph order."""
    try:
        names = [constants.SERIAL_GLYPH_RAW_CELL] + [loaded_b(value) for value in DIGITS]
        names += [cell(*state) for state in all_cells()]
        names += [trial(*state) for state in all_trials()]
        queue = queue_plain_glyphs()
        names += queue + [ready(name) for name in queue]
        names += slot_glyphs()
        names += [constants.SERIAL_GLYPH_REM_UNSEEN] + [rem_seen(value) for value in DIGITS]
        names += [constants.SERIAL_GLYPH_REM_ZERO]
        names += end_glyphs()
        names += [token(index) for index in range(token_count())]
        names += holder_glyphs()
        names += comparison_cells() + summary_glyphs() + decision_glyphs() + status_glyphs()
        names += [constants.SERIAL_GLYPH_POINT, constants.SERIAL_GLYPH_MARKER, constants.SERIAL_GLYPH_R,
                  constants.SERIAL_GLYPH_EXACT, constants.SERIAL_GLYPH_STRIPPED]
        names += [fraction_digit(value) for value in DIGITS]
        names += [constants.SERIAL_GLYPH_NO_POINT, constants.SERIAL_GLYPH_NO_R]
        return names
    except Exception as error:
        raise RuntimeError(f"machine_glyphs failed: {error}") from error


# ---------------------------------------------------------------------------
# Inventory, final glyphs, GDEF
# ---------------------------------------------------------------------------
def digest_block(glyph_id):
    """Return the HarfBuzz digest block of a glyph ID (its 64-ID block mod 64).

    Args:
        glyph_id: glyph ID.
    """
    try:
        return (glyph_id >> constants.SERIAL_DIGEST_BLOCK_BITS) % constants.SERIAL_DIGEST_BLOCKS
    except Exception as error:
        raise RuntimeError(f"digest_block({glyph_id}) failed: {error}") from error


def free_digest_blocks(existing_names):
    """Return the digest blocks no glyph before the serial block uses (IDs 128..511 count as free when every name
    there is a cmap glyph of another script: no calculator line makes them).

    Args:
        existing_names: the glyph names already in the inventory, in ID order.
    """
    try:
        pattern = re.compile(constants.SERIAL_DIGEST_TEXT_NAME_PATTERN)
        text_ids = range(constants.SERIAL_DIGEST_TEXT_FIRST_ID, min(constants.SERIAL_DIGEST_TEXT_END_ID,
                                                                     len(existing_names)))
        text_only = all(pattern.match(existing_names[glyph_id]) for glyph_id in text_ids)
        used = set()
        for glyph_id in range(len(existing_names)):
            if text_only and glyph_id in text_ids:
                continue
            used.add(digest_block(glyph_id))
        return set(range(constants.SERIAL_DIGEST_BLOCKS)) - used
    except Exception as error:
        raise RuntimeError(f"free_digest_blocks failed: {error}") from error


def place_entries(front, machine, existing_names):
    """Return the serial entries in glyph order: every machine glyph at an ID in a free digest block; the front-end
    glyphs (never in a serial pass's coverage) and then empty fillers take the IDs in between.

    Args:
        front: front-end entries (name, kind, argument).
        machine: machine entries (name, kind, argument).
        existing_names: the glyph names already in the inventory, in ID order.
    """
    try:
        free = free_digest_blocks(existing_names)
        if not free:
            return front + machine
        placed = []
        front_queue = list(front)
        machine_queue = list(machine)
        glyph_id = len(existing_names)
        fillers = 0
        while machine_queue:
            if digest_block(glyph_id) in free:
                placed.append(machine_queue.pop(0))
            elif front_queue:
                placed.append(front_queue.pop(0))
            else:
                placed.append((f"{constants.SERIAL_PREFIX_FILLER}{fillers}", inventory.GRID_ENTRY_BLANK, None))
                fillers += 1
            glyph_id += 1
        return placed + front_queue
    except Exception as error:
        raise RuntimeError(f"place_entries failed: {error}") from error


def inventory_entries(max_digits, div_digits, div_trim=False, existing_names=None):
    """Return the serial path's glyphs as (name, kind, argument), in glyph order (div_grid.inventory_entries kinds).

    The block is appended after every shipped glyph, as the grid's was, so no shipped glyph ID moves. With
    ``existing_names`` the machine glyphs are placed in free HarfBuzz digest blocks (place_entries).

    Args:
        max_digits: N (unused: the register is sized by SERIAL_RAW_CELLS).
        div_digits: K of the grid hook (unused by the serial path).
        div_trim: the grid trims (unused by the serial path).
        existing_names: the glyph names before the serial block, in ID order, or None for no placement.
    """
    try:
        entries = [(b_tag(value), inventory.GRID_ENTRY_DIGIT, value) for value in DIGITS]
        entries += [(eq_tag(width), inventory.GRID_ENTRY_EQUAL, None) for width in divisor_widths()]
        entries += [(b_first(value), inventory.GRID_ENTRY_DIGIT, value) for value in NONZERO]
        entries.append((constants.KDIV_PREFIX_B_FIRST_ZERO, inventory.GRID_ENTRY_DIGIT, 0))
        entries += [(b_confirmed(value), inventory.GRID_ENTRY_DIGIT, value) for value in DIGITS]
        entries.append((constants.KDIV_GLYPH_B_ZERO_SO_FAR, inventory.GRID_ENTRY_DIGIT, 0))
        for raw_glyph in div_grid.division_raw_operators():
            entries.append((div_grid.grid_operator(raw_glyph), inventory.GRID_ENTRY_OPERATOR, raw_glyph))
        entries += [(name, inventory.GRID_ENTRY_EQUAL, None) for name in equal_forms()]
        entries.append((constants.GLYPH_PENDING_CUT, inventory.GRID_ENTRY_HELPER, None))
        machine = [(name, inventory.GRID_ENTRY_BLANK, None) for name in machine_glyphs()]
        if existing_names is None:
            return entries + machine
        return place_entries(entries, machine, existing_names)
    except Exception as error:
        raise RuntimeError(f"inventory_entries failed: {error}") from error


def result_family_entries():
    """Return the final result glyphs the serial path adds to each family (the grid's: hNull, barred 0 and 9, the
    cut marker)."""
    try:
        return div_grid.result_family_entries()
    except Exception as error:
        raise RuntimeError(f"result_family_entries failed: {error}") from error


def final_glyph_extras():
    """Return (hidden, sealed, visible) final result glyphs added to SEAL's and REVEAL's families (the grid's)."""
    try:
        return div_grid.final_glyph_extras()
    except Exception as error:
        raise RuntimeError(f"final_glyph_extras failed: {error}") from error


def gdef_ligatures(div_digits, div_trim=False):
    """Return the serial glyphs in the GDEF ligature class.

    B digits (KS_LOADA's view skips them), the raw and loaded cells and the zero slots (also skipped by KS_LOADA),
    the quotient slots and the fraction slots (the comparison passes skip them), and the two blank result
    positions (SEAL steps over them, like bq).

    Args:
        div_digits: K of the grid hook (unused).
        div_trim: the grid trims (unused).
    """
    try:
        zero_slot = constants.SERIAL_GLYPH_ZERO_SLOT
        return (b_digit_glyphs() + [constants.SERIAL_GLYPH_RAW_CELL] + [loaded_b(value) for value in DIGITS]
                + [zero_slot, ready(zero_slot)] + slot_glyphs() + status_glyphs()
                + [constants.SERIAL_GLYPH_NO_POINT, constants.SERIAL_GLYPH_NO_R])
    except Exception as error:
        raise RuntimeError(f"gdef_ligatures failed: {error}") from error


def gdef_marks():
    """Return the serial glyphs in the GDEF mark class: the holders and phase cells (the walk never sees them;
    the comparison passes see them through a mark filtering set) and the point, marker and 'r' positions."""
    try:
        return (holder_glyphs() + comparison_cells() + summary_glyphs() + decision_glyphs()
                + [constants.SERIAL_GLYPH_POINT, constants.SERIAL_GLYPH_MARKER, constants.SERIAL_GLYPH_R])
    except Exception as error:
        raise RuntimeError(f"gdef_marks failed: {error}") from error


# ---------------------------------------------------------------------------
# The PAD spawn
# ---------------------------------------------------------------------------
def position_index(width, position):
    """Return the index, in the spawned X_1 .. X_21 + queue list, of the glyph that becomes quotient slot
    ``position`` once KS_DELX has removed the 20 - width raw cells that read nothing.

    Positions 1..width+1 are X_{20-width+p} (index 19-width+p); position p > width+1 is queue glyph p-width-1
    (index 20 + p - width - 1): the same formula.

    Args:
        width: typed divisor digits.
        position: 1..28.
    """
    try:
        return constants.SERIAL_RAW_CELLS - 2 - width + position
    except Exception as error:
        raise RuntimeError(f"position_index({width}, {position}) failed: {error}") from error


def phase_group(width, phase):
    """Return the marks spawned for snapshot phase ``phase`` (plain, 2..3 typed digits): the summary cell, c2
    (a zero cell for a 2-digit divisor), then the holders of c1 and c0 (and c2 for 3 digits).

    Args:
        width: 2 or 3.
        phase: 0..8.
    """
    try:
        group = [constants.SERIAL_GLYPH_SUMMARY_BLANK]
        if width < constants.SERIAL_SNAPSHOT_DIGITS:
            group.append(div_grid.remainder_cell(0, 0))
        group += [holder(width, phase, position) for position in range(width - 1, -1, -1)]
        return group
    except Exception as error:
        raise RuntimeError(f"phase_group({width}, {phase}) failed: {error}") from error


def spawn(mode, width):
    """Return the glyphs PAD writes after a confirmed serial '=' (the '=' itself not included).

    Args:
        mode: MODE_PLAIN or MODE_REMAINDER.
        width: typed divisor digits 2..20.
    """
    try:
        integer_queue = [constants.SERIAL_GLYPH_SLOT] * constants.SERIAL_INTEGER_PLACES
        zero_queue = [constants.SERIAL_GLYPH_ZERO_SLOT] * constants.SERIAL_FRACTION_PLACES
        queue = zero_queue + integer_queue if mode == MODE_REMAINDER else integer_queue + zero_queue
        queue[0] = ready(queue[0])
        body = [constants.SERIAL_GLYPH_RAW_CELL] * constants.SERIAL_RAW_CELLS + queue
        inserts = {}
        last_integer = constants.SERIAL_INTEGER_PLACES
        last_place = constants.SERIAL_PLACES
        if mode == MODE_REMAINDER:
            inserts[position_index(width, last_place)] = [constants.SERIAL_GLYPH_R]
        elif short_width(width):
            for phase in range(constants.SERIAL_FRACTION_PLACES + 1):
                inserts[position_index(width, last_integer + phase)] = phase_group(width, phase)
        else:
            inserts[position_index(width, last_integer)] = [constants.SERIAL_GLYPH_POINT]
            inserts[position_index(width, last_place)] = [constants.SERIAL_GLYPH_MARKER]
        glyphs = [token(0)]
        for index, name in enumerate(body):
            glyphs.append(name)
            glyphs += inserts.get(index, [])
        end = constants.SERIAL_GLYPH_END_REMAINDER if mode == MODE_REMAINDER else constants.SERIAL_GLYPH_END
        return glyphs + [end]
    except Exception as error:
        raise RuntimeError(f"spawn({mode}, {width}) failed: {error}") from error


def growth_ratio(dividend_digits):
    """Return the worst growth (peak glyphs / typed characters) of a serial division with a dividend of
    ``dividend_digits`` digits, over every typed divisor length 2..20 and both forms (plain, ss02). The peak is
    right after PAD (the walk only rewrites and deletes): the typed line plus the spawn.

    Args:
        dividend_digits: |A|.
    """
    try:
        worst = 0.0
        for width in divisor_widths():
            typed = dividend_digits + 1 + width + 1
            for mode in (MODE_PLAIN, MODE_REMAINDER):
                worst = max(worst, (typed + len(spawn(mode, width))) / typed)
        return round(worst, 2)
    except Exception as error:
        raise RuntimeError(f"growth_ratio({dividend_digits}) failed: {error}") from error


def statistics(max_digits):
    """Return the serial path's build statistics: the worst growth of the shortest and the widest dividend.

    Args:
        max_digits: N.
    """
    try:
        return {"growth_ratio_div_shortest": growth_ratio(1), "growth_ratio_div_widest": growth_ratio(max_digits)}
    except Exception as error:
        raise RuntimeError(f"statistics failed: {error}") from error


# ---------------------------------------------------------------------------
# Classes
# ---------------------------------------------------------------------------
def emit_classes(writer, max_digits, div_digits, div_trim=False, copy_null=None):
    """Emit the serial path's glyph classes (before the guard classes, which list KDT_ALL, KDV_ALL and KDOP).

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K of the grid hook (unused).
        div_trim: the trims: AF_P{p} (KDIV_UNPAD_A's input) is defined as for the grid.
        copy_null: unused (the serial path has no null slots).
    """
    try:
        writer.define_class("KDT_ALL", [b_tag(value) for value in DIGITS])
        writer.define_class("KDT_ZERO", [b_tag(0)])
        writer.define_class("KDT_NONZERO", [b_tag(value) for value in NONZERO])
        writer.define_class("KDF_ALL", [b_first(value) for value in NONZERO])
        writer.define_class("KDV", [b_confirmed(value) for value in DIGITS])
        writer.define_class("KDV_ALL", b_digit_glyphs())
        writer.define_class("RAW_PER_KDT", list(constants.DIGIT_NAMES))
        writer.define_class("KDOP", [div_grid.grid_operator(raw_glyph) for raw_glyph in div_grid.division_raw_operators()])
        if div_trim:
            for position in range(1, max_digits + 1):
                writer.define_class(f"AF_P{position}", [f"aF{value}_{position}" for value in DIGITS])
        define(writer, "EQT", equal_tag_forms())
        define(writer, "EQP", [eq_plain(width) for width in divisor_widths()])
        define(writer, "EQR", [eq_remainder(width) for width in divisor_widths()])
        define(writer, "EQ", [class_ref("EQP"), class_ref("EQR")])
        tokens = [token(index) for index in range(token_count() - 1)]
        define(writer, "TK", tokens)
        define(writer, "TKNEXT", [token(index + 1) for index in range(token_count() - 1)])
        for value in DIGITS:
            define(writer, f"KB{value}", b_value_glyphs(value))
        define(writer, "BALL", b_digit_glyphs())
        cells = [cell(*state) for state in all_cells()]
        trials = [trial(*state) for state in all_trials()]
        define(writer, "REG", cells)
        define(writer, "TRIALS", trials)
        define(writer, "CELLIN", [class_ref("REG"), class_ref("TRIALS")])
        define(writer, "QS", slot_glyphs())
        define(writer, "XB", [loaded_b(value) for value in DIGITS])
    except Exception as error:
        raise RuntimeError(f"emit_classes failed: {error}") from error


# ---------------------------------------------------------------------------
# Rules added to shared lookups (TAG, CONFIRM, PAD_OPERANDS, PAD, ZEROS)
# ---------------------------------------------------------------------------
def emit_tag_equal_rules(writer, div_digits):
    """TAG: '=' of A / B with b = 2..20 typed digits of B becomes kdEqT{b} (after the one-digit rule). One rule per
    length (a 21st digit leaves the operator outside every context: no expression, J4).

    Args:
        writer: FeaWriter.
        div_digits: K of the grid hook (unused).
    """
    try:
        for width in divisor_widths():
            digits = " ".join(["@RAW_DIGIT"] * width)
            writer.rule(f"rsub @RAW_DIGIT @OP_RAW_DIV {digits} {constants.GLYPH_EQUAL}' by {eq_tag(width)}")
    except Exception as error:
        raise RuntimeError(f"emit_tag_equal_rules failed: {error}") from error


def emit_tag_digit_rules(writer, div_digits):
    """TAG: the B digits left of kdEqT{b} are tagged (kdT{v}); kdEqT{b} was written only when exactly b raw
    digits sit between the operator and '=', so the chain stops at the operator.

    Args:
        writer: FeaWriter.
        div_digits: K of the grid hook (unused).
    """
    try:
        writer.rule(f"rsub @RAW_DIGIT' {class_ref('EQT')} by @KDT_ALL")
        writer.rule("rsub @RAW_DIGIT' @KDT_ALL by @KDT_ALL")
    except Exception as error:
        raise RuntimeError(f"emit_tag_digit_rules failed: {error}") from error


def emit_tag_operator_rule(writer):
    """TAG: the operator before tagged B digits is tagged as for a one-digit B.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.rule("rsub @RAW_DIGIT @OP_RAW_DIV' @KDT_ALL by @OPT_DIV")
    except Exception as error:
        raise RuntimeError(f"emit_tag_operator_rule failed: {error}") from error


def emit_confirm_operator_rule(writer):
    """CONFIRM: a tagged '/' or '÷' before tagged B digits becomes kdOp_{raw}.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.rule("sub @OPT_DIV' @KDT_ALL by @KDOP")
    except Exception as error:
        raise RuntimeError(f"emit_confirm_operator_rule failed: {error}") from error


def emit_confirm_rules(writer):
    """CONFIRM: B digits after kdOp are confirmed left to right; '=' learns whether B = 0 (kdEq0: E) and keeps its
    typed length (kdEq{b}). A reverted operator reverts every B digit and then '='.

    Args:
        writer: FeaWriter.
    """
    try:
        first_zero = constants.KDIV_PREFIX_B_FIRST_ZERO
        zero_so_far = constants.KDIV_GLYPH_B_ZERO_SO_FAR
        zero_left = glyph_list([first_zero, zero_so_far])
        confirmed_left = glyph_list([first_zero, zero_so_far, "@KDF_ALL", "@KDV"])
        writer.rule(f"sub @KDOP @KDT_ZERO' by {first_zero}")
        writer.rule("sub @KDOP @KDT_NONZERO' by @KDF_ALL")
        writer.rule(f"sub {zero_left} @KDT_ZERO' by {zero_so_far}")
        writer.rule(f"sub {confirmed_left} @KDT_ALL' by @KDV")
        writer.rule("sub @KDT_ALL' by @RAW_PER_KDT")
        writer.rule(f"sub {zero_left} {class_ref('EQT')}' by {constants.KDIV_GLYPH_EQ_ZERO}")
        writer.rule(f"sub {glyph_list(['@KDF_ALL', '@KDV'])} {class_ref('EQT')}' by {class_ref('EQP')}")
        writer.rule(f"sub {class_ref('EQT')}' by {constants.GLYPH_EQUAL}")
    except Exception as error:
        raise RuntimeError(f"emit_confirm_rules failed: {error}") from error


def emit_pad_rules(writer, max_digits, div_digits):
    """PAD: after kdEq{b} / kdEqR{b} the token, the register and the queue (spawn); hErr after kdEq0. B and A are not
    padded (KS_LOADB reads the operator as B's leading 0; KDIV_UNPAD_A keeps A unpadded).

    Args:
        writer: FeaWriter.
        max_digits: N (unused).
        div_digits: K of the grid hook (unused).
    """
    try:
        for width in divisor_widths():
            writer.rule(f"sub {eq_plain(width)} by {eq_plain(width)} {' '.join(spawn(MODE_PLAIN, width))}")
            writer.rule(f"sub {eq_remainder(width)} by {eq_remainder(width)} "
                        f"{' '.join(spawn(MODE_REMAINDER, width))}")
        writer.rule(f"sub {constants.KDIV_GLYPH_EQ_ZERO} by {constants.KDIV_GLYPH_EQ_ZERO} {inventory.HIDDEN_ERROR}")
    except Exception as error:
        raise RuntimeError(f"emit_pad_rules failed: {error}") from error


def emit_unpad_nested(writer, max_digits):
    """Emit KDIV_UNPAD_A (the grid's, unchanged: A of a serial division is not padded either).

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        div_grid.emit_unpad_nested(writer, max_digits)
    except Exception as error:
        raise RuntimeError(f"emit_unpad_nested failed: {error}") from error


def emit_unpad_rules(writer, max_digits):
    """PAD_OPERANDS: the grid's KDIV_UNPAD_A call before @KDOP, unchanged.

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        div_grid.emit_unpad_rules(writer, max_digits)
    except Exception as error:
        raise RuntimeError(f"emit_unpad_rules failed: {error}") from error


def emit_zero_rules(writer):
    """ZEROS: nothing (KS_SHOW writes the hidden final glyphs, leading blanks included).

    Args:
        writer: FeaWriter.
    """
    try:
        return None
    except Exception as error:
        raise RuntimeError(f"emit_zero_rules failed: {error}") from error


def emit_form(writer):
    """Emit KDIV_FORM (Type 1, under ss02 only, after CONFIRM): kdEq{b} becomes kdEqR{b}, so PAD spawns the
    remainder form.

    Args:
        writer: FeaWriter.
    """
    try:
        writer.begin_lookup(constants.LOOKUP_KDIV_FORM)
        writer.rule(f"sub {class_ref('EQP')} by {class_ref('EQR')}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_form failed: {error}") from error


def uses_null_pass(copy_null, div_trim):
    """Return False: the serial path has no null slots (no KDIV_NULLS).

    Args:
        copy_null: unused.
        div_trim: unused.
    """
    try:
        return False
    except Exception as error:
        raise RuntimeError(f"uses_null_pass failed: {error}") from error


def emit_null_slot_nested(writer, max_digits):
    """Emit nothing (no null slots).

    Args:
        writer: FeaWriter.
        max_digits: N.
    """
    try:
        return None
    except Exception as error:
        raise RuntimeError(f"emit_null_slot_nested failed: {error}") from error


# ---------------------------------------------------------------------------
# The serial lookups
# ---------------------------------------------------------------------------
class SerialEmitter:
    """Writes the serial lookups in execution order and counts the gated passes (each advances the token)."""

    def __init__(self, writer):
        """Start with no gated pass.

        Args:
            writer: FeaWriter.
        """
        try:
            self.writer = writer
            self.gated = 0
            self.names = list(constants.serial_lookups())
        except Exception as error:
            raise RuntimeError(f"SerialEmitter init failed: {error}") from error

    def begin(self, name, flag=None):
        """Open a gated top-level lookup; it must be the next one of constants.serial_lookups().

        Args:
            name: lookup name.
            flag: lookupflag text, or None.
        """
        try:
            expected = self.names[self.gated]
            if name != expected:
                raise ValueError(f"serial lookup {name} out of order (expected {expected})")
            self.gated += 1
            self.writer.begin_lookup(name)
            if flag:
                self.writer.line(f"{INDENT}lookupflag {flag};")
        except Exception as error:
            raise RuntimeError(f"SerialEmitter.begin({name}) failed: {error}") from error

    def nested(self, name, rules):
        """Write one nested lookup (only called from contextual rules).

        Args:
            name: lookup name.
            rules: rule strings without the trailing semicolon.
        """
        try:
            self.writer.begin_lookup(name)
            for rule in rules:
                self.writer.rule(rule)
            self.writer.end_lookup()
        except Exception as error:
            raise RuntimeError(f"SerialEmitter.nested({name}) failed: {error}") from error

    def reverse_gate(self):
        """Write the Type 8 token rule of a gated pass: the token advances by one."""
        try:
            self.writer.rule(f"rsub {class_ref('TK')}' by {class_ref('TKNEXT')}")
        except Exception as error:
            raise RuntimeError(f"SerialEmitter.reverse_gate failed: {error}") from error

    def forward_gate(self):
        """Write the forward token rule of a gated pass: the token advances by one (one nested call)."""
        try:
            self.writer.rule(f"sub {class_ref('TK')}' lookup {constants.LOOKUP_SERIAL_ADVANCE}")
        except Exception as error:
            raise RuntimeError(f"SerialEmitter.forward_gate failed: {error}") from error

    def single_gate(self):
        """Write the Type 1 / Type 2 token rules of a gated pass: the token advances by one."""
        try:
            for index in range(token_count() - 1):
                self.writer.rule(f"sub {token(index)} by {token(index + 1)}")
        except Exception as error:
            raise RuntimeError(f"SerialEmitter.single_gate failed: {error}") from error


def emit_nested(emitter):
    """Emit the serial path's nested lookups (before the passes that call them).

    Args:
        emitter: SerialEmitter.
    """
    try:
        emitter.nested(constants.LOOKUP_SERIAL_ADVANCE,
                       [f"sub {token(index)} by {token(index + 1)}" for index in range(token_count() - 1)])
        for weight in sorted(set(constants.SERIAL_TRIAL_WEIGHTS), reverse=True):
            emitter.nested(f"{constants.LOOKUP_SERIAL_INC}{weight}",
                           [f"sub {slot_state(digit, seen)} by {slot_state(min(digit + weight, 9), seen)}"
                            for digit in DIGITS for seen in SEEN_STATES])
            rules = []
            for state in all_trials():
                borrow, own_b, right_b, value = state
                result = (value - multiple_digit(weight, own_b, right_b) - borrow) % constants.RADIX
                rules.append(f"sub {trial(*state)} by {cell(own_b, right_b, result)}")
            emitter.nested(f"{constants.LOOKUP_SERIAL_APPLY}{weight}", rules)
        emit_slide_nested(emitter)
        for value in DIGITS:
            emitter.nested(f"{constants.LOOKUP_SERIAL_FILL}{value}",
                           [f"sub {name} by {div_grid.remainder_cell(value, 0)}" for name in holder_glyphs()])
        states = all_cells() + all_trials()
        names = [cell(*state) for state in all_cells()] + [trial(*state) for state in all_trials()]
        emitter.nested(constants.LOOKUP_SERIAL_LZ_UNSEEN,
                       [f"sub {name} by {constants.SERIAL_GLYPH_REM_UNSEEN if state[-1] == 0 else rem_seen(state[-1])}"
                        for name, state in zip(names, states)])
        emitter.nested(constants.LOOKUP_SERIAL_LZ_SEEN,
                       [f"sub {name} by {rem_seen(state[-1])}" for name, state in zip(names, states)])
        emitter.nested(constants.LOOKUP_SERIAL_FIN_ZERO,
                       [f"sub {constants.SERIAL_GLYPH_END} by {constants.SERIAL_GLYPH_END_ZERO}",
                        f"sub {constants.SERIAL_GLYPH_END_REMAINDER} by {constants.SERIAL_GLYPH_END_REMAINDER_ZERO}"])
        emitter.nested(constants.LOOKUP_SERIAL_FIN_NONZERO,
                       [f"sub {constants.SERIAL_GLYPH_END} by {constants.SERIAL_GLYPH_END_NONZERO}",
                        f"sub {constants.SERIAL_GLYPH_END_REMAINDER} by {constants.SERIAL_GLYPH_END_REMAINDER_NONZERO}"])
        post = div_grid.decision_glyph(constants.KDIV_DECISION_POST)
        emitter.nested(constants.LOOKUP_SERIAL_TO_POST, [f"sub {name} by {post}" for name in summary_glyphs()])
        own = {constants.SERIAL_GLYPH_SUMMARY_BLANK: constants.KDIV_DECISION_PRE,
               div_grid.summary_glyph(constants.KDIV_SUMMARY_NONE): constants.KDIV_DECISION_PRE,
               div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO): constants.KDIV_DECISION_ZERO}
        for shift in range(1, constants.SERIAL_FRACTION_PLACES + 1):
            own[div_grid.summary_glyph(str(shift))] = div_grid.repeat_decision(shift)
        emitter.nested(constants.LOOKUP_SERIAL_TO_DECISION,
                       [f"sub {name} by {div_grid.decision_glyph(own[name])}" for name in summary_glyphs()])
    except Exception as error:
        raise RuntimeError(f"emit_nested failed: {error}") from error


def emit_loads(emitter):
    """Emit KS_LOADB, KS_LOADA, KS_DELX and KS_NLOAD.

    KS_LOADB (IgnoreMarks): raw cell X_k reads divisor digit 21 - k at distance 23 (X_{k-1} .. X_1, the token and
    '=' lie between); the operator gives the leading 0, a cell beyond it reads nothing. KS_LOADA (IgnoreMarks
    IgnoreLigatures: B, the cells and the zero slots are skipped): integer queue glyph j reads dividend digit
    20 - j at distance 23 (Q_{j-1} .. Q_1, the token, '=' and the operator lie between); a 0 needs no load.

    Args:
        emitter: SerialEmitter.
    """
    try:
        writer = emitter.writer
        raw = constants.SERIAL_GLYPH_RAW_CELL
        distance = constants.SERIAL_RAW_CELLS + 2
        define(writer, "ANYB", [class_ref("BALL"), class_ref("EQ"), class_ref("TK"), raw])
        wild_b = repeat_ref("ANYB", distance - 1)
        emitter.begin(constants.LOOKUP_SERIAL_LOADB, FLAG_IGNORE_MARKS)
        for value in DIGITS:
            writer.rule(f"rsub {class_ref(f'KB{value}')} {wild_b} {raw}' by {loaded_b(value)}")
        writer.rule(f"rsub @KDOP {wild_b} {raw}' by {loaded_b(0)}")
        emitter.reverse_gate()
        writer.end_lookup()
        slot = constants.SERIAL_GLYPH_SLOT
        define(writer, "ANYA", ["@AV", "@KDOP", class_ref("EQ"), class_ref("TK"), slot, ready(slot)])
        wild_a = repeat_ref("ANYA", constants.SERIAL_INTEGER_PLACES + 2)
        emitter.begin(constants.LOOKUP_SERIAL_LOADA, FLAG_IGNORE_MARKS_LIGATURES)
        for value in NONZERO:
            writer.rule(f"rsub aV{value} {wild_a} {glyph_list([slot, ready(slot)])}' by "
                        f"{glyph_list([loaded_a(value), ready(loaded_a(value))])}")
        emitter.reverse_gate()
        writer.end_lookup()
        emitter.begin(constants.LOOKUP_SERIAL_DELX)
        writer.rule(f"sub {raw} by {NULL_OUTPUT}")
        emitter.single_gate()
        writer.end_lookup()
        emitter.begin(constants.LOOKUP_SERIAL_NLOAD, FLAG_IGNORE_MARKS)
        outputs = [cell(own_b, 0, 0) for own_b in DIGITS] + [token(index + 1) for index in range(token_count() - 1)]
        writer.rule(f"rsub {glyph_list([class_ref('XB'), class_ref('TK')])}' by {glyph_list(outputs)}")
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_loads failed: {error}") from error


def queue_digits():
    """Return the register value each queue glyph of queue_plain_glyphs() brings (the slot and the zero slot: 0)."""
    try:
        return [0] + list(NONZERO) + [0]
    except Exception as error:
        raise RuntimeError(f"queue_digits failed: {error}") from error


def emit_slide_nested(emitter):
    """Emit the nested lookups of the forward KS_SLIDE (D68 sanitizer budget): KS_SHIFT{b} (a cell or trial keeps its
    value and its own b becomes its right b; its own b becomes b, read from the left neighbour; the queue head becomes
    the bottom cell), KS_TOPS / KS_TOPU (the top cell becomes quotient slot p) and KS_READY (the next queue glyph
    becomes the head). They sit once in the LookupList, so the sanitizer checks their 3,011-glyph arrays once per
    walk instead of once per place.

    Args:
        emitter: SerialEmitter.
    """
    try:
        queue_plain = queue_plain_glyphs()
        for left_b in DIGITS:
            rules = [f"sub {cell(own_b, right_b, value)} by {cell(left_b, own_b, value)}"
                     for own_b, right_b, value in all_cells()]
            rules += [f"sub {trial(borrow, own_b, right_b, value)} by {cell(left_b, own_b, value)}"
                      for borrow, own_b, right_b, value in all_trials()]
            rules += [f"sub {ready(name)} by {cell(left_b, 0, digit)}" for name, digit in zip(queue_plain, queue_digits())]
            emitter.nested(f"{constants.LOOKUP_SERIAL_SHIFT}{left_b}", rules)
        register = [cell(*state) for state in all_cells()] + [trial(*state) for state in all_trials()]
        emitter.nested(constants.LOOKUP_SERIAL_TOP_SEEN, [f"sub {name} by {slot_state(0, 1)}" for name in register])
        emitter.nested(constants.LOOKUP_SERIAL_TOP_UNSEEN, [f"sub {name} by {slot_state(0, 0)}" for name in register])
        emitter.nested(constants.LOOKUP_SERIAL_READY, [f"sub {name} by {ready(name)}" for name in queue_plain])
    except Exception as error:
        raise RuntimeError(f"emit_slide_nested failed: {error}") from error


def emit_walk(emitter):
    """Emit the 28 places: KS_SLIDE{p}, four KS_RIPPLE{p}_{i} / KS_COMMIT{p}_{i}, and KS_SNAP{j} after place 20 + j.

    Args:
        emitter: SerialEmitter.
    """
    try:
        writer = emitter.writer
        cells = [cell(*state) for state in all_cells()]
        trials = [trial(*state) for state in all_trials()]
        queue_plain = queue_plain_glyphs()
        queue_ready = [ready(name) for name in queue_plain]
        define(writer, "QPLAIN", queue_plain)
        define(writer, "QREADY", queue_ready)
        # Forward slide (D68 sanitizer budget): the left neighbour is already rewritten, so its right b is its old
        # own b, the b this glyph takes. The top cell and the cell after it match together: the top becomes the slot,
        # the second cell takes the top's b, 0.
        for right_b in DIGITS:
            define(writer, f"CN{right_b}", [cell(own_b, right_b, value) for own_b in DIGITS for value in DIGITS])
        define(writer, "QSSEEN", [slot_state(digit, seen) for digit in DIGITS for seen in SEEN_STATES if digit or seen])
        define(writer, "QSUNSEEN", [slot_state(0, 0)] + [token(index) for index in range(token_count())])
        slide_rules = [f"sub {class_ref('QSSEEN')} {class_ref('CELLIN')}' lookup {constants.LOOKUP_SERIAL_TOP_SEEN} "
                       f"{class_ref('CELLIN')}' lookup {constants.LOOKUP_SERIAL_SHIFT}0",
                       f"sub {class_ref('QSUNSEEN')} {class_ref('CELLIN')}' lookup {constants.LOOKUP_SERIAL_TOP_UNSEEN} "
                       f"{class_ref('CELLIN')}' lookup {constants.LOOKUP_SERIAL_SHIFT}0"]
        for left_b in DIGITS:
            for moving in ("CELLIN", "QREADY"):
                slide_rules.append(f"sub {class_ref(f'CN{left_b}')} {class_ref(moving)}' "
                                   f"lookup {constants.LOOKUP_SERIAL_SHIFT}{left_b}")
        slide_rules.append(f"sub {class_ref('CN0')} {class_ref('QPLAIN')}' lookup {constants.LOOKUP_SERIAL_READY}")
        next_tokens = [token(index + 1) for index in range(token_count() - 1)]
        ripple_out = {}
        for borrow in BORROW_STATES:
            outputs = [trial(borrow, *state) for state in all_cells()]
            outputs += [trial(borrow, own_b, right_b, value) for _old, own_b, right_b, value in all_trials()]
            if not borrow:
                outputs += next_tokens
            ripple_out[borrow] = glyph_list(outputs)
        for weight in sorted(set(constants.SERIAL_TRIAL_WEIGHTS), reverse=True):
            define(writer, f"BORROW{weight}", [trial(*state) for state in all_trials() if borrow_out(weight, state)])
            define(writer, f"TOK{weight}", [trial(*state) for state in all_trials() if not borrow_out(weight, state)])
        for value in DIGITS:
            define(writer, f"CR{value}", [cell(own_b, right_b, value) for own_b in DIGITS for right_b in DIGITS]
                   + [trial(borrow, own_b, right_b, value) for borrow in BORROW_STATES for own_b in DIGITS
                      for right_b in DIGITS])
        for phase in range(constants.SERIAL_FRACTION_PLACES + 1):
            phase_holders = []
            for width in constants.SERIAL_SNAPSHOT_WIDTHS:
                names = [holder(width, phase, position) for position in range(width - 1, -1, -1)]
                define(writer, f"HD{width}_{phase}", names)
                phase_holders += names
            define(writer, f"HD{phase}", phase_holders)
            define(writer, f"SNAPANY{phase}", [class_ref(f"HD{phase}"), class_ref("CELLIN")])
        for place in range(1, constants.SERIAL_PLACES + 1):
            emitter.begin(f"{constants.LOOKUP_SERIAL_SLIDE}{place}", FLAG_IGNORE_MARKS)
            for rule in slide_rules:
                writer.rule(rule)
            emitter.forward_gate()
            writer.end_lookup()
            for trial_index, weight in enumerate(constants.SERIAL_TRIAL_WEIGHTS):
                emitter.begin(f"{constants.LOOKUP_SERIAL_RIPPLE}{place}_{trial_index}", FLAG_IGNORE_MARKS)
                writer.rule(f"rsub {class_ref('CELLIN')}' {class_ref(f'BORROW{weight}')} by {ripple_out[1]}")
                writer.rule(f"rsub {glyph_list([class_ref('CELLIN'), class_ref('TK')])}' by {ripple_out[0]}")
                writer.end_lookup()
                emitter.begin(f"{constants.LOOKUP_SERIAL_COMMIT}{place}_{trial_index}", FLAG_IGNORE_MARKS)
                apply = f"{constants.LOOKUP_SERIAL_APPLY}{weight}"
                writer.rule(f"sub {class_ref('QS')}' lookup {constants.LOOKUP_SERIAL_INC}{weight} "
                            f"{class_ref(f'TOK{weight}')}")
                writer.rule(f"sub {class_ref('QS')} {class_ref(f'TOK{weight}')}' lookup {apply}")
                writer.rule(f"sub {class_ref('REG')} {class_ref(f'TOK{weight}')}' lookup {apply}")
                writer.rule(f"sub {class_ref('REG')} {class_ref(f'BORROW{weight}')}' lookup {apply}")
                emitter.forward_gate()
                writer.end_lookup()
            if place >= constants.SERIAL_INTEGER_PLACES:
                emit_snap(emitter, place - constants.SERIAL_INTEGER_PLACES)
    except Exception as error:
        raise RuntimeError(f"emit_walk failed: {error}") from error


def emit_snap(emitter, phase):
    """Emit KS_SNAP{phase} (forward, only phase ``phase``'s holders visible as marks): right after place 20 + phase,
    the phase group sits right left of the register, so holder c_t reads the register cell of significance t at
    distance width + 1 to its right (the top cell c_width is 0 and is never read).

    Args:
        emitter: SerialEmitter.
        phase: 0..8.
    """
    try:
        writer = emitter.writer
        emitter.begin(f"{constants.LOOKUP_SERIAL_SNAP}{phase}", f"UseMarkFilteringSet {class_ref(f'HD{phase}')}")
        for width in constants.SERIAL_SNAPSHOT_WIDTHS:
            between = repeat_ref(f"SNAPANY{phase}", width)
            for value in DIGITS:
                writer.rule(f"sub {class_ref(f'HD{width}_{phase}')}' lookup {constants.LOOKUP_SERIAL_FILL}{value} "
                            f"{between} {class_ref(f'CR{value}')}")
        emitter.forward_gate()
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_snap({phase}) failed: {error}") from error


def emit_remainder_passes(emitter):
    """Emit KS_LZ (the remainder cells: leading zeros unseen) and KS_FIN (the end glyph: remainder 0 or not).

    Args:
        emitter: SerialEmitter.
    """
    try:
        writer = emitter.writer
        unseen = constants.SERIAL_GLYPH_REM_UNSEEN
        define(writer, "RFS", [rem_seen(value) for value in DIGITS])
        define(writer, "ENDS", [constants.SERIAL_GLYPH_END, constants.SERIAL_GLYPH_END_REMAINDER])
        emitter.begin(constants.LOOKUP_SERIAL_LZ, FLAG_IGNORE_MARKS)
        writer.rule(f"sub {class_ref('QS')} {class_ref('CELLIN')}' lookup {constants.LOOKUP_SERIAL_LZ_UNSEEN}")
        writer.rule(f"sub {unseen} {class_ref('CELLIN')}' lookup {constants.LOOKUP_SERIAL_LZ_UNSEEN}")
        writer.rule(f"sub {class_ref('RFS')} {class_ref('CELLIN')}' lookup {constants.LOOKUP_SERIAL_LZ_SEEN}")
        emitter.forward_gate()
        writer.end_lookup()
        emitter.begin(constants.LOOKUP_SERIAL_FIN, FLAG_IGNORE_MARKS)
        writer.rule(f"sub {unseen} {class_ref('ENDS')}' lookup {constants.LOOKUP_SERIAL_FIN_ZERO}")
        writer.rule(f"sub {class_ref('RFS')} {class_ref('ENDS')}' lookup {constants.LOOKUP_SERIAL_FIN_NONZERO}")
        emitter.forward_gate()
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_remainder_passes failed: {error}") from error


def emit_comparisons(emitter):
    """Emit KS_EQ0..8, KS_DECIDE and KS_STATUS: v3.4's display logic on the snapshot groups.

    Comparison view (IgnoreLigatures, the phase cells a mark filtering set): the slots are ligatures, so the phase
    groups [summary c2 c1 c0] of phases 0..8 stand next to each other, phase 0 leftmost; the token is left of
    phase 0 and the remainder cells right of phase 8. KS_EQ{s} (Type 8): c_i of phase j becomes kdc{v}_1 when phase
    j - s, 4s glyphs to the left, has the same digit in that column and c_{i-1} (its right neighbour, already
    rewritten) is kdc_1 (for c0 the right neighbour is the next summary or a remainder cell); the summary records
    the match. KS_DECIDE (forward): the summary becomes the decision, post when the previous phase's decision (just
    rewritten) holds an event. KS_STATUS (Type 8, the slots visible): every fraction slot (its left neighbour is
    the previous phase's c0) becomes kdfd{d}{status}, from its own decision and the later phases'.

    Args:
        emitter: SerialEmitter.
    """
    try:
        writer = emitter.writer
        cells = comparison_cells()
        sums = summary_glyphs()
        decisions = decision_glyphs()
        define(writer, "CMP", cells + sums + decisions)
        define(writer, "KC", cells + sums + decisions)
        define(writer, "KCELL", cells)
        define(writer, "KCELL_E0", [div_grid.remainder_cell(value, 0) for value in DIGITS for _equal in (0, 1)])
        define(writer, "KC_E1", [div_grid.remainder_cell(value, 1) for value in DIGITS])
        for value in DIGITS:
            define(writer, f"KCD{value}", [div_grid.remainder_cell(value, 0), div_grid.remainder_cell(value, 1)])
        define(writer, "SUM", sums)
        define(writer, "KD", decisions)
        define(writer, "REMNANT", [constants.SERIAL_GLYPH_REM_UNSEEN, class_ref("RFS")])
        define(writer, "EQRIGHT", [class_ref("KC_E1"), class_ref("SUM"), class_ref("KD"), class_ref("REMNANT")])
        view = f"{constants.LOOKUP_FLAG_IGNORE_LIGATURES} UseMarkFilteringSet {class_ref('CMP')}"
        group = constants.SERIAL_GROUP_SIZE
        for shift in range(constants.SERIAL_FRACTION_PLACES + 1):
            emitter.begin(f"{constants.LOOKUP_SERIAL_EQ}{shift}", view)
            if shift == 0:
                writer.rule(f"rsub {class_ref('KCD0')}' {class_ref('EQRIGHT')} by {div_grid.remainder_cell(0, 1)}")
            else:
                between = repeat_ref("KC", group * shift - 1)
                for value in DIGITS:
                    writer.rule(f"rsub {class_ref(f'KCD{value}')} {between} {class_ref(f'KCD{value}')}' "
                                f"{class_ref('EQRIGHT')} by {div_grid.remainder_cell(value, 1)}")
            writer.rule(f"rsub {class_ref('KCELL')}' by {class_ref('KCELL_E0')}")
            if shift == 0:
                writer.rule(f"rsub {class_ref('SUM')}' {class_ref('KC_E1')} by "
                            f"{div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO)}")
                writer.rule(f"rsub {class_ref('SUM')}' by {div_grid.summary_glyph(constants.KDIV_SUMMARY_NONE)}")
            else:
                writer.rule(f"rsub {class_ref('SUM')}' {class_ref('KC_E1')} by {div_grid.summary_glyph(str(shift))}")
            emitter.reverse_gate()
            writer.end_lookup()
        define(writer, "KD_DONE", decisions[1:])
        emitter.begin(constants.LOOKUP_SERIAL_DECIDE, view)
        writer.rule(f"sub {class_ref('KD_DONE')} {repeat_ref('KC', group - 1)} {class_ref('SUM')}' "
                    f"lookup {constants.LOOKUP_SERIAL_TO_POST}")
        writer.rule(f"sub {class_ref('SUM')}' lookup {constants.LOOKUP_SERIAL_TO_DECISION}")
        emitter.forward_gate()
        writer.end_lookup()
        emit_status(emitter)
    except Exception as error:
        raise RuntimeError(f"emit_comparisons failed: {error}") from error


def emit_status(emitter):
    """Emit KS_STATUS (Type 8; the slots and the phase cells visible): v3.4's KDIV_STATUS, mirrored. Phase k + d is
    5d glyphs to the right of fraction slot k's decision.

    Args:
        emitter: SerialEmitter.
    """
    try:
        writer = emitter.writer
        slots = slot_glyphs()
        for status in constants.KDIV_STATUSES:
            define(writer, f"KFD_{status}", [div_grid.fraction_holder(digit, status) for digit in DIGITS
                                             for _seen in SEEN_STATES])
        define(writer, "SLOTANY", [class_ref("QS")] + status_glyphs())
        repeats = [div_grid.decision_glyph(div_grid.repeat_decision(shift))
                   for shift in range(1, constants.SERIAL_FRACTION_PLACES + 1)]
        define(writer, "KD_REPEAT", repeats)
        for distance in range(1, constants.SERIAL_FRACTION_PLACES):
            define(writer, f"KD_REPEAT_GT{distance}", repeats[distance:])
        pre = div_grid.decision_glyph(constants.KDIV_DECISION_PRE)
        post = div_grid.decision_glyph(constants.KDIV_DECISION_POST)
        zero = div_grid.decision_glyph(constants.KDIV_DECISION_ZERO)
        cells_after = repeat_ref("KC", constants.SERIAL_GROUP_SIZE - 1)
        left = f"{class_ref('KCELL')} {class_ref('QS')}'"
        emitter.begin(constants.LOOKUP_SERIAL_STATUS, f"UseMarkFilteringSet {class_ref('CMP')}")
        writer.rule(f"rsub {left} {post} by {class_ref(f'KFD_{constants.KDIV_STATUS_HIDDEN}')}")
        writer.rule(f"rsub {left} {zero} by {class_ref(f'KFD_{constants.KDIV_STATUS_PLAIN}')}")
        writer.rule(f"rsub {left} {class_ref('KD_REPEAT')} by {class_ref(f'KFD_{constants.KDIV_STATUS_BARRED}')}")
        writer.rule(f"rsub {left} {pre} {cells_after} {class_ref('REMNANT')} "
                    f"by {class_ref(f'KFD_{constants.KDIV_STATUS_CUT}')}")
        for distance in range(1, constants.SERIAL_FRACTION_PLACES):
            lookahead = [pre, cells_after]
            for _phase in range(distance - 1):
                lookahead += [class_ref("SLOTANY"), class_ref("KD"), cells_after]
            lookahead += [class_ref("SLOTANY"), class_ref(f"KD_REPEAT_GT{distance}")]
            writer.rule(f"rsub {left} {' '.join(lookahead)} by {class_ref(f'KFD_{constants.KDIV_STATUS_BARRED}')}")
        writer.rule(f"rsub {left} {pre} by {class_ref(f'KFD_{constants.KDIV_STATUS_PLAIN}')}")
        emitter.reverse_gate()
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_status failed: {error}") from error


def emit_show(emitter):
    """Emit KS_SHOW (Type 8, every glyph visible): the slots, the phase decisions of phases 0 and 8, the point,
    marker and 'r' positions and the ss02 remainder cells become hidden final glyphs (or helper states), right to
    left.

    ss02: a remainder digit shows; its leading zeros become hNull when a digit follows, else bq; 'r' shows when a
    digit or hNull follows. Plain 4..20 digits: the remainder cells learn whether the remainder is 0 (the end
    glyph tells the rightmost); the marker is the cut marker unless it is; trailing zeros of an exact decimal are
    stripped; the point goes when nothing follows it. Plain 2..3 digits: phase 0's decision is the point (blank for
    evZ: an integer), phase 8's is the marker when slot 28's status is cut, the fraction slots follow their status.
    Every mode: the units slot (its right neighbour is the point, the blank point, 'r' or the blank 'r') shows 0;
    other unseen zeros are leading blanks.

    Args:
        emitter: SerialEmitter.
    """
    try:
        writer = emitter.writer
        hidden_digits = [hidden_digit(value) for value in DIGITS]
        define(writer, "HDIG", hidden_digits)
        define(writer, "FDIG", [fraction_digit(value) for value in DIGITS])
        define(writer, "QSZERO", [slot_state(0, seen) for seen in SEEN_STATES])
        define(writer, "QSREST", [name for name in slot_glyphs() if name != slot_state(0, 0)])
        define(writer, "KFDALL", status_glyphs())
        status_out = []
        for digit in DIGITS:
            for status in constants.KDIV_STATUSES:
                if status == constants.KDIV_STATUS_HIDDEN:
                    status_out.append(inventory.GLYPH_BLANK)
                elif status == constants.KDIV_STATUS_BARRED:
                    status_out.append(inventory.barred_glyph(inventory.HIDDEN_PREFIX, digit))
                else:
                    status_out.append(hidden_digit(digit))
        point = inventory.HIDDEN_POINT
        no_point = constants.SERIAL_GLYPH_NO_POINT
        no_r = constants.SERIAL_GLYPH_NO_R
        null = constants.KDIV_HIDDEN_NULL
        unseen = constants.SERIAL_GLYPH_REM_UNSEEN
        rem_zero = constants.SERIAL_GLYPH_REM_ZERO
        stripped = constants.SERIAL_GLYPH_STRIPPED
        exact = constants.SERIAL_GLYPH_EXACT
        digit_or_null = glyph_list([class_ref("HDIG"), null])
        define(writer, "UNITS_RIGHT", [point, no_point, inventory.HIDDEN_REMAINDER, no_r])
        emitter.begin(constants.LOOKUP_SERIAL_SHOW)
        # Plain 4..20 digits: a zero remainder is known from the end glyph and passed left.
        writer.rule(f"rsub {unseen}' {glyph_list([constants.SERIAL_GLYPH_END_ZERO, rem_zero])} by {rem_zero}")
        # ss02: the remainder digits, its leading zeros and 'r'.
        writer.rule(f"rsub {class_ref('RFS')}' {glyph_list([constants.SERIAL_GLYPH_END_REMAINDER_NONZERO, class_ref('HDIG'), null])} "
                    f"by {class_ref('HDIG')}")
        writer.rule(f"rsub {unseen}' {digit_or_null} by {null}")
        writer.rule(f"rsub {unseen}' {glyph_list([constants.SERIAL_GLYPH_END_REMAINDER_ZERO, constants.SERIAL_GLYPH_END_REMAINDER_NONZERO, inventory.GLYPH_BLANK])} "
                    f"by {inventory.GLYPH_BLANK}")
        writer.rule(f"rsub {constants.SERIAL_GLYPH_R}' {digit_or_null} by {inventory.HIDDEN_REMAINDER}")
        writer.rule(f"rsub {constants.SERIAL_GLYPH_R}' by {no_r}")
        # Plain 4..20 digits: marker, fraction, point.
        writer.rule(f"rsub {constants.SERIAL_GLYPH_MARKER}' {rem_zero} by {exact}")
        writer.rule(f"rsub {constants.SERIAL_GLYPH_MARKER}' by {constants.KDIV_HIDDEN_CUT}")
        writer.rule(f"rsub {class_ref('QSZERO')}' {glyph_list([exact, stripped])} by {stripped}")
        fraction_outputs = [fraction_digit(digit) for digit in DIGITS for _seen in SEEN_STATES]
        writer.rule(f"rsub {class_ref('QS')}' {glyph_list([exact, constants.KDIV_HIDDEN_CUT, stripped, class_ref('FDIG')])} "
                    f"by {glyph_list(fraction_outputs)}")
        writer.rule(f"rsub {constants.SERIAL_GLYPH_POINT}' {stripped} by {no_point}")
        writer.rule(f"rsub {constants.SERIAL_GLYPH_POINT}' by {point}")
        # Plain 2..3 digits: point and marker from the phase decisions, the fraction slots from their status.
        zero_decision = div_grid.decision_glyph(constants.KDIV_DECISION_ZERO)
        writer.rule(f"rsub {class_ref('QS')} {zero_decision}' by {no_point}")
        writer.rule(f"rsub {class_ref('QS')} {class_ref('KD')}' by {point}")
        writer.rule(f"rsub {class_ref(f'KFD_{constants.KDIV_STATUS_CUT}')} {class_ref('KD')}' "
                    f"by {constants.KDIV_HIDDEN_CUT}")
        writer.rule(f"rsub {class_ref('KFDALL')}' by {glyph_list(status_out)}")
        # Every mode: the integer slots.
        writer.rule(f"rsub {slot_state(0, 0)}' {class_ref('UNITS_RIGHT')} by {hidden_digit(0)}")
        writer.rule(f"rsub {slot_state(0, 0)}' by {inventory.GLYPH_BLANK}")
        rest_outputs = [hidden_digit(digit) for digit in DIGITS for seen in SEEN_STATES if digit or seen]
        writer.rule(f"rsub {class_ref('QSREST')}' by {glyph_list(rest_outputs)}")
        emitter.reverse_gate()
        writer.end_lookup()
    except Exception as error:
        raise RuntimeError(f"emit_show failed: {error}") from error


def emit_delete(emitter):
    """Emit KS_DELM (Type 2, the last gated pass): every machine glyph left goes, the shown fraction digits of a
    4..20-digit divisor become h{d}, and the token goes only at its final value (any other value advances, so SEAL
    still meets the token between '=' and the result and seals nothing).

    Args:
        emitter: SerialEmitter.
    """
    try:
        writer = emitter.writer
        kept = set(constants.SERIAL_PREFIX_TOKEN + str(index) for index in range(token_count()))
        kept.update(fraction_digit(value) for value in DIGITS)
        emitter.begin(constants.LOOKUP_SERIAL_DELM)
        for name in machine_glyphs():
            if name not in kept:
                writer.rule(f"sub {name} by {NULL_OUTPUT}")
        for value in DIGITS:
            writer.rule(f"sub {fraction_digit(value)} by {hidden_digit(value)}")
        final = token_count() - 2
        for index in range(token_count() - 1):
            if index == final:
                writer.rule(f"sub {token(index)} by {NULL_OUTPUT}")
            else:
                writer.rule(f"sub {token(index)} by {token(index + 1)}")
        writer.end_lookup()
        if emitter.gated != len(emitter.names):
            raise RuntimeError(f"{emitter.gated} gated passes written, {len(emitter.names)} expected")
    except Exception as error:
        raise RuntimeError(f"emit_delete failed: {error}") from error


def emit_grid_lookups(writer, max_digits, div_digits, div_trim=False, grid_order=None, copy_null=None):
    """Emit the serial lookups in execution order (after MUL_READ, before LOCAL), nested ones first.

    Args:
        writer: FeaWriter.
        max_digits: N.
        div_digits: K of the grid hook (unused).
        div_trim: the grid trims (unused).
        grid_order: the grid's subtable order (unused).
        copy_null: unused.
    """
    try:
        emitter = SerialEmitter(writer)
        emit_nested(emitter)
        emit_loads(emitter)
        emit_walk(emitter)
        emit_remainder_passes(emitter)
        emit_comparisons(emitter)
        emit_show(emitter)
        emit_delete(emitter)
    except Exception as error:
        raise RuntimeError(f"emit_grid_lookups failed: {error}") from error
