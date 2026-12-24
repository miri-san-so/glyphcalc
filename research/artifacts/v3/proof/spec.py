"""The proven slice of the language, and its specification as MDDs.

Slice (research/v3-proof.md §2): one line that is exactly ``A op B =`` with
    A, B   1..W digits each (leading zeros allowed), every digit a free variable 0..9
    op     '+', ASCII '-', or U+2212
plus, for a small-frame font, the OVERFLOW shapes where A or B has W+1 digits (no result).

A SHAPE fixes (len A, len B, op). Its digit variables are ordered column by column from the units
digit (a_0, b_0, a_1, b_1, ...): the MDD reads the operands the way a carry propagates, which keeps
every diagram linear in W (research/v3-proof.md §4 explains why a left-to-right order cannot).

Specification: the line followed by the exact result of integer arithmetic, written as decimal
text without leading zeros and with '-' (ASCII hyphen) when negative, i.e.
``text + str(int(A) op int(B))``; an overflow shape is followed by nothing, or, in a `=?` build (v3 item 2.8,
D57: the `=` is recognised but gets no result), by constants.QMARK_SENTINEL only (prove_addsub.load_display shows
the `=?` glyphs as '=' plus that sentinel). testlib's Oracle says the same thing on this slice (render with
mark_qmark for a `=?` build); check_spec_against_oracle tests that.
"""

import mdd
import proof_constants as pc

FALSE = mdd.FALSE
TRUE = mdd.TRUE


class Shape:
    """One layout of the slice: operand lengths and operator."""

    def __init__(self, left_length, right_length, operator_char, overflow_width=None, qmark=False):
        """Create a shape and its variable order.

        Args:
            left_length: digits of A.
            right_length: digits of B.
            operator_char: '+', '-' or U+2212.
            overflow_width: W when an operand longer than W must give no result, else None.
            qmark: True for a `=?` build: an overflow shape's '=' shows the mark (QMARK_SENTINEL), no result.
        """
        try:
            self.left_length = left_length
            self.right_length = right_length
            self.operator_char = operator_char
            self.overflow = overflow_width is not None and max(left_length, right_length) > overflow_width
            self.marked_overflow = self.overflow and bool(qmark)
            self.left_levels = {}
            self.right_levels = {}
            level = 0
            for column in range(max(left_length, right_length)):
                if column < left_length:
                    self.left_levels[column] = level
                    level += 1
                if column < right_length:
                    self.right_levels[column] = level
                    level += 1
            self.variable_count = level
        except Exception as error:
            raise RuntimeError(f"Shape init failed: {error}") from error

    def specification(self, manager):
        """Return the Specification of this shape.

        Args:
            manager: MddManager.
        """
        try:
            return Specification(manager, self)
        except Exception as error:
            raise RuntimeError(f"specification failed: {error}") from error

    def label(self):
        """Return a short label such as ``3+2`` (U+2212 shown as 'm')."""
        try:
            symbol = "m" if self.operator_char == pc.constants.CHAR_MINUS else self.operator_char
            return f"{self.left_length}{symbol}{self.right_length}"
        except Exception as error:
            raise RuntimeError(f"label failed: {error}") from error

    def items(self):
        """Return the symbolic line: characters and digit-variable levels, left to right."""
        try:
            left = [self.left_levels[column] for column in range(self.left_length - 1, -1, -1)]
            right = [self.right_levels[column] for column in range(self.right_length - 1, -1, -1)]
            return left + [self.operator_char] + right + [pc.EQUAL_CHAR]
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


def operand_partitions(manager, levels, columns):
    """Return the digit partition of every column (constant 0 above the operand's length).

    Args:
        manager: MddManager.
        levels: dict column -> level.
        columns: number of columns.
    """
    try:
        return [mdd.partition_of_variable(manager, levels[column]) if column in levels else mdd.partition_constant(0)
                for column in range(columns)]
    except Exception as error:
        raise RuntimeError(f"operand_partitions failed: {error}") from error


def ripple(manager, first_digits, second_digits, sign):
    """Return (digit partitions, final carry partition) of first + sign * second, column by column.

    Args:
        manager: MddManager.
        first_digits: list of partitions, units first.
        second_digits: list of partitions, units first.
        sign: +1 (carry) or -1 (borrow).
    """
    try:
        carry = mdd.partition_constant(0)
        digits = []
        for first, second in zip(first_digits, second_digits):
            total = mdd.partition_combine(manager, mdd.summed, first, mdd.signed_partition(manager, second, sign),
                                          carry)
            digits.append(mdd.partition_combine(manager, mdd.column_digit, total))
            carry = mdd.partition_combine(manager, mdd.column_carry, total)
        return digits, carry
    except Exception as error:
        raise RuntimeError(f"ripple failed: {error}") from error


