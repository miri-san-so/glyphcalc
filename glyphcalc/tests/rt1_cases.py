"""Regression cases for the red-team round RT1 (research/RT1-platforms-attack.md).

Each case states, by hand and independently of the oracle, what each font must show:
    NO_RESULT        the line renders exactly as typed
    a result string  that exact result appears after the '=' of the (only) valid expression

A test passes only if the font shows exactly that. A result that differs from the stated one is
a WRONG answer and always fails, whatever the oracle says.
"""

NO_RESULT = None
LOOSE = "loose"
STRICT = "strict"

# (input line, expected rendering in the loose Regular font, expected rendering in Strict).
# Expected renderings are full lines; NO_RESULT means "the input, unchanged".
RT1_CASES = (
    # RT1-2: number notation must not turn into a shorter operand.
    ("1 000+1=", NO_RESULT, NO_RESULT),
    ("1\u00a0000+1=", NO_RESULT, NO_RESULT),
    ("1\u202f000+1=", NO_RESULT, NO_RESULT),
    ("1\u2009000+1=", NO_RESULT, NO_RESULT),
    ("1  000+1=", NO_RESULT, NO_RESULT),
    ("1'000+1=", NO_RESULT, NO_RESULT),
    ("1\u2019000+1=", NO_RESULT, NO_RESULT),
    ("1_000+1=", NO_RESULT, NO_RESULT),
    ("1e5+1=", NO_RESULT, NO_RESULT),
    ("1E5+1=", NO_RESULT, NO_RESULT),
    ("0x10+1=", NO_RESULT, NO_RESULT),
    ("2^10+1=", NO_RESULT, NO_RESULT),
    ("4:30+1=", NO_RESULT, NO_RESULT),
    ("a1+1=", NO_RESULT, NO_RESULT),
    ("x2+3=", NO_RESULT, NO_RESULT),
    ("I00+1=", NO_RESULT, NO_RESULT),
    ("l29+871=", NO_RESULT, NO_RESULT),
    ("O1+1=", NO_RESULT, NO_RESULT),
    ("1\u030729+871=", NO_RESULT, NO_RESULT),
    ("1\uff129+871=", NO_RESULT, NO_RESULT),
    ("\uff11+1=", NO_RESULT, NO_RESULT),
    ("9 8+1=", NO_RESULT, NO_RESULT),
    ("12,345+1=", NO_RESULT, NO_RESULT),
    ("3.14+1=", "3.14+1=4.14", NO_RESULT),  # v2 syntax (D-SYNTAX): a decimal operand computes
    ("(1+1=)", NO_RESULT, NO_RESULT),
    ("$5+5=", NO_RESULT, NO_RESULT),
    # RT1-3: '=' followed by spaces and a digit is the author's own answer: leave it alone.
    ("2+2= 5", NO_RESULT, NO_RESULT),
    ("2+2=\u00a05", NO_RESULT, NO_RESULT),
    ("2+2=  5", NO_RESULT, NO_RESULT),
    ("2+2=\u202f5", NO_RESULT, NO_RESULT),
    ("2+2=\uff15", NO_RESULT, NO_RESULT),
    ("1+1==2", NO_RESULT, NO_RESULT),
    ("1+1=2", NO_RESULT, NO_RESULT),
    # RT1-1: the strict sentinel.
    ("129+871=", "129+871=1000", NO_RESULT),
    ("=129+871=", NO_RESULT, "=129+871=1000"),
    (" 129+871=", " 129+871=1000", " 129+871=1000"),
    ("\u00a0129+871=", "\u00a0129+871=1000", "\u00a0129+871=1000"),
    ("total 64+36=", "total 64+36=100", "total 64+36=100"),
    ("x=12+3=", NO_RESULT, "x=12+3=15"),
    ("3-5=", "3-5=-2", NO_RESULT),
    ("=3-5=", NO_RESULT, "=3-5=-2"),
    ("=12\u00d79=", NO_RESULT, "=12\u00d79=108"),
    ("=17/5=", NO_RESULT, "=17/5=3.4"),
    ("=7\u00f70=", NO_RESULT, "=7\u00f70=E"),
    # RT1-3 refined: '=' + spaces + the start of another valid expression computes both
    # (several sums separated by spaces); a digit that does not start one keeps the guard.
    ("1+1= 2+3=", "1+1=2 2+3=5", "1+1= 2+3=5"),
    ("1+1= 2+2=", "1+1=2 2+2=4", "1+1= 2+2=4"),
    ("=1+1= =2+2=", NO_RESULT, "=1+1=2 =2+2=4"),
    (" 1+1= 2+2=", " 1+1=2 2+2=4", " 1+1=2 2+2=4"),
    ("1+1=\u00a02+2=", "1+1=2\u00a02+2=4", "1+1=\u00a02+2=4"),
    ("1+1=  2+2=", "1+1=2  2+2=4", "1+1=  2+2=4"),
    ("12+30= 7-9= 6\u00d77= 85\u00f74=", "12+30=42 7-9=-2 6\u00d77=42 85\u00f74=21.25",
     "12+30= 7-9=-2 6\u00d77=42 85\u00f74=21.25"),
    (" 12+30= 7-9= 6\u00d77= 85\u00f74=", " 12+30=42 7-9=-2 6\u00d77=42 85\u00f74=21.25",
     " 12+30=42 7-9=-2 6\u00d77=42 85\u00f74=21.25"),
    ("2+2= 5+5", NO_RESULT, NO_RESULT),
    ("2+2= 5+5= 7", NO_RESULT, NO_RESULT),
    ("2+2= 1 000+1=", NO_RESULT, NO_RESULT),
    # v2 (decision D43): x takes a B of 1..N digits, so a multi-digit x after '= ' computes.
    ("2+2= 3*12=", "2+2=4 3*12=36", "2+2= 3*12=36"),
    ("2+2= \uff12+2=", NO_RESULT, NO_RESULT),
    # Decision D42 (found by the v2 syntax study): a signed or decimal number after '=' is an answer
    # already written down, so the '=' is guarded like `2+2=4` (v2.0 showed `3-5=-2-2`).
    (" 3-5=-2", NO_RESULT, NO_RESULT),
    (" 3-5=\u22122", NO_RESULT, NO_RESULT),
    (" 7-9= -2", NO_RESULT, NO_RESULT),
    (" 7-9=\u00a0\u00a0-2", NO_RESULT, NO_RESULT),
    (" 2+2=.5", NO_RESULT, NO_RESULT),
    (" 1+1=+2", NO_RESULT, NO_RESULT),
    # v2 syntax (D-SYNTAX): a signed expression after '= ' releases the guard like an unsigned one.
    (" 2+2= -3+5=", " 2+2=4 -3+5=2", " 2+2=4 -3+5=2"),
    (" 1+1=-x", " 1+1=2-x", " 1+1=2-x"),
    (" 2+2=-", " 2+2=4-", " 2+2=4-"),
    # v2 (decisions D36, D-SYNTAX): + and - take up to 160 integer digits, so a 21-digit operand computes; and a
    # well-formed + / - expression after '= ' releases the guard even when it is too long itself.
    ("2+2= 123456789012345678901+1=", "2+2=4 123456789012345678901+1=123456789012345678902",
     "2+2= 123456789012345678901+1=123456789012345678902"),
    ("2+2= 1+123456789012345678901=", "2+2=4 1+123456789012345678901=123456789012345678902",
     "2+2= 1+123456789012345678901=123456789012345678902"),
    ("2+2= " + "1" * 170 + "+1=", "2+2=4 " + "1" * 170 + "+1=", NO_RESULT),
    ("2+2= 1-" + "1" * 170 + "=", "2+2=4 1-" + "1" * 170 + "=", NO_RESULT),
    ("2+2= " + "1" * 21 + "\u00d71=", NO_RESULT, NO_RESULT),
    # B of x is position-free like + and - (D43): a too-long B still releases the guard, but its
    # own expression shows nothing (the grid's top rod catches it).
    ("2+2= 3\u00d7" + "1" * 21 + "=", "2+2=4 3\u00d7" + "1" * 21 + "=", NO_RESULT),
    ("512*512=", "512*512=262144", NO_RESULT),
    ("=512\u00d7512=", NO_RESULT, "=512\u00d7512=262144"),
    (" 12\u00d734= 56*78=", " 12\u00d734=408 56*78=4368", " 12\u00d734=408 56*78=4368"),
    ("2+2= 5=", NO_RESULT, NO_RESULT),
    ("2+2= 1.5+1=", "2+2=4 1.5+1=2.5", "2+2= 1.5+1=2.5"),  # D-SYNTAX: decimals
    ("2+2= 15+1=", "2+2=4 15+1=16", "2+2= 15+1=16"),
    ("7+5= ____", "7+5=12 ____", NO_RESULT),
    ("a 1+1=", "a 1+1=2", "a 1+1=2"),
    # v2 syntax (decision D-SYNTAX, research/v2-syntax.md): misreadings of decimals, signs, chains and
    # the author's own answer, at F = 8 fraction digits, M = 4 operands, W = 160 integer digits.
    ("1.=", NO_RESULT, NO_RESULT),  # point without fraction digits, no operator
    ("1.+2=", NO_RESULT, NO_RESULT),  # point must be followed by a digit
    (".5+1=", NO_RESULT, NO_RESULT),  # point needs a leading digit; also the run split of 1.5+1= after '1'
    ("1.2.3+1=", NO_RESULT, NO_RESULT),  # version string: second point is a bad left neighbour
    ("1+2.3.4=", NO_RESULT, NO_RESULT),  # two points in the last operand: no operator next to it
    ("192.168.1.1+1=", NO_RESULT, NO_RESULT),  # IP address
    ("v1.2+1=", NO_RESULT, NO_RESULT),  # letter before A
    ("$1.50+2=", NO_RESULT, NO_RESULT),  # currency sign before A (covered ASCII)
    ("1.5e3+1=", NO_RESULT, NO_RESULT),  # scientific notation
    ("1e-3+1=", NO_RESULT, NO_RESULT),  # exponent sign is not a leading sign ('e' before it)
    ("1.123456789+1=", NO_RESULT, NO_RESULT),  # fraction of 9 digits > F = 8
    ("1,5+2=", NO_RESULT, NO_RESULT),  # European decimal comma is ambiguous
    ("1,000.5+1=", NO_RESULT, NO_RESULT),  # comma thousands separator
    ("1 000.5+1=", NO_RESULT, NO_RESULT),  # space thousands separator
    ("1\xa0000.5+1=", NO_RESULT, NO_RESULT),  # no-break-space thousands separator
    ("x-3+5=", NO_RESULT, NO_RESULT),  # minus after a letter (x-3) is not a sign
    ("a -3+5=", NO_RESULT, NO_RESULT),  # RT5-A1 (D54): a single letter before the spaces is a variable
    ("ab -3+5=", "ab -3+5=2", "ab -3+5=2"),  # sign after a space after a word is a valid start
    ("5 -3+5=", NO_RESULT, NO_RESULT),  # digit, space, sign: thousands-style rule
    ("--3+5=", NO_RESULT, NO_RESULT),  # double sign
    ("+3+5=", NO_RESULT, NO_RESULT),  # unary plus is not accepted
    ("5--3=", NO_RESULT, NO_RESULT),  # negative right operand is not accepted
    ("5+-3=", NO_RESULT, NO_RESULT),  # negative right operand is not accepted
    ("-3=", NO_RESULT, NO_RESULT),  # a single signed number is not an expression
    ("-3\xd74=", NO_RESULT, NO_RESULT),  # negative A only for + and -
    ("-3+5=", NO_RESULT, NO_RESULT),  # RT5-B1 (D54): a sign at the run start may follow a run split
    (" -3+5=", " -3+5=2", " -3+5=2"),  # negative first operand after a space
    (" -3-5=", " -3-5=-8", " -3-5=-8"),  # negative first operand, one hyphen operator
    (" \u22123\u22125=", " \u22123\u22125=-8", " \u22123\u22125=-8"),  # U+2212 sign and operator
    ("=-3+5=", NO_RESULT, "=-3+5=2"),  # strict sentinel before a sign
    ("1.5\xd73=", NO_RESULT, NO_RESULT),  # decimal A with x is deferred
    ("2+3*4=", NO_RESULT, NO_RESULT),  # no precedence: never 20 or 14
    ("2*3+1=", NO_RESULT, NO_RESULT),  # mixed x and + chain is not accepted
    ("2024-12-23=", NO_RESULT, NO_RESULT),  # ISO date: two consecutive ASCII hyphen operators
    ("2024\u221212\u221223=", "2024\u221212\u221223=1989", NO_RESULT),  # U+2212 chain is arithmetic
    ("23.12.2024=", NO_RESULT, NO_RESULT),  # dotted date has no operator
    ("23.12.2024-1=", NO_RESULT, NO_RESULT),  # dotted date: A = 12.2024 follows a point
    ("12:30-1=", NO_RESULT, NO_RESULT),  # time
    ("555-123-4567=", NO_RESULT, NO_RESULT),  # phone number: two consecutive ASCII hyphens
    ("10-2-3=", NO_RESULT, NO_RESULT),  # hyphen guard also blocks a real chain: type U+2212
    ("10\u22122\u22123=", "10\u22122\u22123=5", NO_RESULT),  # U+2212 chain
    ("1+2+3+4+5=", NO_RESULT, NO_RESULT),  # 5 operands > M = 4
    ("1+2+3+4=", "1+2+3+4=10", NO_RESULT),  # 4-operand chain
    ("12-4+7=", "12-4+7=15", NO_RESULT),  # left to right, one hyphen
    ("1-2+3-4=", "1-2+3-4=-2", NO_RESULT),  # hyphens not consecutive
    ("3-5=-2", NO_RESULT, NO_RESULT),  # author's answer with a sign (v1 shows 3-5=-2-2)
    ("1-2=-1", NO_RESULT, NO_RESULT),  # author's answer with a sign
    ("2+2=-4", NO_RESULT, NO_RESULT),  # author's (wrong) answer with a sign
    ("2+2= -5", NO_RESULT, NO_RESULT),  # space then a signed number
    ("2+2=.5", NO_RESULT, NO_RESULT),  # point and digit right after '='
    ("2+2= -3+5=", "2+2=4 -3+5=2", "2+2= -3+5=2"),  # a signed expression after '= ' releases the guard
    ("2+2= -3=", NO_RESULT, NO_RESULT),  # a signed number that is not an expression keeps the guard
    ("2+2= 1.123456789+1=", NO_RESULT, NO_RESULT),  # fraction > F is not tagged: guard holds, second is invalid
    ("1+1=-3+5=", NO_RESULT, NO_RESULT),  # sign right after '=' guards; strict: '=' after a digit is no sentinel (RT4-A8)
    (" 1+1= -3+5=", " 1+1=2 -3+5=2", " 1+1=2 -3+5=2"),  # a valid signed chain after '= ' releases the guard
    (" 1 - -3+5=", NO_RESULT, NO_RESULT),  # RT4-A1: operator, spaces, then the sign of a chain
    (" - 3+5=", NO_RESULT, NO_RESULT),  # RT4-A1: the sign must touch the first digit
    (" 2+2= \u20133+5=", NO_RESULT, NO_RESULT),  # RT4-A3: a dash is no sign; across spaces it guards
    (" 2+2= -3+5=4", NO_RESULT, NO_RESULT),  # the second '=' is guarded, so the sign is an answer
    (" 2+2=$-3+5=", NO_RESULT, NO_RESULT),  # RT5-A4 (D54): visible glyph, sign, digit is a written answer
    (" 3 x -2+5=", NO_RESULT, NO_RESULT),  # RT4-A1 times letter before the sign
    ("0.1+0.2=", "0.1+0.2=0.3", NO_RESULT),  # exact decimal, no binary rounding
    ("1.50+2.5=", "1.50+2.5=4.00", NO_RESULT),  # scale = max fraction length
    ("0.5-0.5=", "0.5-0.5=0.0", NO_RESULT),  # zero keeps its scale, no sign
    (" -0.5+0.5=", " -0.5+0.5=0.0", " -0.5+0.5=0.0"),  # no negative zero
    (" -1.25-0.75=", " -1.25-0.75=-2.00", " -1.25-0.75=-2.00"),  # negative decimal result
    ("19.99+0.01=", "19.99+0.01=20.00", NO_RESULT),  # carry through the point
    ("1.5\u22122=", "1.5\u22122=-0.5", NO_RESULT),  # negative result below one keeps 0
    (" -0+0=", " -0+0=0", " -0+0=0"),  # integer zero, no sign
    ("5+1=", "5+1=6", NO_RESULT),  # run split of 1.5+1= after the point: Regular shows 6 (limitation), Strict nothing
    # Run splits inside A (what a browser hands the font after `<b>1</b>29+871=`): the strict
    # font must show nothing; the loose font computes the visible suffix (documented limit).
    ("29+871=", "29+871=900", NO_RESULT),
    ("9+871=", "9+871=880", NO_RESULT),
    ("000+1=", "000+1=1", NO_RESULT),
)

# Lines that only the strict font is required to keep blank: a run that starts inside A.
STRICT_SPLIT_SOURCES = ("=129+871=", "=99999999999999999999+1=", "=1234\u00d79=", "=1234\u00d75678=", "=987654321/7=",
                        "=1000-1=")


def expected_line(case, mode):
    """Return the expected rendering of one RT1 case for a boundary mode.

    Args:
        case: one tuple of RT1_CASES.
        mode: LOOSE or STRICT.
    """
    try:
        text, loose_expected, strict_expected = case
        expected = loose_expected if mode == LOOSE else strict_expected
        return text if expected is NO_RESULT else expected
    except Exception as error:
        raise RuntimeError(f"expected_line failed: {error}") from error


def strict_split_lines():
    """Return every suffix of the STRICT_SPLIT_SOURCES that starts inside operand A."""
    try:
        lines = []
        for source in STRICT_SPLIT_SOURCES:
            operator_index = next(index for index, character in enumerate(source[1:], start=1)
                                  if not character.isdigit())
            for split_index in range(1, operator_index):
                lines.append(source[split_index:])
        return lines
    except Exception as error:
        raise RuntimeError(f"strict_split_lines failed: {error}") from error
