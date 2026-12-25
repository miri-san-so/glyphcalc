"""Coverage model of the x register (v4, decision D67, research/v4-mul-register.md; built with --mul-grid register).

test_coverage.py uses this module only for a build whose display map names the register (testlib.load_display_map
sets widths.mul_grid); a ripple or csa build gets exactly v3.4's lines and claims.

The register is long multiplication on one row of cells: at place p every window cell k (p <= k <= p + |A|) holds
a = a_{k-p} (the cell above A's top digit holds a = 0), the running digit r = digit k of S_{p-1} = A * (B mod 10^p)
and, from its right neighbour, the carry-in c; MUL_ACC_p writes s = r + a*x + c (x = b_p). The model below
recomputes that arithmetic, not the font generator's rules (only the glyph naming functions of mul_register.py are
shared), in three parts:

  * the local states (place, x, a, r, c, and for MUL_SHIFT the right neighbour's a = v) that exist. Place 0 and
    place 1 are searched exhaustively: an automaton over the digits of A (place 0: the row's carry and the last
    two digits of A; place 1: the carries of row 0 and of the place-1 row and the last two digits of A), for every
    x (and b_0). Places >= 2 are bounded from above by the arithmetic alone (r, r' <= 9, c' <= x) and that bound
    is reached: B = B' * 10^(p-1) makes place p behave as place 1 of B' (the places below write zeros), and the 29
    SHIFT states the bound allows beyond place 1 have literal place-2 witnesses (PLACE_TWO_WITNESSES);
  * the reachable mappings of every register lookup (reachable_mappings) and, from the generated rule universe of
    each lookup, the unreachable ones with their reasons (register_claims);
  * the witness lines (register_lines): greedy walks through the place-0 and place-1 automata that hit every local
    state, the place-1 lines repeated at every place p (B' * 10^(p-1)), the place-2 witnesses at every place >= 2.
    simulate_line (a direct cell-by-cell simulation of one x line) checks, when the lines are built, that the lines
    reach every reachable mapping and nothing outside it.

test_coverage then checks both directions against the font: reachable mappings must be observed, claimed ones never.
MUL_B_OPEN (every confirmed B digit, as v3.4's grid read them) has no claims: all 40 mappings are reachable.
"""

import functools
import os
import random
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402,F401  (puts src/ on the path)
import constants  # noqa: E402
import glyph_inventory as inventory  # noqa: E402
import mul_register  # noqa: E402

SUITE_REGISTER = "register"
RADIX = constants.RADIX
DIGITS = range(RADIX)
MULTIPLY_SIGN = constants.CHAR_ASTERISK
EQUAL_SIGN = constants.CHAR_EQUAL
ZERO_TEXT = "0"
WITNESS_SEED = 6700
LINE_CANDIDATES = 4
KIND_LAST = "last"
KIND_PRODUCT = "product"
FAMILY_ACC = "acc"
FAMILY_SHIFT = "shift"
FAMILY_RETIRE = "retire"
# B's digits above the place-1 pair of a product-kind witness (B' = b_2 b_1 b_0), and above the place-2 triple
# (B' = b_3 b_2 b_1 b_0): any digit; 1 keeps the line short.
UPPER_B_DIGIT = "1"
# (A, b_1 b_0, x = b_2): at place 2 the SHIFT state of the comment arises (carry, a, digit, v); the place-1 search
# never makes it. Found by a random search of the arithmetic; simulate_line re-checks each when the lines are built.
PLACE_TWO_WITNESSES = (
    ("5008", "99", 7),  # (1, 0, 0, 0)
    ("9015", "33", 9),  # (1, 0, 1, 1)
    ("9028", "11", 9),  # (1, 0, 2, 2)
    ("9038", "33", 9),  # (1, 0, 3, 3)
    ("7047", "85", 9),  # (1, 0, 4, 4)
    ("1058", "94", 9),  # (1, 0, 5, 5)
    ("5068", "59", 9),  # (1, 0, 6, 6)
    ("7079", "14", 9),  # (1, 0, 7, 7)
    ("9089", "44", 9),  # (1, 0, 8, 8)
    ("1149", "85", 9),  # (2, 1, 3, 4)
    ("6159", "81", 9),  # (2, 1, 4, 5)
    ("5168", "58", 9),  # (2, 1, 5, 6)
    ("31796", "94", 9),  # (2, 1, 6, 7)
    ("51899", "77", 9),  # (2, 1, 7, 8)
    ("332896", "06", 9),  # (3, 2, 6, 8)
    ("4336", "23", 9),  # (4, 3, 0, 3)
    ("7349", "68", 9),  # (4, 3, 1, 4)
    ("3359", "29", 9),  # (4, 3, 2, 5)
    ("3369", "89", 9),  # (4, 3, 3, 6)
    ("2378", "42", 9),  # (4, 3, 4, 7)
    ("33898", "59", 9),  # (4, 3, 5, 8)
    ("66579", "03", 9),  # (6, 5, 2, 7)
    ("5158977", "31", 9),  # (6, 5, 3, 8)
    ("8668", "23", 9),  # (7, 6, 0, 6)
    ("7679", "26", 9),  # (7, 6, 1, 7)
    ("86894", "46", 9),  # (7, 6, 2, 8)
    ("6778", "59", 9),  # (8, 7, 0, 7)
    ("55789", "95", 9),  # (8, 7, 1, 8)
    ("68899", "29", 9),  # (9, 8, 0, 8)
)

