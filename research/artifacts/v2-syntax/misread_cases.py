"""Hand-written RT1-style misread cases for the v2 syntax (research/v2-syntax.md).

Rule: a font shows the CORRECT result or NO result, never a wrong one. Each case states by hand,
independently of the oracle, what the full v2 prototype must show at F = 8 fraction digits,
M = 4 chain operands, WI = 160 integer digits, with every v2 feature on (decimals, negative first
operand, chains, hyphen guard, sign guard):

    NO_RESULT        the line renders exactly as typed
    a string         the full expected line (result appended after '=')

Run-split cases (`5+1=`, `.5+1=`) are what a browser hands the font after a style change inside
`1.5+1=`: Regular computes the visible suffix (the documented RT1-1 limitation, as in v1), Strict
shows nothing.
"""

NO_RESULT = None
LOOSE = "loose"
STRICT = "strict"
NBSP = "\u00a0"
MINUS_SIGN = "\u2212"
TIMES = "\u00d7"

# (input line, expected loose rendering, expected strict rendering, reason)
MISREAD_CASES = (
    # Decimal notation that is not a v2 number.
    ("1.=", NO_RESULT, NO_RESULT, "point without fraction digits, no operator"),
    ("1.+2=", NO_RESULT, NO_RESULT, "point must be followed by a digit"),
    (".5+1=", NO_RESULT, NO_RESULT, "point needs a leading digit; also the run split of 1.5+1= after '1'"),
    ("1.2.3+1=", NO_RESULT, NO_RESULT, "version string: second point is a bad left neighbour"),
    ("1+2.3.4=", NO_RESULT, NO_RESULT, "two points in the last operand: no operator next to it"),
    ("192.168.1.1+1=", NO_RESULT, NO_RESULT, "IP address"),
    ("v1.2+1=", NO_RESULT, NO_RESULT, "letter before A"),
    ("$1.50+2=", NO_RESULT, NO_RESULT, "currency sign before A (covered ASCII)"),
    ("1.5e3+1=", NO_RESULT, NO_RESULT, "scientific notation"),
    ("1e-3+1=", NO_RESULT, NO_RESULT, "exponent sign is not a leading sign ('e' before it)"),
    ("1.123456789+1=", NO_RESULT, NO_RESULT, "fraction of 9 digits > F = 8"),
    # Locale separators: never a decimal comma, never a thousands group.
    ("1,5+2=", NO_RESULT, NO_RESULT, "European decimal comma is ambiguous"),
    ("1,000.5+1=", NO_RESULT, NO_RESULT, "comma thousands separator"),
    ("1 000.5+1=", NO_RESULT, NO_RESULT, "space thousands separator"),
    ("1" + NBSP + "000.5+1=", NO_RESULT, NO_RESULT, "no-break-space thousands separator"),
    # Signs.
    ("x-3+5=", NO_RESULT, NO_RESULT, "minus after a letter (x-3) is not a sign"),
    ("a -3+5=", "a -3+5=2", "a -3+5=2", "sign after a space is a valid start"),
    ("5 -3+5=", NO_RESULT, NO_RESULT, "digit, space, sign: thousands-style rule"),
    ("--3+5=", NO_RESULT, NO_RESULT, "double sign"),
    ("+3+5=", NO_RESULT, NO_RESULT, "unary plus is not accepted"),
    ("5--3=", NO_RESULT, NO_RESULT, "negative right operand is not accepted"),
    ("5+-3=", NO_RESULT, NO_RESULT, "negative right operand is not accepted"),
    ("-3=", NO_RESULT, NO_RESULT, "a single signed number is not an expression"),
    ("-3" + TIMES + "4=", NO_RESULT, NO_RESULT, "negative A only for + and -"),
    ("-3+5=", "-3+5=2", NO_RESULT, "negative first operand"),
    ("-3-5=", "-3-5=-8", NO_RESULT, "negative first operand, one hyphen operator"),
    (MINUS_SIGN + "3" + MINUS_SIGN + "5=", MINUS_SIGN + "3" + MINUS_SIGN + "5=-8", NO_RESULT, "U+2212 sign and operator"),
    ("=-3+5=", NO_RESULT, "=-3+5=2", "strict sentinel before a sign"),
    # x and / stay v1 (no decimals, no chains, no precedence).
    ("1.5" + TIMES + "3=", NO_RESULT, NO_RESULT, "decimal A with x is deferred"),
    ("2+3*4=", NO_RESULT, NO_RESULT, "no precedence: never 20 or 14"),
    ("2*3+1=", NO_RESULT, NO_RESULT, "mixed x and + chain is not accepted"),
    # Dates, times, phone numbers.
    ("2024-12-23=", NO_RESULT, NO_RESULT, "ISO date: two consecutive ASCII hyphen operators"),
    ("2024" + MINUS_SIGN + "12" + MINUS_SIGN + "23=", "2024" + MINUS_SIGN + "12" + MINUS_SIGN + "23=1989", NO_RESULT,
     "U+2212 chain is arithmetic"),
    ("23.12.2024=", NO_RESULT, NO_RESULT, "dotted date has no operator"),
    ("23.12.2024-1=", NO_RESULT, NO_RESULT, "dotted date: A = 12.2024 follows a point"),
    ("12:30-1=", NO_RESULT, NO_RESULT, "time"),
    ("555-123-4567=", NO_RESULT, NO_RESULT, "phone number: two consecutive ASCII hyphens"),
    # Chains.
    ("10-2-3=", NO_RESULT, NO_RESULT, "hyphen guard also blocks a real chain: type U+2212"),
    ("10" + MINUS_SIGN + "2" + MINUS_SIGN + "3=", "10" + MINUS_SIGN + "2" + MINUS_SIGN + "3=5", NO_RESULT, "U+2212 chain"),
    ("1+2+3+4+5=", NO_RESULT, NO_RESULT, "5 operands > M = 4"),
    ("1+2+3+4=", "1+2+3+4=10", NO_RESULT, "4-operand chain"),
    ("12-4+7=", "12-4+7=15", NO_RESULT, "left to right, one hyphen"),
    ("1-2+3-4=", "1-2+3-4=-2", NO_RESULT, "hyphens not consecutive"),
    # The author's own (negative / decimal) answer after '='.
    ("3-5=-2", NO_RESULT, NO_RESULT, "author's answer with a sign (v1 shows 3-5=-2-2)"),
    ("1-2=-1", NO_RESULT, NO_RESULT, "author's answer with a sign"),
    ("2+2=-4", NO_RESULT, NO_RESULT, "author's (wrong) answer with a sign"),
    ("2+2= -5", NO_RESULT, NO_RESULT, "space then a signed number"),
    ("2+2=.5", NO_RESULT, NO_RESULT, "point and digit right after '='"),
    ("2+2= -3+5=", "2+2=4 -3+5=2", "2+2= -3+5=2", "a signed expression after '= ' releases the guard"),
    ("2+2= -3=", NO_RESULT, NO_RESULT, "a signed number that is not an expression keeps the guard"),
    ("2+2= 1.5+1=", "2+2=4 1.5+1=2.5", "2+2= 1.5+1=2.5", "a decimal expression after '= ' releases the guard"),
    ("2+2= 1.123456789+1=", NO_RESULT, NO_RESULT, "fraction > F is not tagged: guard holds, second is invalid"),
    ("1+1=-3+5=", NO_RESULT, "1+1=-3+5=2", "sign right after '=' guards; strict reads '=' as sentinel"),
    # Decimal results (scale = largest fraction length).
    ("0.1+0.2=", "0.1+0.2=0.3", NO_RESULT, "exact decimal, no binary rounding"),
    ("1.50+2.5=", "1.50+2.5=4.00", NO_RESULT, "scale = max fraction length"),
    ("0.5-0.5=", "0.5-0.5=0.0", NO_RESULT, "zero keeps its scale, no sign"),
    ("-0.5+0.5=", "-0.5+0.5=0.0", NO_RESULT, "no negative zero"),
    ("-1.25-0.75=", "-1.25-0.75=-2.00", NO_RESULT, "negative decimal result"),
    ("19.99+0.01=", "19.99+0.01=20.00", NO_RESULT, "carry through the point"),
    ("1.5" + MINUS_SIGN + "2=", "1.5" + MINUS_SIGN + "2=-0.5", NO_RESULT, "negative result below one keeps 0"),
    ("3.14+1=", "3.14+1=4.14", NO_RESULT, "v1 left this alone; v2 computes it"),
    ("-0+0=", "-0+0=0", NO_RESULT, "integer zero, no sign"),
    # Run splits inside A (documented limitation, RT1-1): Regular computes the suffix.
    ("5+1=", "5+1=6", NO_RESULT, "run split of 1.5+1= after the point: Regular shows 6 (limitation), Strict nothing"),
)


def expected_line(case, mode):
    """Return the expected rendering of one misread case for a boundary mode.

    Args:
        case: one tuple of MISREAD_CASES.
        mode: LOOSE or STRICT.
    """
    try:
        text, loose_expected, strict_expected, _reason = case
        expected = loose_expected if mode == LOOSE else strict_expected
        return text if expected is NO_RESULT else expected
    except Exception as error:
        raise RuntimeError(f"expected_line failed: {error}") from error