class Specification:
    """The expected result of one shape as MDDs: sign guard, magnitude digits, result length."""

    def __init__(self, manager, shape):
        """Build the specification.

        Args:
            manager: MddManager.
            shape: Shape.
        """
        try:
            self.manager = manager
            self.shape = shape
            columns = max(shape.left_length, shape.right_length)
            left = operand_partitions(manager, shape.left_levels, columns)
            right = operand_partitions(manager, shape.right_levels, columns)
            if shape.operator_char == pc.constants.CHAR_PLUS:
                digits, carry = ripple(manager, left, right, 1)
                self.magnitude = digits + [carry]
                self.negative = FALSE
            else:
                forward_digits, forward_borrow = ripple(manager, left, right, -1)
                backward_digits, _backward_borrow = ripple(manager, right, left, -1)
                self.negative = forward_borrow.get(-1, FALSE)
                self.magnitude = []
                for forward, backward in zip(forward_digits, backward_digits):
                    chosen = {}
                    for value, guard in forward.items():
                        chosen[value] = manager.disjunction(chosen.get(value, FALSE),
                                                           manager.difference(guard, self.negative))
                    for value, guard in backward.items():
                        chosen[value] = manager.disjunction(chosen.get(value, FALSE),
                                                           manager.conjunction(guard, self.negative))
                    self.magnitude.append({value: guard for value, guard in chosen.items() if guard != FALSE})
            self.nonzero = [manager.disjunction_all(guard for value, guard in digit.items() if value != 0)
                            for digit in self.magnitude]
            self.result_length = self.build_result_length()
        except Exception as error:
            raise RuntimeError(f"Specification({shape.label()}) failed: {error}") from error

    def build_result_length(self):
        """Return the partition of len(result text) (0 for an overflow shape, 1 (the `=?` sentinel) for a marked one)."""
        try:
            manager = self.manager
            if self.shape.marked_overflow:
                return {len(pc.constants.QMARK_SENTINEL): TRUE}
            if self.shape.overflow:
                return {0: TRUE}
            lengths = {}
            above_zero = TRUE
            for column in range(len(self.magnitude) - 1, -1, -1):
                if column == 0:
                    significant = above_zero
                else:
                    significant = manager.conjunction(self.nonzero[column], above_zero)
                    above_zero = manager.difference(above_zero, self.nonzero[column])
                if significant == FALSE:
                    continue
                for sign_guard, extra in ((self.negative, 1), (manager.negation(self.negative), 0)):
                    joint = manager.conjunction(significant, sign_guard)
                    if joint != FALSE:
                        length = column + 1 + extra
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
            if self.shape.marked_overflow:
                return TRUE if index == 0 and character == pc.constants.QMARK_SENTINEL else FALSE
            guard = FALSE
            if index == 0 and character == pc.NEGATIVE_SIGN_CHAR:
                guard = self.negative
            if character in pc.DIGIT_CHARS:
                value = int(character)
                column = result_length - 1 - index
                if 0 <= column < len(self.magnitude):
                    guard = manager.disjunction(guard, manager.difference(
                        self.magnitude[column].get(value, FALSE), self.negative))
                if index >= 1 and 0 <= column < len(self.magnitude):
                    guard = manager.disjunction(guard, manager.conjunction(
                        self.magnitude[column].get(value, FALSE), self.negative))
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
                for character in pc.NEGATIVE_SIGN_CHAR + pc.DIGIT_CHARS + pc.constants.QMARK_SENTINEL:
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


def slice_shapes(width, overflow_width=None, operator_chars=pc.OPERATOR_CHARS, qmark=False):
    """Return every shape with operands of 1..width digits (and W+1 overflow shapes if asked).

    Args:
        width: largest operand length proven.
        overflow_width: the font's W, to add the shapes with one operand of W+1 digits; or None.
        operator_chars: operators to include.
        qmark: True for a `=?` build (prove_addsub.display_has_qmark): overflow shapes expect the mark.
    """
    try:
        shapes = []
        top = width if overflow_width is None else max(width, overflow_width + 1)
        for operator_char in operator_chars:
            for left_length in range(1, top + 1):
                for right_length in range(1, top + 1):
                    longest = max(left_length, right_length)
                    if longest <= width or (overflow_width is not None and longest == overflow_width + 1
                                            and min(left_length, right_length) <= width):
                        shapes.append(Shape(left_length, right_length, operator_char, overflow_width, qmark))
        return shapes
    except Exception as error:
        raise RuntimeError(f"slice_shapes failed: {error}") from error