WHY_PLACE_ZERO_RUNNING = ("at place 0 every running digit r is 0: MUL_LOAD_A writes mM{a}_0 and nothing adds to the "
                          "register before place 0")
WHY_PLACE_ZERO_CARRY = ("at place 0 the register holds 0, so s = a*x + c, and c <= x - 1 by induction along the window "
                        "(floor((9x + x - 1) / 10) = x - 1; c = 0 for x = 0), while this mapping needs a larger carry-in")
WHY_CARRY_BOUND = ("c <= x by induction along the window (the bottom cell's carry-in is 0; c <= x gives "
                   "s = r + a*x + c <= 9 + 9x + x, so the carry out is <= x), while this mapping needs c > x")
WHY_SHIFT_PLACE_ZERO = ("the exhaustive search of place 0 (coverage_mul_register.place_zero_states: every x, every "
                        "digit of A) never leaves this cell next to a right neighbour holding a = v, nor as the "
                        "window's bottom cell (RETIRE)")
WHY_SHIFT_PLACE_ONE = ("the exhaustive search of place 1 (coverage_mul_register.place_one_states: every b_0 and b_1, "
                       "every digit of A) never leaves this cell next to a right neighbour holding a = v, nor as "
                       "the window's bottom cell (RETIRE)")
WHY_SHIFT_BOUND = ("s = r + a*x + c with c = floor((r' + v*x + c') / 10), c' <= x and r, r' <= 9 (the bottom "
                   "cell: c = 0) never gives this carry and digit next to a right neighbour holding a = v")


def register_build(max_digits):
    """Return True when the display map of this build names the register (testlib.load_display_map).

    Args:
        max_digits: testlib.OperandWidths of the build.
    """
    try:
        return getattr(max_digits, "mul_grid", None) == constants.MUL_GRID_REGISTER
    except Exception as error:
        raise RuntimeError(f"register_build failed: {error}") from error


# ---------------------------------------------------------------------------
# Local states
# ---------------------------------------------------------------------------
def empty_states():
    """Return {family: empty set} for the ACC, SHIFT and RETIRE local states."""
    try:
        return {FAMILY_ACC: set(), FAMILY_SHIFT: set(), FAMILY_RETIRE: set()}
    except Exception as error:
        raise RuntimeError(f"empty_states failed: {error}") from error


def place_zero_step(state, a_digit, x_value):
    """Advance the place-0 automaton by one digit of A; return (new state, ACC state, SHIFT or RETIRE state).

    A state is (cell index capped at 1, carry into the cell, the previous digit of A). The window cell k holds
    a = a_k, r = 0 and the carry of cell k - 1.

    Args:
        state: (index, carry_in, previous a).
        a_digit: a_k.
        x_value: b_0.
    """
    try:
        index, carry_in, previous = state
        carry, digit = divmod(a_digit * x_value + carry_in, RADIX)
        acc_state = (x_value, a_digit, 0, carry_in)
        if index == 0:
            moved = (FAMILY_RETIRE, (carry, a_digit, digit))
        else:
            moved = (FAMILY_SHIFT, (carry, a_digit, digit, previous))
        return (1, carry, a_digit), acc_state, moved
    except Exception as error:
        raise RuntimeError(f"place_zero_step failed: {error}") from error


def place_one_step(state, a_digit, low_digit, x_value):
    """Advance the place-1 automaton by one digit of A; return (new state, ACC state or None, SHIFT/RETIRE or None).

    A state is (cell index capped at 2, carry of row 0 = A * b_0 into this digit, carry of the place-1 row into this
    cell, a_{k-1}, a_{k-2}). Digit k of A sets r = digit k of A * b_0; the place-1 window cell k (k >= 1) holds
    a = a_{k-1}, that r and the carry of cell k - 1.

    Args:
        state: (index, row-0 carry, place-1 carry, previous a, the one before).
        a_digit: a_k.
        low_digit: b_0.
        x_value: b_1.
    """
    try:
        index, row_carry, carry_in, previous, before = state
        row_carry_out, running = divmod(a_digit * low_digit + row_carry, RADIX)
        if index == 0:
            return (1, row_carry_out, 0, a_digit, None), None, None
        carry, digit = divmod(running + previous * x_value + carry_in, RADIX)
        acc_state = (x_value, previous, running, carry_in)
        if index == 1:
            moved = (FAMILY_RETIRE, (carry, previous, digit))
        else:
            moved = (FAMILY_SHIFT, (carry, previous, digit, before))
        return (2, row_carry_out, carry, a_digit, previous), acc_state, moved
    except Exception as error:
        raise RuntimeError(f"place_one_step failed: {error}") from error


def search_states(starts, step):
    """Breadth-first search of one automaton from its start states; return {family: states} it visits.

    Args:
        starts: [(start state, step arguments after the digit)].
        step: place_zero_step or place_one_step.
    """
    try:
        states = empty_states()
        for start, arguments in starts:
            seen = {start}
            queue = deque([start])
            while queue:
                state = queue.popleft()
                for a_digit in DIGITS:
                    new_state, acc_state, moved = step(state, a_digit, *arguments)
                    if acc_state is not None:
                        states[FAMILY_ACC].add(acc_state)
                    if moved is not None:
                        states[moved[0]].add(moved[1])
                    if new_state not in seen:
                        seen.add(new_state)
                        queue.append(new_state)
        return states
    except Exception as error:
        raise RuntimeError(f"search_states failed: {error}") from error


