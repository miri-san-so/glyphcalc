"""Reachability of the + - chain mappings (decisions D-SYNTAX / D-CHAIN) for test_coverage.py.

The chain lookups map whole glyph classes (every rod state x every signed digit, every column sum x
every carry), so they define many combinations no chain can produce. This module

  1. enumerates the substitution mappings the generator defines for the chain lookups (it mirrors
     emit_fetch, emit_normalize, emit_local in gsub_program.py rule by rule),
  2. states, per lookup, a reachability predicate derived from the column model below, and
  3. builds a witness chain for every mapping the predicate calls reachable.

coverage_unreachable.py lists (defined - reachable) with the reason of the predicate that fails;
coverage_reach.py adds the witness lines. test_coverage.py then checks both sides against the font:
a claimed mapping that fires, or a reachable one no witness makes fire, is a failure.

Column model (D-CHAIN). Operands t = 1..m (m <= M = 4) are counted from the right; each has a term sign
s_t (+ or -: every sign pattern is reachable, the leftmost operand through a leading sign). A column
is reached by the operands that have a digit there: every operand reaches the point and the F
fraction columns (a pad counts as the digit 0 and as "not real"), integer column i is reached by the
operands with at least i integer digits, so the operands reaching column i+1 also reach column i.
  * FETCH_t reads operand t into every rod: a digit makes the rod live and real (rv{v}_L), a pad
    keeps it, a missing digit exhausts it (rv{v}_X or nrX, never real) and so does a missing operand
    t > m (then every rod of the chain, the point too, is exhausted). The top rod reads a digit only
    when an integer part is longer than W (overflow).
  * The carry out of a column with p positive and n negative operands is at most p-1 and at least
    -(n-1) (an inductive bound: 9p + (p-1) < 10p), so a carry of +-c needs c+1 operands of that sign.
  * The digits left of a column (after NORMALIZE) spell Q = c + V, the carry c the column sends left
    plus the value V of the operand digits above it; a signed-digit number has the sign of its first
    non-zero digit, so LOCAL's left context is the sign of Q.

Tiered rods (v3 prototype, research/v3-tiers-v2.md; every function takes tier1_digits = W1 or None for main):
  * the short FETCH_t is main's FETCH_t on R1 = W1+F+1 rods, except that its top rod reading a digit writes
    ovf1 and operand t is hidden into its own family hd{t}{P|N}_v, hpt{t}, hpad{t};
  * FETCH_tL is main's FETCH_t on the long family (rvL*, vL, nrXL, topL, topLX) of the integer columns
    W1+1..W and the top column W+1, with the same column model. vL and topL exist only before FETCH_1L (every
    long rod and the long top read operand 1); there are no pads or points. UNHIDE gives FETCH_tL operand t back as
    cd{t}P_v / cd{t}N_v (a hyphen-signed digit comes back in the minus form), cp{t}P and pad{t}, so only those are
    ever hidden by FETCH_tL;
  * NORMALIZE treats a long real rod like a short one (any integer column); vL and topL never reach it.
  Witnesses for the long tier are main's tens-column witnesses moved to integer column W1+2 (so the long rod family
  holds the sum and column W1+1, also long, sends the carry).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402,F401  (puts src/ on the path)
import constants  # noqa: E402
import glyph_inventory as inventory  # noqa: E402

RADIX = constants.RADIX
MAX_DIGIT = RADIX - 1
CHAIN_OPERANDS = constants.DEFAULT_CHAIN_OPERANDS
FRACTION_DIGITS = constants.DEFAULT_FRACTION_DIGITS
CONTEXT_UNDECIDED = "U"
CONTEXT_POSITIVE = "P"
CONTEXT_NEGATIVE = "M"
CONTEXTS = (CONTEXT_UNDECIDED, CONTEXT_POSITIVE, CONTEXT_NEGATIVE)
PLUS_CHAR = constants.CHAR_PLUS
MINUS_CHAR = constants.CHAR_MINUS
POINT_CHAR = constants.CHAR_PERIOD
EQUAL_CHAR = constants.CHAR_EQUAL
WITNESSES_PER_LINE = 8
LOOKUP_FETCH = constants.LOOKUP_FETCH_PREFIX + "{}"
LOOKUP_FETCH_LONG = LOOKUP_FETCH + constants.LOOKUP_FETCH_LONG_SUFFIX
TENS_PLACE = 2
HIDE_POINT = "point"
RULE_REAL = "real"
RULE_REAL_LONG = "real_long"

WHY_FETCH_STATE = ("FETCH_{t}: this rod state never exists before pass {t} (column model: a rod is slotC/stopC "
                   "only before FETCH_1, exhausted real rods need an operand that reached the column and a "
                   "shorter next one, so they appear from FETCH_3 with |sum| <= 9(t-2); the point is ptrL from "
                   "FETCH_2 and ptrX only after a missing operand t >= 3)")
WHY_FETCH_STEP = ("FETCH_{t}: no column takes this step (a pad only stands in a fraction column, which every "
                  "present operand reaches; the point is read only by FETCH_1; a fraction rod is exhausted only "
                  "by a missing operand, never in FETCH_2; the top rod is stopC only in FETCH_1)")
WHY_FETCH_HYPHEN = ("operand M is the leftmost operand: no operator stands left of it, so CONFIRM never writes "
                    "its hyphen-signed digits or point")
WHY_NORMALIZE = ("NORMALIZE: no column has this sum together with this carry from its right (a carry of +-c needs "
                 "c+1 operands of that sign among the M, an exhausted rod at most M-1 operands, a live one all M)")
WHY_NORMALIZE_STATE = ("NORMALIZE: stopC never survives FETCH_1, and a never-real fraction rod (slotC, or nrX in a "
                       "fraction column) only has never-real rods to its right, so it never gets a carry; ptrX "
                       "(at most M-1 operands) never gets a carry of +-(M-1)")
WHY_FETCH_LONG_STATE = ("FETCH_{t}L: this long rod state never exists before pass {t} (vL and topL are read by "
                        "operand 1 in FETCH_1L, so they exist only then; exhausted real long rods need an operand that "
                        "reached the column and a shorter next one, so they appear from FETCH_3L)")
WHY_FETCH_LONG_HIDE = ("FETCH_{t}L: UNHIDE gives operand t back as cd{t}P / cd{t}N digits (a hyphen-signed digit in the "
                       "minus form), the point as cp{t}P and every pad or virtual point as pad{t}, so this glyph never "
                       "stands in operand t when FETCH_{t}L runs")
WHY_NORMALIZE_LONG = ("NORMALIZE: vL and topL never survive FETCH_1L (every long rod and the long top read operand 1), "
                      "so they never reach NORMALIZE")
WHY_LOCAL_SIGNS = ("NORMALIZE writes ne{d}_{c} by truncated division, so a non-zero digit and a non-zero carry "
                   "always have the same sign: this glyph is never written")
WHY_LOCAL_CONTEXT = ("LOCAL: the left context is the sign of Q = carry + value of the operand digits above the "
                     "column; with this digit and carry, the operand signs that produce them leave Q no way to have "
                     "this sign")


def safe(function_name):
    """Return a decorator that re-raises any error of the wrapped function with its name.

    Args:
        function_name: name used in the error message.
    """
    try:
        def decorate(function):
            """Wrap ``function``."""
            try:
                def wrapper(*arguments, **keywords):
                    """Call the wrapped function, re-raising with context."""
                    try:
                        return function(*arguments, **keywords)
                    except Exception as error:
                        raise RuntimeError(f"{function_name} failed: {error}") from error
                return wrapper
            except Exception as error:
                raise RuntimeError(f"decorate({function_name}) failed: {error}") from error
        return decorate
    except Exception as error:
        raise RuntimeError(f"safe({function_name}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Column model bounds
# ---------------------------------------------------------------------------
@safe("carry_bounds")
def carry_bounds(positives, negatives):
    """Return (lowest, highest) carry out of a column reached by these operand counts."""
    return -max(negatives - 1, 0), max(positives - 1, 0)


@safe("sign_splits")
def sign_splits(count):
    """Return every (positives, negatives) split of ``count`` operands."""
    return [(positives, count - positives) for positives in range(count + 1)]


@safe("truncate")
def truncate(value):
    """Return (digit, carry) of the truncated division the font uses (digit has the sign of value)."""
    return inventory.truncated_division(value)


# ---------------------------------------------------------------------------
# FETCH_t
# ---------------------------------------------------------------------------
@safe("fetch_input_states")
def fetch_input_states(operand_index):
    """Return (states, values) exactly as gsub_program.value_rod_inputs."""
    limit = MAX_DIGIT * (operand_index - 1)
    states = [inventory.GLYPH_VALUE_SLOT, inventory.GLYPH_NEVER_EXHAUSTED]
    values = [0, 0]
    for value in range(-limit, limit + 1):
        for flag in inventory.ROD_FLAGS:
            states.append(inventory.real_rod(value, flag))
            values.append(value)
    return states, values


@safe("fetch_defined")
def fetch_defined(operand_index, tier1_digits=None):
    """Return {(input, (output,)): kind} for every non-identity mapping FETCH_t defines.

    Kinds: (KIND, state, value, delta) tuples the predicate reads. With tiers: the short tier's FETCH_t (its
    overflow is ovf1 and it hides into operand t's own family, gsub_program.tier_hidden_of_operand).
    """
    states, values = fetch_input_states(operand_index)
    never = (inventory.GLYPH_VALUE_SLOT, inventory.GLYPH_NEVER_EXHAUSTED)
    defined = {}

    def add(source, target, kind):
        """Record a mapping unless it is an identity."""
        try:
            if source != target:
                defined.setdefault((source, (target,)), []).append(kind)
        except Exception as inner_error:
            raise RuntimeError(f"add failed: {inner_error}") from inner_error

    for state, value in zip(states, values):
        exhausted = inventory.GLYPH_NEVER_EXHAUSTED if state in never else inventory.real_rod(value, inventory.FLAG_EXHAUSTED)
        live = inventory.GLYPH_VALUE_SLOT if state in never else inventory.real_rod(value, inventory.FLAG_LIVE)
        add(state, exhausted, ("exhaust", state, value, 0))
        add(state, live, ("pad", state, value, 0))
        add(state, inventory.GLYPH_POINT_LIVE if state == inventory.GLYPH_VALUE_SLOT else state,
            ("point", state, value, 0))
        for delta in inventory.signed_range():
            add(state, inventory.real_rod(value + delta, inventory.FLAG_LIVE), ("digit", state, value, delta))
    for point_state in (inventory.GLYPH_POINT_LIVE, inventory.GLYPH_POINT_EXHAUSTED):
        add(point_state, inventory.GLYPH_POINT_EXHAUSTED, ("exhaust", point_state, 0, 0))
        add(point_state, inventory.GLYPH_POINT_LIVE, ("point", point_state, 0, 0))
    for stop_state in (inventory.GLYPH_STOP_ROD, inventory.GLYPH_STOP_EXHAUSTED):
        add(stop_state, inventory.GLYPH_STOP_EXHAUSTED, ("exhaust", stop_state, 0, 0))
        add(stop_state, inventory.GLYPH_OVERFLOW_ROD if tier1_digits is None else inventory.GLYPH_TIER1_OVERFLOW,
            ("overflow", stop_state, 0, 0))
    for source, target, kind in hide_mappings(operand_index, tier1_digits is not None):
        add(source, target, kind)
    return defined


@safe("hide_mappings")
def hide_mappings(operand_index, short_tier):
    """Return [(source, target, kind)] of FETCH_t's hide rule: main's dH*, ptH, padH, or the short tier's own
    family hd{t}{P|N}_v, hpt{t}, hpad{t} (a hyphen-signed digit is hidden with the minus sign)."""
    mappings = []
    for term_sign in inventory.TERM_SIGNS:
        for value in range(RADIX):
            target = (inventory.tier_hidden_digit(operand_index, inventory.TIER_HIDDEN_SIGN_OF[term_sign], value)
                      if short_tier else inventory.hidden_operand_digit(value))
            mappings.append((inventory.confirmed_digit(operand_index, term_sign, value), target,
                             ("hide", term_sign, value, 0)))
        point_target = inventory.tier_hidden_point(operand_index) if short_tier else inventory.GLYPH_HIDDEN_POINT
        mappings.append((inventory.confirmed_point(operand_index, term_sign), point_target,
                         ("hide", term_sign, 0, HIDE_POINT)))
    pad_target = inventory.tier_hidden_pad(operand_index) if short_tier else inventory.GLYPH_HIDDEN_PAD
    mappings.append((inventory.pad_glyph(operand_index), pad_target, ("hide", None, 0, 0)))
    mappings.append((inventory.virtual_point(operand_index), pad_target, ("hide", "virtual", 0, 0)))
    return mappings


@safe("rod_kind")
def rod_kind(state):
    """Return 'slot', 'never', 'live', 'exhausted', 'point_live', 'point_exhausted', 'stop', 'stop_x'."""
    names = {inventory.GLYPH_VALUE_SLOT: "slot", inventory.GLYPH_NEVER_EXHAUSTED: "never",
             inventory.GLYPH_POINT_LIVE: "point_live", inventory.GLYPH_POINT_EXHAUSTED: "point_exhausted",
             inventory.GLYPH_STOP_ROD: "stop", inventory.GLYPH_STOP_EXHAUSTED: "stop_x"}
    if state in names:
        return names[state]
    return "live" if state.endswith(inventory.FLAG_LIVE) else "exhausted"


@safe("fetch_state_exists")
def fetch_state_exists(operand_index, state, value):
    """Return True if the rod state can stand before FETCH_t (column model)."""
    kind = rod_kind(state)
    if operand_index == 1:
        return kind in ("slot", "stop")
    if kind == "slot":
        return True
    if kind in ("never", "point_live", "stop_x"):
        return True
    if kind == "live":
        return abs(value) <= MAX_DIGIT * (operand_index - 1)
    if kind == "point_exhausted":
        return operand_index >= 4
    if kind == "exhausted":
        return operand_index >= 3 and abs(value) <= MAX_DIGIT * (operand_index - 2)
    return False


@safe("fetch_step_reachable")
def fetch_step_reachable(operand_index, kind_tuple):
    """Return True if one rule kind of FETCH_t can fire on an existing state (column model)."""
    rule, state, value, delta = kind_tuple
    if rule == "hide":
        return not (operand_index == CHAIN_OPERANDS and state == inventory.TERM_HYPHEN)
    if not fetch_state_exists(operand_index, state, value):
        return False
    kind = rod_kind(state)
    if rule == "digit":
        return kind in ("slot", "never", "live", "exhausted")
    if rule == "pad":
        return kind in ("slot", "live")
    if rule == "point":
        return kind == "slot" and operand_index == 1
    if rule == "overflow":
        return kind in ("stop", "stop_x")
    if rule == "exhaust":
        if kind == "slot":
            return operand_index != 2
        if kind == "point_live":
            return operand_index >= 3
        return kind in ("never", "live", "exhausted", "point_exhausted", "stop", "stop_x")
    return False


@safe("fetch_claims")
def fetch_claims(operand_index, tier1_digits=None):
    """Return {(input, outputs): reason} for the FETCH_t mappings no chain reaches."""
    claims = {}
    for mapping, kinds in fetch_defined(operand_index, tier1_digits).items():
        if any(fetch_step_reachable(operand_index, kind) for kind in kinds):
            continue
        rule, state, value, _delta = kinds[0]
        if rule == "hide":
            claims[mapping] = WHY_FETCH_HYPHEN
        elif not any(fetch_state_exists(operand_index, kind[1], kind[2]) for kind in kinds):
            claims[mapping] = WHY_FETCH_STATE.format(t=operand_index)
        else:
            claims[mapping] = WHY_FETCH_STEP.format(t=operand_index)
    return claims


# ---------------------------------------------------------------------------
# FETCH_tL (tiered rods only)
# ---------------------------------------------------------------------------
@safe("long_kind")
def long_kind(state):
    """Return the main rod kind ('slot', 'never', 'live', 'exhausted', 'stop', 'stop_x') of a long rod state."""
    names = {inventory.GLYPH_LONG_SLOT: "slot", inventory.GLYPH_LONG_NEVER_EXHAUSTED: "never",
             inventory.GLYPH_LONG_TOP: "stop", inventory.GLYPH_LONG_TOP_EXHAUSTED: "stop_x"}
    if state in names:
        return names[state]
    return "live" if state.endswith(inventory.FLAG_LIVE) else "exhausted"


@safe("fetch_long_defined")
def fetch_long_defined(operand_index):
    """Return {(input, (output,)): kinds} for every non-identity mapping FETCH_tL defines (gsub_program.emit_fetch_long)."""
    limit = MAX_DIGIT * (operand_index - 1)
    states = [inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_NEVER_EXHAUSTED]
    values = [0, 0]
    for value in range(-limit, limit + 1):
        for flag in inventory.ROD_FLAGS:
            states.append(inventory.long_rod(value, flag))
            values.append(value)
    never = (inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_NEVER_EXHAUSTED)
    defined = {}

    def add(source, target, kind):
        """Record a mapping unless it is an identity."""
        try:
            if source != target:
                defined.setdefault((source, (target,)), []).append(kind)
        except Exception as inner_error:
            raise RuntimeError(f"add failed: {inner_error}") from inner_error

    for state, value in zip(states, values):
        exhausted = (inventory.GLYPH_LONG_NEVER_EXHAUSTED if state in never
                     else inventory.long_rod(value, inventory.FLAG_EXHAUSTED))
        add(state, exhausted, ("exhaust", state, value, 0))
        for delta in inventory.signed_range():
            add(state, inventory.long_rod(value + delta, inventory.FLAG_LIVE), ("digit", state, value, delta))
    for top_state in (inventory.GLYPH_LONG_TOP, inventory.GLYPH_LONG_TOP_EXHAUSTED):
        add(top_state, inventory.GLYPH_LONG_TOP_EXHAUSTED, ("exhaust", top_state, 0, 0))
        add(top_state, inventory.GLYPH_OVERFLOW_ROD, ("overflow", top_state, 0, 0))
    for source, target, kind in hide_mappings(operand_index, False):
        add(source, target, kind)
    return defined


@safe("fetch_long_state_exists")
def fetch_long_state_exists(operand_index, state, value):
    """Return True if the long rod state can stand before FETCH_tL (column model, integer columns only)."""
    kind = long_kind(state)
    if operand_index == 1:
        return kind in ("slot", "stop")
    if kind in ("never", "stop_x"):
        return True
    if kind == "live":
        return abs(value) <= MAX_DIGIT * (operand_index - 1)
    if kind == "exhausted":
        return operand_index >= 3 and abs(value) <= MAX_DIGIT * (operand_index - 2)
    return False


@safe("fetch_long_step_reachable")
def fetch_long_step_reachable(operand_index, kind_tuple):
    """Return True if one rule kind of FETCH_tL can fire (column model; hides after UNHIDE)."""
    rule, state, _value, detail = kind_tuple
    if rule == "hide":
        if detail == HIDE_POINT:
            return state == inventory.TERM_PLUS
        return state in (inventory.TERM_PLUS, inventory.TERM_MINUS, None)
    if not fetch_long_state_exists(operand_index, state, kind_tuple[2]):
        return False
    kind = long_kind(state)
    if rule == "digit":
        return kind in ("slot", "never", "live", "exhausted")
    if rule == "overflow":
        return kind in ("stop", "stop_x")
    return rule == "exhaust"


@safe("fetch_long_claims")
def fetch_long_claims(operand_index):
    """Return {(input, outputs): reason} for the FETCH_tL mappings no chain reaches."""
    claims = {}
    for mapping, kinds in fetch_long_defined(operand_index).items():
        if any(fetch_long_step_reachable(operand_index, kind) for kind in kinds):
            continue
        if kinds[0][0] == "hide":
            claims[mapping] = WHY_FETCH_LONG_HIDE.format(t=operand_index)
        else:
            claims[mapping] = WHY_FETCH_LONG_STATE.format(t=operand_index)
    return claims


# ---------------------------------------------------------------------------
# NORMALIZE
# ---------------------------------------------------------------------------
@safe("normalize_defined")
def normalize_defined(tier1_digits=None):
    """Return {(input, (output,)): [(kind, value, flag, carry)]} as emit_normalize defines them (with the
    long rod family of a tiered build: real long rods as RULE_REAL_LONG, vL / nrXL / topL / topLX as "above")."""
    limit = inventory.accumulator_limit()
    carries = range(-inventory.carry_limit(), inventory.carry_limit() + 1)
    defined = {}

    def add(source, target, kind):
        """Record a mapping unless it is an identity."""
        try:
            if source != target:
                defined.setdefault((source, (target,)), []).append(kind)
        except Exception as inner_error:
            raise RuntimeError(f"add failed: {inner_error}") from inner_error

    rod_families = [(inventory.real_rod, RULE_REAL)]
    above_states = [inventory.GLYPH_VALUE_SLOT, inventory.GLYPH_NEVER_EXHAUSTED,
                    inventory.GLYPH_STOP_ROD, inventory.GLYPH_STOP_EXHAUSTED]
    if tier1_digits is not None:
        rod_families.append((inventory.long_rod, RULE_REAL_LONG))
        above_states += [inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_NEVER_EXHAUSTED,
                         inventory.GLYPH_LONG_TOP, inventory.GLYPH_LONG_TOP_EXHAUSTED]
    for rod_name, rule in rod_families:
        for value in range(-limit, limit + 1):
            for flag in inventory.ROD_FLAGS:
                for carry in carries:
                    add(rod_name(value, flag), inventory.normalized_rod(*truncate(value + carry)),
                        (rule, value, flag, carry))
    for state in above_states:
        for carry in carries:
            if carry:
                add(state, inventory.normalized_rod(carry, 0), ("above", state, None, carry))
        add(state, inventory.GLYPH_BLANK, ("above", state, None, 0))
    for state in (inventory.GLYPH_POINT_LIVE, inventory.GLYPH_POINT_EXHAUSTED):
        add(state, inventory.GLYPH_BLANK, ("point", state, None, 0))
        for carry in carries:
            add(state, inventory.point_carry(carry), ("point", state, None, carry))
    add(inventory.GLYPH_SIGN_SLOT, inventory.GLYPH_BLANK, ("sign_slot", None, None, 0))
    return defined


@safe("real_column_config")
def real_column_config(value, flag, carry):
    """Return (operand count, positives, reach positives, reach negatives, last reaches) of a column
    with this final state and carry-in, or None (column model: m = M operands; an exhausted rod is not
    reached by operand M)."""
    for positives, negatives in sign_splits(CHAIN_OPERANDS):
        low, high = carry_bounds(positives, negatives)
        if not low <= carry <= high:
            continue
        for leftmost_positive in ((True,) if positives == CHAIN_OPERANDS else
                                  (False,) if negatives == CHAIN_OPERANDS else (True, False)):
            reach_positives = positives - (0 if flag == inventory.FLAG_LIVE or not leftmost_positive else 1)
            reach_negatives = negatives - (0 if flag == inventory.FLAG_LIVE or leftmost_positive else 1)
            if reach_positives + reach_negatives == 0:
                continue
            if -MAX_DIGIT * reach_negatives <= value <= MAX_DIGIT * reach_positives:
                return positives, negatives, reach_positives, reach_negatives, leftmost_positive
    return None


@safe("normalize_reachable")
def normalize_reachable(kind_tuple):
    """Return True if one NORMALIZE rule kind can fire (column model)."""
    rule, first, flag, carry = kind_tuple
    if rule in (RULE_REAL, RULE_REAL_LONG):
        return real_column_config(first, flag, carry) is not None
    if rule == "sign_slot":
        return True
    if rule == "point":
        if first == inventory.GLYPH_POINT_EXHAUSTED:
            return abs(carry) <= CHAIN_OPERANDS - 2
        return True
    if first in (inventory.GLYPH_STOP_ROD, inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_TOP):
        return False
    if first == inventory.GLYPH_VALUE_SLOT:
        return carry == 0
    return True


@safe("normalize_claims")
def normalize_claims(tier1_digits=None):
    """Return {(input, outputs): reason} for the NORMALIZE mappings no chain reaches."""
    claims = {}
    long_never = (inventory.GLYPH_LONG_SLOT, inventory.GLYPH_LONG_TOP)
    for mapping, kinds in normalize_defined(tier1_digits).items():
        if any(normalize_reachable(kind) for kind in kinds):
            continue
        if kinds[0][0] in (RULE_REAL, RULE_REAL_LONG):
            claims[mapping] = WHY_NORMALIZE
        elif kinds[0][1] in long_never:
            claims[mapping] = WHY_NORMALIZE_LONG
        else:
            claims[mapping] = WHY_NORMALIZE_STATE
    return claims


# ---------------------------------------------------------------------------
# LOCAL (chain rules only; the division rules are main's)
# ---------------------------------------------------------------------------
@safe("local_defined")
def local_defined():
    """Return {(input, (output,)): [(context, digit, carry or None)]} for LOCAL's chain rules."""
    carries = range(-inventory.carry_limit(), inventory.carry_limit() + 1)
    defined = {}
    for digit in inventory.signed_range():
        for carry in carries:
            source = inventory.normalized_rod(digit, carry)
            if digit == 0:
                undecided = inventory.GLYPH_SIGN_UNDECIDED
            else:
                sign = inventory.SIGN_POSITIVE if digit > 0 else inventory.SIGN_NEGATIVE
                undecided = inventory.signed_difference_glyph(digit, sign)
            outputs = ((CONTEXT_UNDECIDED, undecided),
                       (CONTEXT_POSITIVE, inventory.signed_difference_glyph(digit, inventory.SIGN_POSITIVE)),
                       (CONTEXT_NEGATIVE, inventory.signed_difference_glyph(digit, inventory.SIGN_NEGATIVE)))
            for context, target in outputs:
                defined.setdefault((source, (target,)), []).append((context, digit, carry))
    for carry in carries:
        source = inventory.point_carry(carry)
        for context, letter in ((CONTEXT_UNDECIDED, inventory.POINT_UNDECIDED),
                                (CONTEXT_POSITIVE, inventory.SIGN_POSITIVE),
                                (CONTEXT_NEGATIVE, inventory.SIGN_NEGATIVE)):
            defined.setdefault((source, (inventory.point_signed(letter),)), []).append((context, None, carry))
    return defined


