"""v2 input policy (the Oracle) for decimals, a negative first operand and + / - chains.

This states, independently of any GSUB program, what a v2 GlyphCalc font must show. It extends
``glyphcalc/tests/testlib.Oracle`` (v1 + D36) and is switchable per feature, so each prototype
font can be checked against exactly the features it implements.

Additive expression (+ and -), read right to left from its '=' exactly as the font's TAG pass does:

    chain    = [sign] number (addop number){1..M-1} '='
    number   = digit{1..WI} ( '.' digit{1..F} )?      a point needs a digit on both sides
    addop    = '+' | '-' | U+2212
    sign     = '-' | U+2212                           only when FEATURE_NEGATIVE_FIRST is on

  * The chain is maximal: an addop with an ASCII digit right before it is an operator, so it always
    extends the chain to the left. A chain with more than M operands has no result (the font tags at
    most M operands and the leftmost tagged one then has an operator as its left neighbour).
  * The leftmost element (the sign if there is one, else the first digit) must pass the v1 left
    boundary rule (loose or strict, and "a digit then 1..K spaces" invalidates).
  * FEATURE_HYPHEN_GUARD: two consecutive operators that are both ASCII hyphen-minus give no result
    (`2024-12-23=`, `555-123-4567=`); U+2212 or a '+' in between computes (`10\u22122\u22123=`, `12-4+7=`).
  * Result: the exact decimal value; scale = the largest fraction length among the operands
    (`1.50+2.5=4.00`, `0.1+0.2=0.3`); no leading zeros except one before the point; '-' only when the
    value is not zero (`0.5-0.5=0.0`).

Multiplicative expressions are v1: ``A op d =`` with A of 1..N ASCII digits (no point, no sign, no
chain) and d one digit.

Right guard of a computed '=' (v1 + v2): no result when '=' is followed by a digit or '=', or
(FEATURE_SIGN_GUARD) by a sign and a digit, or by a point and a digit (`3-5=-2`, `2+2=.5`), or by
1..K space-like characters and then such a number, unless that number is the leftmost element of
another expression that the font tags (a sign or digit starting a well-formed chain of at most M
operands whose own '=' is not guarded, or a v1 multiplicative expression that fits).
"""

import decimal

import syntax_constants as names
from syntax_constants import constants
import testlib  # glyphcalc/tests/testlib.py

DECIMAL_CONTEXT = decimal.Context(prec=1000)


class AdditiveChain:
    """A parsed + / - chain: operands and operators left to right, the sign and the positions."""

    def __init__(self, operands, operators, sign_char, start_index, end_index):
        """Store the parse.

        Args:
            operands: list of (integer digits, fraction digits) tuples, left to right.
            operators: list of operator characters, left to right (len(operands) - 1 of them).
            sign_char: the leading sign character or None.
            start_index: index of the leftmost element (sign or first digit).
            end_index: index right after the '='.
        """
        try:
            self.operands = operands
            self.operators = operators
            self.sign_char = sign_char
            self.start_index = start_index
            self.end_index = end_index
        except Exception as error:
            raise RuntimeError(f"AdditiveChain init failed: {error}") from error