@functools.lru_cache(maxsize=None)
def place_zero_states():
    """Return {family: states} of place 0, exhaustively (every x, every digit sequence of A)."""
    try:
        return search_states([((0, 0, None), (x_value,)) for x_value in DIGITS], place_zero_step)
    except Exception as error:
        raise RuntimeError(f"place_zero_states failed: {error}") from error


@functools.lru_cache(maxsize=None)
def place_one_states():
    """Return {family: states} of place 1, exhaustively (every b_0 and b_1, every digit sequence of A)."""
    try:
        return search_states([((0, 0, 0, None, None), (low_digit, x_value))
                              for low_digit in DIGITS for x_value in DIGITS], place_one_step)
    except Exception as error:
        raise RuntimeError(f"place_one_states failed: {error}") from error


@functools.lru_cache(maxsize=None)
def bound_states():
    """Return {family: states} the arithmetic allows at any place (an upper bound): r, r' <= 9, c, c' <= x."""
    try:
        states = empty_states()
        for x_value in DIGITS:
            for a_value in DIGITS:
                for running in DIGITS:
                    for carry_in in range(x_value + 1):
                        states[FAMILY_ACC].add((x_value, a_value, running, carry_in))
                    states[FAMILY_RETIRE].add(divmod(running + a_value * x_value, RADIX)[:1] + (a_value,)
                                              + divmod(running + a_value * x_value, RADIX)[1:])
                    for right_a in DIGITS:
                        for right_running in DIGITS:
                            for right_carry in range(x_value + 1):
                                carry_in = (right_running + right_a * x_value + right_carry) // RADIX
                                carry, digit = divmod(running + a_value * x_value + carry_in, RADIX)
                                states[FAMILY_SHIFT].add((carry, a_value, digit, right_a))
        return states
    except Exception as error:
        raise RuntimeError(f"bound_states failed: {error}") from error


@functools.lru_cache(maxsize=None)
def higher_place_states():
    """Return {family: states} of every place >= 2: the bound, after checking that it is reached.

    Place 1's states occur at every place p >= 1 (B = B' * 10^(p-1)); the SHIFT states the bound adds must be exactly
    those of PLACE_TWO_WITNESSES (checked by simulation in register_lines), and ACC and RETIRE must need nothing more.
    """
    try:
        bound, place_one = bound_states(), place_one_states()
        for family in (FAMILY_ACC, FAMILY_RETIRE):
            if bound[family] != place_one[family]:
                raise ValueError(f"{family}: place 1 does not reach the bound ({len(place_one[family])} of "
                                 f"{len(bound[family])})")
        if not place_one[FAMILY_SHIFT] <= bound[FAMILY_SHIFT]:
            raise ValueError("place 1 has SHIFT states outside the bound")
        return bound
    except Exception as error:
        raise RuntimeError(f"higher_place_states failed: {error}") from error