@safe("context_possible")
def context_possible(context, carry, positives, negatives):
    """Return True if Q = carry + V can have the sign ``context`` (V from the operand digits above)."""
    if context == CONTEXT_UNDECIDED:
        return carry == 0 or (carry < 0 and positives >= 1) or (carry > 0 and negatives >= 1)
    if context == CONTEXT_POSITIVE:
        return positives >= 1
    return negatives >= 1


@safe("local_config")
def local_config(context, digit, carry):
    """Return (positives, negatives, column sum x) for a LOCAL step, or None (column model).

    digit None means the point: it passes the carry ``carry`` of the first fraction column.
    """
    for positives, negatives in sign_splits(CHAIN_OPERANDS):
        low, high = carry_bounds(positives, negatives)
        if digit is None:
            total = carry
            if not low <= carry <= high:
                continue
        else:
            if digit and carry and (digit > 0) != (carry > 0):
                return None
            total = RADIX * carry + digit
            if not -MAX_DIGIT * negatives + low <= total <= MAX_DIGIT * positives + high:
                continue
        if context_possible(context, carry if digit is not None else carry, positives, negatives):
            return positives, negatives, total
    return None


@safe("local_claims")
def local_claims():
    """Return {(input, outputs): reason} for LOCAL chain mappings no chain reaches."""
    claims = {}
    for mapping, kinds in local_defined().items():
        if any(local_config(*kind) is not None for kind in kinds):
            continue
        _context, digit, carry = kinds[0]
        opposite = digit is not None and digit and carry and (digit > 0) != (carry > 0)
        claims[mapping] = WHY_LOCAL_SIGNS if opposite else WHY_LOCAL_CONTEXT
    return claims


