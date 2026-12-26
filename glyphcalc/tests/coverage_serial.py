"""Coverage model of the v4 serial long division (research/v4-div-serial.md, D68; built with --div-path serial).

test_coverage.py and coverage_unreachable.py use this module only for a build whose display map names
``div_path == serial`` (testlib.load_display_map); a grid build keeps coverage_div.py.

The serial machine (src/div_serial.py docstring) divides A by a typed divisor B of 2..20 digits on a register of
|B| + 1 cells. This model recomputes, from the arithmetic of long division and not from the font generator's rules
(only its glyph NAMING functions are shared), what every serial pass writes:

  * the register after the slide of place p holds V = 10 r + a (r < B the remainder so far, a the place's dividend
    digit: A right-aligned in 20 integer places, then 8 zero places; under ss02 8 zero places, then A);
  * the four trial subtractions 5B, 2B, 2B, B (the digit of each is its weight): the borrow into the cell of
    significance s is [V mod 10^s < wB mod 10^s]; a trial commits when V >= wB (the top cell does not borrow),
    which takes wB off V and adds the weight to the quotient slot; an uncommitted trial leaves its trial glyphs;
  * after place 20 + j (plain, 2..3-digit divisors) the remainder r is copied into the phase's holders; then
    v3.4's comparison logic on those nine snapshots (r_j = 0, r_j = r_{j-s}), the decisions and the statuses;
  * the remainder's leading zeros, the end glyph, SHOW's hidden final glyphs and DELM's deletion.

SimulatedLine writes, per top-level serial lookup, the (input glyph, output glyph) pairs that the passes write on
one line (both forms: plain and ss02 for the same text). Every serial token mapping tk_i -> tk_{i+1} is written by
exactly one pass (the token counts the gated passes already run), so the model also writes those.

Exact reachability of the register passes (SLIDE, RIPPLE, COMMIT): RowAutomaton / PlaceReach are a digit
transducer, least significant digit first, over (B's digits, V's digits) with the state (the quotient digit
q = V div B as the commit pattern of the four trials, the four borrow bits, B's previous digit). A guess of q is
checked at the top row (the borrow out of trial t must say V >= w_t B exactly when the pattern commits t), so every
accepted path is one real run, and the tuples it writes (cells, trial cells, applied cells, slide outputs) are
exactly the passes' mappings. The limit L of a place (V < 10^L: the place has read L digits of A) is enforced by
V's digits. The model is checked three ways: the transducer's set contains every mapping of the simulator over
1.2 million random lines, every mapping it writes is defined by the font, and every one of its mappings has a
witness line (serial_pairs raises when a witness line does not write its mapping).

Corpus (serial_pairs): fixed lines, random lines, the proper fractions of a two-digit divisor, then PACKED lines
(PathPacker walks the transducer of one place so that a line writes many still unobserved tuples of that place,
extend_dividend picks A's remaining digits for the other places, plain and ss02) and finally one witness line per
mapping left. The count is dominated by the small places: place p has p digits of V, so one line writes at most
p + 1 informative rows of its slide tuples (3 * 10^4 per place), which bounds place 2 alone at about 15,000 lines.

Claims (serial_claims): every defined mapping the model never writes, each with its family's proof (tokens,
RIPPLE t0 trial inputs, RIPPLE t2 repeats, queue and top-row slide families, the comparison logic's summaries and
flags, DECIDE, STATUS, SHOW, and DELM's glyphs that SHOW and the earlier passes already removed); the rest of the
register families get the transducer's proof. The test in test_coverage.py checks both directions (a claimed but
observed mapping, or an unclaimed but unobserved one, fails).
"""

import functools
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402,F401  (puts src/ on the path)
import constants  # noqa: E402
import div_grid  # noqa: E402
import div_serial  # noqa: E402
import glyph_inventory as inventory  # noqa: E402

SUITE_SERIAL = "serial"
CONFIRM_REVERT_LEFT = "1.5"   # a decimal dividend: the operator reverts (coverage_div.REVERT_LEFT)
CONFIRM_REVERT_DIGIT = "7"
CONFIRM_ZERO_LEFT = "5"
DIVISION_SIGN = "/"
EQUAL_SIGN = "="
RADIX = constants.RADIX
DIGITS = range(RADIX)
PLACES = constants.SERIAL_PLACES
INTEGER_PLACES = constants.SERIAL_INTEGER_PLACES
FRACTION_PLACES = constants.SERIAL_FRACTION_PLACES
WEIGHTS = constants.SERIAL_TRIAL_WEIGHTS
SNAPSHOT_WIDTHS = constants.SERIAL_SNAPSHOT_WIDTHS
GROUP_SIZE = constants.SERIAL_GROUP_SIZE
NULL_GLYPH = div_serial.NULL_OUTPUT
MODE_PLAIN = div_serial.MODE_PLAIN
MODE_REMAINDER = div_serial.MODE_REMAINDER
SERIAL_LOOKUPS = tuple(constants.serial_lookups())
PASS_INDEX = {name: index for index, name in enumerate(SERIAL_LOOKUPS)}
GATED_PASSES = len(SERIAL_LOOKUPS)
MAX_SLOT_DIGIT = RADIX - 1
EQ_COLUMNS = constants.SERIAL_SNAPSHOT_DIGITS
PHASES = FRACTION_PLACES + 1


@functools.lru_cache(maxsize=None)
def cell_glyph(own_b, right_b, value):
    """Return the register cell glyph (cached div_serial.cell).

    Args:
        own_b: b_i.
        right_b: b_{i-1}.
        value: the cell's digit.
    """
    try:
        return div_serial.cell(own_b, right_b, value)
    except Exception as error:
        raise RuntimeError(f"cell_glyph failed: {error}") from error


@functools.lru_cache(maxsize=None)
def trial_glyph(borrow, own_b, right_b, value):
    """Return the trial cell glyph (cached div_serial.trial).

    Args:
        borrow: borrow in.
        own_b: b_i.
        right_b: b_{i-1}.
        value: the cell's digit before the trial.
    """
    try:
        return div_serial.trial(borrow, own_b, right_b, value)
    except Exception as error:
        raise RuntimeError(f"trial_glyph failed: {error}") from error


@functools.lru_cache(maxsize=None)
def slot_glyph(digit, seen):
    """Return the quotient slot glyph (cached div_serial.slot_state).

    Args:
        digit: 0..9.
        seen: 0 or 1.
    """
    try:
        return div_serial.slot_state(digit, seen)
    except Exception as error:
        raise RuntimeError(f"slot_glyph failed: {error}") from error


@functools.lru_cache(maxsize=None)
def token_glyph(index):
    """Return the completion token glyph (cached div_serial.token).

    Args:
        index: the count of gated passes already run.
    """
    try:
        return div_serial.token(index)
    except Exception as error:
        raise RuntimeError(f"token_glyph failed: {error}") from error


@functools.lru_cache(maxsize=None)
def slide_name(place):
    """Return KS_SLIDE{place}.

    Args:
        place: 1..28.
    """
    try:
        return f"{constants.LOOKUP_SERIAL_SLIDE}{place}"
    except Exception as error:
        raise RuntimeError(f"slide_name failed: {error}") from error


@functools.lru_cache(maxsize=None)
def ripple_name(place, trial_index):
    """Return KS_RIPPLE{place}_{trial_index}.

    Args:
        place: 1..28.
        trial_index: 0..3.
    """
    try:
        return f"{constants.LOOKUP_SERIAL_RIPPLE}{place}_{trial_index}"
    except Exception as error:
        raise RuntimeError(f"ripple_name failed: {error}") from error


@functools.lru_cache(maxsize=None)
def commit_name(place, trial_index):
    """Return KS_COMMIT{place}_{trial_index}.

    Args:
        place: 1..28.
        trial_index: 0..3.
    """
    try:
        return f"{constants.LOOKUP_SERIAL_COMMIT}{place}_{trial_index}"
    except Exception as error:
        raise RuntimeError(f"commit_name failed: {error}") from error


@functools.lru_cache(maxsize=None)
def snap_name(phase):
    """Return KS_SNAP{phase}.

    Args:
        phase: 0..8.
    """
    try:
        return f"{constants.LOOKUP_SERIAL_SNAP}{phase}"
    except Exception as error:
        raise RuntimeError(f"snap_name failed: {error}") from error


@functools.lru_cache(maxsize=None)
def eq_name(shift):
    """Return KS_EQ{shift}.

    Args:
        shift: 0..8.
    """
    try:
        return f"{constants.LOOKUP_SERIAL_EQ}{shift}"
    except Exception as error:
        raise RuntimeError(f"eq_name failed: {error}") from error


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


def digits_big_endian(value, width):
    """Return the ``width`` decimal digits of a value, most significant first.

    Args:
        value: non-negative integer below 10 ** width.
        width: digit count.
    """
    try:
        return [int(character) for character in f"{value:0{width}d}"]
    except Exception as error:
        raise RuntimeError(f"digits_big_endian({value}, {width}) failed: {error}") from error


class Recorder:
    """Collects the (input glyph, output glyph) pairs per lookup, each with the first line that writes it."""

    def __init__(self, keep_witnesses=True):
        """Create empty collections.

        Args:
            keep_witnesses: remember the first line of every mapping.
        """
        try:
            self.reachable = {}
            self.witnesses = {}
            self.line = ""
            self.fresh = []
            self.keep_witnesses = keep_witnesses
        except Exception as error:
            raise RuntimeError(f"Recorder init failed: {error}") from error

    def record(self, lookup, glyph, output):
        """File one mapping (an unchanged glyph is no mapping).

        Args:
            lookup: top-level lookup name.
            glyph: input glyph name.
            output: output glyph name.
        """
        try:
            if glyph == output:
                return
            mapping = (glyph, () if output == NULL_GLYPH else (output,))
            known = self.reachable.setdefault(lookup, set())
            if mapping not in known:
                known.add(mapping)
                self.fresh.append((lookup, mapping))
                if self.keep_witnesses:
                    self.witnesses[(lookup, mapping)] = self.line
        except Exception as error:
            raise RuntimeError(f"record({lookup}) failed: {error}") from error

    def gate(self, lookup):
        """File the token mapping of a gated pass (the token equals the number of passes already run).

        Args:
            lookup: top-level serial lookup name.
        """
        try:
            index = PASS_INDEX[lookup]
            last = index == GATED_PASSES - 1
            self.record(lookup, token_glyph(index), NULL_GLYPH if last else token_glyph(index + 1))
        except Exception as error:
            raise RuntimeError(f"gate({lookup}) failed: {error}") from error