def place_states(place):
    """Return {family: states} that exist at place p (place_zero_states, place_one_states, higher_place_states).

    Args:
        place: p.
    """
    try:
        if place == 0:
            return place_zero_states()
        if place == 1:
            return place_one_states()
        return higher_place_states()
    except Exception as error:
        raise RuntimeError(f"place_states({place}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Mappings
# ---------------------------------------------------------------------------
def acc_mapping(acc_state, last):
    """Return the MUL_ACC mapping of one ACC state.

    Args:
        acc_state: (x, a, r, c).
        last: True at B's top place (mL -> mK).
    """
    try:
        x_value, a_value, running, carry_in = acc_state
        carry, digit = divmod(running + a_value * x_value + carry_in, RADIX)
        output = mul_register.kept_cell(carry, digit) if last else mul_register.carried_cell(carry, a_value, digit)
        return mul_register.product_cell(x_value, a_value, running, last), (output,)
    except Exception as error:
        raise RuntimeError(f"acc_mapping({acc_state}) failed: {error}") from error


def xb_mapping(acc_state, last):
    """Return the MUL_XB mapping (mM -> mP / mL) of the cell of one ACC state.

    Args:
        acc_state: (x, a, r, c).
        last: True at B's top place.
    """
    try:
        x_value, a_value, running, _carry_in = acc_state
        return mul_register.window_cell(a_value, running), (mul_register.product_cell(x_value, a_value, running,
                                                                                     last),)
    except Exception as error:
        raise RuntimeError(f"xb_mapping({acc_state}) failed: {error}") from error


def shift_mapping(shift_state):
    """Return the MUL_SHIFT mapping of one SHIFT state (the cell takes a = v of its right neighbour).

    Args:
        shift_state: (carry, a, digit, v).
    """
    try:
        carry, a_value, digit, right_a = shift_state
        return mul_register.carried_cell(carry, a_value, digit), (mul_register.window_cell(right_a, digit),)
    except Exception as error:
        raise RuntimeError(f"shift_mapping({shift_state}) failed: {error}") from error


def retire_mapping(retire_state):
    """Return the MUL_SHIFT RETIRE mapping of one bottom-cell state.

    Args:
        retire_state: (carry, a, digit).
    """
    try:
        carry, a_value, digit = retire_state
        return mul_register.carried_cell(carry, a_value, digit), (mul_register.final_cell(digit),)
    except Exception as error:
        raise RuntimeError(f"retire_mapping({retire_state}) failed: {error}") from error


def take_b_mapping(value):
    """Return the MUL_XB mapping that uses up B digit ``value`` (mBo -> mBd).

    Args:
        value: digit.
    """
    try:
        return mul_register.open_b(value), (mul_register.done_b(value),)
    except Exception as error:
        raise RuntimeError(f"take_b_mapping({value}) failed: {error}") from error


def top_mapping():
    """Return the MUL_SHIFT mapping of the mZ just above the window (it becomes the new top cell mM0_0)."""
    try:
        return constants.GLYPH_MULR_ZERO, (mul_register.window_cell(0, 0),)
    except Exception as error:
        raise RuntimeError(f"top_mapping failed: {error}") from error


def load_universe():
    """Return every MUL_LOAD_A mapping (all reachable: an A digit, the top cell, the cells above)."""
    try:
        blank, blank_top, zero = (constants.GLYPH_MULR_BLANK, constants.GLYPH_MULR_BLANK_TOP,
                                  constants.GLYPH_MULR_ZERO)
        mappings = {(blank, (mul_register.window_cell(value, 0),)) for value in DIGITS}
        mappings |= {(blank, (zero,)), (blank_top, (mul_register.window_cell(0, 0),)), (blank_top, (zero,))}
        return mappings
    except Exception as error:
        raise RuntimeError(f"load_universe failed: {error}") from error


def read_universe():
    """Return every MUL_REG_READ mapping (all reachable: every mF, every mK, mZ and eqX)."""
    try:
        mappings = {(mul_register.final_cell(digit), (inventory.rod_digit(digit),)) for digit in DIGITS}
        mappings |= {(mul_register.kept_cell(carry, digit), (inventory.rod_digit(digit),))
                     for carry in DIGITS for digit in DIGITS}
        mappings |= {(constants.GLYPH_MULR_ZERO, (inventory.rod_digit(0),)),
                     (constants.GLYPH_EQ_MUL, (constants.GLYPH_EQ_MUL_DONE,))}
        return mappings
    except Exception as error:
        raise RuntimeError(f"read_universe failed: {error}") from error


def xb_universe(place):
    """Return every mapping MUL_XB_p defines: TAKE_B (p >= 1) and mM{a}_{r} -> mP / mL for every x.

    Args:
        place: p.
    """
    try:
        mappings = {take_b_mapping(value) for value in DIGITS} if place else set()
        for last in (False, True):
            mappings |= {xb_mapping((x_value, a_value, running, 0), last)
                         for x_value in DIGITS for a_value in DIGITS for running in DIGITS}
        return mappings
    except Exception as error:
        raise RuntimeError(f"xb_universe({place}) failed: {error}") from error


def acc_universe(place):
    """Return every mapping MUL_ACC_p defines: every mP / mL cell with every carry-in of its subtables.

    Args:
        place: p (place 0 has carry-ins 0..8, mul_register.carry_ins).
    """
    try:
        carry_ins = mul_register.carry_ins(place)
        return {acc_mapping((x_value, a_value, running, carry_in), last)
                for last in (False, True) for x_value in DIGITS for a_value in DIGITS for running in DIGITS
                for carry_in in carry_ins}
    except Exception as error:
        raise RuntimeError(f"acc_universe({place}) failed: {error}") from error


def shift_universe():
    """Return every mapping a MUL_SHIFT_p defines: each mC cell to every mM{v}_{d} and to mF{d}, and mZ -> mM0_0."""
    try:
        mappings = {top_mapping()}
        for carry in DIGITS:
            for a_value in DIGITS:
                for digit in DIGITS:
                    mappings.add(retire_mapping((carry, a_value, digit)))
                    mappings |= {shift_mapping((carry, a_value, digit, right_a)) for right_a in DIGITS}
        return mappings
    except Exception as error:
        raise RuntimeError(f"shift_universe failed: {error}") from error


@functools.lru_cache(maxsize=None)
def reachable_mappings(max_digits):
    """Return {register lookup name: reachable mappings} (MUL_B_OPEN excluded: every mapping of it is reachable).

    Args:
        max_digits: N (int).
    """
    try:
        reachable = {constants.LOOKUP_MULR_LOAD_A: load_universe(), constants.LOOKUP_MULR_READ: read_universe()}
        last_place = int(max_digits) - 1
        for place in range(int(max_digits)):
            states = place_states(place)
            xb_name = constants.MULR_XB_TEMPLATE.format(place=place)
            acc_name = constants.MULR_ACC_TEMPLATE.format(place=place)
            reachable[xb_name] = {take_b_mapping(value) for value in DIGITS} if place else set()
            reachable[acc_name] = set()
            for last in (False, True):
                reachable[xb_name] |= {xb_mapping(acc_state, last) for acc_state in states[FAMILY_ACC]}
                reachable[acc_name] |= {acc_mapping(acc_state, last) for acc_state in states[FAMILY_ACC]}
            if place < last_place:
                # The cells ACC_p leaves move in SHIFT_{p+1} (only a product-kind place leaves mC cells).
                shift_name = constants.MULR_SHIFT_TEMPLATE.format(place=place + 1)
                reachable[shift_name] = {top_mapping()}
                reachable[shift_name] |= {shift_mapping(state) for state in states[FAMILY_SHIFT]}
                reachable[shift_name] |= {retire_mapping(state) for state in states[FAMILY_RETIRE]}
        return reachable
    except Exception as error:
        raise RuntimeError(f"reachable_mappings({max_digits}) failed: {error}") from error


def claim_reason(lookup_name, place, mapping):
    """Return the reason a defined register mapping is unreachable.

    Args:
        lookup_name: register lookup.
        place: its place p (SHIFT_p reads the cells place p - 1 left).
        mapping: (input glyph, output tuple).
    """
    try:
        if lookup_name.startswith(constants.MULR_SHIFT_TEMPLATE.split("{")[0]):
            if place == 1:
                return WHY_SHIFT_PLACE_ZERO
            return WHY_SHIFT_PLACE_ONE if place == 2 else WHY_SHIFT_BOUND
        if place == 0:
            running = int(mapping[0].rsplit("_", 1)[1])
            if running or lookup_name.startswith(constants.MULR_XB_TEMPLATE.split("{")[0]):
                return WHY_PLACE_ZERO_RUNNING
            return WHY_PLACE_ZERO_CARRY
        return WHY_CARRY_BOUND
    except Exception as error:
        raise RuntimeError(f"claim_reason({lookup_name}) failed: {error}") from error


def register_claims(max_digits):
    """Return {lookup name: {(input glyph, output tuple): reason}} for every register mapping no input reaches.

    The defined mappings are generated from the rule families of mul_register.py (xb_universe, acc_universe,
    shift_universe; MUL_LOAD_A and MUL_REG_READ have none unreachable), so a font that defines other mappings
    fails test_coverage's claimed-but-not-defined or reachable-but-unobserved checks.

    Args:
        max_digits: N (int).
    """
    try:
        reachable = reachable_mappings(int(max_digits))
        claims = {}
        shift_all = shift_universe()
        for place in range(int(max_digits)):
            families = [(constants.MULR_XB_TEMPLATE.format(place=place), xb_universe(place)),
                        (constants.MULR_ACC_TEMPLATE.format(place=place), acc_universe(place))]
            if place:
                families.insert(0, (constants.MULR_SHIFT_TEMPLATE.format(place=place), shift_all))
            for lookup_name, universe in families:
                unreachable = universe - reachable.get(lookup_name, set())
                if unreachable:
                    claims[lookup_name] = {mapping: claim_reason(lookup_name, place, mapping)
                                           for mapping in unreachable}
        return claims
    except Exception as error:
        raise RuntimeError(f"register_claims({max_digits}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Simulation of one line
# ---------------------------------------------------------------------------
def simulate_line(left_text, right_text, max_digits):
    """Return the set of (lookup name, input glyph, output tuple) the register writes for left_text x right_text.

    A direct cell-by-cell simulation (cells 0 .. 2N, cell 0 next to mEND): MUL_LOAD_A, then per place SHIFT, XB and
    ACC, then MUL_REG_READ's completion chain. A B of more than N digits has no top place within the N places (the
    window never writes mL); an A of more than N digits is no x expression (CONFIRM), so nothing is written. After
    B's top place p = |B| - 1, MUL_XB_{p+1} still uses up b_p (MULR_TAKE_B); the window has no mC left to shift.

    Args:
        left_text: A's digits.
        right_text: B's digits.
        max_digits: N (int).
    """
    try:
        width = int(max_digits)
        written = set()
        if len(left_text) > width:
            return written
        a_digits = [int(character) for character in reversed(left_text)]
        b_digits = [int(character) for character in reversed(right_text)]
        cell_count = 2 * width + 1
        cells = [(constants.GLYPH_MULR_ZERO,)] * cell_count
        load = constants.LOOKUP_MULR_LOAD_A
        for index in range(width + 1):
            source = constants.GLYPH_MULR_BLANK_TOP if index == width else constants.GLYPH_MULR_BLANK
            if index < len(a_digits):
                cells[index] = ("M", a_digits[index], 0)
            elif index == len(a_digits):
                cells[index] = ("M", 0, 0)
            written.add((load, source, (cell_glyph(cells[index]),)))
        for place in range(min(width, len(b_digits) + 1)):
            if place:
                shift_cells(cells, place, written)
            last = place == len(b_digits) - 1
            xb_name = constants.MULR_XB_TEMPLATE.format(place=place)
            if place:
                # TAKE_B only needs the open digit next to eqX: it also uses up B's top digit at place |B|.
                written.add((xb_name,) + take_b_mapping(b_digits[place - 1]))
            if place == len(b_digits):
                break
            x_value = b_digits[place]
            for index in range(cell_count):
                if cells[index][0] == "M":
                    before = cell_glyph(cells[index])
                    cells[index] = ("L" if last else "P", x_value, cells[index][1], cells[index][2])
                    written.add((xb_name, before, (cell_glyph(cells[index]),)))
            accumulate(cells, place, written)
        read_cells(cells, written)
        return written
    except Exception as error:
        raise RuntimeError(f"simulate_line({left_text!r}, {right_text!r}) failed: {error}") from error


def cell_glyph(cell):
    """Return the glyph name of a simulated cell.

    Args:
        cell: ("M", a, r), ("P" / "L", x, a, r), ("C", carry, a, digit), ("K", carry, digit), ("F", digit) or
            (mZ,).
    """
    try:
        kind = cell[0]
        if kind == "M":
            return mul_register.window_cell(cell[1], cell[2])
        if kind in ("P", "L"):
            return mul_register.product_cell(cell[1], cell[2], cell[3], kind == "L")
        if kind == "C":
            return mul_register.carried_cell(cell[1], cell[2], cell[3])
        if kind == "K":
            return mul_register.kept_cell(cell[1], cell[2])
        if kind == "F":
            return mul_register.final_cell(cell[1])
        return cell[0]
    except Exception as error:
        raise RuntimeError(f"cell_glyph({cell}) failed: {error}") from error


def shift_cells(cells, place, written):
    """Simulate MUL_SHIFT_p (left to right: every cell reads its right neighbour as it was before the pass).

    Args:
        cells: the cells (changed in place).
        place: p >= 1.
        written: set receiving the mappings.
    """
    try:
        name = constants.MULR_SHIFT_TEMPLATE.format(place=place)
        before = list(cells)
        for index in range(len(cells) - 1, -1, -1):
            cell = before[index]
            right = before[index - 1] if index else ("END",)
            new_cell = None
            if cell[0] == "C" and right[0] == "C":
                new_cell = ("M", right[2], cell[3])
            elif cell[0] == "C" and right[0] in ("F", "END"):
                new_cell = ("F", cell[3])
            elif cell[0] == constants.GLYPH_MULR_ZERO and right[0] == "C" and right[2] == 0:
                new_cell = ("M", 0, 0)
            if new_cell is not None:
                cells[index] = new_cell
                written.add((name, cell_glyph(cell), (cell_glyph(new_cell),)))
    except Exception as error:
        raise RuntimeError(f"shift_cells({place}) failed: {error}") from error


def accumulate(cells, place, written):
    """Simulate MUL_ACC_p (right to left: s = r + a*x + carry-in of the right neighbour).

    Args:
        cells: the cells (changed in place).
        place: p.
        written: set receiving the mappings.
    """
    try:
        name = constants.MULR_ACC_TEMPLATE.format(place=place)
        for index in range(len(cells)):
            cell = cells[index]
            if cell[0] not in ("P", "L"):
                continue
            right = cells[index - 1] if index else ("END",)
            carry_in = right[1] if right[0] in ("C", "K") else 0
            carry, digit = mul_register.carry_out(cell[1], cell[2], cell[3], carry_in)
            new_cell = ("K", carry, digit) if cell[0] == "L" else ("C", carry, cell[2], digit)
            cells[index] = new_cell
            written.add((name, cell_glyph(cell), (cell_glyph(new_cell),)))
    except Exception as error:
        raise RuntimeError(f"accumulate({place}) failed: {error}") from error


def read_cells(cells, written):
    """Simulate MUL_REG_READ: from mEND leftwards every final cell (mF, mK, mZ) becomes its rod digit; eqX
    becomes eqXV only when every cell did.

    Args:
        cells: the cells.
        written: set receiving the mappings.
    """
    try:
        name = constants.LOOKUP_MULR_READ
        for cell in cells:
            if cell[0] == "F":
                digit = cell[1]
            elif cell[0] == "K":
                digit = cell[2]
            elif cell[0] == constants.GLYPH_MULR_ZERO:
                digit = 0
            else:
                return
            written.add((name, cell_glyph(cell), (inventory.rod_digit(digit),)))
        written.add((name, constants.GLYPH_EQ_MUL, (constants.GLYPH_EQ_MUL_DONE,)))
    except Exception as error:
        raise RuntimeError(f"read_cells failed: {error}") from error


# ---------------------------------------------------------------------------
# Witness lines
# ---------------------------------------------------------------------------
def place_zero_walk(x_value, targets, line_hits, rng, length):
    """Return the digits of A (low first) of one place-0 witness, chosen greedily to hit uncovered states.

    Args:
        x_value: b_0.
        targets: {family: uncovered states} (read only).
        line_hits: set receiving (family, state) of the states this line hits.
        rng: random.Random.
        length: |A|.
    """
    try:
        def gain(moves):
            """Return how many uncovered states, new to this line, a list of (family, state) hits."""
            try:
                return sum(1 for move in moves if move[1] in targets[move[0]] and move not in line_hits)
            except Exception as inner_error:
                raise RuntimeError(f"gain failed: {inner_error}") from inner_error

        state, digits = (0, 0, None), []
        for position in range(length + 1):
            choices = [0] if position == length else list(DIGITS)
            best, best_score = None, -1
            for a_digit in choices:
                new_state, acc_state, moved = place_zero_step(state, a_digit, x_value)
                moves = [(FAMILY_ACC, acc_state), moved]
                score = 2 * gain(moves)
                if position + 1 < length + 1:
                    score += max(gain([(FAMILY_ACC, step[1]), step[2]]) for step in
                                 (place_zero_step(new_state, next_digit, x_value) for next_digit in DIGITS))
                score += rng.random()
                if score > best_score:
                    best, best_score = (a_digit, new_state, moves), score
            a_digit, state, moves = best
            line_hits.update(moves)
            if position < length:
                digits.append(a_digit)
        return digits
    except Exception as error:
        raise RuntimeError(f"place_zero_walk failed: {error}") from error


def place_one_walk(low_digit, x_value, targets, line_hits, rng, length):
    """Return the digits of A (low first) of one place-1 witness, chosen greedily to hit uncovered states.

    Args:
        low_digit: b_0.
        x_value: b_1.
        targets: {family: uncovered states} (read only).
        line_hits: set receiving (family, state) of the states this line hits.
        rng: random.Random.
        length: |A|.
    """
    try:
        def moves_of(acc_state, moved):
            """Return the (family, state) hits of one step."""
            try:
                return ([(FAMILY_ACC, acc_state)] if acc_state is not None else []) + \
                    ([moved] if moved is not None else [])
            except Exception as inner_error:
                raise RuntimeError(f"moves_of failed: {inner_error}") from inner_error

        def gain(moves):
            """Return how many uncovered states, new to this line, a list of (family, state) hits."""
            try:
                return sum(1 for move in moves if move[1] in targets[move[0]] and move not in line_hits)
            except Exception as inner_error:
                raise RuntimeError(f"gain failed: {inner_error}") from inner_error

        state, digits = (0, 0, 0, None, None), []
        # Digits a_0 .. a_{|A|-1}, then two zero steps: cell |A| (r = the row-0 carry) and the top cell (a = 0).
        for position in range(length + 2):
            choices = [0] if position >= length else list(DIGITS)
            best, best_score = None, -1
            for a_digit in choices:
                new_state, acc_state, moved = place_one_step(state, a_digit, low_digit, x_value)
                moves = moves_of(acc_state, moved)
                score = 2 * gain(moves)
                if position + 1 < length + 2:
                    next_choices = [0] if position + 1 >= length else list(DIGITS)
                    score += max(gain(moves_of(*place_one_step(new_state, next_digit, low_digit, x_value)[1:]))
                                 for next_digit in next_choices)
                score += rng.random()
                if score > best_score:
                    best, best_score = (a_digit, new_state, moves), score
            a_digit, state, moves = best
            line_hits.update(moves)
            if position < length:
                digits.append(a_digit)
        return digits
    except Exception as error:
        raise RuntimeError(f"place_one_walk failed: {error}") from error


def digits_text(digits):
    """Return the number text of digits given low first.

    Args:
        digits: digits, units first.
    """
    try:
        return "".join(str(digit) for digit in reversed(digits))
    except Exception as error:
        raise RuntimeError(f"digits_text failed: {error}") from error


def cover_place(place, kind, targets, rng, max_digits):
    """Return (A, B') witness pairs that hit every state of targets at place 0 or 1, for one kind.

    Args:
        place: 0 or 1.
        kind: KIND_LAST (B' ends at this place) or KIND_PRODUCT (one more digit of B' above it).
        targets: {family: uncovered states} (consumed).
        rng: random.Random.
        max_digits: N (|A| of the witnesses).
    """
    try:
        pairs = []
        while any(targets.values()):
            best = None
            pairs_tried = [(rng.randrange(RADIX), rng.randrange(RADIX)) for _attempt in range(LINE_CANDIDATES)]
            wanted_x = {state[0] for state in targets[FAMILY_ACC]}
            if wanted_x:
                pairs_tried += [(rng.randrange(RADIX), rng.choice(sorted(wanted_x)))]
            for attempt_round in range(2):
                for low_digit, x_value in pairs_tried:
                    line_hits = set()
                    if place == 0:
                        digits = place_zero_walk(x_value, targets, line_hits, rng, max_digits)
                        right = str(x_value)
                    else:
                        digits = place_one_walk(low_digit, x_value, targets, line_hits, rng, max_digits)
                        right = f"{x_value}{low_digit}"
                    new = {move for move in line_hits if move[1] in targets[move[0]]}
                    if best is None or len(new) > len(best[2]):
                        best = (digits_text(digits), right, new)
                if best[2] or attempt_round:
                    break
                pairs_tried = [(low_digit, x_value) for low_digit in DIGITS for x_value in DIGITS]
            if not best[2]:
                best = path_witness(place, targets)
            for family, state in best[2]:
                targets[family].discard(state)
            right = best[1] if kind == KIND_LAST else UPPER_B_DIGIT + best[1]
            pairs.append((best[0], right))
        return pairs
    except Exception as error:
        raise RuntimeError(f"cover_place({place}, {kind}) failed: {error}") from error


def path_witness(place, targets):
    """Return (A, B' digits, hits) of a shortest digit path to one uncovered state the greedy walks missed.

    A breadth-first search of the place's automaton (every b_0 and x) with parent links; the path's digits are A.

    Args:
        place: 0 or 1.
        targets: {family: uncovered states} (read only).
    """
    try:
        if place == 0:
            starts = [((0, 0, None), (x_value,)) for x_value in DIGITS]
            step = place_zero_step
        else:
            starts = [((0, 0, 0, None, None), (low_digit, x_value)) for low_digit in DIGITS for x_value in DIGITS]
            step = place_one_step
        for start, arguments in starts:
            parents = {start: None}
            queue = deque([start])
            while queue:
                state = queue.popleft()
                for a_digit in DIGITS:
                    new_state, acc_state, moved = step(state, a_digit, *arguments)
                    moves = ([(FAMILY_ACC, acc_state)] if acc_state is not None else []) + \
                        ([moved] if moved is not None else [])
                    hits = {move for move in moves if move[1] in targets[move[0]]}
                    if hits or new_state not in parents:
                        digits, cursor = [a_digit], state
                        while parents[cursor] is not None:
                            cursor, digit = parents[cursor]
                            digits.append(digit)
                        if hits:
                            right = str(arguments[0]) if place == 0 else f"{arguments[1]}{arguments[0]}"
                            return digits_text(list(reversed(digits))), right, hits
                        parents[new_state] = (state, a_digit)
                        queue.append(new_state)
        raise ValueError(f"place {place}: {sum(map(len, targets.values()))} states no digit path reaches")
    except Exception as error:
        raise RuntimeError(f"path_witness({place}) failed: {error}") from error


def place_targets(place, kind):
    """Return {family: states} a place-0 or place-1 witness set of one kind must hit.

    Args:
        place: 0 or 1.
        kind: KIND_LAST (ACC states only: a top place leaves no mC to shift) or KIND_PRODUCT.
    """
    try:
        states = place_states(place)
        targets = {FAMILY_ACC: set(states[FAMILY_ACC]), FAMILY_SHIFT: set(), FAMILY_RETIRE: set()}
        if kind == KIND_PRODUCT:
            targets[FAMILY_SHIFT] = set(states[FAMILY_SHIFT])
            targets[FAMILY_RETIRE] = set(states[FAMILY_RETIRE])
        return targets
    except Exception as error:
        raise RuntimeError(f"place_targets({place}, {kind}) failed: {error}") from error


@functools.lru_cache(maxsize=None)
def witness_pairs(max_digits):
    """Return the (A, B) digit strings of every register witness line, after checking them by simulation.

    Place-0 pairs as found; place-1 pairs (A, B') as A x B' * 10^(p-1) for every place p >= 1; the place-2
    witnesses as A x (1 x b_1 b_0) * 10^(p-2) for every place p >= 2 whose SHIFT_{p+1} exists; and short A lines
    for MUL_LOAD_A's cells above A. Raises if the simulated lines miss a reachable mapping or write one the model
    calls unreachable.

    Args:
        max_digits: N (int).
    """
    try:
        width = int(max_digits)
        rng = random.Random(WITNESS_SEED)
        pairs = []
        for kind in (KIND_LAST, KIND_PRODUCT):
            pairs += cover_place(0, kind, place_targets(0, kind), rng, width)
        place_one_pairs = []
        for kind in (KIND_LAST, KIND_PRODUCT):
            place_one_pairs += cover_place(1, kind, place_targets(1, kind), rng, width)
        for place in range(1, width):
            pairs += [(left, right + ZERO_TEXT * (place - 1)) for left, right in place_one_pairs]
        for place in range(2, width - 1):
            pairs += [(left, UPPER_B_DIGIT + str(x_value) + low + ZERO_TEXT * (place - 2))
                      for left, low, x_value in PLACE_TWO_WITNESSES]
        pairs += [(ZERO_TEXT * length, ZERO_TEXT) for length in range(1, width + 1)]
        check_witnesses(pairs, width)
        return tuple(pairs)
    except Exception as error:
        raise RuntimeError(f"witness_pairs({max_digits}) failed: {error}") from error


def check_witnesses(pairs, width):
    """Raise unless the simulated witness lines write exactly the reachable register mappings (B_OPEN aside).

    Args:
        pairs: (A, B) digit strings.
        width: N.
    """
    try:
        reachable = reachable_mappings(width)
        written = set()
        for left, right in pairs:
            written |= simulate_line(left, right, width)
        written_by_lookup = {}
        for lookup_name, glyph, outputs in written:
            written_by_lookup.setdefault(lookup_name, set()).add((glyph, outputs))
        for lookup_name, mappings in reachable.items():
            seen = written_by_lookup.get(lookup_name, set())
            if mappings - seen:
                raise ValueError(f"{lookup_name}: {len(mappings - seen)} reachable mappings no witness writes, e.g. "
                                 f"{sorted(mappings - seen)[:3]}")
            if seen - mappings:
                raise ValueError(f"{lookup_name}: witnesses write {len(seen - mappings)} mappings the model calls "
                                 f"unreachable, e.g. {sorted(seen - mappings)[:3]}")
    except Exception as error:
        raise RuntimeError(f"check_witnesses failed: {error}") from error


def register_lines(max_digits, prefix):
    """Return the register witness lines ("A*B=") of a register build.

    Args:
        max_digits: N (testlib.OperandWidths).
        prefix: text put before every line (the strict sentinel, or "").
    """
    try:
        return [f"{prefix}{left}{MULTIPLY_SIGN}{right}{EQUAL_SIGN}" for left, right in witness_pairs(int(max_digits))]
    except Exception as error:
        raise RuntimeError(f"register_lines failed: {error}") from error