# ---------------------------------------------------------------------------
# Witness chains
# ---------------------------------------------------------------------------
class Operand:
    """One chain operand: term sign, integer digits and fraction digits (most significant first)."""

    def __init__(self, sign, integer_digits, fraction_digits=""):
        """Store the operand.

        Args:
            sign: +1 or -1.
            integer_digits: digit string, at least one digit.
            fraction_digits: digit string (may be empty).
        """
        try:
            self.sign = sign
            self.integer_digits = integer_digits
            self.fraction_digits = fraction_digits
        except Exception as error:
            raise RuntimeError(f"Operand init failed: {error}") from error


@safe("chain_text")
def chain_text(operands):
    """Return the text of a chain; ``operands`` is ordered t = 1 (rightmost) first; U+2212 for minus."""
    pieces = []
    for position, operand in enumerate(reversed(operands)):
        if position == 0:
            pieces.append(MINUS_CHAR if operand.sign < 0 else "")
        else:
            pieces.append(PLUS_CHAR if operand.sign > 0 else MINUS_CHAR)
        pieces.append(operand.integer_digits)
        if operand.fraction_digits:
            pieces.append(POINT_CHAR + operand.fraction_digits)
    return "".join(pieces) + EQUAL_CHAR


@safe("spread")
def spread(total, count):
    """Return ``count`` digits 0..9 that add up to ``total`` (0 <= total <= 9 count)."""
    digits = []
    remaining = total
    for _index in range(count):
        digit = min(MAX_DIGIT, remaining)
        digits.append(digit)
        remaining -= digit
    if remaining:
        raise ValueError(f"cannot spread {total} over {count} digits")
    return digits


