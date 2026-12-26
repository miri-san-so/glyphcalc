"""Coverage model of the multi-digit division grid (v3 item 2.1, research/v3-div-v2.md; built with --div-digits K).

test_coverage.py uses this module only for a build whose display map names K > 1; a default build gets exactly
main's lines and claims.

The grid model (GridModel) recomputes, cell by cell, what the grid's passes write, from the arithmetic of
research/v3-div-v2.md §1.2 and §1.5 (non-restoring long division with trial rows 8B, +-4B, +-2B, +-B and a
correction row over K+2 ten's-complement digits; then the comparison passes over the final rows), not from
the font generator's rules (only its glyph naming functions are shared):

  * one phase is a function of (B, the K+2-digit remainder window it reads, its dividend digit, whether its
    correction row is the final row). The windows a dividend prefix can leave are found by a breadth-first
    search from the window 0 (the first phase reads 0), for every B of K digits, B = 0 included (the grid
    runs there too; '=' shows E). So the model visits every phase input there is;
  * the F fraction phases (dividend 0) follow slot 1's final row; EQ0..EQF, DECIDE and STATUS are simulated
    on the comparison view of slot 1 and the fraction phases for every slot-1 result the search reaches;
  * QREAD, COPY and the ss02 remainder rods (ZEROS) follow from the same search;
  * v3.3 shared grid (grid_flags): every B < 100 also runs typed with 2 digits, on the kd2 slots, with each row's
    top cell a dummy (kd2x, kd2xF) that CASCADE sets from c_K's sign; with the null pre-pass the slots past A
    become null in KDIV_NULLS, and KDIV_COPY's fallback is claimed as its ABORT-ONLY fail-closed net.

Every mapping the model writes gets one witness line (the dividend prefix of the search, the digit, and a
trailing digit for a phase that is not the last), so grid_lines drives each of them; every defined mapping of
a modelled lookup that the model never writes is claimed unreachable (div_claims). test_coverage then checks
both directions against the font: model mappings must be observed, claimed ones never. CONFIRM, PAD, SEAL and
REVEAL get short claim families with their reasons.
"""

import functools
import os
import sys
from collections import deque

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402,F401  (puts src/ on the path)
import testpool  # noqa: E402
import constants  # noqa: E402
import div_grid  # noqa: E402
import glyph_inventory as inventory  # noqa: E402

SUITE_GRID = "grid"
DIVISION_SIGN = "/"
EQUAL_SIGN = "="
RADIX = constants.RADIX
DIGITS = range(RADIX)
SUB = constants.KDIV_OP_SUB
ADD = constants.KDIV_OP_ADD
IDLE = constants.KDIV_OP_IDLE
OPERATION_SIGN = {SUB: -1, ADD: 1, IDLE: 0}
FRACTION_DIGITS = constants.KDIV_FRACTION_DIGITS
HEAD_NAME_SEPARATOR = "_"
# A typed A that CONFIRM refuses for division (a decimal, D52), so every B tag reverts to its digit.
REVERT_LEFT = "1.5"
SLOT_DIVISOR = "37"
# v3.3 shared grid: a typed 2-digit B (SLOT_DIVISOR) runs on the kd2 slots, so the kd slots need a typed 3-digit B.
SLOT_DIVISOR_FULL = "137"
TRAILING_DIGIT = "0"
LEFT_DIGIT_PATTERN = "31415926535897932384"
REPEATED_DIVISOR_DIGIT = "7"
# model_mappings: worker count (set_model_jobs), cache per argument tuple.
MODEL_JOBS = 1
MODEL_CACHE = {}
WINDOW_EXTRA_COLUMNS = 2

GRID_LOOKUPS_MODELLED = (constants.LOOKUP_KDIV_COPY, constants.LOOKUP_KDIV_CASCADE, constants.LOOKUP_KDIV_QREAD,
                         constants.LOOKUP_KDIV_DECIDE, constants.LOOKUP_KDIV_STATUS) + \
    tuple(f"{constants.LOOKUP_KDIV_EQ_PREFIX}{shift}" for shift in range(FRACTION_DIGITS + 1))

WHY_MODEL = ("the grid model of coverage_div.py (every B of K digits, every remainder window a dividend prefix "
             "reaches, every dividend digit, both phase kinds, the F fraction phases and the comparison passes "
             "after every slot-1 result) never writes it")
WHY_REMAINDER_RODS = ("the ss02 remainder rods of every reachable slot-1 remainder (coverage_div.py) never take it: "
                      "flag z only on a 0 with zeros to its right, a blank only after a zero remainder, hNull only "
                      "for leading zeros after 'r'")
WHY_POSITION_ONE_FIRST = "a B of 2..K digits never starts at position 1 (TAG tags only 2..K digits)"
WHY_POSITION_K_INNER = "position K is always B's first digit (TAG tags at most K digits), never a later one"
WHY_ZERO_FIRST = "a first B digit 0 becomes kdFz (CONFIRM's zero rule comes first), never kdF0"
WHY_CUT_LAST = "the cut marker is always the last result glyph (SEAL's END, shown at once), never sealed"
WHY_NULL_NOT_LAST = "hNull is a leading remainder zero after 'r': a nonzero remainder digit always follows it"
WHY_CUT_NEVER_SEALED = "hCut is never sealed (see SEAL), so hsCut never occurs"
WHY_GRID_REHIDE = ("re-hide of a grid result glyph (D50): needs SEAL stopped inside an expression, which only an ops "
                   "abort does; this corpus never aborts (ABORT-ONLY, tests/test_abort_engines.py)")
