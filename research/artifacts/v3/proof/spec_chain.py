"""The extended slice: the whole v2 + / - grammar (D52) on a bare line, as MDDs.

A CHAIN SHAPE fixes the operand count (2..M), every operand's integer and fraction length, the
operators and the optional leading sign:

    [' ' s] n op n [op n [op n]] =      n = digit{i} ['.' digit{f}],  op in + - U+2212,  s in - U+2212

(RT5-B1: a leading sign needs a space before it, so a signed line starts with one space.) Every
digit is a free variable. Whether a shape computes at all (more than W integer digits, the hyphen
guard on two ASCII '-' operators, ...) does not depend on the digit values; it is read from
testlib's Oracle on one probe line of the shape. The RESULT of a computing shape is specified here
by exact arithmetic: with scale = the longest fraction, every operand is an integer of
10^-scale units; P = the sum of the positive terms, N = the sum of the negative ones (multi-operand
ripple, carries up to M-1), and the result is sign(P - N) and |P - N| (the borrow ripple of spec.py),
written as [-] integer part (no leading zeros, at least one digit) ['.' scale digits], never -0.

Variables are ordered by column (10^-scale first), then by operand, as in spec.py.
"""

import mdd
import proof_constants as pc
import spec

FALSE = mdd.FALSE
TRUE = mdd.TRUE
POINT_CHAR = pc.constants.CHAR_PERIOD
SPACE_CHAR = pc.constants.CHAR_SPACE
PROBE_DIGIT = 1


class ChainShape:
    """One layout of the extended slice."""

    def __init__(self, operands, operators, sign_char, oracle):
        """Create the shape, its variable order, and decide (with the oracle) whether it computes.

        Args:
            operands: list of (integer length, fraction length), left to right.
            operators: operator characters between the operands.
            sign_char: leading sign ('-' or U+2212) or None.
            oracle: testlib Oracle of the font's widths.
        """
        try:
            self.operands = list(operands)
            self.operators = list(operators)
            self.sign_char = sign_char
            self.scale = max(fraction for _integer, fraction in self.operands)
            self.levels = {}
            top = max(integer for integer, _fraction in self.operands)
            level = 0
            for column in range(-self.scale, top):
                for operand_index, (integer, fraction) in enumerate(self.operands):
                    if -fraction <= column < integer:
                        self.levels[(operand_index, column)] = level
                        level += 1
            self.variable_count = level
            self.columns = range(-self.scale, top)
            probe = self.text_of([PROBE_DIGIT] * self.variable_count)
            self.overflow = not oracle.expressions(probe)
        except Exception as error:
            raise RuntimeError(f"ChainShape init failed: {error}") from error

    def specification(self, manager):
        """Return the ChainSpecification of this shape.

        Args:
            manager: MddManager.
        """
        try:
            return ChainSpecification(manager, self)
        except Exception as error:
            raise RuntimeError(f"specification failed: {error}") from error

    def label(self):
        """Return a short label such as ``s2.1+1m3.1`` (leading sign s / S, U+2212 shown as 'm')."""
        try:
            pieces = [] if self.sign_char is None else ["S" if self.sign_char == pc.constants.CHAR_MINUS else "s"]
            for operand_index, (integer, fraction) in enumerate(self.operands):
                if operand_index:
                    operator = self.operators[operand_index - 1]
                    pieces.append("m" if operator == pc.constants.CHAR_MINUS else operator)
                pieces.append(f"{integer}.{fraction}" if fraction else str(integer))
            return "".join(pieces)
        except Exception as error:
            raise RuntimeError(f"label failed: {error}") from error

    def items(self):
        """Return the symbolic line: characters and digit-variable levels, left to right."""
        try:
            items = [] if self.sign_char is None else [SPACE_CHAR, self.sign_char]
            for operand_index, (integer, fraction) in enumerate(self.operands):
                if operand_index:
                    items.append(self.operators[operand_index - 1])
                items.extend(self.levels[(operand_index, column)] for column in range(integer - 1, -1, -1))
                if fraction:
                    items.append(POINT_CHAR)
                    items.extend(self.levels[(operand_index, column)] for column in range(-1, -fraction - 1, -1))
            items.append(pc.EQUAL_CHAR)
            return items
        except Exception as error:
            raise RuntimeError(f"items failed: {error}") from error

    def text_of(self, assignment):
        """Return the concrete line for one assignment.

        Args:
            assignment: digit per level.
        """
        try:
            return "".join(pc.DIGIT_CHARS[assignment[item]] if isinstance(item, int) else item
                           for item in self.items())
        except Exception as error:
            raise RuntimeError(f"text_of failed: {error}") from error

    def term_signs(self):
        """Return +1 / -1 for every operand (the leading sign, then each operator)."""
        try:
            signs = [-1 if self.sign_char else 1]
            signs += [1 if operator == pc.constants.CHAR_PLUS else -1 for operator in self.operators]
            return signs
        except Exception as error:
            raise RuntimeError(f"term_signs failed: {error}") from error