class OracleV2(testlib.Oracle):
    """Reference implementation of the v2 input policy."""

    def __init__(self, max_digits=names.DEFAULT_MUL_DIGITS, boundary_mode=constants.BOUNDARY_LOOSE,
                 decomposes=True, integer_digits=names.DEFAULT_ROD_COUNT, fraction_digits=0,
                 chain_operands=2, features=()):
        """Store the policy parameters.

        Args:
            max_digits: N, operand width of x and /.
            boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
            decomposes: see testlib.is_covered.
            integer_digits: WI, integer digits per + / - operand.
            fraction_digits: F, fraction digits per + / - operand (0: no decimals).
            chain_operands: M, operands per + / - chain (2: pairs only).
            features: iterable of FEATURE_* names that are switched on.
        """
        try:
            super().__init__(testlib.OperandWidths(max_digits, integer_digits), boundary_mode, decomposes)
            self.integer_digits = int(integer_digits)
            self.fraction_digits = int(fraction_digits)
            self.chain_operands = int(chain_operands)
            self.features = frozenset(features)
            if self.fraction_digits and names.FEATURE_DECIMALS not in self.features:
                raise ValueError("fraction_digits > 0 needs FEATURE_DECIMALS")
        except Exception as error:
            raise RuntimeError(f"OracleV2 init failed: {error}") from error

    def has(self, feature):
        """Return True if a FEATURE_* switch is on.

        Args:
            feature: FEATURE_* name.
        """
        try:
            return feature in self.features
        except Exception as error:
            raise RuntimeError(f"has({feature}) failed: {error}") from error

    def parse_number_left(self, text, end):
        """Parse the number that ends right before ``end``; return ((int, frac), start) or None.

        Args:
            text: the whole line.
            end: index right after the last digit.
        """
        try:
            cursor = end
            while cursor > 0 and text[cursor - 1] in names.ASCII_DIGITS:
                cursor -= 1
            if cursor == end:
                return None
            right_digits = text[cursor:end]
            if self.has(names.FEATURE_DECIMALS) and cursor >= 2 and text[cursor - 1] == names.CHAR_POINT \
                    and text[cursor - 2] in names.ASCII_DIGITS:
                point_index = cursor - 1
                cursor = point_index
                while cursor > 0 and text[cursor - 1] in names.ASCII_DIGITS:
                    cursor -= 1
                return (text[cursor:point_index], right_digits), cursor
            return (right_digits, ""), cursor
        except Exception as error:
            raise RuntimeError(f"parse_number_left failed: {error}") from error

    def parse_additive(self, text, equal_index):
        """Return the maximal AdditiveChain that ends at the '=' at ``equal_index``, or None.

        Args:
            text: the whole line.
            equal_index: index of the '='.
        """
        try:
            operands, operators = [], []
            end = equal_index
            while True:
                parsed = self.parse_number_left(text, end)
                if parsed is None:
                    return None
                operand, start = parsed
                operands.insert(0, operand)
                if start >= 2 and text[start - 1] in names.ADDITIVE_OPERATOR_CHARS \
                        and text[start - 2] in names.ASCII_DIGITS:
                    operators.insert(0, text[start - 1])
                    end = start - 1
                    continue
                break
            if len(operands) < 2:
                return None
            sign_char = None
            if self.has(names.FEATURE_NEGATIVE_FIRST) and start >= 1 and text[start - 1] in names.SIGN_CHARS:
                sign_char = text[start - 1]
                start -= 1
            return AdditiveChain(operands, operators, sign_char, start, equal_index + 1)
        except Exception as error:
            raise RuntimeError(f"parse_additive failed: {error}") from error

    def chain_is_taggable(self, chain):
        """Return True if the font's TAG pass tags this chain.

        TAG counts operands (at most M) and fraction digits (a point is only tagged when 1..F digits
        follow it), but it knows nothing about integer widths and the hyphen guard (CONFIRM checks
        those), so a chain that is too wide still releases the '= spaces' guard (D36 policy).

        Args:
            chain: AdditiveChain.
        """
        try:
            limit = self.chain_operands if self.has(names.FEATURE_CHAINS) else 2
            if any(len(fraction_part) > self.fraction_digits for _integer, fraction_part in chain.operands):
                return False
            return len(chain.operands) <= limit
        except Exception as error:
            raise RuntimeError(f"chain_is_taggable failed: {error}") from error

    def chain_is_valid(self, chain):
        """Return True if a taggable chain also has valid widths and passes the hyphen guard.

        Args:
            chain: AdditiveChain.
        """
        try:
            if not self.chain_is_taggable(chain):
                return False
            for integer_part, fraction_part in chain.operands:
                if not 1 <= len(integer_part) <= self.integer_digits:
                    return False
                if len(fraction_part) > self.fraction_digits:
                    return False
            if self.has(names.FEATURE_HYPHEN_GUARD):
                for left_operator, right_operator in zip(chain.operators, chain.operators[1:]):
                    if left_operator == constants.CHAR_HYPHEN and right_operator == constants.CHAR_HYPHEN:
                        return False
            return True
        except Exception as error:
            raise RuntimeError(f"chain_is_valid failed: {error}") from error

    def number_follows(self, text, index):
        """Return True if a number-like sequence starts at ``index``: [sign] [point] digit (v2 guard).

        Without FEATURE_SIGN_GUARD only a digit counts (the v1 guard).

        Args:
            text: the whole line.
            index: index to look at.
        """
        try:
            cursor = index
            if self.has(names.FEATURE_SIGN_GUARD):
                if cursor < len(text) and text[cursor] in names.SIGN_CHARS:
                    cursor += 1
                if cursor < len(text) and text[cursor] == names.CHAR_POINT:
                    cursor += 1
            return cursor < len(text) and text[cursor] in names.DIGIT_ANY_CHARS
        except Exception as error:
            raise RuntimeError(f"number_follows failed: {error}") from error

    def right_guard_ok(self, text, end):
        """Return True if what follows '=' (``end`` is just after it) allows a result.

        Args:
            text: the whole line.
            end: index right after the '='.
        """
        try:
            if end >= len(text):
                return True
            if text[end] == constants.CHAR_EQUAL or self.number_follows(text, end):
                return False
            if text[end] in constants.SPACE_LIKE_CHARS:
                space_count = 0
                while end + space_count < len(text) and text[end + space_count] in constants.SPACE_LIKE_CHARS:
                    space_count += 1
                after_spaces = end + space_count
                if space_count <= constants.MAX_GUARD_SPACES and self.number_follows(text, after_spaces) \
                        and not self.starts_expression(text, after_spaces):
                    return False
            return True
        except Exception as error:
            raise RuntimeError(f"right_guard_ok failed: {error}") from error

    def starts_expression(self, text, start):
        """Return True if the font tags an expression whose leftmost element is at ``start``.

        Args:
            text: the whole line.
            start: index right after the spaces.
        """
        try:
            # A chain contains no '=', so only the first '=' after ``start`` can end it.
            equal_index = text.find(constants.CHAR_EQUAL, start + 1)
            if equal_index >= 0:
                chain = self.parse_additive(text, equal_index)
                if chain is not None and chain.start_index == start:
                    return self.chain_is_taggable(chain) and self.right_guard_ok(text, chain.end_index)
            match = testlib.CANDIDATE_PATTERN.match(text, start)
            if match is None or match.group(2) not in names.MULTIPLICATIVE_OPERATOR_CHARS:
                return False
            if not self.operands_ok(match.group(1), match.group(2), match.group(3)):
                return False
            return self.right_guard_ok(text, match.end())
        except Exception as error:
            raise RuntimeError(f"starts_expression failed: {error}") from error

    def multiplicative_at(self, text, equal_index):
        """Return (start, A, op, d) of a v1 multiplicative expression ending at '=', or None.

        Args:
            text: the whole line.
            equal_index: index of the '='.
        """
        try:
            if equal_index < 3 or text[equal_index - 1] not in names.ASCII_DIGITS:
                return None
            operator_index = equal_index - 2
            if text[operator_index] not in names.MULTIPLICATIVE_OPERATOR_CHARS:
                return None
            cursor = operator_index
            while cursor > 0 and text[cursor - 1] in names.ASCII_DIGITS:
                cursor -= 1
            if cursor == operator_index:
                return None
            return cursor, text[cursor:operator_index], text[operator_index], text[equal_index - 1]
        except Exception as error:
            raise RuntimeError(f"multiplicative_at failed: {error}") from error

    def expressions(self, text):
        """Return a list of (end index after '=', result text) for every valid expression.

        Args:
            text: input line.
        """
        try:
            found = []
            for equal_index, character in enumerate(text):
                if character != constants.CHAR_EQUAL:
                    continue
                multiplicative = self.multiplicative_at(text, equal_index)
                if multiplicative is not None:
                    start, left_text, operator_char, right_text = multiplicative
                    if self.operands_ok(left_text, operator_char, right_text) \
                            and self.left_boundary_ok(text, start) \
                            and self.right_guard_ok(text, equal_index + 1):
                        found.append((equal_index + 1, testlib.compute_result(left_text, operator_char, right_text)))
                    continue
                chain = self.parse_additive(text, equal_index)
                if chain is None or not self.chain_is_valid(chain):
                    continue
                if not self.left_boundary_ok(text, chain.start_index):
                    continue
                if not self.right_guard_ok(text, chain.end_index):
                    continue
                found.append((chain.end_index, chain_result(chain)))
            return found
        except Exception as error:
            raise RuntimeError(f"expressions({text!r}) failed: {error}") from error