# v3.3 (copy_null prepass, research/speed-copy.md section 3): KDIV_NULLS nulls every slot past A before KDIV_COPY
# runs, so KDIV_COPY's padding fallback is the fail-closed net, claimed like D50's re-hide and D-log's ABORT-ONLY.
WHY_COPY_NULL_NET = ("fail-closed net (speed-copy): KDIV_NULLS already wrote kdnull into every slot past A, so "
                     "KDIV_COPY only meets a raw slot there after a budget cut inside KDIV_NULLS, a nested call "
                     "refused on HarfBuzz <= 11 or an engine that skips the pass; this corpus never aborts "
                     "(ABORT-ONLY, not impossible: tests/test_abort_engines.py)")
WHY_NULL_SLOT_ONE = ("slot 1 reads A's last digit and every division has |A| >= 1, so KDIV_NULLS's ignore rule "
                     "always keeps it: slot 1 is never null (structurally unreachable)")


class PhaseResult:
    """What one phase writes: CASCADE mappings, the last row, head 4, the window it leaves, its quotient digit."""

    def __init__(self, mappings, last_row, head4, window_out, quotient):
        """Store a phase result.

        Args:
            mappings: list of (input glyph, output glyph) that CASCADE writes in this phase.
            last_row: output glyph names of the correction (or final) row, column 0 .. K+1.
            head4: head-4 glyph name.
            window_out: the remainder window this phase leaves (int, K+2 digits).
            quotient: partial - sign of head 4 (not reduced).
        """
        try:
            self.mappings = mappings
            self.last_row = last_row
            self.head4 = head4
            self.window_out = window_out
            self.quotient = quotient
        except Exception as error:
            raise RuntimeError(f"PhaseResult init failed: {error}") from error