@safe("signed_digits")
def signed_digits(value, signs):
    """Return digits d_t (one per sign) with sum(s_t d_t) == value, or None."""
    positives = [index for index, sign in enumerate(signs) if sign > 0]
    negatives = [index for index, sign in enumerate(signs) if sign < 0]
    for negative_total in range(0, MAX_DIGIT * len(negatives) + 1):
        positive_total = value + negative_total
        if 0 <= positive_total <= MAX_DIGIT * len(positives):
            digits = [0] * len(signs)
            for index, digit in zip(positives, spread(positive_total, len(positives))):
                digits[index] = digit
            for index, digit in zip(negatives, spread(negative_total, len(negatives))):
                digits[index] = digit
            return digits
    return None


@safe("uniform_signs")
def uniform_signs(value, count):
    """Return ``count`` signs that can make ``value`` (all + for value >= 0, all - otherwise)."""
    return [1 if value >= 0 else -1] * count


@safe("at_place")
def at_place(digit, place):
    """Return the integer text whose digit at integer column ``place`` is ``digit`` (zeros below it)."""
    return f"{digit}" + "0" * (place - 1)


@safe("fetch_witnesses")
def fetch_witnesses(place=TENS_PLACE):
    """Return chains that make every reachable FETCH_t digit / exhaustion / overflow step fire.

    The target is integer column ``place`` (main: the tens column; tiers: column W1+2, a long rod with the long
    column W1+1 below it): operands before t set its sum and flag, operand t reads (or misses) the digit delta.
    Fraction-column reads use the first fraction column (main's place only).
    """
    chains = set()
    with_fractions = place == TENS_PLACE
    for operand_index in range(1, CHAIN_OPERANDS + 1):
        before = operand_index - 1
        for delta in inventory.signed_range():
            reader_sign = -1 if delta < 0 else 1
            reader = Operand(reader_sign, at_place(abs(delta), place))
            fraction_reader = Operand(reader_sign, "0", str(abs(delta)))
            filler = [Operand(1, "0") for _index in range(before)]
            chains.add(chain_text(filler + [reader] + ([Operand(1, "1")] if operand_index == 1 else [])))
            if with_fractions:
                chains.add(chain_text(filler + [fraction_reader] + ([Operand(1, "1")] if operand_index == 1 else [])))
            if before == 0:
                continue
            for value in range(-MAX_DIGIT * before, MAX_DIGIT * before + 1):
                signs = uniform_signs(value, before)
                digits = signed_digits(value, signs)
                tens = [Operand(sign, at_place(digit, place)) for sign, digit in zip(signs, digits)]
                fractions = [Operand(sign, "0", str(digit)) for sign, digit in zip(signs, digits)]
                chains.add(chain_text(tens + [reader]))
                chains.add(chain_text(tens + [Operand(reader_sign, "0")]))
                if with_fractions:
                    chains.add(chain_text(fractions + [fraction_reader]))
                if before >= 2 and abs(value) <= MAX_DIGIT * (before - 1):
                    signs = uniform_signs(value, before - 1)
                    digits = signed_digits(value, signs)
                    lower = [Operand(sign, at_place(digit, place)) for sign, digit in zip(signs, digits)]
                    chains.add(chain_text(lower + [Operand(1, "0"), reader]))
    return sorted(chains)