def chain_result(chain):
    """Return the result text of a valid additive chain (exact decimal, scale = max fraction length).

    Args:
        chain: AdditiveChain.
    """
    try:
        scale = max(len(fraction_part) for _integer, fraction_part in chain.operands)
        signs = [-1 if chain.sign_char else 1] + [1 if operator == constants.CHAR_PLUS else -1
                                                   for operator in chain.operators]
        total = decimal.Decimal(0)
        for sign, (integer_part, fraction_part) in zip(signs, chain.operands):
            literal = integer_part + (names.CHAR_POINT + fraction_part if fraction_part else "")
            total = DECIMAL_CONTEXT.add(total, DECIMAL_CONTEXT.multiply(decimal.Decimal(sign), decimal.Decimal(literal)))
        quantum = decimal.Decimal(1).scaleb(-scale)
        total = total.quantize(quantum, context=DECIMAL_CONTEXT)
        if total == 0:
            total = abs(total)
        text = format(total, "f")
        return text
    except Exception as error:
        raise RuntimeError(f"chain_result failed: {error}") from error


def make_oracle(boundary_mode=constants.BOUNDARY_LOOSE, integer_digits=names.DEFAULT_ROD_COUNT,
                fraction_digits=0, chain_operands=2, features=(), decomposes=True):
    """Return an OracleV2 (shorthand used by the prototypes and the case list).

    Args:
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        integer_digits: WI.
        fraction_digits: F.
        chain_operands: M.
        features: FEATURE_* names.
        decomposes: see testlib.is_covered.
    """
    try:
        return OracleV2(names.DEFAULT_MUL_DIGITS, boundary_mode, decomposes, integer_digits,
                        fraction_digits, chain_operands, features)
    except Exception as error:
        raise RuntimeError(f"make_oracle failed: {error}") from error