class GridModel:
    """Cell-level model of the grid arithmetic for one (N, K); see the module docstring."""

    def __init__(self, max_digits, div_digits, div_trim=False):
        """Set up the model.

        Args:
            max_digits: N.
            div_digits: K.
            div_trim: the v3.1 grid trims: row 1's c_0 is the glyph kdvzf{d}_{b} that carries the dividend digit d.
        """
        try:
            self.max_digits = int(max_digits)
            self.div_digits = div_digits
            self.div_trim = div_trim
            self.width = div_digits + 2
            self.window_cache = {}
            self.allowed = set(div_grid.op_carry_tags())
            self.allowed_final = set(div_grid.op_carry_tags(final_row=True))
        except Exception as error:
            raise RuntimeError(f"GridModel init failed: {error}") from error

    def window_digits(self, window):
        """Return the K+2 digits of a window, column 0 first.

        Args:
            window: int.
        """
        try:
            return [(window // RADIX ** column) % RADIX for column in range(self.width)]
        except Exception as error:
            raise RuntimeError(f"window_digits({window}) failed: {error}") from error

    def apply_row(self, kind, previous, divisor_digits, operation, final_row):
        """Return (cell mappings, digits) of one row: x + op * weight * b with a signed carry, column 0 first.

        Args:
            kind: row kind ("1".."5", "F").
            previous: the x digits of the row, column 0 first.
            divisor_digits: b per column (0 for the two top columns).
            operation: SUB, ADD or IDLE.
            final_row: True for the final row (kdvF family, final tags).
        """
        try:
            allowed = self.allowed_final if final_row else self.allowed
            carry_in = 0
            mappings, digits = [], []
            for column in range(self.width):
                total = (previous[column] + OPERATION_SIGN[operation] * constants.KDIV_ROW_WEIGHT[kind]
                         * divisor_digits[column] + carry_in)
                digit = total % RADIX
                carry_out = (total - digit) // RADIX
                if (operation, carry_out) not in allowed:
                    raise ValueError(f"carry {carry_out} of {operation} outside the grid's tags (row {kind})")
                name = div_grid.out_glyph(digit, operation, carry_out, final_row=final_row)
                if self.div_trim and column == 0 and kind == constants.KDIV_ROW_TRIAL_KINDS[0]:
                    # v3.1 trims: row 1's c_0 carries the dividend digit itself (previous[0]).
                    source = div_grid.c0_filled(previous[0], divisor_digits[column])
                else:
                    source = div_grid.cell_name(constants.KDIV_PREFIX_FILLED, kind, divisor_digits[column])
                mappings.append((source, name))
                digits.append(digit)
                carry_in = carry_out
            return mappings, digits
        except Exception as error:
            raise RuntimeError(f"apply_row({kind}) failed: {error}") from error

    def phase(self, divisor, window, digit, final):
        """Return the PhaseResult of one phase.

        Args:
            divisor: B value.
            window: the remainder window the phase reads (0 for the first phase).
            digit: the phase's dividend digit.
            final: True if its correction row is the final row (slot 1, fraction phases).
        """
        try:
            divisor_digits = [(divisor // RADIX ** column) % RADIX if column < self.div_digits else 0
                              for column in range(self.width)]
            row = [digit] + self.window_digits(window)[:self.width - 1]
            mappings = []
            partial, sign = 0, 0
            for index, kind in enumerate(constants.KDIV_ROW_TRIAL_KINDS):
                operation = SUB if index == 0 or not sign else ADD
                row_mappings, row = self.apply_row(kind, row, divisor_digits, operation, False)
                mappings += row_mappings
                weight = constants.KDIV_TRIAL_WEIGHTS[index]
                partial = weight if index == 0 else (partial - weight if sign else partial + weight)
                sign = 1 if row[-1] >= constants.KDIV_NEGATIVE_TOP_DIGIT else 0
                head_kind = constants.KDIV_HEAD_KINDS[index]
                mappings.append((div_grid.head_blank(head_kind), div_grid.head_glyph(head_kind, partial, sign)))
            last_kind = constants.KDIV_ROW_FINAL if final else constants.KDIV_ROW_CORRECTION
            row_mappings, last_digits = self.apply_row(last_kind, row, divisor_digits, ADD if sign else IDLE, final)
            mappings += row_mappings
            window_out = sum(value * RADIX ** column for column, value in enumerate(last_digits))
            head4 = div_grid.head_glyph(constants.KDIV_HEAD_KINDS[-1], partial, sign)
            return PhaseResult(mappings, [output for _glyph, output in row_mappings], head4, window_out,
                               partial - sign)
        except Exception as error:
            raise RuntimeError(f"phase({divisor}, {window}, {digit}, {final}) failed: {error}") from error

    def next_window(self, divisor, window, digit):
        """Return the window a phase leaves (cached; the last row's kind does not change it).

        Args:
            divisor: B value.
            window: the window the phase reads.
            digit: its dividend digit.
        """
        try:
            key = (divisor, window, digit)
            if key not in self.window_cache:
                self.window_cache[key] = self.phase(divisor, window, digit, False).window_out
            return self.window_cache[key]
        except Exception as error:
            raise RuntimeError(f"next_window({divisor}, {window}, {digit}) failed: {error}") from error

    def reach(self, divisor):
        """Return {window: shortest dividend prefix that leaves it} for one B (breadth-first from window 0).

        Args:
            divisor: B value.
        """
        try:
            paths = {0: ""}
            queue = deque([0])
            while queue:
                window = queue.popleft()
                if len(paths[window]) >= self.max_digits - 1:
                    continue
                for digit in DIGITS:
                    window_out = self.next_window(divisor, window, digit)
                    if window_out not in paths:
                        paths[window_out] = paths[window] + str(digit)
                        queue.append(window_out)
            return paths
        except Exception as error:
            raise RuntimeError(f"reach({divisor}) failed: {error}") from error


class ComparisonPhase:
    """One phase in the comparison view: its cells (column 0 .. K+1), each [digit, glyph], and head 4."""

    def __init__(self, last_row, head4):
        """Store the phase.

        Args:
            last_row: final-row output glyph names, column 0 first.
            head4: head-4 glyph name.
        """
        try:
            prefix_length = len(constants.KDIV_PREFIX_FINAL_OUT)
            self.cells = [[int(name[prefix_length]), name] for name in last_row]
            self.head4 = head4
        except Exception as error:
            raise RuntimeError(f"ComparisonPhase init failed: {error}") from error


def simulate_equal_passes(phases, div_digits, record):
    """Run EQ0..EQF on slot 1 (phase 0) and the fraction phases, recording mappings.

    Each pass runs right to left (phase 0 first, a phase's column 0 first); a cell's right neighbour and its
    partner phase j - p are already rewritten. A phase j < p has no phase p to its right (slot 2's holder, a
    null slot or B is there), so EQp never matches it.

    Args:
        phases: list of ComparisonPhase, phase 0 first.
        div_digits: K.
        record: callable(lookup name, input glyph, output glyph).
    """
    try:
        for shift in range(FRACTION_DIGITS + 1):
            lookup = f"{constants.LOOKUP_KDIV_EQ_PREFIX}{shift}"
            for index, phase in enumerate(phases):
                equal_flags = []
                for column in range(div_digits):
                    digit, glyph = phase.cells[column]
                    neighbour_equal = column == 0 or equal_flags[column - 1] == 1
                    if shift == 0:
                        match = digit == 0 and neighbour_equal
                    else:
                        partner_index = index - shift
                        match = (partner_index >= 0 and neighbour_equal
                                 and phases[partner_index].cells[column][0] == digit)
                    output = div_grid.remainder_cell(digit, 1 if match else 0)
                    equal_flags.append(1 if match else 0)
                    record(lookup, glyph, output)
                    phase.cells[column] = [digit, output]
                summary_digit, summary_glyph = phase.cells[div_digits]
                all_equal = equal_flags[-1] == 1
                if shift == 0:
                    output = div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO if all_equal
                                                    else constants.KDIV_SUMMARY_NONE)
                else:
                    output = div_grid.summary_glyph(str(shift)) if all_equal else summary_glyph
                record(lookup, summary_glyph, output)
                phase.cells[div_digits] = [summary_digit, output]
    except Exception as error:
        raise RuntimeError(f"simulate_equal_passes failed: {error}") from error


def simulate_decide(phases, div_digits, record):
    """Run DECIDE (right to left) and return the decision cell glyph of every phase (or its unchanged top cell).

    Args:
        phases: list of ComparisonPhase after the EQ passes, phase 0 first.
        div_digits: K.
        record: callable(lookup name, input glyph, output glyph).
    """
    try:
        done = {div_grid.decision_glyph(state) for state in div_grid.decision_states()[1:]}
        top_inputs = {div_grid.out_glyph(0, operation, carry, final_row=True)
                      for operation, carry in div_grid.op_carry_tags(final_row=True)}
        summary_to_decision = {div_grid.summary_glyph(constants.KDIV_SUMMARY_NONE): constants.KDIV_DECISION_PRE,
                               div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO): constants.KDIV_DECISION_ZERO}
        for shift in range(1, FRACTION_DIGITS + 1):
            summary_to_decision[div_grid.summary_glyph(str(shift))] = div_grid.repeat_decision(shift)
        decisions = []
        for index, phase in enumerate(phases):
            top_digit, top_glyph = phase.cells[div_digits + 1]
            if top_glyph not in top_inputs:
                decisions.append(top_glyph)
                continue
            if index > 0 and decisions[index - 1] in done:
                output = div_grid.decision_glyph(constants.KDIV_DECISION_POST)
            else:
                output = div_grid.decision_glyph(summary_to_decision[phase.cells[div_digits][1]])
            record(constants.LOOKUP_KDIV_DECIDE, top_glyph, output)
            phase.cells[div_digits + 1] = [top_digit, output]
            decisions.append(output)
        return decisions
    except Exception as error:
        raise RuntimeError(f"simulate_decide failed: {error}") from error


def fraction_status(index, decisions):
    """Return the STATUS of fraction phase ``index`` (its right neighbour holds a decision), or None.

    Args:
        index: phase index (1..F).
        decisions: decision cell glyph per phase, from simulate_decide.
    """
    try:
        own = decisions[index]
        repeats = {div_grid.decision_glyph(div_grid.repeat_decision(shift)): shift
                   for shift in range(1, FRACTION_DIGITS + 1)}
        decision_glyphs = {div_grid.decision_glyph(state) for state in div_grid.decision_states()}
        if own == div_grid.decision_glyph(constants.KDIV_DECISION_POST):
            return constants.KDIV_STATUS_HIDDEN
        if own == div_grid.decision_glyph(constants.KDIV_DECISION_ZERO):
            return constants.KDIV_STATUS_PLAIN
        if own in repeats:
            return constants.KDIV_STATUS_BARRED
        if own != div_grid.decision_glyph(constants.KDIV_DECISION_PRE):
            return None
        last_index = len(decisions) - 1
        if index == last_index:
            return constants.KDIV_STATUS_CUT
        for distance in range(1, FRACTION_DIGITS):
            event_index = index + distance
            if event_index > last_index:
                break
            between = decisions[index + 1:event_index]
            if all(state in decision_glyphs for state in between) and repeats.get(decisions[event_index], 0) > distance:
                return constants.KDIV_STATUS_BARRED
        return constants.KDIV_STATUS_PLAIN
    except Exception as error:
        raise RuntimeError(f"fraction_status({index}) failed: {error}") from error


def simulate_status(phases, decisions, record):
    """Run STATUS: head 4 of a fraction phase gets its digit and status; slot 1's becomes the point holder.

    Args:
        phases: list of ComparisonPhase, phase 0 first.
        decisions: from simulate_decide.
        record: callable(lookup name, input glyph, output glyph).
    """
    try:
        decision_glyphs = {div_grid.decision_glyph(state) for state in div_grid.decision_states()}
        for index, phase in enumerate(phases):
            partial_text, sign_text = phase.head4.rsplit(HEAD_NAME_SEPARATOR, 2)[1:]
            value = div_grid.holder_value(int(partial_text), int(sign_text))
            status = None
            if index > 0 and decisions[index - 1] in decision_glyphs:
                status = fraction_status(index, decisions)
            if status is not None:
                record(constants.LOOKUP_KDIV_STATUS, phase.head4, div_grid.fraction_holder(value, status))
            elif decisions[index] == div_grid.decision_glyph(constants.KDIV_DECISION_ZERO):
                record(constants.LOOKUP_KDIV_STATUS, phase.head4, div_grid.point_holder(constants.KDIV_POINT_INTEGER))
            elif decisions[index] in decision_glyphs:
                record(constants.LOOKUP_KDIV_STATUS, phase.head4,
                       div_grid.point_holder(constants.KDIV_POINT_FRACTION))
    except Exception as error:
        raise RuntimeError(f"simulate_status failed: {error}") from error


def remainder_rod_mappings(window, div_digits):
    """Return the ZEROS mappings of the ss02 remainder rods for one slot-1 remainder window.

    Args:
        window: slot 1's final-row window (the remainder in columns 0 .. K-1).
        div_digits: K.
    """
    try:
        digits = [(window // RADIX ** column) % RADIX for column in range(div_digits)]
        rods = []
        for column in range(div_digits - 1, -1, -1):
            nonzero_at_or_right = any(digits[lower] for lower in range(column + 1))
            flag = constants.KDIV_FLAG_NONZERO if nonzero_at_or_right else constants.KDIV_FLAG_ZERO
            rods.append((digits[column], div_grid.remainder_digit(digits[column], flag)))
        first_nonzero = any(digits)
        previous = inventory.HIDDEN_REMAINDER if first_nonzero else inventory.GLYPH_BLANK
        mappings = []
        for value, glyph in rods:
            if previous in (inventory.HIDDEN_REMAINDER, constants.KDIV_HIDDEN_NULL) and value == 0:
                output = constants.KDIV_HIDDEN_NULL
            elif previous == inventory.GLYPH_BLANK:
                output = inventory.GLYPH_BLANK
            else:
                output = f"{inventory.HIDDEN_PREFIX}{value}"
            mappings.append((glyph, output))
            previous = output
        return mappings
    except Exception as error:
        raise RuntimeError(f"remainder_rod_mappings({window}) failed: {error}") from error


class ModelRecorder:
    """Collects model mappings per lookup, each with the first witness line that writes it."""

    def __init__(self):
        """Create empty collections."""
        try:
            self.reachable = {}
            self.witnesses = {}
            self.line = ""
        except Exception as error:
            raise RuntimeError(f"ModelRecorder init failed: {error}") from error

    def record(self, lookup, glyph, output):
        """File one mapping with the current witness line (an unchanged glyph is no mapping).

        Args:
            lookup: top-level lookup name.
            glyph: input glyph name.
            output: output glyph name.
        """
        try:
            if glyph == output:
                return
            mapping = (glyph, (output,))
            self.reachable.setdefault(lookup, set()).add(mapping)
            self.witnesses.setdefault((lookup, mapping), self.line)
        except Exception as error:
            raise RuntimeError(f"record({lookup}) failed: {error}") from error


def division_line(left_text, divisor_text):
    """Return `A/B=` without a sentinel prefix.

    Args:
        left_text: A as typed.
        divisor_text: B as typed.
    """
    try:
        return f"{left_text}{DIVISION_SIGN}{divisor_text}{EQUAL_SIGN}"
    except Exception as error:
        raise RuntimeError(f"division_line failed: {error}") from error


def record_slots(recorder, max_digits, shared=False, null_pass=False):
    """Record COPY's mappings: slot t reads digit v (A = v and t - 1 more digits), slots past A become null.

    v3.3: in the shared grid a typed 2-digit B gets the kd2 slots (kd2slot{t} -> kd2cp{v} / kd2cpL{v}) and a typed
    3-digit B the kd slots; with the null pre-pass the slots past A become null in KDIV_NULLS, not in KDIV_COPY.

    Args:
        recorder: ModelRecorder.
        max_digits: N.
        shared: the shared grid (grid_flags).
        null_pass: KDIV_NULLS runs before KDIV_COPY (grid_flags).
    """
    try:
        slot_kinds = [(False, SLOT_DIVISOR_FULL if shared else SLOT_DIVISOR)]
        if shared:
            slot_kinds.append((True, SLOT_DIVISOR))
        null_lookup = constants.LOOKUP_KDIV_NULLS if null_pass else constants.LOOKUP_KDIV_COPY
        for slot_index in range(1, max_digits + 1):
            copied = constants.KDIV_PREFIX_COPIED_LAST if slot_index == 1 else constants.KDIV_PREFIX_COPIED
            for small, divisor_text in slot_kinds:
                slot_glyph = div_grid.slot(slot_index)
                slot_glyph = div_grid.small_name(slot_glyph) if small else slot_glyph
                for value in DIGITS:
                    copied_glyph = f"{copied}{value}"
                    copied_glyph = div_grid.small_name(copied_glyph) if small else copied_glyph
                    recorder.line = division_line(str(value) + LEFT_DIGIT_PATTERN[:slot_index - 1], divisor_text)
                    recorder.record(constants.LOOKUP_KDIV_COPY, slot_glyph, copied_glyph)
                if slot_index > 1:
                    recorder.line = division_line(LEFT_DIGIT_PATTERN[:slot_index - 1], divisor_text)
                    recorder.record(null_lookup, slot_glyph, constants.KDIV_GLYPH_NULL)
            if slot_index > 1:
                recorder.record(constants.LOOKUP_KDIV_QREAD, div_grid.quotient_rod(slot_index),
                                div_grid.quotient_digit(0))
    except Exception as error:
        raise RuntimeError(f"record_slots failed: {error}") from error


def record_slot_one(recorder, model, divisor, divisor_text, prefix_digits, digit, result, seen):
    """Record what follows a slot-1 phase: QREAD of its digit at every position, the fraction phases and the
    comparison passes (once per distinct slot-1 result), and the ss02 remainder rods.

    Args:
        recorder: ModelRecorder (its line is the slot-1 witness).
        model: GridModel.
        divisor: B value.
        divisor_text: B as typed.
        prefix_digits: the dividend prefix before slot 1.
        digit: slot 1's dividend digit.
        result: slot 1's PhaseResult.
        seen: set of slot-1 signatures already simulated.
    """
    try:
        slot_line = recorder.line
        if 0 <= result.quotient < RADIX:
            for position in range(1, model.max_digits - len(prefix_digits) + 1):
                recorder.line = division_line(f"{prefix_digits}{digit}{TRAILING_DIGIT * (position - 1)}",
                                              divisor_text)
                recorder.record(constants.LOOKUP_KDIV_QREAD, div_grid.quotient_rod(position),
                                div_grid.quotient_digit(result.quotient))
        recorder.line = slot_line
        signature = (divisor, tuple(result.last_row), result.head4)
        if signature in seen:
            return
        seen.add(signature)
        phases = [ComparisonPhase(result.last_row, result.head4)]
        window = result.window_out
        for _phase in range(FRACTION_DIGITS):
            fraction = model.phase(divisor, window, 0, True)
            for glyph, output in fraction.mappings:
                recorder.record(constants.LOOKUP_KDIV_CASCADE, glyph, output)
            phases.append(ComparisonPhase(fraction.last_row, fraction.head4))
            window = fraction.window_out
        simulate_equal_passes(phases, model.div_digits, recorder.record)
        decisions = simulate_decide(phases, model.div_digits, recorder.record)
        simulate_status(phases, decisions, recorder.record)
        if divisor:
            for glyph, output in remainder_rod_mappings(result.window_out, model.div_digits):
                recorder.record(constants.LOOKUP_ZEROS, glyph, output)
    except Exception as error:
        raise RuntimeError(f"record_slot_one({divisor}) failed: {error}") from error


@functools.lru_cache(maxsize=4)
def grid_flags(max_digits):
    """Return (shared, null_pass) of a division build from its display map (testlib.load_display_map).

    shared: the v3.3 shared grid (`--div-grid shared`, K = 3 with the trims): a typed 2-digit B runs the K = 3
    lookups on kd2 slots with a dummy top cell. null_pass: KDIV_NULLS runs before KDIV_COPY (`--copy-null prepass`).

    Args:
        max_digits: testlib.OperandWidths of the font.
    """
    try:
        shared = (getattr(max_digits, "div_grid", constants.DIV_GRID_UNIFORM) == constants.DIV_GRID_SHARED
                  and getattr(max_digits, "div_trim", False)
                  and getattr(max_digits, "divisor", 1) == constants.KDIV_SMALL_DIGITS + 1)
        return shared, bool(getattr(max_digits, "null_pass", False))
    except Exception as error:
        raise RuntimeError(f"grid_flags failed: {error}") from error


@functools.lru_cache(maxsize=None)
def negative_cells():
    """Return the cell outputs of CASCADE's @KDIV_NEG class: every non-final out glyph with a digit >= 5."""
    try:
        return frozenset(div_grid.out_glyph(digit, operation, carry) for digit in DIGITS
                         if digit >= constants.KDIV_NEGATIVE_TOP_DIGIT
                         for operation, carry in div_grid.op_carry_tags())
    except Exception as error:
        raise RuntimeError(f"negative_cells failed: {error}") from error


def shared_dummy_mappings(mappings, width, final):
    """Return the dummy mappings of a typed 2-digit B's phase in the shared grid (v3.3, div_grid.shared_phase_block).

    The block is the K = 3 block of the same B (b_2 = 0) with every row's top cell c_{K+1} a dummy: kd2x in a row
    that is not final, set from c_K's sign (its right neighbour: @KDIV_NEG -> 9, else 0, idle, no carry), and kd2xF
    in a final row, set to the final zero (r < B < 100). So the model reads c_K from the phase's K = 3 rows.

    Args:
        mappings: PhaseResult.mappings of the K = 3 phase (trial rows of width cells and a head, then the last row).
        width: cells per row (K + 2).
        final: True if the last row is the final row.
    """
    try:
        trial_rows = len(constants.KDIV_ROW_TRIAL_KINDS)
        if len(mappings) != (trial_rows + 1) * width + trial_rows:
            raise ValueError(f"{len(mappings)} phase mappings, not {(trial_rows + 1) * width + trial_rows}")
        dummies = []
        for row_index in range(trial_rows + 1):
            row_start = row_index * (width + 1)
            if final and row_index == trial_rows:
                dummies.append((constants.KDIV_GLYPH_DUMMY_FINAL,
                                div_grid.out_glyph(0, IDLE, 0, final_row=True)))
                continue
            below_top = mappings[row_start + width - 2][1]
            top_digit = RADIX - 1 if below_top in negative_cells() else 0
            dummies.append((constants.KDIV_GLYPH_DUMMY, div_grid.out_glyph(top_digit, IDLE, 0)))
        return dummies
    except Exception as error:
        raise RuntimeError(f"shared_dummy_mappings failed: {error}") from error


def record_divisor(model, recorder, divisor, shared, small_limit, seen):
    """Record every mapping the model writes for ONE divisor B (all its windows, digits and phase kinds).

    Divisors are independent: the slot-1 signature (``seen``) includes the divisor, so a worker may run any
    subset of divisors and the merged result is the sequential one.

    Args:
        model: GridModel.
        recorder: ModelRecorder.
        divisor: B value.
        shared: the v3.3 shared grid (grid_flags).
        small_limit: B below this also runs typed with 2 digits (0 without the shared grid).
        seen: set of slot-1 signatures already simulated.
    """
    try:
        div_digits = model.div_digits
        max_digits = model.max_digits
        divisor_text = f"{divisor:0{div_digits}d}"
        for window, prefix_digits in model.reach(divisor).items():
            for digit in DIGITS:
                for final in (False, True):
                    if len(prefix_digits) + (1 if final else 2) > max_digits:
                        continue
                    result = model.phase(divisor, window, digit, final)
                    recorder.line = division_line(prefix_digits + str(digit) + ("" if final else TRAILING_DIGIT),
                                                  divisor_text)
                    for glyph, output in result.mappings:
                        recorder.record(constants.LOOKUP_KDIV_CASCADE, glyph, output)
                    if divisor < small_limit:
                        # v3.3 shared grid: the same B typed with 2 digits; only the dummies differ.
                        phase_line = recorder.line
                        small_text = f"{divisor:0{constants.KDIV_SMALL_DIGITS}d}"
                        recorder.line = division_line(
                            prefix_digits + str(digit) + ("" if final else TRAILING_DIGIT), small_text)
                        for glyph, output in shared_dummy_mappings(result.mappings, model.width, final):
                            recorder.record(constants.LOOKUP_KDIV_CASCADE, glyph, output)
                        recorder.line = phase_line
                    if final:
                        record_slot_one(recorder, model, divisor, divisor_text, prefix_digits, digit, result, seen)
    except Exception as error:
        raise RuntimeError(f"record_divisor({divisor}) failed: {error}") from error


def record_divisor_chunk(task):
    """Worker of model_mappings: record the slots (first chunk only) and a run of divisors; return the recorder state.

    Args:
        task: (max_digits, div_digits, div_trim, shared, null_pass, divisors, with_slots).
    """
    try:
        max_digits, div_digits, div_trim, shared, null_pass, divisors, with_slots = task
        model = GridModel(max_digits, div_digits, div_trim)
        recorder = ModelRecorder()
        if with_slots:
            record_slots(recorder, max_digits, shared, null_pass)
        small_limit = RADIX ** constants.KDIV_SMALL_DIGITS if shared else 0
        seen = set()
        for divisor in divisors:
            record_divisor(model, recorder, divisor, shared, small_limit, seen)
        return recorder.reachable, recorder.witnesses
    except Exception as error:
        raise RuntimeError(f"record_divisor_chunk failed: {error}") from error


def divisor_weight(divisor, div_digits):
    """Return the relative cost of one divisor: its window count (B = 0 reaches every window, 10^(K+2) of them).

    Args:
        divisor: B value.
        div_digits: K.
    """
    try:
        return RADIX ** (div_digits + WINDOW_EXTRA_COLUMNS) if divisor == 0 else divisor
    except Exception as error:
        raise RuntimeError(f"divisor_weight({divisor}) failed: {error}") from error


def split_divisors(div_digits, jobs):
    """Cut 0..10^K-1 into contiguous runs of about equal cost (divisor_weight), ``jobs`` x CHUNKS_PER_WORKER at most.

    Args:
        div_digits: K.
        jobs: worker count.
    """
    try:
        divisors = list(range(RADIX ** div_digits))
        target_count = max(1, jobs * testpool.CHUNKS_PER_WORKER)
        target = sum(divisor_weight(divisor, div_digits) for divisor in divisors) / target_count
        chunks, current, current_weight = [], [], 0
        for divisor in divisors:
            current.append(divisor)
            current_weight += divisor_weight(divisor, div_digits)
            if current_weight >= target:
                chunks.append(current)
                current, current_weight = [], 0
        if current:
            chunks.append(current)
        return chunks
    except Exception as error:
        raise RuntimeError(f"split_divisors failed: {error}") from error


def set_model_jobs(jobs):
    """Set the worker count of model_mappings (default 1: in-process, as before).

    Args:
        jobs: worker count (test_coverage's --jobs).
    """
    try:
        global MODEL_JOBS
        MODEL_JOBS = max(1, int(jobs))
    except Exception as error:
        raise RuntimeError(f"set_model_jobs failed: {error}") from error


def model_mappings(max_digits, div_digits, div_trim=False, shared=False, null_pass=False):
    """Return ({lookup name: set of (input, (output,))}, {(lookup, mapping): witness line without prefix}).

    The result is cached per argument tuple (grid_lines and div_claims both ask for it, the model is the same;
    callers only read it) and, with MODEL_JOBS > 1, computed by that many workers over contiguous divisor runs
    that are merged in order: unions of sets, first witness wins, exactly the sequential result.

    Args:
        max_digits: N (int).
        div_digits: K.
        div_trim: the v3.1 grid trims (row 1's c_0 glyphs).
        shared: the v3.3 shared grid (grid_flags): every B < 100 also runs typed with 2 digits (kd2 slots, dummies).
        null_pass: KDIV_NULLS writes the null slots (grid_flags).
    """
    try:
        key = (int(max_digits), div_digits, div_trim, shared, null_pass)
        if key in MODEL_CACHE:
            return MODEL_CACHE[key]
        chunks = split_divisors(div_digits, MODEL_JOBS) if MODEL_JOBS > 1 else [list(range(RADIX ** div_digits))]
        tasks = [(int(max_digits), div_digits, div_trim, shared, null_pass, chunk, index == 0)
                 for index, chunk in enumerate(chunks)]
        reachable, witnesses = {}, {}
        for chunk_reachable, chunk_witnesses in testpool.map_ordered(record_divisor_chunk, tasks, MODEL_JOBS):
            for lookup, mappings in chunk_reachable.items():
                reachable.setdefault(lookup, set()).update(mappings)
            for witness_key, line in chunk_witnesses.items():
                witnesses.setdefault(witness_key, line)
        MODEL_CACHE[key] = (reachable, witnesses)
        return reachable, witnesses
    except Exception as error:
        raise RuntimeError(f"model_mappings(N={max_digits}, K={div_digits}) failed: {error}") from error


def structural_lines(max_digits, div_digits):
    """Return the lines that are not model witnesses: B tags that revert (and confirm) for every digit at
    every position, and one line per (len(A), len(B)) pair with |B| = 2..K.

    Args:
        max_digits: N.
        div_digits: K.
    """
    try:
        lines = []
        for width in range(constants.KDIV_MIN_DIVISOR_DIGITS, div_digits + 1):
            for value in DIGITS:
                lines.append(division_line(REVERT_LEFT, str(value) * width))
                lines.append(division_line(str(value), str(value) * width))
            divisor_text = REPEATED_DIVISOR_DIGIT * width
            for left_width in range(1, int(max_digits) + 1):
                lines.append(division_line(LEFT_DIGIT_PATTERN[:left_width], divisor_text))
        return lines
    except Exception as error:
        raise RuntimeError(f"structural_lines failed: {error}") from error


def grid_lines(max_digits, prefix):
    """Return the grid witness lines of a division build (empty for main's fonts).

    Args:
        max_digits: testlib.OperandWidths of the font (N, and K as .divisor).
        prefix: the style's sentinel prefix.
    """
    try:
        div_digits = getattr(max_digits, "divisor", 1)
        if div_digits < constants.KDIV_MIN_DIVISOR_DIGITS:
            return []
        _reachable, witnesses = model_mappings(int(max_digits), div_digits, getattr(max_digits, "div_trim", False),
                                               *grid_flags(max_digits))
        lines = sorted(set(witnesses.values())) + structural_lines(max_digits, div_digits)
        return [prefix + line for line in lines]
    except Exception as error:
        raise RuntimeError(f"grid_lines failed: {error}") from error


def confirm_pad_claims(div_digits):
    """Return the CONFIRM and PAD claims of B's position tags: position 1 never starts B, position K always
    does, and a first digit 0 is always kdFz.

    Args:
        div_digits: K.
    """
    try:
        confirm, pad = {}, {}
        for position in range(1, div_digits + 1):
            padding = (constants.KDIV_GLYPH_B_PAD,) * (div_digits - position)
            for value in DIGITS:
                tag = div_grid.b_tag(value, position)
                first = div_grid.b_first(value, position)
                if position == 1 or value == 0:
                    reason = WHY_POSITION_ONE_FIRST if position == 1 else WHY_ZERO_FIRST
                    confirm[(tag, (first,))] = reason
                    pad[(first, padding + (div_grid.b_confirmed(value),))] = reason
                if position == div_digits:
                    confirm[(tag, (div_grid.b_confirmed(value),))] = WHY_POSITION_K_INNER
            if position == 1:
                first_zero = div_grid.b_first_zero(position)
                confirm[(div_grid.b_tag(0, position), (first_zero,))] = WHY_POSITION_ONE_FIRST
                pad[(first_zero, padding + (constants.KDIV_GLYPH_B_ZERO_SO_FAR,))] = WHY_POSITION_ONE_FIRST
            if position == div_digits:
                confirm[(div_grid.b_tag(0, position), (constants.KDIV_GLYPH_B_ZERO_SO_FAR,))] = WHY_POSITION_K_INNER
        return {constants.LOOKUP_CONFIRM: confirm, constants.LOOKUP_PAD: pad}
    except Exception as error:
        raise RuntimeError(f"confirm_pad_claims({div_digits}) failed: {error}") from error


def seal_reveal_claims():
    """Return the SEAL and REVEAL claims of the grid's result glyphs (the cut marker, hNull, re-hides)."""
    try:
        hidden, sealed, _visible = div_grid.final_glyph_extras()
        seal = {
            (constants.KDIV_HIDDEN_CUT, (constants.KDIV_SEALED_CUT,)): WHY_CUT_LAST,
            (constants.KDIV_HIDDEN_NULL, (constants.KDIV_VISIBLE_NULL,)): WHY_NULL_NOT_LAST,
        }
        reveal = {(constants.KDIV_SEALED_CUT, (constants.KDIV_VISIBLE_CUT,)): WHY_CUT_NEVER_SEALED}
        for hidden_name, sealed_name in zip(hidden, sealed):
            reveal[(sealed_name, (hidden_name,))] = WHY_GRID_REHIDE
        return {constants.LOOKUP_SEAL: seal, constants.LOOKUP_REVEAL: reveal}
    except Exception as error:
        raise RuntimeError(f"seal_reveal_claims failed: {error}") from error


def div_claims(max_digits, div_digits, defined):
    """Return {lookup name: {(input glyph, output glyph tuple): reason}} for the grid's unreachable mappings.

    Modelled lookups (GRID_LOOKUPS_MODELLED, and ZEROS' remainder rods): every defined mapping the model never
    writes. A model mapping that the font does not define is an error in the model: it raises.

    Args:
        max_digits: N.
        div_digits: K.
        defined: {lookup name: set of defined (input, outputs)} from test_coverage.extract_program.
    """
    try:
        shared, null_pass = grid_flags(max_digits)
        reachable, _witnesses = model_mappings(int(max_digits), div_digits, getattr(max_digits, "div_trim", False),
                                               shared, null_pass)
        claims = {}
        for lookup in GRID_LOOKUPS_MODELLED:
            real = {mapping for mapping in defined.get(lookup, set()) if mapping[1] != (mapping[0],)}
            outside = sorted(reachable.get(lookup, set()) - real)
            if outside:
                raise ValueError(f"model writes {len(outside)} {lookup} mappings the font does not define: "
                                 f"{outside[:3]}")
            claims[lookup] = {mapping: WHY_MODEL for mapping in real - reachable.get(lookup, set())}
        if null_pass:
            # v3.3: KDIV_COPY's padding fallback (slot -> kdnull) is the speed-copy fail-closed net (ABORT-ONLY),
            # and KDIV_NULLS's slot-1 rules are structurally unreachable (slot 1 is never null).
            copy_claims = claims.get(constants.LOOKUP_KDIV_COPY, {})
            for mapping in copy_claims:
                if mapping[1] == (constants.KDIV_GLYPH_NULL,):
                    copy_claims[mapping] = WHY_COPY_NULL_NET
            slot_one = div_grid.slot(1)
            slot_one_names = {slot_one, div_grid.small_name(slot_one)}
            claims[constants.LOOKUP_KDIV_NULLS] = {
                mapping: WHY_NULL_SLOT_ONE for mapping in defined.get(constants.LOOKUP_KDIV_NULLS, set())
                if mapping[0] in slot_one_names and mapping[1] == (constants.KDIV_GLYPH_NULL,)}
        rod_glyphs = set(div_grid.remainder_digits())
        rods_defined = {mapping for mapping in defined.get(constants.LOOKUP_ZEROS, set()) if mapping[0] in rod_glyphs}
        rods_reachable = reachable.get(constants.LOOKUP_ZEROS, set())
        if rods_reachable - rods_defined:
            raise ValueError(f"model writes ZEROS rod mappings the font does not define: "
                             f"{sorted(rods_reachable - rods_defined)[:3]}")
        claims[constants.LOOKUP_ZEROS] = {mapping: WHY_REMAINDER_RODS for mapping in rods_defined - rods_reachable}
        for family in (confirm_pad_claims(div_digits), seal_reveal_claims()):
            for lookup, lookup_claims in family.items():
                claims.setdefault(lookup, {}).update(lookup_claims)
        return claims
    except Exception as error:
        raise RuntimeError(f"div_claims(K={div_digits}) failed: {error}") from error