def multi_sum(manager, digit_rows, column_count):
    """Return the digit partitions (units first, column_count + 1 of them) of a sum of operands.

    Args:
        manager: MddManager.
        digit_rows: list of operands, each a list of digit partitions (units first).
        column_count: number of columns.
    """
    try:
        carry = mdd.partition_constant(0)
        digits = []
        for column in range(column_count):
            total = carry
            for row in digit_rows:
                total = mdd.partition_combine(manager, mdd.summed, total, row[column])
            digits.append(mdd.partition_combine(manager, mdd.column_digit, total))
            carry = mdd.partition_combine(manager, mdd.column_carry, total)
        digits.append(carry)
        return digits
    except Exception as error:
        raise RuntimeError(f"multi_sum failed: {error}") from error


class ChainSpecification:
    """Expected result of one chain shape: sign guard, magnitude digits, the point position."""

    def __init__(self, manager, shape):
        """Build the specification.

        Args:
            manager: MddManager.
            shape: ChainShape.
        """
        try:
            self.manager = manager
            self.shape = shape
            column_count = len(shape.columns) + len(shape.operands)
            rows = []
            for operand_index in range(len(shape.operands)):
                row = []
                for offset in range(column_count):
                    column = offset - shape.scale
                    level = shape.levels.get((operand_index, column))
                    row.append(mdd.partition_of_variable(manager, level) if level is not None
                               else mdd.partition_constant(0))
                rows.append(row)
            signs = shape.term_signs()
            positive = multi_sum(manager, [row for row, sign in zip(rows, signs) if sign > 0], column_count)
            negative_rows = [row for row, sign in zip(rows, signs) if sign < 0]
            negative = (multi_sum(manager, negative_rows, column_count) if negative_rows
                        else [mdd.partition_constant(0)] * (column_count + 1))
            forward_digits, forward_borrow = spec.ripple(manager, positive, negative, -1)
            backward_digits, _backward_borrow = spec.ripple(manager, negative, positive, -1)
            self.negative = forward_borrow.get(-1, FALSE)
            self.magnitude = []
            for forward, backward in zip(forward_digits, backward_digits):
                chosen = {}
                for value, guard in forward.items():
                    chosen[value] = manager.disjunction(chosen.get(value, FALSE), manager.difference(guard, self.negative))
                for value, guard in backward.items():
                    chosen[value] = manager.disjunction(chosen.get(value, FALSE), manager.conjunction(guard, self.negative))
                self.magnitude.append({value: guard for value, guard in chosen.items() if guard != FALSE})
            self.nonzero = [manager.disjunction_all(guard for value, guard in digit.items() if value != 0)
                            for digit in self.magnitude]
            self.integer_lengths = self.build_integer_lengths()
            self.result_length = self.build_result_length()
        except Exception as error:
            raise RuntimeError(f"ChainSpecification({shape.label()}) failed: {error}") from error

    def build_integer_lengths(self):
        """Return the partition of the number of integer-part digits shown (at least 1)."""
        try:
            manager = self.manager
            scale = self.shape.scale
            lengths = {}
            above_zero = TRUE
            for offset in range(len(self.magnitude) - 1, scale - 1, -1):
                if offset == scale:
                    significant = above_zero
                else:
                    significant = manager.conjunction(self.nonzero[offset], above_zero)
                    above_zero = manager.difference(above_zero, self.nonzero[offset])
                if significant != FALSE:
                    lengths[offset - scale + 1] = manager.disjunction(lengths.get(offset - scale + 1, FALSE),
                                                                      significant)
            return lengths
        except Exception as error:
            raise RuntimeError(f"build_integer_lengths failed: {error}") from error

    def build_result_length(self):
        """Return the partition of len(result text) (0 when the shape does not compute)."""
        try:
            manager = self.manager
            if self.shape.overflow:
                return {0: TRUE}
            fraction_part = self.shape.scale + 1 if self.shape.scale else 0
            lengths = {}
            for integer_length, integer_guard in self.integer_lengths.items():
                for sign_guard, extra in ((self.negative, 1), (manager.negation(self.negative), 0)):
                    joint = manager.conjunction(integer_guard, sign_guard)
                    if joint != FALSE:
                        length = extra + integer_length + fraction_part
                        lengths[length] = manager.disjunction(lengths.get(length, FALSE), joint)
            return lengths
        except Exception as error:
            raise RuntimeError(f"build_result_length failed: {error}") from error

    def expected_char_guard(self, result_length, index, character):
        """Return the guard under which result character ``index`` is ``character`` (length fixed).

        Args:
            result_length: the result text's length (the caller restricts to that length's guard).
            index: 0-based index from the left of the result text.
            character: one character.
        """
        try:
            manager = self.manager
            scale = self.shape.scale
            fraction_part = scale + 1 if scale else 0
            guard = FALSE
            for sign_guard, extra in ((self.negative, 1), (manager.negation(self.negative), 0)):
                integer_length = result_length - extra - fraction_part
                if integer_length < 1:
                    continue
                if extra and index == 0:
                    if character == pc.NEGATIVE_SIGN_CHAR:
                        guard = manager.disjunction(guard, sign_guard)
                    continue
                position = index - extra
                if position < integer_length:
                    offset = scale + integer_length - 1 - position
                elif position == integer_length:
                    if character == POINT_CHAR:
                        guard = manager.disjunction(guard, sign_guard)
                    continue
                else:
                    offset = scale - (position - integer_length)
                if character in pc.DIGIT_CHARS and 0 <= offset < len(self.magnitude):
                    guard = manager.disjunction(guard, manager.conjunction(
                        sign_guard, self.magnitude[offset].get(int(character), FALSE)))
            return guard
        except Exception as error:
            raise RuntimeError(f"expected_char_guard failed: {error}") from error

    def evaluate_result(self, assignment):
        """Return the expected result text for one assignment (reads the MDDs, for cross-checks).

        Args:
            assignment: digit per level.
        """
        try:
            manager = self.manager
            for length, guard in self.result_length.items():
                if manager.evaluate(guard, assignment):
                    break
            else:
                raise ValueError("no result length covers the assignment")
            characters = []
            for index in range(length):
                for character in pc.NEGATIVE_SIGN_CHAR + POINT_CHAR + pc.DIGIT_CHARS:
                    if manager.evaluate(self.expected_char_guard(length, index, character), assignment):
                        characters.append(character)
                        break
                else:
                    raise ValueError(f"no character at result index {index}")
            return "".join(characters)
        except Exception as error:
            raise RuntimeError(f"evaluate_result failed: {error}") from error

    def roots(self):
        """Return every MDD root of the specification (for size reporting)."""
        try:
            roots = [self.negative] + list(self.nonzero) + list(self.result_length.values())
            for digit in self.magnitude:
                roots.extend(digit.values())
            return roots
        except Exception as error:
            raise RuntimeError(f"roots failed: {error}") from error
