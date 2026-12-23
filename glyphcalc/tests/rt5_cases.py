"""Regression cases for the red-team round RT5 (research/RT5-A-syntax.md, research/RT5-B-engines-apps.md):
misreads of the v2 syntax (decision D54).

Each case states, by hand and independently of the oracle, what each font must show (the same
format as rt1_cases.py and rt4_cases.py):
    NO_RESULT        the line renders exactly as typed
    a result string  the full line with the result(s) after the '=' of every valid expression

Most lines start with a space: that is Strict's start marker, so both fonts are tested on the
policy itself and not only on Strict's marker rule.
"""

from rt1_cases import LOOSE, NO_RESULT, STRICT, expected_line  # noqa: F401  (re-exported for callers)

BALANCE_LINE = " Balance -3+5="
SPACED_SIGNED_LINE = " -3+5="
ROW_TWO_SUMS = " 1+1= 2+2="
ROW_SUM_AND_SIGNED = " 1+1= -3+5="

# (input line, expected rendering in the loose Regular font, expected rendering in Strict).
RT5_CASES = (
    # R5-A1: a signed chain after a space run needs a hard boundary before the run: not an operand
    # end, a single letter (a variable), a digit-adjacent letter run, a symbol.
    (" (2+3) -3+5=", NO_RESULT, NO_RESULT),
    ("(2+3) -3+5=", NO_RESULT, NO_RESULT),
    (" (2+3) \u22123+5=", NO_RESULT, NO_RESULT),
    (" a+b -3+5=", NO_RESULT, NO_RESULT),
    (" f(x) -3+5=", NO_RESULT, NO_RESULT),
    (" 3! -3+5=", NO_RESULT, NO_RESULT),
    (" |-5| -3+5=", NO_RESULT, NO_RESULT),
    (" [2] -1+1=", NO_RESULT, NO_RESULT),
    (" {2} -1+1=", NO_RESULT, NO_RESULT),
    (" x -1.5+0.5=", NO_RESULT, NO_RESULT),
    (" y -3+5=", NO_RESULT, NO_RESULT),
    (" n   -1+1=", NO_RESULT, NO_RESULT),
    (" 50% -0.5+1=", NO_RESULT, NO_RESULT),
    (" \u00bd -1+1=", NO_RESULT, NO_RESULT),
    (" \u03c0 -3+5=", NO_RESULT, NO_RESULT),
    (" \u0445 -3+5=", NO_RESULT, NO_RESULT),
    (" 5) -3+5=", NO_RESULT, NO_RESULT),
    (" 2ab -3+5=", NO_RESULT, NO_RESULT),
    (" a+bc -3+5=", NO_RESULT, NO_RESULT),
    (" \"a\" -3+5=", NO_RESULT, NO_RESULT),
    (" e.g. -3+5=", NO_RESULT, NO_RESULT),
    (" x\u00b2 -3+5=", NO_RESULT, NO_RESULT),
    (" 5\u00b0 -3+5=", NO_RESULT, NO_RESULT),
    # ... while a word, clause punctuation, '=' or the line start still let it start.
    (BALANCE_LINE, BALANCE_LINE + "2", BALANCE_LINE + "2"),
    (" Total: -3+5=", " Total: -3+5=2", " Total: -3+5=2"),
    (" a, -1+1=", " a, -1+1=0", " a, -1+1=0"),
    (" Why? -1+2=", " Why? -1+2=1", " Why? -1+2=1"),
    (" x = -3+5=", " x = -3+5=2", " x = -3+5=2"),
    (" \u0421\u0443\u043c\u043c\u0430 -3+5=", " \u0421\u0443\u043c\u043c\u0430 -3+5=2",
     " \u0421\u0443\u043c\u043c\u0430 -3+5=2"),
    (" \u03a3\u03cd\u03bd\u03bf\u03bb\u03bf -1+1=", " \u03a3\u03cd\u03bd\u03bf\u03bb\u03bf -1+1=0",
     " \u03a3\u03cd\u03bd\u03bf\u03bb\u03bf -1+1=0"),
    (SPACED_SIGNED_LINE, SPACED_SIGNED_LINE + "2", SPACED_SIGNED_LINE + "2"),
    (ROW_SUM_AND_SIGNED, " 1+1=2 -3+5=2", " 1+1=2 -3+5=2"),
    # Documented limit: the font looks back WORD_LOOKBACK_LETTERS = 8 letters for a digit.
    (" 2abcdefghi -3+5=", " 2abcdefghi -3+5=2", " 2abcdefghi -3+5=2"),
    # Unsigned chains keep the v1 rule (a letter before the spaces is a boundary, D35).
    (" \u03c0 3+5=", " \u03c0 3+5=8", " \u03c0 3+5=8"),
    (" \u041f\u0440\u0438\u0432\u0435\u0442 3+5=", " \u041f\u0440\u0438\u0432\u0435\u0442 3+5=8",
     " \u041f\u0440\u0438\u0432\u0435\u0442 3+5=8"),
    # R5-A2: Greek, Cyrillic, number forms, full-width brackets and quotes are covered and inert.
    ("\u03c0-3+5=", NO_RESULT, NO_RESULT),
    ("\u03c0-0.14+1=", NO_RESULT, NO_RESULT),
    ("\u03b1\u22123+5=", NO_RESULT, NO_RESULT),
    ("\u00bd-1+1=", NO_RESULT, NO_RESULT),
    ("\u221e-1+1=", NO_RESULT, NO_RESULT),
    ("\u216b-3+5=", NO_RESULT, NO_RESULT),
    ("\u0445-3+5=", NO_RESULT, NO_RESULT),
    ("\uff09-3+5=", NO_RESULT, NO_RESULT),
    ("\u201d-3+5=", NO_RESULT, NO_RESULT),
    ("\u03c03+5=", NO_RESULT, NO_RESULT),
    ("\u216b3+5=", NO_RESULT, NO_RESULT),
    ("\u00ab3+5=", NO_RESULT, NO_RESULT),
    # Number forms are digit-like for the guards: `1+1=½` would read 2½.
    (" 1+1=\u00bd", NO_RESULT, NO_RESULT),
    (" 1+1= \u00bd", NO_RESULT, NO_RESULT),
    (" 1+1=\u216b", NO_RESULT, NO_RESULT),
    (" \u00bd 3+5=", NO_RESULT, NO_RESULT),
    (" 3\u00bd+1=", NO_RESULT, NO_RESULT),
    (" \u216b 3+5=", NO_RESULT, NO_RESULT),
    # R5-A3: full-width, ideographic, Arabic and leader points and separators.
    (" 1+1=\uff0e5", NO_RESULT, NO_RESULT),
    (" 1+1=\uff0e\uff15", NO_RESULT, NO_RESULT),
    (" 1+1= \uff0e5", NO_RESULT, NO_RESULT),
    (" 1+1=\u20245", NO_RESULT, NO_RESULT),
    (" 1+1=\ufe525", NO_RESULT, NO_RESULT),
    (" 1+1=\u30025", NO_RESULT, NO_RESULT),
    (" 1+1=-\uff0e5", NO_RESULT, NO_RESULT),
    (" 1+1= -\uff0e5", NO_RESULT, NO_RESULT),
    ("1+1=\u066b5", NO_RESULT, NO_RESULT),
    ("1\uff0e5+2=", NO_RESULT, NO_RESULT),
    (" 3\uff0e14+1=", NO_RESULT, NO_RESULT),
    ("1\uff0c000+1=", NO_RESULT, NO_RESULT),
    (" 12\uff0c345+1=", NO_RESULT, NO_RESULT),
    ("1\u3001000+1=", NO_RESULT, NO_RESULT),
    ("1\u066b5+2=", NO_RESULT, NO_RESULT),
    ("1\u066c000+1=", NO_RESULT, NO_RESULT),
    ("-1\u066b5+2=", NO_RESULT, NO_RESULT),
    ("1\u20245+2=", NO_RESULT, NO_RESULT),
    ("1\ufe525+2=", NO_RESULT, NO_RESULT),
    (" 1\u060c5+2=", NO_RESULT, NO_RESULT),
    (" 1\ufe505+2=", NO_RESULT, NO_RESULT),
    (" 1\u201a000+1=", NO_RESULT, NO_RESULT),
    # R5-A4: '=', a visible glyph, then a sign or point and a digit is a written answer.
    (" 7-9=(-2)", NO_RESULT, NO_RESULT),
    (" 7-9=(\u22122)", NO_RESULT, NO_RESULT),
    (" 7-9=(\u2212.5)", NO_RESULT, NO_RESULT),
    (" 5-8=[-3]", NO_RESULT, NO_RESULT),
    (" 2+2=$-3+5=", NO_RESULT, NO_RESULT),
    (" 2+2=\u20ac-3+5=", NO_RESULT, NO_RESULT),
    (" 7-9=\u2013.5", NO_RESULT, NO_RESULT),
    (" 7-9=\uff0d.5", NO_RESULT, NO_RESULT),
    (" 7-9=(-\uff0e5)", NO_RESULT, NO_RESULT),
    # ... but '=' then spaces, or a visible glyph without a number, still computes.
    (ROW_TWO_SUMS, " 1+1=2 2+2=4", " 1+1=2 2+2=4"),
    (" 7-9=(x)", " 7-9=-2(x)", " 7-9=-2(x)"),
    (" 2+2=-", " 2+2=4-", " 2+2=4-"),
    (" 1+1=)", " 1+1=2)", " 1+1=2)"),
    # R5-A5: '=' after spaces after a digit is a prose equality: neither side computes (both fonts),
    # and in Strict it is no start marker either.
    (" 1+1 =2+3=", NO_RESULT, NO_RESULT),
    (" 2+2 =5+1=", NO_RESULT, NO_RESULT),
    (" 2+2 =-3+5=", NO_RESULT, NO_RESULT),
    (" 2*3 =6+1=", NO_RESULT, NO_RESULT),
    (" 2+2 = 5+1=", NO_RESULT, NO_RESULT),
    (" 2 + 2 = 5+1=", NO_RESULT, NO_RESULT),
    (" 2+2 = -3+5=", NO_RESULT, NO_RESULT),
    (" 2+2 = 3*4=", NO_RESULT, NO_RESULT),
    (" 8/2 = 9/3=", NO_RESULT, NO_RESULT),
    (" 2+2  =  5+1=", NO_RESULT, NO_RESULT),
    (" x = 2+2=", " x = 2+2=4", " x = 2+2=4"),
    # RT5-B1: a leading sign needs a space (or Strict's '=') inside the run before it: at the run start
    # it may follow a run split (Firefox at NBSP: `5\u00a0-1.5+2=` shapes `-1.5+2=` alone).
    ("-3+5=", NO_RESULT, NO_RESULT),
    ("\u22123+5=", NO_RESULT, NO_RESULT),
    ("-1.5+2=", NO_RESULT, NO_RESULT),
    ("5\u00a0-1.5+2=", NO_RESULT, NO_RESULT),
    ("10\u00a0-3+5=", NO_RESULT, NO_RESULT),
    ("Total:\u00a05\u00a0-1+3=", NO_RESULT, NO_RESULT),
    ("=-3+5=", NO_RESULT, "=-3+5=2"),
    ("x=-1.5+1=", NO_RESULT, "x=-1.5+1=-0.5"),
    ("3+5=", "3+5=8", NO_RESULT),
    # R5-A6 (not a bug): U+2212 is a mathematical minus, never in a date.
    (" 2024\u221212\u221223=", " 2024\u221212\u221223=1989", " 2024\u221212\u221223=1989"),
    (" 2024-12-23=", NO_RESULT, NO_RESULT),
)


def rt5_lines_and_expected(mode):
    """Return (lines, hand-written expected renderings) of every RT5 case for a boundary mode.

    Args:
        mode: LOOSE or STRICT.
    """
    try:
        return [case[0] for case in RT5_CASES], [expected_line(case, mode) for case in RT5_CASES]
    except Exception as error:
        raise RuntimeError(f"rt5_lines_and_expected failed: {error}") from error