@safe("overflow_witnesses")
def overflow_witnesses(width):
    """Return chains whose operand t (t = 1..M) is the first with an integer part longer than W, and
    overflowed chains with a fraction (the dead cascade reaches the point rod in every sign state)."""
    too_long = "1" + "0" * width
    chains = []
    for operand_index in range(1, CHAIN_OPERANDS + 1):
        operands = [Operand(1, "1") for _index in range(operand_index - 1)] + [Operand(1, too_long)]
        if operand_index == 1:
            operands.append(Operand(1, "1"))
        chains.append(chain_text(operands))
    zeros = "0" * (width + 1)
    nines = "9" * (width + 1)
    for leading in (Operand(1, nines), Operand(-1, nines), Operand(1, zeros)):
        for sign in (1, -1):
            chains.append(chain_text([Operand(sign, "0", "5"), leading]))
    return chains


@safe("normalize_witnesses")
def normalize_witnesses(width, tier1_digits=None):
    """Return chains that make every reachable NORMALIZE mapping fire.

    Real rods: integer column 2 holds the sum, the units column sends the carry (4 operands; an
    exhausted rod leaves out operand M there). Rods above the operands and the top rod get carries from
    the column below them; the point gets the carry of the first fraction column.
    """
    chains = set()
    for (_source, _outputs), kinds in normalize_defined(tier1_digits).items():
        for kind in kinds:
            if not normalize_reachable(kind):
                continue
            chain = normalize_witness(kind, width, tier1_digits)
            if chain:
                chains.add(chain)
                break
    return sorted(chains)