class SimulatedLine:
    """The serial machine on one line A / B, in one mode, written as arithmetic (see the module docstring)."""

    def __init__(self, left_text, divisor_text, remainder_form, recorder):
        """Set up one division.

        Args:
            left_text: A as typed (digits, 1..20).
            divisor_text: B as typed (2..20 digits, leading zeros count).
            remainder_form: ss02 (D55): the quotient is q r rem.
            recorder: Recorder.
        """
        try:
            self.recorder = recorder
            self.width = len(divisor_text)
            self.divisor = int(divisor_text)
            self.remainder_form = remainder_form
            self.labels = [0] + [int(character) for character in divisor_text]
            padded = left_text.zfill(INTEGER_PLACES)
            integer_digits = [int(character) for character in padded]
            zeros = [0] * FRACTION_PLACES
            self.dividend_digits = zeros + integer_digits if remainder_form else integer_digits + zeros
            self.quotient = []
            self.slot_seen = []
            self.remainders = []
            self.cells = []
            self.values = []
            self.mode = MODE_REMAINDER if remainder_form else MODE_PLAIN
        except Exception as error:
            raise RuntimeError(f"SimulatedLine init failed: {error}") from error

    def right_label(self, row):
        """Return the divisor digit of the cell right of ``row`` (0 below the bottom cell).

        Args:
            row: 0 (top) .. width (bottom).
        """
        try:
            return self.labels[row + 1] if row < self.width else 0
        except Exception as error:
            raise RuntimeError(f"right_label({row}) failed: {error}") from error

    def queue_glyph(self, place):
        """Return the plain form of the queue glyph of a place before any slide readies it.

        Args:
            place: 1..28.
        """
        try:
            digit = self.dividend_digits[place - 1]
            if self.remainder_form:
                zero_place = place <= FRACTION_PLACES
            else:
                zero_place = place > INTEGER_PLACES
            if zero_place:
                return constants.SERIAL_GLYPH_ZERO_SLOT
            return div_serial.loaded_a(digit) if digit else constants.SERIAL_GLYPH_SLOT
        except Exception as error:
            raise RuntimeError(f"queue_glyph({place}) failed: {error}") from error

    def run(self):
        """Simulate every pass in execution order."""
        try:
            self.run_loads()
            self.run_places()
            self.run_remainder()
            if self.mode == MODE_PLAIN and self.width <= constants.SERIAL_SHORT_DIVISOR_DIGITS:
                self.run_comparisons()
            else:
                self.run_idle_comparisons()
            self.run_show_and_delete()
        except Exception as error:
            raise RuntimeError(f"SimulatedLine.run failed: {error}") from error

    def run_loads(self):
        """KS_LOADB, KS_LOADA, KS_DELX, KS_NLOAD."""
        try:
            record = self.recorder.record
            raw = constants.SERIAL_GLYPH_RAW_CELL
            self.recorder.gate(constants.LOOKUP_SERIAL_LOADB)
            for value in set(self.labels):
                record(constants.LOOKUP_SERIAL_LOADB, raw, div_serial.loaded_b(value))
            self.recorder.gate(constants.LOOKUP_SERIAL_LOADA)
            integer_first = FRACTION_PLACES + 1 if self.remainder_form else 1
            for place in range(integer_first, integer_first + INTEGER_PLACES):
                digit = self.dividend_digits[place - 1]
                if digit:
                    plain_queue = constants.SERIAL_GLYPH_SLOT
                    loaded = div_serial.loaded_a(digit)
                    if place == 1:
                        record(constants.LOOKUP_SERIAL_LOADA, div_serial.ready(plain_queue),
                               div_serial.ready(loaded))
                    else:
                        record(constants.LOOKUP_SERIAL_LOADA, plain_queue, loaded)
            self.recorder.gate(constants.LOOKUP_SERIAL_DELX)
            if self.width < constants.SERIAL_MAX_DIVISOR_DIGITS:
                record(constants.LOOKUP_SERIAL_DELX, raw, NULL_GLYPH)
            self.recorder.gate(constants.LOOKUP_SERIAL_NLOAD)
            for value in set(self.labels):
                record(constants.LOOKUP_SERIAL_NLOAD, div_serial.loaded_b(value), cell_glyph(value, 0, 0))
        except Exception as error:
            raise RuntimeError(f"run_loads failed: {error}") from error

    def run_places(self):
        """The 28 places: slide, four trials (ripple, commit), and the snapshots after place 20 + j."""
        try:
            record = self.recorder.record
            width = self.width
            labels = self.labels
            cells = [cell_glyph(labels[row], 0, 0) for row in range(width + 1)]
            digits = [0] * (width + 1)
            remainder = 0
            seen = 0
            for place in range(1, PLACES + 1):
                slide = slide_name(place)
                self.recorder.gate(slide)
                dividend = self.dividend_digits[place - 1]
                record(slide, div_serial.ready(self.queue_glyph(place)), cell_glyph(labels[width], 0, dividend))
                if place < PLACES:
                    following = self.queue_glyph(place + 1)
                    record(slide, following, div_serial.ready(following))
                for row in range(1, width + 1):
                    record(slide, cells[row], cell_glyph(labels[row - 1], labels[row], digits[row]))
                record(slide, cells[0], slot_glyph(0, seen))
                value = 10 * remainder + dividend
                digits = digits_big_endian(value, width + 1)
                cells = [cell_glyph(labels[row], self.right_label(row), digits[row]) for row in range(width + 1)]
                quotient_digit = 0
                for trial_index, weight in enumerate(WEIGHTS):
                    multiple = weight * self.divisor
                    multiple_digits = digits_big_endian(multiple, width + 1)
                    borrows = [0] * (width + 1)
                    borrow = 0
                    for row in range(width, -1, -1):
                        borrows[row] = borrow
                        borrow = 1 if digits[row] < multiple_digits[row] + borrow else 0
                    trials = [trial_glyph(borrows[row], labels[row], self.right_label(row), digits[row])
                              for row in range(width + 1)]
                    ripple = ripple_name(place, trial_index)
                    self.recorder.gate(ripple)
                    for row in range(width + 1):
                        record(ripple, cells[row], trials[row])
                    commit = commit_name(place, trial_index)
                    self.recorder.gate(commit)
                    if value >= multiple:
                        record(commit, slot_glyph(quotient_digit, seen),
                               slot_glyph(min(quotient_digit + weight, MAX_SLOT_DIGIT), seen))
                        value -= multiple
                        digits = digits_big_endian(value, width + 1)
                        cells = [cell_glyph(labels[row], self.right_label(row), digits[row])
                                 for row in range(width + 1)]
                        for row in range(width + 1):
                            record(commit, trials[row], cells[row])
                        quotient_digit += weight
                    else:
                        cells = trials
                remainder = value
                self.quotient.append(quotient_digit)
                seen = 1 if (seen or quotient_digit) else 0
                self.slot_seen.append(seen)
                self.remainders.append(remainder)
                if place >= INTEGER_PLACES:
                    self.run_snapshot(place - INTEGER_PLACES, remainder)
            self.cells = cells
            self.values = digits
        except Exception as error:
            raise RuntimeError(f"run_places failed: {error}") from error

    def run_snapshot(self, phase, remainder):
        """KS_SNAP{phase}: the phase's holders copy the remainder digits (plain, 2..3-digit divisors).

        Args:
            phase: 0..8.
            remainder: the remainder after place 20 + phase.
        """
        try:
            lookup = snap_name(phase)
            self.recorder.gate(lookup)
            if self.mode == MODE_PLAIN and self.width in SNAPSHOT_WIDTHS:
                digits = digits_big_endian(remainder, self.width)
                for position in range(self.width):
                    self.recorder.record(lookup, div_serial.holder(self.width, phase, position),
                                         div_grid.remainder_cell(digits[self.width - 1 - position], 0))
        except Exception as error:
            raise RuntimeError(f"run_snapshot({phase}) failed: {error}") from error

    def run_remainder(self):
        """KS_LZ and KS_FIN: the remainder cells (leading zeros unseen) and the end glyph."""
        try:
            record = self.recorder.record
            self.recorder.gate(constants.LOOKUP_SERIAL_LZ)
            self.remainder_cells = []
            nonzero = False
            for row in range(self.width + 1):
                digit = self.values[row]
                nonzero = nonzero or digit != 0
                output = div_serial.rem_seen(digit) if nonzero else constants.SERIAL_GLYPH_REM_UNSEEN
                record(constants.LOOKUP_SERIAL_LZ, self.cells[row], output)
                self.remainder_cells.append(output)
            self.recorder.gate(constants.LOOKUP_SERIAL_FIN)
            zero = not nonzero
            if self.remainder_form:
                end = constants.SERIAL_GLYPH_END_REMAINDER
                final = constants.SERIAL_GLYPH_END_REMAINDER_ZERO if zero else constants.SERIAL_GLYPH_END_REMAINDER_NONZERO
            else:
                end = constants.SERIAL_GLYPH_END
                final = constants.SERIAL_GLYPH_END_ZERO if zero else constants.SERIAL_GLYPH_END_NONZERO
            record(constants.LOOKUP_SERIAL_FIN, end, final)
            self.end_glyph = final
            self.zero_remainder = zero
        except Exception as error:
            raise RuntimeError(f"run_remainder failed: {error}") from error

    def run_idle_comparisons(self):
        """KS_EQ0..8, KS_DECIDE, KS_STATUS on a line without phase groups: only the token moves."""
        try:
            for shift in range(PHASES):
                self.recorder.gate(eq_name(shift))
            self.recorder.gate(constants.LOOKUP_SERIAL_DECIDE)
            self.recorder.gate(constants.LOOKUP_SERIAL_STATUS)
            self.decisions = []
            self.statuses = []
            self.final_cells = []
        except Exception as error:
            raise RuntimeError(f"run_idle_comparisons failed: {error}") from error

    def run_comparisons(self):
        """v3.4's comparison logic on the nine snapshots: KS_EQ0..8, KS_DECIDE, KS_STATUS."""
        try:
            record = self.recorder.record
            snapshots = [self.remainders[INTEGER_PLACES - 1 + phase] for phase in range(PHASES)]
            columns = [digits_big_endian(snapshot, EQ_COLUMNS) for snapshot in snapshots]
            cells = [[div_grid.remainder_cell(column[index], 0) for index in range(EQ_COLUMNS)]
                     for column in columns]
            summaries = [constants.SERIAL_GLYPH_SUMMARY_BLANK] * PHASES
            for shift in range(PHASES):
                lookup = eq_name(shift)
                self.recorder.gate(lookup)
                for phase in range(PHASES):
                    flags = []
                    matches = phase >= shift
                    equal = True
                    for index in range(EQ_COLUMNS - 1, -1, -1):
                        target = 0 if shift == 0 else (columns[phase - shift][index] if matches else None)
                        equal = equal and matches and columns[phase][index] == target
                        flags.append(1 if equal else 0)
                    flags.reverse()
                    for index in range(EQ_COLUMNS):
                        output = div_grid.remainder_cell(columns[phase][index], flags[index])
                        record(lookup, cells[phase][index], output)
                        cells[phase][index] = output
                    top_equal = flags[0] == 1
                    if shift == 0:
                        state = constants.KDIV_SUMMARY_ZERO if top_equal else constants.KDIV_SUMMARY_NONE
                        output = div_grid.summary_glyph(state)
                    else:
                        output = div_grid.summary_glyph(str(shift)) if top_equal else summaries[phase]
                    record(lookup, summaries[phase], output)
                    summaries[phase] = output
            self.recorder.gate(constants.LOOKUP_SERIAL_DECIDE)
            decisions = []
            summary_decision = {div_grid.summary_glyph(constants.KDIV_SUMMARY_NONE): constants.KDIV_DECISION_PRE,
                                div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO): constants.KDIV_DECISION_ZERO}
            for shift in range(1, FRACTION_PLACES + 1):
                summary_decision[div_grid.summary_glyph(str(shift))] = div_grid.repeat_decision(shift)
            for phase in range(PHASES):
                own = summary_decision[summaries[phase]]
                after_event = phase > 0 and decisions[phase - 1] != constants.KDIV_DECISION_PRE
                state = constants.KDIV_DECISION_POST if after_event else own
                decisions.append(state)
                record(constants.LOOKUP_SERIAL_DECIDE, summaries[phase], div_grid.decision_glyph(state))
            self.decisions = decisions
            self.final_cells = [name for phase_cells in cells for name in phase_cells]
            self.recorder.gate(constants.LOOKUP_SERIAL_STATUS)
            statuses = [None]
            for phase in range(1, PHASES):
                status = self.fraction_status(phase, decisions)
                statuses.append(status)
                place = INTEGER_PLACES + phase
                digit = self.quotient[place - 1]
                record(constants.LOOKUP_SERIAL_STATUS, slot_glyph(digit, self.slot_seen_before(place)),
                       div_grid.fraction_holder(digit, status))
            self.statuses = statuses
        except Exception as error:
            raise RuntimeError(f"run_comparisons failed: {error}") from error

    def slot_seen_before(self, place):
        """Return the seen flag of a quotient slot: a nonzero quotient digit left of it.

        Args:
            place: 1..28.
        """
        try:
            return self.slot_seen[place - 2] if place > 1 else 0
        except Exception as error:
            raise RuntimeError(f"slot_seen_before({place}) failed: {error}") from error

    def fraction_status(self, phase, decisions):
        """Return the status of fraction digit ``phase`` (1..8) from the decisions (v3.4's display rules).

        Args:
            phase: 1..8.
            decisions: decision states of phases 0..8.
        """
        try:
            own = decisions[phase]
            if own == constants.KDIV_DECISION_POST:
                return constants.KDIV_STATUS_HIDDEN
            if own == constants.KDIV_DECISION_ZERO:
                return constants.KDIV_STATUS_PLAIN
            if own != constants.KDIV_DECISION_PRE:
                return constants.KDIV_STATUS_BARRED
            if phase == PHASES - 1:
                return constants.KDIV_STATUS_CUT
            for later in range(phase + 1, PHASES):
                for shift in range(later - phase + 1, FRACTION_PLACES + 1):
                    if decisions[later] == div_grid.repeat_decision(shift):
                        return constants.KDIV_STATUS_BARRED
            return constants.KDIV_STATUS_PLAIN
        except Exception as error:
            raise RuntimeError(f"fraction_status({phase}) failed: {error}") from error

    def final_digit(self, digit, status):
        """Return the final glyph of a fraction slot with a status.

        Args:
            digit: the quotient digit.
            status: a KDIV_STATUSES entry.
        """
        try:
            if status == constants.KDIV_STATUS_HIDDEN:
                return inventory.GLYPH_BLANK
            if status == constants.KDIV_STATUS_BARRED:
                return inventory.barred_glyph(inventory.HIDDEN_PREFIX, digit)
            return div_serial.hidden_digit(digit)
        except Exception as error:
            raise RuntimeError(f"final_digit failed: {error}") from error

    def run_show_and_delete(self):
        """KS_SHOW (every glyph becomes a hidden final glyph or a helper state) and KS_DELM (the machine goes)."""
        try:
            self.recorder.gate(constants.LOOKUP_SERIAL_SHOW)
            if self.remainder_form:
                leftovers, units_right = self.show_remainder_form()
            elif self.width <= constants.SERIAL_SHORT_DIVISOR_DIGITS:
                leftovers, units_right = self.show_short()
            else:
                leftovers, units_right = self.show_long()
            self.show_integer_slots(units_right)
            self.recorder.gate(constants.LOOKUP_SERIAL_DELM)
            fraction_names = {div_serial.fraction_digit(digit): digit for digit in DIGITS}
            for name in leftovers:
                if name in fraction_names:
                    self.recorder.record(constants.LOOKUP_SERIAL_DELM, name,
                                         div_serial.hidden_digit(fraction_names[name]))
                else:
                    self.recorder.record(constants.LOOKUP_SERIAL_DELM, name, NULL_GLYPH)
        except Exception as error:
            raise RuntimeError(f"run_show_and_delete failed: {error}") from error

    def show_remainder_form(self):
        """SHOW under ss02: the remainder cells (digits, hNull, blank) and 'r'; return (glyphs left for DELM, the
        glyph right of the units slot)."""
        try:
            record = self.recorder.record
            show = constants.LOOKUP_SERIAL_SHOW
            unseen = constants.SERIAL_GLYPH_REM_UNSEEN
            leftovers = [self.end_glyph]
            for name in self.remainder_cells:
                if name == unseen:
                    output = inventory.GLYPH_BLANK if self.zero_remainder else constants.KDIV_HIDDEN_NULL
                else:
                    output = div_serial.hidden_digit(int(name[len(constants.SERIAL_PREFIX_REM_SEEN):]))
                record(show, name, output)
            if self.zero_remainder:
                record(show, constants.SERIAL_GLYPH_R, constants.SERIAL_GLYPH_NO_R)
                leftovers.append(constants.SERIAL_GLYPH_NO_R)
                return leftovers, constants.SERIAL_GLYPH_NO_R
            record(show, constants.SERIAL_GLYPH_R, inventory.HIDDEN_REMAINDER)
            return leftovers, inventory.HIDDEN_REMAINDER
        except Exception as error:
            raise RuntimeError(f"show_remainder_form failed: {error}") from error

    def show_zero_remainder(self):
        """SHOW (plain): a zero remainder passes its knowledge left (ksrU -> ksrZ); return the remainder cells left."""
        try:
            leftovers = []
            for name in self.remainder_cells:
                if self.zero_remainder:
                    self.recorder.record(constants.LOOKUP_SERIAL_SHOW, name, constants.SERIAL_GLYPH_REM_ZERO)
                    leftovers.append(constants.SERIAL_GLYPH_REM_ZERO)
                else:
                    leftovers.append(name)
            return leftovers
        except Exception as error:
            raise RuntimeError(f"show_zero_remainder failed: {error}") from error

    def show_long(self):
        """SHOW, plain divisor of 4..20 digits: marker, fraction digits (trailing zeros of an exact decimal
        stripped) and point; return (glyphs left for DELM, the glyph right of the units slot)."""
        try:
            record = self.recorder.record
            show = constants.LOOKUP_SERIAL_SHOW
            leftovers = self.show_zero_remainder() + [self.end_glyph]
            marker = constants.SERIAL_GLYPH_EXACT if self.zero_remainder else constants.KDIV_HIDDEN_CUT
            record(show, constants.SERIAL_GLYPH_MARKER, marker)
            if self.zero_remainder:
                leftovers.append(marker)
            following = marker
            for place in range(PLACES, INTEGER_PLACES, -1):
                digit = self.quotient[place - 1]
                stripped = digit == 0 and following in (constants.SERIAL_GLYPH_EXACT, constants.SERIAL_GLYPH_STRIPPED)
                output = constants.SERIAL_GLYPH_STRIPPED if stripped else div_serial.fraction_digit(digit)
                record(show, slot_glyph(digit, self.slot_seen_before(place)), output)
                leftovers.append(output)
                following = output
            if following == constants.SERIAL_GLYPH_STRIPPED:
                point = constants.SERIAL_GLYPH_NO_POINT
                leftovers.append(point)
            else:
                point = inventory.HIDDEN_POINT
            record(show, constants.SERIAL_GLYPH_POINT, point)
            return leftovers, point
        except Exception as error:
            raise RuntimeError(f"show_long failed: {error}") from error

    def show_short(self):
        """SHOW, plain divisor of 2..3 digits: the point from phase 0's decision, the fraction slots from their
        status, the marker from phase 8; return (glyphs left for DELM, the glyph right of the units slot)."""
        try:
            record = self.recorder.record
            show = constants.LOOKUP_SERIAL_SHOW
            leftovers = self.show_zero_remainder() + [self.end_glyph] + list(self.final_cells)
            first_decision = div_grid.decision_glyph(self.decisions[0])
            if self.decisions[0] == constants.KDIV_DECISION_ZERO:
                point = constants.SERIAL_GLYPH_NO_POINT
                leftovers.append(point)
            else:
                point = inventory.HIDDEN_POINT
            record(show, first_decision, point)
            for phase in range(1, PHASES):
                digit = self.quotient[INTEGER_PLACES + phase - 1]
                status = self.statuses[phase]
                record(show, div_grid.fraction_holder(digit, status), self.final_digit(digit, status))
                decision_name = div_grid.decision_glyph(self.decisions[phase])
                if phase == PHASES - 1 and status == constants.KDIV_STATUS_CUT:
                    record(show, decision_name, constants.KDIV_HIDDEN_CUT)
                else:
                    leftovers.append(decision_name)
            return leftovers, point
        except Exception as error:
            raise RuntimeError(f"show_short failed: {error}") from error

    def show_integer_slots(self, units_right):
        """SHOW: the integer slots become hidden digits; an unseen zero is a blank, except the units slot.

        Args:
            units_right: the glyph right of the units slot (point, blank point, 'r' or blank 'r').
        """
        try:
            last = PLACES if self.remainder_form else INTEGER_PLACES
            for place in range(1, last + 1):
                digit = self.quotient[place - 1]
                seen = self.slot_seen_before(place)
                if digit == 0 and seen == 0:
                    output = div_serial.hidden_digit(0) if place == last else inventory.GLYPH_BLANK
                else:
                    output = div_serial.hidden_digit(digit)
                self.recorder.record(constants.LOOKUP_SERIAL_SHOW, slot_glyph(digit, seen), output)
        except Exception as error:
            raise RuntimeError(f"show_integer_slots failed: {error}") from error


