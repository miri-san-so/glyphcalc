"""Independent oracle of the v4.0 display of a division by a 4..20-digit divisor (research task 1).

Pure Python, no font. The rule is the one the team lead gave: plain style shows the integer quotient, then up to 8 fraction
digits (TRUNCATED, never rounded) and the existing cut marker, the way v3.4 shows a 1..3-digit division whose exact
decimal does not fit; `ss02` shows `q r rem`, as it does for short divisors. Every place where the right answer is a
judgement call is a field of Policy; VARIANTS lists the default plus one alternative per call, so a checker can say
"the font shows variant X" instead of "wrong".

Labels used in this file: MEASURED (read from the v3.4 fonts) and ESTIMATE (argued).
"""

import math
import os
import sys
from dataclasses import dataclass, replace

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import repo_location  # noqa: E402

REPO_DIR = repo_location.REPO_DIR
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "src"))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "tests"))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

LONG_MIN_DIGITS = 4
LONG_MAX_DIGITS = 20
FRACTION_DIGITS = constants.KDIV_FRACTION_DIGITS
CUT_MARKER = constants.CHAR_ELLIPSIS
POINT = constants.CHAR_PERIOD
BAR = constants.CHAR_COMBINING_OVERLINE
ERROR_TEXT = constants.DISPLAY_ERROR
REMAINDER_LETTER = constants.DISPLAY_REMAINDER
FRACTION_CUT_ALWAYS = "cut-always"
FRACTION_TERMINATE = "terminate"
FRACTION_V34 = "v34-exact"
ZERO_REMAINDER_INTEGER = "integer-only"
ZERO_REMAINDER_FRACTION = "zero-fraction"
ZERO_DIVISOR_ERROR = "E"
ZERO_DIVISOR_NOTHING = "nothing"
OVERLONG_NOTHING = "nothing"
OVERLONG_COMPUTE = "compute-by-value"
DEFAULT_NAME = "default"
NO_RESULT = ""


@dataclass(frozen=True)
class Policy:
    """The judgement calls of the long-divisor display (each field is one entry of long-div-spec.md section 4).

    Attributes:
        fraction: FRACTION_TERMINATE (DECIDED default: the decimal stops, with no marker, where the remainder reaches 0
            within 8 digits; otherwise 8 truncated digits + marker, no repetend bars), FRACTION_CUT_ALWAYS (8 digits +
            marker whenever the remainder is not 0) or FRACTION_V34 (v3.4's rule: the exact decimal with its repetend barred
            when pre-period + period <= 8, else 8 digits + marker).
        zero_remainder: ZERO_REMAINDER_INTEGER (default: `100/10000=` is a whole quotient, no fraction shown) or
            ZERO_REMAINDER_FRACTION (the integer, the point, 8 zeros and the marker).
        zero_divisor: ZERO_DIVISOR_ERROR (default: `5/0000=` shows E like `5/000=`) or ZERO_DIVISOR_NOTHING.
        overlong: OVERLONG_NOTHING (default: a divisor typed with more than 20 digits shows nothing even when
            its leading zeros make the value short) or OVERLONG_COMPUTE.
    """

    fraction: str = FRACTION_TERMINATE
    zero_remainder: str = ZERO_REMAINDER_INTEGER
    zero_divisor: str = ZERO_DIVISOR_ERROR
    overlong: str = OVERLONG_NOTHING


DEFAULT_POLICY = Policy()
# Decided by the orchestrator (decisions.md): the default policy is the only correct form, so there are no alternatives.
VARIANTS = {DEFAULT_NAME: DEFAULT_POLICY}