@safe("carry_digits")
def carry_digits(carry, signs):
    """Return per-operand digits whose signed sum is 10 x carry (so the carry out is ``carry``)."""
    digits = signed_digits(RADIX * carry, signs)
    if digits is None:
        raise ValueError(f"no digits for carry {carry} with signs {signs}")
    return digits


@safe("normalize_witness")
def normalize_witness(kind, width, tier1_digits=None):
    """Return one witness chain for a reachable NORMALIZE kind, or None if none is needed.

    Main's witnesses use integer columns 1 (carry) and 2 (target); a long rod's (tiers) use columns W1+1 and W1+2.
    The short tier's top rod is column W1+1, the long tier's top rod column W+1.
    """
    rule, first, flag, carry = kind
    if rule == "sign_slot":
        return None
    long_place = TENS_PLACE if tier1_digits is None else tier1_digits + TENS_PLACE
    place = long_place if rule == RULE_REAL_LONG or first == inventory.GLYPH_LONG_NEVER_EXHAUSTED else TENS_PLACE
    tail = "0" * (place - TENS_PLACE)
    if rule in (RULE_REAL, RULE_REAL_LONG):
        positives, _negatives, reach_positives, reach_negatives, leftmost_positive = real_column_config(
            first, flag, carry)
        signs = ([1] * positives + [-1] * (CHAIN_OPERANDS - positives))
        if flag == inventory.FLAG_EXHAUSTED:
            leftmost_sign = 1 if leftmost_positive else -1
            signs.remove(leftmost_sign)
            signs.append(leftmost_sign)
        units = carry_digits(carry, signs)
        reach = signs[:CHAIN_OPERANDS - (0 if flag == inventory.FLAG_LIVE else 1)]
        tens = signed_digits(first, reach)
        del reach_positives, reach_negatives
        operands = []
        for index, sign in enumerate(signs):
            if index < len(tens):
                operands.append(Operand(sign, f"{tens[index]}{units[index]}{tail}"))
            else:
                operands.append(Operand(sign, f"{units[index]}{tail}"))
        return chain_text(operands)
    if rule == "point":
        count = CHAIN_OPERANDS if first == inventory.GLYPH_POINT_LIVE else CHAIN_OPERANDS - 1
        signs = [1 if carry >= 0 else -1] * count
        digits = carry_digits(carry, signs) if carry else [1] * count
        return chain_text([Operand(sign, "0", str(digit)) for sign, digit in zip(signs, digits)])
    signs = [1 if carry >= 0 else -1] * CHAIN_OPERANDS
    digits = carry_digits(carry, signs) if carry else [1] * CHAIN_OPERANDS
    if first in (inventory.GLYPH_STOP_EXHAUSTED, inventory.GLYPH_LONG_TOP_EXHAUSTED):
        top_width = tier1_digits if tier1_digits is not None and first == inventory.GLYPH_STOP_EXHAUSTED else width
        return chain_text([Operand(sign, str(digit) + "0" * (top_width - 1)) for sign, digit in zip(signs, digits)])
    return chain_text([Operand(sign, str(digit) + tail) for sign, digit in zip(signs, digits)])