def simulate_line(left_text, divisor_text, recorder):
    """Write the mappings of one line (plain and ss02) into a Recorder; a zero divisor has no machine (E).

    Args:
        left_text: A as typed (1..20 digits).
        divisor_text: B as typed (2..20 digits).
        recorder: Recorder.
    """
    try:
        if int(divisor_text) == 0:
            return
        for remainder_form in (False, True):
            SimulatedLine(left_text, divisor_text, remainder_form, recorder).run()
    except Exception as error:
        raise RuntimeError(f"simulate_line({left_text}, {divisor_text}) failed: {error}") from error


# ---------------------------------------------------------------------------
# The exact reachable set of the register passes: a digit transducer over (B, R)
# ---------------------------------------------------------------------------
STATE_PATTERNS = 10
STATE_BORROWS = 16
MAX_TYPED_DIGITS = 7
UNLIMITED_LIMIT = MAX_TYPED_DIGITS + 2
SLOT_RIPPLE = 0
SLOT_APPLY = 4


def commit_pattern(quotient):
    """Return the commit decisions (c_0..c_3) of the four trials for the quotient digit q = floor(R / B): the
    machine commits trial t when V >= w_t B, which is the greedy decomposition of q into 5, 2, 2, 1.

    Args:
        quotient: 0..9.
    """
    try:
        remaining = quotient
        pattern = []
        for weight in WEIGHTS:
            if remaining >= weight:
                pattern.append(1)
                remaining -= weight
            else:
                pattern.append(0)
        return tuple(pattern)
    except Exception as error:
        raise RuntimeError(f"commit_pattern({quotient}) failed: {error}") from error