def fraction_digits_of(left_value, right_value):
    """Return the first FRACTION_DIGITS digits of the fraction of left / right, truncated (never rounded).

    Args:
        left_value: A >= 0.
        right_value: B >= 1.
    """
    try:
        remainder = left_value % right_value
        return str(remainder * constants.RADIX ** FRACTION_DIGITS // right_value).rjust(FRACTION_DIGITS, "0")
    except Exception as error:
        raise RuntimeError(f"fraction_digits_of({left_value}, {right_value}) failed: {error}") from error


def terminates_within(remainder, right_value):
    """Return True if remainder / right_value is a terminating decimal of at most FRACTION_DIGITS digits.

    Args:
        remainder: 1 <= r < B.
        right_value: B >= 2.
    """
    try:
        return remainder * constants.RADIX ** FRACTION_DIGITS % right_value == 0
    except Exception as error:
        raise RuntimeError(f"terminates_within({remainder}, {right_value}) failed: {error}") from error


def v34_exact_or_cut(left_value, right_value):
    """Return v3.4's display rule (testlib.cut_decimal_quotient) computed by simulating the 8 digit steps, so that it
    stays fast for a divisor of 20 digits (testlib's multiplicative_order loops once per period digit).

    The exact decimal with the repetend barred when the remainder reaches 0 or repeats within FRACTION_DIGITS digits,
    else 8 truncated digits and the cut marker.

    Args:
        left_value: A >= 0.
        right_value: B >= 1.
    """
    try:
        quotient, remainder = divmod(left_value, right_value)
        if remainder == 0:
            return str(quotient)
        remainders, digits = [remainder], []
        for _step in range(FRACTION_DIGITS):
            scaled = remainders[-1] * constants.RADIX
            digits.append(str(scaled // right_value))
            following = scaled % right_value
            if following == 0:
                return f"{quotient}{POINT}{''.join(digits)}"
            if following in remainders:
                start = remainders.index(following)
                barred = "".join(digit + BAR for digit in digits[start:])
                return f"{quotient}{POINT}{''.join(digits[:start])}{barred}"
            remainders.append(following)
        return f"{quotient}{POINT}{''.join(digits)}{CUT_MARKER}"
    except Exception as error:
        raise RuntimeError(f"v34_exact_or_cut({left_value}, {right_value}) failed: {error}") from error


def decimal_result(left_text, right_text, policy=DEFAULT_POLICY):
    """Return the plain-style result text after '=' of A / B for a divisor of 4..20 digits (B may start with zeros).

    Args:
        left_text: digits of A (1..20).
        right_text: digits of B (typed length, leading zeros included).
        policy: the judgement calls.
    """
    try:
        left_value, right_value = int(left_text), int(right_text)
        if right_value == 0:
            return ERROR_TEXT if policy.zero_divisor == ZERO_DIVISOR_ERROR else NO_RESULT
        quotient, remainder = divmod(left_value, right_value)
        if remainder == 0:
            if policy.zero_remainder == ZERO_REMAINDER_FRACTION:
                return f"{quotient}{POINT}{'0' * FRACTION_DIGITS}{CUT_MARKER}"
            return str(quotient)
        if policy.fraction == FRACTION_V34:
            return v34_exact_or_cut(left_value, right_value)
        digits = fraction_digits_of(left_value, right_value)
        if policy.fraction == FRACTION_TERMINATE and terminates_within(remainder, right_value):
            return f"{quotient}{POINT}{digits.rstrip('0')}"
        return f"{quotient}{POINT}{digits}{CUT_MARKER}"
    except Exception as error:
        raise RuntimeError(f"decimal_result({left_text}, {right_text}) failed: {error}") from error


def remainder_result(left_text, right_text, policy=DEFAULT_POLICY):
    """Return the ss02 result text of A / B: `q`, or `q r rem` when the remainder is not 0 (`27r1`).

    Args:
        left_text: digits of A.
        right_text: digits of B.
        policy: the judgement calls (only zero_divisor applies).
    """
    try:
        left_value, right_value = int(left_text), int(right_text)
        if right_value == 0:
            return ERROR_TEXT if policy.zero_divisor == ZERO_DIVISOR_ERROR else NO_RESULT
        quotient, remainder = divmod(left_value, right_value)
        return str(quotient) + (f"{REMAINDER_LETTER}{remainder}" if remainder else "")
    except Exception as error:
        raise RuntimeError(f"remainder_result({left_text}, {right_text}) failed: {error}") from error


ACTIVE_POLICY = DEFAULT_POLICY
_ORIGINAL_COMPUTE = testlib.compute_result


def patched_compute_result(left_text, operator_char, right_text, division_form=constants.DIVISION_FORM_DECIMAL):
    """Stand-in for testlib.compute_result that applies the long-divisor rule when B has 4..20 typed digits.

    Everything else (1..3-digit divisors, + - x) goes to the original function, which is v3.4's oracle.

    Args:
        left_text: digits of A.
        operator_char: operator as typed.
        right_text: digits of B.
        division_form: the form testlib passes (DIVISION_FORM_CUT in plain style, REMAINDER under ss02).
    """
    try:
        is_division = operator_char in testlib.DIV_OPERATORS
        if is_division and len(right_text) >= LONG_MIN_DIGITS:
            if division_form == constants.DIVISION_FORM_REMAINDER:
                return remainder_result(left_text, right_text, ACTIVE_POLICY)
            return decimal_result(left_text, right_text, ACTIVE_POLICY)
        return _ORIGINAL_COMPUTE(left_text, operator_char, right_text, division_form)
    except Exception as error:
        raise RuntimeError(f"patched_compute_result failed: {error}") from error


class LongOracle(testlib.Oracle):
    """testlib.Oracle (v3.4's input policy) widened to accept divisors of up to LONG_MAX_DIGITS typed digits."""

    def __init__(self, boundary_mode, remainder_form, policy):
        """Build the oracle of one style, one feature set and one policy.

        Args:
            boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
            remainder_form: True for ss02.
            policy: Policy.
        """
        try:
            limit = LONG_MAX_DIGITS if policy.overlong == OVERLONG_NOTHING else 10 ** 4
            widths = testlib.OperandWidths(constants.DEFAULT_MAX_DIGITS, constants.DEFAULT_ADDSUB_DIGITS,
                                           div_digits=limit)
            form = constants.DIVISION_FORM_REMAINDER if remainder_form else constants.DIVISION_FORM_DECIMAL
            super().__init__(widths, boundary_mode, True, None, division_form=form)
            self.policy = policy
        except Exception as error:
            raise RuntimeError(f"LongOracle init failed: {error}") from error

    def render_with_policy(self, text):
        """Return the expected visible text of a line under this oracle's policy.

        Args:
            text: input line.
        """
        try:
            global ACTIVE_POLICY
            ACTIVE_POLICY = self.policy
            testlib.compute_result = patched_compute_result
            try:
                return self.render(text)
            finally:
                testlib.compute_result = _ORIGINAL_COMPUTE
        except Exception as error:
            raise RuntimeError(f"render_with_policy({text!r}) failed: {error}") from error


def build_oracles(boundary_mode, remainder_form):
    """Return {variant name: LongOracle} for one style and feature set.

    Args:
        boundary_mode: BOUNDARY_LOOSE or BOUNDARY_STRICT.
        remainder_form: True for ss02.
    """
    try:
        return {name: LongOracle(boundary_mode, remainder_form, policy) for name, policy in VARIANTS.items()}
    except Exception as error:
        raise RuntimeError(f"build_oracles failed: {error}") from error


def result_glyph_units(result_text):
    """Return the visible result glyphs of a result text, one text per glyph: a barred digit (digit + U+0305) is one
    glyph, the cut marker is one glyph.

    Args:
        result_text: text after '='.
    """
    try:
        return testlib.result_units(result_text)
    except Exception as error:
        raise RuntimeError(f"result_glyph_units failed: {error}") from error


def expected_glyph_family(unit_text):
    """Return the name family of the result glyph that draws one unit (v3.4 names, MEASURED): digit d is `res<d>`,
    '.' is `resPoint` (`resDivPt1` after a 1-digit divisor), a barred digit `resBar<d>`, the marker `resCut`, 'r'
    `resRem`, 'E' `resErr`.

    Args:
        unit_text: one unit of result_glyph_units.
    """
    try:
        if unit_text == POINT:
            return "resPoint"
        if unit_text == CUT_MARKER:
            return "resCut"
        if unit_text == REMAINDER_LETTER:
            return "resRem"
        if unit_text == ERROR_TEXT:
            return "resErr"
        if unit_text.endswith(BAR):
            return f"resBar{unit_text[0]}"
        return f"res{unit_text}"
    except Exception as error:
        raise RuntimeError(f"expected_glyph_family({unit_text!r}) failed: {error}") from error


def judgement_tags(left_text, operator_char, right_text):
    """Return the names of the VARIANTS whose display of one plain-style A op B line differs from the default's.

    Args:
        left_text: digits of A.
        operator_char: operator as typed.
        right_text: digits of B.
    """
    try:
        if operator_char not in testlib.DIV_OPERATORS or len(right_text) < LONG_MIN_DIGITS:
            return []
        if len(right_text) > LONG_MAX_DIGITS:
            return ["J4-overlong-compute"] if int(right_text) else []
        default_text = decimal_result(left_text, right_text, DEFAULT_POLICY)
        return [name for name, policy in VARIANTS.items()
                if name != DEFAULT_NAME and decimal_result(left_text, right_text, policy) != default_text]
    except Exception as error:
        raise RuntimeError(f"judgement_tags failed: {error}") from error


def main(argv):
    """Print the expected display of lines given on the command line, under every variant.

    Args:
        argv: lines such as `1/12345=`.
    """
    try:
        for text in argv:
            for remainder_form in (False, True):
                oracles = build_oracles(constants.BOUNDARY_LOOSE, remainder_form)
                print(f"{'ss02 ' if remainder_form else 'plain'} {text!r}")
                for name, oracle in oracles.items():
                    print(f"    {name:26s} {oracle.render_with_policy(text)!r}")
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