@safe("local_witnesses")
def local_witnesses():
    """Return chains that make every reachable LOCAL chain mapping fire.

    Integer columns: units (carry in), tens (the target, sum x = 10 carry + digit) and hundreds, whose
    operand digits set V so that Q = carry + V has the wanted sign. The point: the first fraction
    column sends the carry, the integer parts set V.
    """
    chains = set()
    for (_source, _outputs), kinds in local_defined().items():
        for kind in kinds:
            config = local_config(*kind)
            if config is None:
                continue
            chains.add(local_witness(kind, config))
            break
    return sorted(chains)


@safe("context_value")
def context_value(context, carry):
    """Return V such that Q = carry + V has the sign of ``context``; V never needs an operand of the other sign
    (a carry of the wanted sign alone decides it, V = 0)."""
    if context == CONTEXT_UNDECIDED:
        return -carry
    if context == CONTEXT_POSITIVE:
        return 0 if carry > 0 else 1 - carry
    return 0 if carry < 0 else -1 - carry


@safe("place_value")
def place_value(value, signs):
    """Return per-operand non-negative integers A_t with sum(s_t A_t) == value (one operand carries it)."""
    amounts = [0] * len(signs)
    if value == 0:
        return amounts
    wanted = 1 if value > 0 else -1
    index = signs.index(wanted)
    amounts[index] = abs(value)
    return amounts