def multiple_digit_at(weight, own_digit, lower_digit):
    """Return the digit of weight x B at the significance of ``own_digit`` (B's digit there; ``lower_digit`` is
    B's digit one place lower). Carry-free for 5, 2 and 1: floor(w (10 b_s + b_{s-1}) / 10) mod 10.

    Args:
        weight: 5, 2 or 1.
        own_digit: b_s.
        lower_digit: b_{s-1}.
    """
    try:
        return (weight * (10 * own_digit + lower_digit) // RADIX) % RADIX
    except Exception as error:
        raise RuntimeError(f"multiple_digit_at failed: {error}") from error


class RowAutomaton:
    """The digit transducer of one place of the register, least significant digit first.

    The register after the slide of a place holds V = R = 10 r + a < 10 B (R's digits are free, B's digits are
    free; leading zeros of B count as typed digits). Each row (a significance s) reads one digit pair
    (b_s, R_s) and the state (the quotient digit q = floor(R / B) as a guess, the borrow into the row of each of
    the four trial chains, b_{s-1}). A guess is checked at the top row: the borrow out of trial t must say
    V_t >= w_t B exactly when the guess commits it. So every accepted path is a real run, and the tuples it
    writes (cells, trial cells, applied cells) are exactly what the passes of one place write.
    """

    def __init__(self):
        """Build the transition tables (one entry per state and digit pair)."""
        try:
            self.patterns = [commit_pattern(quotient) for quotient in range(STATE_PATTERNS)]
            self.pair_names = []
            self.pair_index = {}
            self.next_state = [0] * (STATE_PATTERNS * STATE_BORROWS * RADIX * RADIX * RADIX)
            self.emission = [None] * len(self.next_state)
            self.end_info = [None] * len(self.next_state)
            for state in range(STATE_PATTERNS * STATE_BORROWS * RADIX):
                for own_digit in DIGITS:
                    for register_digit in DIGITS:
                        self.build_entry(state, own_digit, register_digit)
        except Exception as error:
            raise RuntimeError(f"RowAutomaton init failed: {error}") from error

    @staticmethod
    def split_state(state):
        """Return (q, borrow mask, previous B digit) of a state number.

        Args:
            state: 0 .. 1599.
        """
        try:
            return state // (STATE_BORROWS * RADIX), (state // RADIX) % STATE_BORROWS, state % RADIX
        except Exception as error:
            raise RuntimeError(f"split_state({state}) failed: {error}") from error

    @staticmethod
    def entry_number(state, own_digit, register_digit):
        """Return the table index of a transition.

        Args:
            state: state number.
            own_digit: b_s.
            register_digit: R_s.
        """
        try:
            return (state * RADIX + own_digit) * RADIX + register_digit
        except Exception as error:
            raise RuntimeError(f"entry_number failed: {error}") from error

    def pair_id(self, slot, glyph, output):
        """Return the number of an (slot, input glyph, output glyph) triple, adding it on first use.

        Args:
            slot: SLOT_RIPPLE + t or SLOT_APPLY + t.
            glyph: input glyph name.
            output: output glyph name.
        """
        try:
            key = (slot, glyph, output)
            number = self.pair_index.get(key)
            if number is None:
                number = len(self.pair_names)
                self.pair_index[key] = number
                self.pair_names.append(key)
            return number
        except Exception as error:
            raise RuntimeError(f"pair_id failed: {error}") from error

    def build_entry(self, state, own_digit, register_digit):
        """Compute one transition: the next state, the pairs written and the end-of-place glyph of the row.

        Args:
            state: state number.
            own_digit: b_s.
            register_digit: R_s.
        """
        try:
            quotient, borrow_mask, lower_digit = self.split_state(state)
            pattern = self.patterns[quotient]
            value = register_digit
            next_mask = 0
            pairs = []
            borrows = [(borrow_mask >> trial_index) & 1 for trial_index in range(len(WEIGHTS))]
            end_glyph = None
            end_value = None
            for trial_index, weight in enumerate(WEIGHTS):
                multiple = multiple_digit_at(weight, own_digit, lower_digit)
                borrow_in = borrows[trial_index]
                if trial_index == 0 or pattern[trial_index - 1]:
                    before = cell_glyph(own_digit, lower_digit, value)
                else:
                    before = trial_glyph(borrows[trial_index - 1], own_digit, lower_digit, value)
                after = trial_glyph(borrow_in, own_digit, lower_digit, value)
                if before != after:
                    pairs.append(self.pair_id(SLOT_RIPPLE + trial_index, before, after))
                if value < multiple + borrow_in:
                    next_mask |= 1 << trial_index
                if pattern[trial_index]:
                    value_after = (value - multiple - borrow_in) % RADIX
                    applied = cell_glyph(own_digit, lower_digit, value_after)
                    pairs.append(self.pair_id(SLOT_APPLY + trial_index, after, applied))
                    if trial_index == len(WEIGHTS) - 1:
                        end_glyph, end_value = applied, value_after
                    value = value_after
                elif trial_index == len(WEIGHTS) - 1:
                    end_glyph, end_value = after, value
            entry = self.entry_number(state, own_digit, register_digit)
            self.next_state[entry] = (quotient * STATE_BORROWS + next_mask) * RADIX + own_digit
            self.emission[entry] = tuple(pairs)
            self.end_info[entry] = (end_glyph, own_digit, lower_digit, end_value)
        except Exception as error:
            raise RuntimeError(f"build_entry({state}, {own_digit}, {register_digit}) failed: {error}") from error

    def top_valid(self, state, register_digit):
        """Return True when the top row (B's label 0) with register digit R_b closes a real run: the borrow out of
        trial t is 0 exactly when the guess commits trial t.

        Args:
            state: state number before the top row.
            register_digit: R_b.
        """
        try:
            entry = self.entry_number(state, 0, register_digit)
            quotient = state // (STATE_BORROWS * RADIX)
            mask = (self.next_state[entry] // RADIX) % STATE_BORROWS
            pattern = self.patterns[quotient]
            return all(((mask >> trial_index) & 1) == 1 - pattern[trial_index]
                       for trial_index in range(len(WEIGHTS)))
        except Exception as error:
            raise RuntimeError(f"top_valid failed: {error}") from error


class PlaceReach:
    """Every tuple one place can write for a limit L on R (R < 10^L: the place has read at most L dividend digits).

    The search runs least significant digit first over the states of RowAutomaton. ``forward[s]`` are the states
    reachable at row s that still lead to a closing top row, ``good[s]`` the states from which a closing top row
    follows (within MAX_TYPED_DIGITS typed digits, at least two typed digits in all). A typed transition counts when
    it starts in forward[s] and ends in good[s + 1]; the top row (B's label 0) counts when it starts in forward[s]
    and closes. Every tuple keeps the first transition that writes it (its witness; see witness_digits).
    """

    def __init__(self, automaton, limit):
        """Search the places of limit ``limit``.

        Args:
            automaton: RowAutomaton.
            limit: L (UNLIMITED_LIMIT: no limit within the widths searched).
        """
        try:
            self.automaton = automaton
            self.limit = limit
            self.pairs = {}
            self.slide_pairs = {}
            self.top_pairs = {}
            self.run()
        except Exception as error:
            raise RuntimeError(f"PlaceReach init failed: {error}") from error

    def allowed_digits(self, row):
        """Return the allowed digits of R at a row: any below the limit, else 0.

        Args:
            row: significance s.
        """
        try:
            return DIGITS if row < self.limit else (0,)
        except Exception as error:
            raise RuntimeError(f"allowed_digits({row}) failed: {error}") from error

    def run(self):
        """Compute the good sets backwards, the forward sets and the tuples of every valid transition."""
        try:
            automaton = self.automaton
            state_count = STATE_PATTERNS * STATE_BORROWS * RADIX
            rows = MAX_TYPED_DIGITS + 1
            good = [set() for _ in range(rows + 1)]
            top_entry = [dict() for _ in range(rows + 1)]
            choices = [dict() for _ in range(rows + 1)]
            for row in range(rows - 1, -1, -1):
                for state in range(state_count):
                    if row >= constants.KDIV_MIN_DIVISOR_DIGITS:
                        for register_digit in self.allowed_digits(row):
                            if automaton.top_valid(state, register_digit):
                                top_entry[row][state] = automaton.entry_number(state, 0, register_digit)
                                good[row].add(state)
                                break
                    if row == rows - 1:
                        continue
                    options = {}
                    for own_digit in DIGITS:
                        for register_digit in self.allowed_digits(row):
                            entry = automaton.entry_number(state, own_digit, register_digit)
                            if automaton.next_state[entry] in good[row + 1]:
                                options[own_digit] = entry
                                break
                    if options:
                        choices[row][state] = options
                        good[row].add(state)
            forward = [dict() for _ in range(rows + 1)]
            for quotient in range(STATE_PATTERNS):
                start = quotient * STATE_BORROWS * RADIX
                if start in good[0]:
                    forward[0][start] = None
            for row in range(rows - 1):
                for state in forward[row]:
                    for own_digit in DIGITS:
                        for register_digit in self.allowed_digits(row):
                            entry = automaton.entry_number(state, own_digit, register_digit)
                            following = automaton.next_state[entry]
                            if following in good[row + 1]:
                                if following not in forward[row + 1]:
                                    forward[row + 1][following] = (state, entry)
                                for pair in automaton.emission[entry]:
                                    self.pairs.setdefault(pair, (row, state, entry, False))
            self.good = good
            self.forward = forward
            self.choices = choices
            self.top_entry = top_entry
            for row in range(rows):
                for state in forward[row]:
                    quotient = state // (STATE_BORROWS * RADIX)
                    for register_digit in self.allowed_digits(row):
                        if row >= constants.KDIV_MIN_DIVISOR_DIGITS and automaton.top_valid(state, register_digit):
                            entry = automaton.entry_number(state, 0, register_digit)
                            for pair in automaton.emission[entry]:
                                self.pairs.setdefault(pair, (row, state, entry, True))
                            self.top_pairs.setdefault((automaton.end_info[entry][0], quotient),
                                                      (row, state, entry, True))
                    if row + 1 >= rows:
                        continue
                    for own_digit in DIGITS:
                        for register_digit in self.allowed_digits(row):
                            entry = automaton.entry_number(state, own_digit, register_digit)
                            following = automaton.next_state[entry]
                            if following not in good[row + 1]:
                                continue
                            end_glyph, own_label, lower_label, end_value = automaton.end_info[entry]
                            above = {label: (above_entry, False)
                                     for label, above_entry in choices[row + 1].get(following, {}).items()}
                            if top_entry[row + 1].get(following) is not None:
                                above[0] = (top_entry[row + 1][following], True)
                            for label, (above_entry, above_closes) in above.items():
                                self.slide_pairs.setdefault((end_glyph, cell_glyph(label, own_label, end_value)),
                                                            (row, state, entry, False, above_entry, above_closes))
        except Exception as error:
            raise RuntimeError(f"PlaceReach.run failed: {error}") from error

    def path_digits(self, witness):
        """Return the digits of one complete run through a witness: (B digits, R digits), least significant first,
        B as typed (the top row's label 0 is not a typed digit) and R with its top digit.

        Args:
            witness: (row, state, entry, closes) or, for a slide pair, (row, state, entry, closes, next entry,
                next entry closes).
        """
        try:
            automaton = self.automaton
            row, state, entry, closes = witness[:4]
            before = []
            current_row, current_state = row, state
            while self.forward[current_row][current_state] is not None:
                parent_state, parent_entry = self.forward[current_row][current_state]
                before.append(parent_entry)
                current_row -= 1
                current_state = parent_state
            before.reverse()
            entries = before + [entry]
            if not closes:
                current_row = row + 1
                current_state = automaton.next_state[entry]
                if len(witness) > 4:
                    entries.append(witness[4])
                    closes = witness[5]
                    current_row += 1
                    current_state = automaton.next_state[witness[4]]
                while not closes:
                    top = self.top_entry[current_row].get(current_state)
                    if top is not None:
                        entries.append(top)
                        break
                    options = self.choices[current_row][current_state]
                    chosen = options[min(options)]
                    entries.append(chosen)
                    current_state = automaton.next_state[chosen]
                    current_row += 1
            return self.digits_of(entries, True)
        except Exception as error:
            raise RuntimeError(f"path_digits({witness[:3]}) failed: {error}") from error

    @staticmethod
    def digits_of(entries, closed):
        """Split a list of table entries into (typed B digits, R digits), least significant first.

        Args:
            entries: table indexes, the last one the top row.
            closed: unused marker that the path ends with the top row.
        """
        try:
            register_digits = [entry % RADIX for entry in entries]
            own_digits = [(entry // RADIX) % RADIX for entry in entries[:-1]]
            return own_digits, register_digits
        except Exception as error:
            raise RuntimeError(f"digits_of failed: {error}") from error


def place_line(place, divisor_digits, register_digits, tail_source=None):
    """Return (A as typed, B as typed) of a line whose place ``place`` starts with register value R = 10 r + a,
    given as B's typed digits and R's digits (least significant first).

    The line takes the plain form for places 1..20 (A is R followed by 20 - place digits, so the first ``place``
    digits of A are R) and, for a fraction place 21..28, the ss02 form (place p reads A's digit p - 8). The digits
    after R are zeros, or random when ``tail_source`` is given (they only feed later places).

    Args:
        place: 1..28.
        divisor_digits: B's typed digits, least significant first.
        register_digits: R's digits, least significant first (the top digit included).
        tail_source: random.Random for the digits after R, or None.
    """
    try:
        divisor_text = "".join(str(digit) for digit in reversed(divisor_digits))
        register = int("".join(str(digit) for digit in reversed(register_digits)))
        effective = place if place <= INTEGER_PLACES else place - FRACTION_PLACES
        if register >= 10 ** effective:
            raise ValueError(f"R = {register} has more than {effective} digits")
        free = INTEGER_PLACES - effective
        tail = tail_source.randrange(10 ** free) if tail_source is not None and free else 0
        return str(register * 10 ** free + tail), divisor_text
    except Exception as error:
        raise RuntimeError(f"place_line({place}) failed: {error}") from error


# ---------------------------------------------------------------------------
# Reachable mappings per serial lookup
# ---------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def row_automaton():
    """Return the (cached) RowAutomaton."""
    try:
        return RowAutomaton()
    except Exception as error:
        raise RuntimeError(f"row_automaton failed: {error}") from error


@functools.lru_cache(maxsize=None)
def place_reach(limit):
    """Return the (cached) PlaceReach of a limit.

    Args:
        limit: L, 1..UNLIMITED_LIMIT.
    """
    try:
        return PlaceReach(row_automaton(), limit)
    except Exception as error:
        raise RuntimeError(f"place_reach({limit}) failed: {error}") from error


def place_limit(place):
    """Return the digit limit L of R at a place: the plain form has read ``place`` dividend digits (places 1..20),
    so R < 10^place; from place 9 on every R < 10 B of a B of up to MAX_TYPED_DIGITS digits is possible (and the
    ss02 form reaches the fraction places the same way), which the automaton treats as no limit.

    Args:
        place: 1..28.
    """
    try:
        return min(place, UNLIMITED_LIMIT)
    except Exception as error:
        raise RuntimeError(f"place_limit({place}) failed: {error}") from error


@functools.lru_cache(maxsize=None)
def committed_sums(trial_index):
    """Return the quotient-slot digits a slot can show right before trial ``trial_index`` commits: the weights
    committed by the earlier trials, over every quotient digit q = 0..9 whose pattern commits trial ``trial_index``.

    Args:
        trial_index: 0..3.
    """
    try:
        sums = set()
        for quotient in range(STATE_PATTERNS):
            pattern = commit_pattern(quotient)
            if pattern[trial_index]:
                sums.add(sum(WEIGHTS[earlier] * pattern[earlier] for earlier in range(trial_index)))
        return tuple(sorted(sums))
    except Exception as error:
        raise RuntimeError(f"committed_sums({trial_index}) failed: {error}") from error


def head_glyphs(place):
    """Return the ready queue glyphs that can head the queue at a place (plain: integer places 1..20 then zero
    places; ss02: zero places 1..8 then the integer places).

    Args:
        place: 1..28.
    """
    try:
        heads = [div_serial.ready(constants.SERIAL_GLYPH_SLOT)]
        heads += [div_serial.ready(div_serial.loaded_a(digit)) for digit in range(1, RADIX)]
        if place <= FRACTION_PLACES or place > INTEGER_PLACES:
            heads.append(div_serial.ready(constants.SERIAL_GLYPH_ZERO_SLOT))
        return heads
    except Exception as error:
        raise RuntimeError(f"head_glyphs({place}) failed: {error}") from error


def head_output(head, left_label):
    """Return the register cell a ready queue glyph becomes: the old bottom cell's divisor digit and the digit read.

    Args:
        head: ready queue glyph name.
        left_label: the divisor digit of the old bottom cell.
    """
    try:
        loaded = div_serial.ready(constants.SERIAL_GLYPH_SLOT)
        digit = 0
        for value in range(1, RADIX):
            if head == div_serial.ready(div_serial.loaded_a(value)):
                digit = value
        return cell_glyph(left_label, 0, digit if head != loaded else 0)
    except Exception as error:
        raise RuntimeError(f"head_output({head}) failed: {error}") from error


def slide_mappings(place):
    """Return the mappings KS_SLIDE{place} can write (without the token).

    Args:
        place: 1..28.
    """
    try:
        found = set()
        for head in head_glyphs(place):
            for label in DIGITS:
                found.add((head, (head_output(head, label),)))
        if place < PLACES:
            following = [constants.SERIAL_GLYPH_SLOT] + [div_serial.loaded_a(digit) for digit in range(1, RADIX)]
            if place + 1 <= FRACTION_PLACES or place + 1 > INTEGER_PLACES:
                following.append(constants.SERIAL_GLYPH_ZERO_SLOT)
            for glyph in following:
                found.add((glyph, (div_serial.ready(glyph),)))
        if place == 1:
            for label in DIGITS:
                for own_label in DIGITS:
                    found.add((cell_glyph(own_label, 0, 0), (cell_glyph(label, own_label, 0),)))
            found.add((cell_glyph(0, 0, 0), (slot_glyph(0, 0),)))
            return found
        reach = place_reach(place_limit(place - 1))
        for (glyph, output), _witness in reach.slide_pairs.items():
            found.add((glyph, (output,)))
        top_cells = {kind: set() for kind in ("cell", "trial")}
        for (glyph, quotient), _witness in reach.top_pairs.items():
            if glyph.startswith(constants.SERIAL_PREFIX_TRIAL):
                top_cells["trial"].add((glyph, quotient))
            else:
                top_cells["cell"].add((glyph, quotient))
        for glyph, quotient in top_cells["cell"]:
            found.add((glyph, (slot_glyph(0, 1),)))
        for glyph, quotient in top_cells["trial"]:
            if quotient == 0:
                found.add((glyph, (slot_glyph(0, 0),)))
            else:
                found.add((glyph, (slot_glyph(0, 1),)))
        return found
    except Exception as error:
        raise RuntimeError(f"slide_mappings({place}) failed: {error}") from error


def trial_mappings(place, trial_index):
    """Return (ripple mappings, commit mappings) of KS_RIPPLE{place}_{trial_index} and KS_COMMIT{place}_{trial_index}
    (without the token).

    Args:
        place: 1..28.
        trial_index: 0..3.
    """
    try:
        reach = place_reach(place_limit(place))
        names = row_automaton().pair_names
        ripple, commit = set(), set()
        for pair in reach.pairs:
            slot, glyph, output = names[pair]
            if slot == SLOT_RIPPLE + trial_index:
                ripple.add((glyph, (output,)))
            elif slot == SLOT_APPLY + trial_index:
                commit.add((glyph, (output,)))
        weight = WEIGHTS[trial_index]
        seen_values = (0, 1) if place > 1 else (0,)
        for digit in committed_sums(trial_index):
            for seen in seen_values:
                grown = min(digit + weight, MAX_SLOT_DIGIT)
                if grown != digit:
                    commit.add((slot_glyph(digit, seen), (slot_glyph(grown, seen),)))
        return ripple, commit
    except Exception as error:
        raise RuntimeError(f"trial_mappings({place}, {trial_index}) failed: {error}") from error


# ---------------------------------------------------------------------------
# The corpus
# ---------------------------------------------------------------------------
BASE_LINE_COUNT = 4000
CORPUS_SEED = 20260101
ALPHABETS = ("0123456789", "0123456789", "0123456789", "09", "19", "05", "01", "89", "5", "0159", "2468",
             "13579", "0369")
WIDTH_CHOICES = (2, 3, 4, 5, 6, 8, 10, 12, 15, 18, 19, 20)


def random_digits(random_source, count, alphabet):
    """Return ``count`` random characters of an alphabet.

    Args:
        random_source: random.Random.
        count: length.
        alphabet: characters to draw from.
    """
    try:
        return "".join(random_source.choice(alphabet) for _ in range(count))
    except Exception as error:
        raise RuntimeError(f"random_digits failed: {error}") from error


def random_pair(random_source):
    """Return one random (A as typed, B as typed) pair: B of 2..20 digits (a quarter with leading zeros), A either
    random digits or near a multiple of B (so the remainders hit 0, B - 1 and small values).

    Args:
        random_source: random.Random.
    """
    try:
        width = random_source.choice(WIDTH_CHOICES + (random_source.randint(2, 20),))
        alphabet = random_source.choice(ALPHABETS)
        divisor_text = random_digits(random_source, width, alphabet)
        if random_source.random() < 0.25:
            lead = random_source.randint(1, width - 1)
            divisor_text = "0" * lead + random_digits(random_source, width - lead, alphabet)
        divisor = int(divisor_text)
        if divisor == 0:
            return None
        if random_source.random() < 0.45:
            left_text = random_digits(random_source, random_source.choice((20, 20, random_source.randint(1, 20))),
                                      random_source.choice(ALPHABETS))
        else:
            limit = 10 ** INTEGER_PLACES
            value = random_source.randint(0, (limit - 1) // divisor) * divisor
            value += random_source.choice((0, 1, -1, random_source.randint(0, divisor), -random_source.randint(0, divisor),
                                           random_source.randint(0, 9), divisor // 2, divisor // 3))
            if value < 0 or value >= limit:
                value = abs(value) % limit
            left_text = str(value)
        return left_text, divisor_text
    except Exception as error:
        raise RuntimeError(f"random_pair failed: {error}") from error


def structural_pairs():
    """Return the fixed lines: every typed width 2..20 with the shortest and the longest dividend, a leading-zero
    divisor, and the zero dividend.
    """
    try:
        pairs = []
        for width in range(constants.KDIV_MIN_DIVISOR_DIGITS, constants.SERIAL_MAX_DIVISOR_DIGITS + 1):
            for left_text in ("0", "1", "7" * INTEGER_PLACES, "9" * INTEGER_PLACES, "1" + "0" * (INTEGER_PLACES - 1)):
                for divisor_text in ("1".zfill(width), "7" * width, "9" * width, "1" + "0" * (width - 1)):
                    pairs.append((left_text, divisor_text))
        return pairs
    except Exception as error:
        raise RuntimeError(f"structural_pairs failed: {error}") from error


def model_mapping_sets():
    """Return {(lookup, mapping): witness line source} for every mapping the model says is reachable, as
    (place, kind, key) so witness_pair can rebuild the line.
    """
    try:
        needed = {}
        names = row_automaton().pair_names
        for place in range(1, PLACES + 1):
            reach = place_reach(place_limit(place))
            slide_reach = place_reach(place_limit(place - 1)) if place > 1 else None
            for mapping in slide_mappings(place):
                if mapping[1] != (mapping[0],):
                    needed[(slide_name(place), mapping)] = (place, "slide", mapping, slide_reach)
            for trial_index in range(len(WEIGHTS)):
                ripple, commit = trial_mappings(place, trial_index)
                for lookup, mappings, slot in ((ripple_name(place, trial_index), ripple, SLOT_RIPPLE + trial_index),
                                               (commit_name(place, trial_index), commit, SLOT_APPLY + trial_index)):
                    for mapping in mappings:
                        needed[(lookup, mapping)] = (place, "pair", (slot, mapping), reach)
        return needed
    except Exception as error:
        raise RuntimeError(f"model_mapping_sets failed: {error}") from error


def witness_pair(source):
    """Return the (A, B) line of a model mapping's witness, or None when the model has no digit witness for it.

    Args:
        source: (place, kind, key, PlaceReach) from model_mapping_sets.
    """
    try:
        place, kind, key, reach = source
        names = row_automaton().pair_names
        if kind == "slide":
            if reach is None:
                return None
            glyph, outputs = key
            witness = reach.slide_pairs.get((glyph, outputs[0]))
            if witness is None:
                top = [value for (top_glyph, _quotient), value in reach.top_pairs.items() if top_glyph == glyph]
                witness = top[0] if top else None
            if witness is None:
                return None
            line_place = place - 1
        else:
            slot, mapping = key
            pair = row_automaton().pair_index.get((slot, mapping[0], mapping[1][0]))
            witness = reach.pairs.get(pair) if pair is not None else None
            if witness is None:
                return None
            line_place = place
        divisor_digits, register_digits = reach.path_digits(witness)
        return place_line(line_place, divisor_digits, register_digits)
    except Exception as error:
        raise RuntimeError(f"witness_pair failed: {error}") from error


PACK_WIDTH = constants.SERIAL_MAX_DIVISOR_DIGITS
STALL_LIMIT = 40
WALKS_PER_LINE = 12
EXPLORE_ODDS = 0.15


class PathPacker:
    """Walks the digit transducer of one place so that one line covers as many still unobserved mappings of the
    place as it can: a B of PACK_WIDTH typed digits and the R of the place, row by row, each row taking the digit
    pair whose tuples are the most unobserved (ties and a few exploring steps decided by the seeded random source),
    never leaving the states from which a closing top row follows. Several walks run per line and the best wins.
    """

    def __init__(self, automaton, limit, random_source):
        """Compute, for the limit, which states can still close from each row, and the pair -> entries index.

        Args:
            automaton: RowAutomaton.
            limit: L (R's digits below it are free, the others 0).
            random_source: random.Random.
        """
        try:
            self.automaton = automaton
            self.limit = limit
            self.random_source = random_source
            state_count = STATE_PATTERNS * STATE_BORROWS * RADIX
            self.successors = [[] for _ in range(state_count)]
            self.pair_entries = {}
            for state in range(state_count):
                for own_digit in DIGITS:
                    for register_digit in DIGITS:
                        entry = automaton.entry_number(state, own_digit, register_digit)
                        self.successors[state].append((own_digit, register_digit, entry, automaton.next_state[entry]))
                        for pair in automaton.emission[entry]:
                            self.pair_entries.setdefault(pair, []).append(entry)
            masks = {}
            for zero_only in (False, True):
                masks[zero_only] = []
                for state in range(state_count):
                    mask = 0
                    for _own, register_digit, _entry, following in self.successors[state]:
                        if register_digit == 0 or not zero_only:
                            mask |= 1 << following
                    masks[zero_only].append(mask)
            self.good = [0] * (PACK_WIDTH + 2)
            top_mask = 0
            self.top_states = {}
            for state in range(state_count):
                for register_digit in self.digits_of_row(PACK_WIDTH):
                    if automaton.top_valid(state, register_digit):
                        top_mask |= 1 << state
                        self.top_states.setdefault(state, []).append(register_digit)
            self.good[PACK_WIDTH] = top_mask
            for row in range(PACK_WIDTH - 1, -1, -1):
                mask = 0
                zero_only = row >= limit
                for state in range(state_count):
                    if masks[zero_only][state] & self.good[row + 1]:
                        mask |= 1 << state
                self.good[row] = mask
            self.reward = [0] * len(automaton.next_state)
            self.slides = set()
            self.pairs_left = set()
        except Exception as error:
            raise RuntimeError(f"PathPacker init failed: {error}") from error

    def digits_of_row(self, row):
        """Return the allowed R digits of a row.

        Args:
            row: significance.
        """
        try:
            return DIGITS if row < self.limit else (0,)
        except Exception as error:
            raise RuntimeError(f"digits_of_row({row}) failed: {error}") from error

    def want(self, pair_ids, slides):
        """Set the unobserved pair numbers of the place and the unobserved slide mappings of the next place.

        Args:
            pair_ids: iterable of RowAutomaton pair numbers.
            slides: set of (input glyph, output glyph) of the next place's slide.
        """
        try:
            self.reward = [0] * len(self.automaton.next_state)
            self.pairs_left = set(pair_ids)
            for pair in self.pairs_left:
                for entry in self.pair_entries.get(pair, ()):
                    self.reward[entry] += 1
            self.slides = slides
        except Exception as error:
            raise RuntimeError(f"PathPacker.want failed: {error}") from error

    def retire_pair(self, pair):
        """Stop wanting a pair.

        Args:
            pair: RowAutomaton pair number.
        """
        try:
            if pair in self.pairs_left:
                self.pairs_left.discard(pair)
                for entry in self.pair_entries.get(pair, ()):
                    self.reward[entry] -= 1
        except Exception as error:
            raise RuntimeError(f"PathPacker.retire_pair failed: {error}") from error

    def one_walk(self):
        """Return (score, B digits, R digits) of one randomised greedy path, or None when no start closes."""
        try:
            automaton = self.automaton
            random_source = self.random_source
            starts = [quotient * STATE_BORROWS * RADIX for quotient in range(STATE_PATTERNS)
                      if (self.good[0] >> (quotient * STATE_BORROWS * RADIX)) & 1]
            if not starts:
                return None
            state = random_source.choice(starts)
            own_digits, register_digits = [], []
            previous = None
            total = 0
            for row in range(PACK_WIDTH + 1):
                closing = row == PACK_WIDTH
                allowed = self.digits_of_row(row)
                candidates = []
                for own_digit, register_digit, entry, following in self.successors[state]:
                    if closing:
                        if own_digit != 0 or register_digit not in self.top_states.get(state, ()):
                            continue
                    elif register_digit not in allowed or not (self.good[row + 1] >> following) & 1:
                        continue
                    score = self.reward[entry]
                    if previous is not None and self.slides:
                        if (previous[0], cell_glyph(own_digit, previous[1], previous[2])) in self.slides:
                            score += 1
                    candidates.append((score, own_digit, register_digit, entry, following))
                if not candidates:
                    return None
                if random_source.random() < EXPLORE_ODDS:
                    choice = random_source.choice(candidates)
                else:
                    best = max(candidate[0] for candidate in candidates)
                    choice = random_source.choice([candidate for candidate in candidates if candidate[0] == best])
                score, own_digit, register_digit, entry, following = choice
                total += score
                register_digits.append(register_digit)
                if not closing:
                    own_digits.append(own_digit)
                end_glyph, own_label, _lower, end_value = automaton.end_info[entry]
                previous = (end_glyph, own_label, end_value)
                state = following
            return total, own_digits, register_digits
        except Exception as error:
            raise RuntimeError(f"PathPacker.one_walk failed: {error}") from error

    def walk(self):
        """Return (B digits, R digits) of the best of WALKS_PER_LINE walks (least significant digit first)."""
        try:
            best = None
            for _ in range(WALKS_PER_LINE):
                candidate = self.one_walk()
                if candidate is not None and (best is None or candidate[0] > best[0]):
                    best = candidate
            return None if best is None else (best[1], best[2])
        except Exception as error:
            raise RuntimeError(f"PathPacker.walk failed: {error}") from error


def place_mode_limit(place):
    """Return the digit limit of R of a place for the packer: places 1..20 read ``place`` digits of A (plain form),
    places 21..28 read place - 8 digits of A (ss02 form).

    Args:
        place: 1..28.
    """
    try:
        return place if place <= INTEGER_PLACES else place - FRACTION_PLACES
    except Exception as error:
        raise RuntimeError(f"place_mode_limit({place}) failed: {error}") from error


class GainTable:
    """The unobserved tuples of every place, and the gain of a (B, R) pair at a place: how many of them its run
    writes. Used to pick the digits of A after the packed prefix so that one line serves many places.
    """

    def __init__(self, automaton, pair_entries):
        """Create an empty table.

        Args:
            automaton: RowAutomaton.
            pair_entries: {pair number: [table entries writing it]} (PathPacker.pair_entries).
        """
        try:
            self.automaton = automaton
            self.pair_entries = pair_entries
            self.reward = {}
            self.slides = {}
        except Exception as error:
            raise RuntimeError(f"GainTable init failed: {error}") from error

    def set_place(self, place, pair_ids):
        """Set the unobserved pair numbers of one place.

        Args:
            place: 1..28.
            pair_ids: iterable of RowAutomaton pair numbers still unobserved at the place.
        """
        try:
            reward = [0] * len(self.automaton.next_state)
            pair_ids = set(pair_ids)
            for pair in pair_ids:
                for entry in self.pair_entries.get(pair, ()):
                    reward[entry] += 1
            self.reward[place] = reward
        except Exception as error:
            raise RuntimeError(f"GainTable.set_place({place}) failed: {error}") from error

    def retire_pair(self, place, pair):
        """Stop wanting a pair at a place.

        Args:
            place: 1..28.
            pair: pair number.
        """
        try:
            reward = self.reward.get(place)
            if reward is not None:
                for entry in self.pair_entries.get(pair, ()):
                    reward[entry] -= 1
        except Exception as error:
            raise RuntimeError(f"GainTable.retire_pair failed: {error}") from error

    def gain(self, place, divisor_digits, divisor, register):
        """Return the number of unobserved tuples the run of place ``place`` writes for B and R.

        Args:
            place: 1..28.
            divisor_digits: B's typed digits, least significant first (PACK_WIDTH of them).
            divisor: B's value.
            register: R = 10 r + a.
        """
        try:
            reward = self.reward.get(place)
            if reward is None:
                return 0
            automaton = self.automaton
            slides = self.slides.get(place + 1, ())  # KS_SLIDE{place + 1} takes this place's end glyphs
            quotient = register // divisor
            if quotient >= STATE_PATTERNS:
                return 0
            state = quotient * STATE_BORROWS * RADIX
            total = 0
            previous = None
            for row in range(PACK_WIDTH + 1):
                own_digit = divisor_digits[row] if row < PACK_WIDTH else 0
                register_digit = (register // 10 ** row) % RADIX
                entry = (state * RADIX + own_digit) * RADIX + register_digit
                total += reward[entry]
                if slides and previous is not None:
                    if (previous[0], cell_glyph(own_digit, previous[1], previous[2])) in slides:
                        total += 1
                end_glyph, own_label, _lower, end_value = automaton.end_info[entry]
                previous = (end_glyph, own_label, end_value)
                state = automaton.next_state[entry]
            return total
        except Exception as error:
            raise RuntimeError(f"GainTable.gain({place}) failed: {error}") from error


def extend_dividend(table, random_source, divisor_digits, prefix_digits):
    """Return A's 20 digits (most significant first): the packed prefix, then each next digit chosen among the ten
    to maximise the gain of the plain place it feeds plus the ss02 place it feeds.

    Args:
        table: GainTable.
        random_source: random.Random (breaks ties).
        divisor_digits: B's typed digits, least significant first (PACK_WIDTH).
        prefix_digits: A's first digits, most significant first.
    """
    try:
        divisor = int("".join(str(digit) for digit in reversed(divisor_digits)))
        digits = list(prefix_digits)
        remainder_plain = 0
        remainder_ss = 0
        for index, digit in enumerate(digits):
            remainder_plain = (10 * remainder_plain + digit) % divisor
            remainder_ss = (10 * remainder_ss + digit) % divisor
        for index in range(len(digits), INTEGER_PLACES):
            place_plain = index + 1
            place_ss = index + 1 + FRACTION_PLACES
            best, best_gain = [], -1
            for candidate in DIGITS:
                total = table.gain(place_plain, divisor_digits, divisor, 10 * remainder_plain + candidate)
                total += table.gain(place_ss, divisor_digits, divisor, 10 * remainder_ss + candidate)
                if total > best_gain:
                    best, best_gain = [candidate], total
                elif total == best_gain:
                    best.append(candidate)
            choice = random_source.choice(best)
            digits.append(choice)
            remainder_plain = (10 * remainder_plain + choice) % divisor
            remainder_ss = (10 * remainder_ss + choice) % divisor
        return digits
    except Exception as error:
        raise RuntimeError(f"extend_dividend failed: {error}") from error


def packed_line(place, path, table, random_source):
    """Return (A, B) of a line: the packed (B, R) of ``place`` and A's remaining digits chosen by extend_dividend.

    Args:
        place: 1..28.
        path: (B digits, R digits) least significant first, from PathPacker.walk.
        table: GainTable.
        random_source: random.Random.
    """
    try:
        divisor_digits = list(path[0]) + [0] * (PACK_WIDTH - len(path[0]))
        left_text, divisor_text = place_line(place, path[0], path[1])
        effective = place_mode_limit(place)
        prefix = [int(character) for character in left_text[:effective]]
        digits = extend_dividend(table, random_source, divisor_digits, prefix)
        return "".join(str(digit) for digit in digits), divisor_text
    except Exception as error:
        raise RuntimeError(f"packed_line({place}) failed: {error}") from error


def serial_pairs(progress=None):
    """Return the corpus as a list of (A, B): the structural lines, a few random lines, the proper fractions of a
    two-digit divisor, then for every place packed lines (PathPacker and extend_dividend) until every reachable
    register mapping of the model is observed, then the single-witness line of any mapping the packer missed.

    The model is checked on the way: a witness line whose simulation does not write its mapping is an error.

    Args:
        progress: optional callable(text) for progress reports.
    """
    try:
        recorder = Recorder(keep_witnesses=False)
        pairs = []
        random_source = random.Random(CORPUS_SEED)
        names = row_automaton()

        def add(pair):
            """Simulate a line; keep it when it writes a new mapping; return the new mappings."""
            try:
                del recorder.fresh[:]
                simulate_line(pair[0], pair[1], recorder)
                if recorder.fresh:
                    pairs.append(pair)
                return list(recorder.fresh)
            except Exception as error:
                raise RuntimeError(f"add({pair}) failed: {error}") from error

        for pair in structural_pairs():
            add(pair)
        for _ in range(BASE_LINE_COUNT):
            pair = random_pair(random_source)
            if pair is not None:
                add(pair)
        # Proper fractions (A < B < 100, seen = 0 in the fraction): the statuses of a first nonzero digit.
        for divisor in range(constants.KDIV_MIN_DIVISOR_DIGITS, 100):
            for dividend in range(1, divisor):
                add((str(dividend), str(divisor).zfill(constants.KDIV_MIN_DIVISOR_DIGITS)))
        needed = model_mapping_sets()
        pending = {key: source for key, source in needed.items() if key[1] not in recorder.reachable.get(key[0], ())}
        wanted_pairs = {place: set() for place in range(1, PLACES + 2)}
        wanted_slides = {place: set() for place in range(1, PLACES + 2)}
        for key, source in pending.items():
            place, kind, detail = source[0], source[1], source[2]
            if kind == "slide":
                wanted_slides[place].add((key[1][0], key[1][1][0]))
            else:
                slot, mapping = detail
                pair_id = names.pair_index.get((slot, mapping[0], mapping[1][0]))
                if pair_id is not None:
                    wanted_pairs[place].add(pair_id)
        if progress:
            progress(f"base lines {len(pairs)}, pending {len(pending)}")
        packers = {}
        first_packer = PathPacker(names, UNLIMITED_LIMIT, random_source)
        table = GainTable(names, first_packer.pair_entries)
        table.slides = wanted_slides
        for place in range(1, PLACES + 1):
            table.set_place(place, wanted_pairs[place])

        def retire(fresh):
            """Stop wanting the mappings a line just wrote (the packer of the current place included)."""
            try:
                for lookup, mapping in fresh:
                    source = pending.pop((lookup, mapping), None)
                    if source is None:
                        continue
                    place, kind, detail = source[0], source[1], source[2]
                    if kind == "slide":
                        wanted_slides[place].discard((mapping[0], mapping[1][0]))
                    else:
                        slot, pair_mapping = detail
                        pair_id = names.pair_index.get((slot, pair_mapping[0], pair_mapping[1][0]))
                        wanted_pairs[place].discard(pair_id)
                        table.retire_pair(place, pair_id)
                        if place in packers:
                            packers[place].retire_pair(pair_id)
            except Exception as error:
                raise RuntimeError(f"retire failed: {error}") from error

        for place in range(1, PLACES + 1):
            packer = PathPacker(names, place_mode_limit(place), random_source)
            packers = {place: packer}
            packer.want(wanted_pairs[place], wanted_slides[place + 1] if place < PLACES else set())
            stalled = 0
            lines_here = 0
            while packer.pairs_left or (place < PLACES and wanted_slides[place + 1]):
                path = packer.walk()
                if path is None:
                    break
                left = len(packer.pairs_left) + (len(wanted_slides[place + 1]) if place < PLACES else 0)
                fresh = add(packed_line(place, path, table, random_source))
                lines_here += 1
                retire(fresh)
                now = len(packer.pairs_left) + (len(wanted_slides[place + 1]) if place < PLACES else 0)
                stalled = 0 if now < left else stalled + 1
                if stalled > STALL_LIMIT:
                    break
            if progress:
                progress(f"place {place}: {lines_here} packed lines, {len(pairs)} in all, pending {len(pending)}, "
                         f"left here {len(packer.pairs_left)} pairs and "
                         f"{len(wanted_slides[place + 1]) if place < PLACES else 0} slides")
        packers = {}
        for key in sorted(pending):
            lookup, mapping = key
            if mapping in recorder.reachable.get(lookup, ()):
                continue
            pair = witness_pair(pending[key])
            if pair is None:
                raise RuntimeError(f"no witness line for the reachable mapping {key}")
            retire(add(pair))
            if mapping not in recorder.reachable.get(lookup, ()):
                raise RuntimeError(f"the witness line {pair} does not write {key}")
        return pairs
    except Exception as error:
        raise RuntimeError(f"serial_pairs failed: {error}") from error


def confirm_lines():
    """Return CONFIRM's witness lines for every typed divisor width 2..20 (they are not divisions the simulator
    runs, so serial_pairs does not hold them): a reverted operator (A with a decimal point: the multi-digit path
    takes integers only, so CONFIRM turns kdEqT{b} back into '='), and an all-zero divisor (kdEqT{b} -> kdEq0, E).
    The random and packed corpus rarely makes either for a long divisor (the 16 CONFIRM mappings kdEqT5..19 -> '='
    and kdEqT17 -> kdEq0 were unobserved without these lines).
    """
    try:
        lines = []
        for width in range(constants.KDIV_MIN_DIVISOR_DIGITS, constants.SERIAL_MAX_DIVISOR_DIGITS + 1):
            lines.append(division_line(CONFIRM_REVERT_LEFT, CONFIRM_REVERT_DIGIT * width))
            lines.append(division_line(CONFIRM_ZERO_LEFT, "0" * width))
        return lines
    except Exception as error:
        raise RuntimeError(f"confirm_lines failed: {error}") from error


def serial_lines(prefix):
    """Return the serial path's witness lines, each with the style's sentinel prefix: the simulated division
    pairs (serial_pairs), then CONFIRM's revert and zero-divisor lines (confirm_lines).

    Args:
        prefix: the style's sentinel prefix.
    """
    try:
        lines = [division_line(left_text, divisor_text) for left_text, divisor_text in serial_pairs()]
        return [prefix + line for line in lines + confirm_lines()]
    except Exception as error:
        raise RuntimeError(f"serial_lines failed: {error}") from error


# ---------------------------------------------------------------------------
# Claims: every defined mapping of the serial lookups that the arithmetic can never write
# ---------------------------------------------------------------------------
WHY_TOKEN = ("gated pass: the completion token is exactly the number of passes already run when the pass runs "
             "(PAD spawns kstk0 and every gated pass advances it by one), so only kstk{m} -> kstk{m + 1} (the "
             "last pass: nothing) fires in pass m")
WHY_RIPPLE_NO_TRIAL = ("RIPPLE_t0: runs right after KS_SLIDE{p}, which rewrites every register glyph to a plain "
                       "cell (a trial cell can only be an input of the passes of the same place after it)")
WHY_RIPPLE_REPEAT = ("RIPPLE_t2 repeats the trial of weight 2 on an unchanged V (t1 either committed, which makes "
                     "every glyph a cell, or left the same V): the trial glyph's borrow-in cannot flip")
WHY_TRANSDUCER = ("outside the exact reachable set of the digit transducer (RowAutomaton / PlaceReach): V = 10 r + a "
                  "with r < B and the place's digits of A, the borrow chains of the trials 5B, 2B, 2B, B and the "
                  "greedy commit pattern of q = V div B are fixed by (B digits, V digits), and no pair of them "
                  "writes this tuple (the set is exhaustive: every transducer path is one run, and every model "
                  "mapping has a witness line in the corpus)")
WHY_SLIDE_QUEUE = ("queue glyph classes: the queue's ready/loaded glyphs of a place are fixed by the place "
                   "(plain: 20 integer glyphs then 8 zero glyphs; ss02: 8 zero glyphs then 20 integer glyphs; "
                   "nothing follows place 28)")
WHY_SLIDE_TOP = ("top row of the register: the cell that becomes quotient slot p exists only when a committed last "
                 "trial left V < B and the slot's 'seen' flag follows from the quotient digits (see "
                 "PlaceReach.top_pairs)")
WHY_EQ_FLAG = ("EQ{s}: the flag of a comparison cell is a fresh equality with the phase s places back, so a cell "
               "enters EQ0 with flag 0, and enters EQ1 with flag 1 only when its digit is 0 (the EQ0 flag says it "
               "equals 0)")
WHY_EQ_SUMMARY_ORDER = ("EQ{s}: a phase's summary has only seen the shifts below s (blank only before EQ0, "
                        "none/zero only from EQ0 on), so S_j with j > s and the blank summary cannot enter EQ{s}")
WHY_EQ_ZERO_PHASE = ("kdSz survives only at phase 0: a zero remainder at a phase p >= 1 has r_p = r_(p-1) = 0, so "
                     "EQ1 turns its summary into S1; at EQ{s} >= 2 only phase 0 still carries kdSz, and phase 0 "
                     "has no phase s back")
WHY_EQ_PERIOD = ("EQ{s}: the remainders are a deterministic sequence r -> 10 r mod B, so a phase that matches "
                 "shifts j < s and s matches every multiple of its period d (d | j and d | s); the summary S_j "
                 "that EQ{s} sees is the largest matched shift below s, i.e. j = s - d with d | s; s - j does "
                 "not divide s here")
WHY_DECIDE_BLANK = "the blank summary is gone after EQ0 (every phase's summary becomes none or zero)"
WHY_DECIDE_POST = ("post needs an event at an earlier phase: a zero remainder or a repeat r_q = r_(q - s) makes "
                   "every later phase match a shift too (the sequence stays equal), so a later summary is never "
                   "none, and zero is only phase 0 which has no earlier phase")
WHY_STATUS_SEEN = ("seen = 0 means every quotient digit to its left (the integer part too) is 0, so no subtraction "
                   "happened and r_(20 + j) = 10^j r_20: a repeat or a zero event then needs r_20 = 0 (whose "
                   "digits are all 0), so a hidden digit is 0, and a nonzero r_20 < B < 1000 gives a nonzero "
                   "digit by phase 3, so phase 8 (the cut) has seen = 1")
WHY_SHOW_DECISION = ("the decision glyphs left at KS_SHOW are phase 0's (pre, or evZ which the first rule makes "
                     "the blank point) and phase 8's (cut only from slot 28's status C, which needs the decision "
                     "pre), so hPoint comes only from pre and hCut only from pre")
WHY_DELM_GONE = {
    constants.SERIAL_PREFIX_TRIAL: "register glyphs: KS_LZ turns every remainder cell (cells and trial cells) into ksr*",
    constants.SERIAL_PREFIX_CELL: "register glyphs: KS_LZ turns every remainder cell into ksr*",
    constants.SERIAL_PREFIX_LOADED_B: "raw divisor cells: KS_NLOAD turns every loaded cell into a register cell",
    constants.SERIAL_PREFIX_LOADED_A: "queue glyphs: every place's KS_SLIDE consumes the queue head",
    constants.SERIAL_PREFIX_HOLDER: "snapshot holders: KS_SNAP{j} turns phase j's holders into comparison cells",
    constants.SERIAL_PREFIX_QUOTIENT: "quotient slots: KS_SHOW rewrites every slot (QSREST and the slot 0/0 rules)",
    "kdfd": "fraction status glyphs: KS_SHOW's KFDALL rule rewrites every kdfd*",
    "kdS": "summaries: KS_DECIDE turns every summary into a decision",
}
WHY_DELM_SINGLE = {
    constants.SERIAL_GLYPH_RAW_CELL: "KS_DELX / KS_NLOAD consume every raw cell",
    constants.SERIAL_GLYPH_SLOT: "queue marker: consumed by its place's KS_SLIDE",
    constants.SERIAL_GLYPH_ZERO_SLOT: "queue marker: consumed by its place's KS_SLIDE",
    div_serial.ready(constants.SERIAL_GLYPH_SLOT): "queue marker: consumed by its place's KS_SLIDE",
    div_serial.ready(constants.SERIAL_GLYPH_ZERO_SLOT): "queue marker: consumed by its place's KS_SLIDE",
    constants.SERIAL_GLYPH_END: "KS_FIN turns the end glyph into its zero / nonzero form",
    constants.SERIAL_GLYPH_END_REMAINDER: "KS_FIN turns the end glyph into its zero / nonzero form",
    constants.SERIAL_GLYPH_MARKER: "KS_SHOW's marker rules rewrite every marker",
    constants.SERIAL_GLYPH_POINT: "KS_SHOW's point rules rewrite every point",
    constants.SERIAL_GLYPH_R: "KS_SHOW's 'r' rules rewrite every r",
}

DELM_SURVIVOR_PREFIXES = (
    "kdD", "kdc", constants.SERIAL_GLYPH_END_ZERO, constants.SERIAL_GLYPH_END_NONZERO,
    constants.SERIAL_GLYPH_END_REMAINDER_ZERO, constants.SERIAL_GLYPH_END_REMAINDER_NONZERO,
    constants.SERIAL_GLYPH_EXACT, constants.SERIAL_GLYPH_STRIPPED, constants.SERIAL_PREFIX_FRACTION,
    constants.SERIAL_GLYPH_NO_POINT, constants.SERIAL_GLYPH_NO_R, constants.SERIAL_GLYPH_REM_UNSEEN,
    constants.SERIAL_PREFIX_REM_SEEN, constants.SERIAL_GLYPH_REM_ZERO)


def real_mappings(defined, lookup):
    """Return the defined non-identity mappings of a lookup.

    Args:
        defined: {lookup: set of (glyph, outputs)}.
        lookup: lookup name.
    """
    try:
        return {mapping for mapping in defined.get(lookup, set()) if mapping[1] != (mapping[0],)}
    except Exception as error:
        raise RuntimeError(f"real_mappings({lookup}) failed: {error}") from error


def token_mapping(lookup):
    """Return the one token mapping of a gated pass.

    Args:
        lookup: gated lookup name.
    """
    try:
        index = PASS_INDEX[lookup]
        last = index == GATED_PASSES - 1
        return (token_glyph(index), () if last else (token_glyph(index + 1),))
    except Exception as error:
        raise RuntimeError(f"token_mapping({lookup}) failed: {error}") from error


def is_token(glyph):
    """Return True for a completion token glyph.

    Args:
        glyph: glyph name.
    """
    try:
        return glyph.startswith(constants.SERIAL_PREFIX_TOKEN)
    except Exception as error:
        raise RuntimeError(f"is_token({glyph}) failed: {error}") from error


def summary_shift(glyph):
    """Return the shift s of a summary glyph kdS{s} (1..8), or None.

    Args:
        glyph: glyph name.
    """
    try:
        for shift in range(1, FRACTION_PLACES + 1):
            if glyph == div_grid.summary_glyph(str(shift)):
                return shift
        return None
    except Exception as error:
        raise RuntimeError(f"summary_shift({glyph}) failed: {error}") from error


def comparison_claim(shift, mapping):
    """Return the reason a KS_EQ{shift} mapping can never fire, or None.

    Args:
        shift: 0..8.
        mapping: (input glyph, (output glyph,)).
    """
    try:
        glyph, outputs = mapping
        output = outputs[0] if outputs else None
        for value in DIGITS:
            if glyph == div_grid.remainder_cell(value, 1) and output == div_grid.remainder_cell(value, 0):
                if shift == 0 or (shift == 1 and value != 0):
                    return WHY_EQ_FLAG.format(s=shift)
        input_shift = summary_shift(glyph)
        blank = constants.SERIAL_GLYPH_SUMMARY_BLANK
        if glyph == blank or glyph in (div_grid.summary_glyph(constants.KDIV_SUMMARY_NONE),
                                       div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO)) or input_shift:
            if shift == 0:
                return None if glyph == blank else WHY_EQ_SUMMARY_ORDER.format(s=shift)
            if glyph == blank or (input_shift and input_shift > shift):
                return WHY_EQ_SUMMARY_ORDER.format(s=shift)
            if glyph == div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO) and shift >= 2:
                return WHY_EQ_ZERO_PHASE.format(s=shift)
            if input_shift and input_shift < shift and shift % (shift - input_shift) != 0:
                return WHY_EQ_PERIOD.format(s=shift)
        return None
    except Exception as error:
        raise RuntimeError(f"comparison_claim({shift}, {mapping}) failed: {error}") from error


def decide_claim(mapping):
    """Return the reason a KS_DECIDE mapping can never fire, or None.

    Args:
        mapping: (summary glyph, (decision glyph,)).
    """
    try:
        glyph, outputs = mapping
        if glyph == constants.SERIAL_GLYPH_SUMMARY_BLANK:
            return WHY_DECIDE_BLANK
        if outputs == (div_grid.decision_glyph(constants.KDIV_DECISION_POST),) and glyph in (
                div_grid.summary_glyph(constants.KDIV_SUMMARY_NONE), div_grid.summary_glyph(constants.KDIV_SUMMARY_ZERO)):
            return WHY_DECIDE_POST
        return None
    except Exception as error:
        raise RuntimeError(f"decide_claim({mapping}) failed: {error}") from error


def status_claim(mapping):
    """Return the reason a KS_STATUS mapping can never fire, or None.

    Args:
        mapping: (slot glyph, (status glyph,)).
    """
    try:
        glyph, outputs = mapping
        for digit in DIGITS:
            if glyph == slot_glyph(digit, 0):
                if outputs == (div_grid.fraction_holder(digit, constants.KDIV_STATUS_CUT),):
                    return WHY_STATUS_SEEN
                if digit and outputs == (div_grid.fraction_holder(digit, constants.KDIV_STATUS_HIDDEN),):
                    return WHY_STATUS_SEEN
        return None
    except Exception as error:
        raise RuntimeError(f"status_claim({mapping}) failed: {error}") from error


def show_claim(mapping):
    """Return the reason a KS_SHOW mapping can never fire, or None.

    Args:
        mapping: (decision glyph, (output glyph,)).
    """
    try:
        glyph, outputs = mapping
        pre = div_grid.decision_glyph(constants.KDIV_DECISION_PRE)
        decisions = [div_grid.decision_glyph(state) for state in (
            constants.KDIV_DECISION_ZERO, constants.KDIV_DECISION_POST)]
        decisions += [div_grid.decision_glyph(div_grid.repeat_decision(shift)) for shift in range(1, FRACTION_PLACES + 1)]
        if glyph in decisions and outputs in ((inventory.HIDDEN_POINT,), (constants.KDIV_HIDDEN_CUT,)):
            return WHY_SHOW_DECISION
        return None
    except Exception as error:
        raise RuntimeError(f"show_claim({mapping}) failed: {error}") from error


def delete_claim(mapping):
    """Return the reason a KS_DELM mapping can never fire (the glyph is gone before KS_DELM), or None.

    Args:
        mapping: (glyph, outputs).
    """
    try:
        glyph = mapping[0]
        if is_token(glyph) or glyph.startswith(DELM_SURVIVOR_PREFIXES):
            return None
        for prefix, reason in WHY_DELM_GONE.items():
            if glyph.startswith(prefix):
                return reason
        return WHY_DELM_SINGLE.get(glyph)
    except Exception as error:
        raise RuntimeError(f"delete_claim({mapping}) failed: {error}") from error


def register_claim(lookup, mapping, reachable):
    """Return the reason a SLIDE / RIPPLE / COMMIT mapping the model never writes is unreachable.

    Args:
        lookup: lookup name.
        mapping: (glyph, outputs).
        reachable: the model's set for the lookup.
    """
    try:
        glyph, outputs = mapping
        if lookup.startswith(constants.LOOKUP_SERIAL_RIPPLE):
            trial_index = int(lookup.rsplit("_", 1)[1])
            if trial_index == 0 and glyph.startswith(constants.SERIAL_PREFIX_TRIAL):
                return WHY_RIPPLE_NO_TRIAL
            if trial_index == 2 and glyph.startswith(constants.SERIAL_PREFIX_TRIAL) and outputs and \
                    outputs[0].startswith(constants.SERIAL_PREFIX_TRIAL):
                return WHY_RIPPLE_REPEAT
        if lookup.startswith(constants.LOOKUP_SERIAL_SLIDE):
            if outputs and outputs[0].startswith(constants.SERIAL_PREFIX_QUOTIENT):
                return WHY_SLIDE_TOP
            if glyph.startswith((constants.SERIAL_GLYPH_SLOT, constants.SERIAL_GLYPH_ZERO_SLOT,
                                 constants.SERIAL_PREFIX_LOADED_A)):
                return WHY_SLIDE_QUEUE
        return WHY_TRANSDUCER
    except Exception as error:
        raise RuntimeError(f"register_claim({lookup}) failed: {error}") from error


def serial_claims(defined):
    """Return {lookup: {(input glyph, output tuple): reason}} for the serial lookups: every defined non-identity
    mapping the arithmetic can never write. A mapping the model writes that the font does not define is an error
    in the model (it raises).

    Args:
        defined: {lookup name: set of defined (input, outputs)} (test_coverage.extract_program).
    """
    try:
        claims = {}
        for lookup in SERIAL_LOOKUPS:
            real = real_mappings(defined, lookup)
            claimed = {}
            token = token_mapping(lookup)
            for mapping in real:
                if is_token(mapping[0]) and mapping != token:
                    claimed[mapping] = WHY_TOKEN
            model = None
            if lookup.startswith((constants.LOOKUP_SERIAL_SLIDE, constants.LOOKUP_SERIAL_RIPPLE,
                                  constants.LOOKUP_SERIAL_COMMIT)):
                place, trial_index = parse_register_lookup(lookup)
                if lookup.startswith(constants.LOOKUP_SERIAL_SLIDE):
                    model = {mapping for mapping in slide_mappings(place) if mapping[1] != (mapping[0],)}
                else:
                    ripple, commit = trial_mappings(place, trial_index)
                    model = ripple if lookup.startswith(constants.LOOKUP_SERIAL_RIPPLE) else commit
                model = set(model) | {token}
                outside = sorted(model - real)
                if outside:
                    raise ValueError(f"the model writes {len(outside)} {lookup} mappings the font does not "
                                     f"define: {outside[:3]}")
                for mapping in real - model:
                    if mapping not in claimed:
                        claimed[mapping] = register_claim(lookup, mapping, model)
            else:
                for mapping in real:
                    if mapping in claimed or is_token(mapping[0]):
                        continue
                    reason = finite_claim(lookup, mapping)
                    if reason:
                        claimed[mapping] = reason
            claims[lookup] = claimed
        return claims
    except Exception as error:
        raise RuntimeError(f"serial_claims failed: {error}") from error


def parse_register_lookup(lookup):
    """Return (place, trial index or None) of KS_SLIDE{p}, KS_RIPPLE{p}_{t} or KS_COMMIT{p}_{t}.

    Args:
        lookup: lookup name.
    """
    try:
        digits = lookup[len(constants.LOOKUP_SERIAL_SLIDE):] if lookup.startswith(constants.LOOKUP_SERIAL_SLIDE) \
            else lookup[len(constants.LOOKUP_SERIAL_RIPPLE):]
        if "_" in digits:
            place_text, trial_text = digits.split("_")
            return int(place_text), int(trial_text)
        return int(digits), None
    except Exception as error:
        raise RuntimeError(f"parse_register_lookup({lookup}) failed: {error}") from error


def finite_claim(lookup, mapping):
    """Return the reason a mapping of the finite passes (EQ, DECIDE, STATUS, SHOW, DELM) can never fire, or None.

    Args:
        lookup: lookup name.
        mapping: (glyph, outputs).
    """
    try:
        if lookup.startswith(constants.LOOKUP_SERIAL_EQ):
            return comparison_claim(int(lookup[len(constants.LOOKUP_SERIAL_EQ):]), mapping)
        if lookup == constants.LOOKUP_SERIAL_DECIDE:
            return decide_claim(mapping)
        if lookup == constants.LOOKUP_SERIAL_STATUS:
            return status_claim(mapping)
        if lookup == constants.LOOKUP_SERIAL_SHOW:
            return show_claim(mapping)
        if lookup == constants.LOOKUP_SERIAL_DELM:
            return delete_claim(mapping)
        return None
    except Exception as error:
        raise RuntimeError(f"finite_claim({lookup}) failed: {error}") from error