@safe("local_witness")
def local_witness(kind, config):
    """Return one witness chain for a reachable LOCAL step."""
    context, digit, carry = kind
    positives, negatives, total = config
    signs = [1] * positives + [-1] * negatives
    low, high = carry_bounds(positives, negatives)
    above = place_value(context_value(context, carry), signs)
    if digit is None:
        fraction = carry_digits(carry, signs)
        return chain_text([Operand(sign, str(amount), str(fraction_digit))
                           for sign, amount, fraction_digit in zip(signs, above, fraction)])
    for carry_in in range(low, high + 1):
        tens = signed_digits(total - carry_in, signs)
        if tens is None:
            continue
        units = carry_digits(carry_in, signs)
        return chain_text([Operand(sign, f"{amount}{ten}{unit}")
                           for sign, amount, ten, unit in zip(signs, above, tens, units)])
    raise ValueError(f"no LOCAL witness for {kind}")


@safe("witness_lines")
def witness_lines(width, prefix, tier1_digits=None):
    """Return every chain witness, WITNESSES_PER_LINE per line, each after ``prefix``. A line that
    starts with a signed chain gets a leading space in Regular (RT5-B1, D54: a sign at the run start
    starts no chain). A tiered build adds the long-tier FETCH witnesses and the short tier's overflow."""
    chains = fetch_witnesses() + normalize_witnesses(width, tier1_digits) + local_witnesses()
    if tier1_digits is not None:
        chains += fetch_witnesses(tier1_digits + TENS_PLACE)
    lines = []
    for start in range(0, len(chains), WITNESSES_PER_LINE):
        lines.append(signed_line_start(" ".join(prefix + chain for chain in chains[start:start + WITNESSES_PER_LINE])))
    lines += [signed_line_start(prefix + chain) for chain in overflow_witnesses(width)]
    if tier1_digits is not None:
        lines += [signed_line_start(prefix + chain) for chain in overflow_witnesses(tier1_digits)]
    return lines


@safe("signed_line_start")
def signed_line_start(line):
    """Return the line with a leading space when it starts with a sign (RT5-B1, D54)."""
    if line.startswith(tuple(constants.LEADING_SIGN_CHARS)):
        return constants.CHAR_SPACE + line
    return line


@safe("chain_claims")
def chain_claims(tier1_digits=None):
    """Return {lookup name: {mapping: reason}} for every chain lookup with unreachable mappings."""
    claims = {LOOKUP_FETCH.format(operand_index): fetch_claims(operand_index, tier1_digits)
              for operand_index in range(1, CHAIN_OPERANDS + 1)}
    if tier1_digits is not None:
        claims.update({LOOKUP_FETCH_LONG.format(operand_index): fetch_long_claims(operand_index)
                       for operand_index in range(1, CHAIN_OPERANDS + 1)})
    claims[constants.LOOKUP_NORMALIZE] = normalize_claims(tier1_digits)
    claims[constants.LOOKUP_LOCAL] = local_claims()
    return claims
