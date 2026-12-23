"""Regression cases for the red-team round RT4-A (research/RT4-A-misreads.md): text-level misreads.

Each case states, by hand and independently of the oracle, what each font must show (the same
format as rt1_cases.py):
    NO_RESULT        the line renders exactly as typed
    a result string  the full line with the result(s) after the '=' of every valid expression

Most lines start with a space: that is Strict's start marker, so both fonts are tested on the
policy itself and not only on Strict's marker rule. A test passes only if the font shows exactly
this; a result that differs from the stated one is a WRONG answer and always fails.
"""

from rt1_cases import LOOSE, NO_RESULT, STRICT, expected_line  # noqa: F401  (re-exported for callers)

# (input line, expected rendering in the loose Regular font, expected rendering in Strict).
RT4_CASES = (
    # RT4-A1: an operator (or look-alike), then spaces, then A is a chain, not an expression.
    (" 1 + 2*3=", NO_RESULT, NO_RESULT),
    (" 10 - 3+2=", NO_RESULT, NO_RESULT),
    (" 1 + 2+3=", NO_RESULT, NO_RESULT),
    (" 100 - 20+5=", NO_RESULT, NO_RESULT),
    (" 8 / 2+2=", NO_RESULT, NO_RESULT),
    (" 8 \u00f7 2+2=", NO_RESULT, NO_RESULT),
    (" 2 \u00d7 3+4=", NO_RESULT, NO_RESULT),
    (" 2 * 3+4=", NO_RESULT, NO_RESULT),
    ("- 5+3=", NO_RESULT, NO_RESULT),
    (" - 5+3=", NO_RESULT, NO_RESULT),
    (" \u2212 5+3=", NO_RESULT, NO_RESULT),
    (" 1 +\u00a02*3=", NO_RESULT, NO_RESULT),
    (" 1 +   2*3=", NO_RESULT, NO_RESULT),
    (" 2*3 + 4*5=", NO_RESULT, NO_RESULT),
    ("=1 + 2*3=", NO_RESULT, NO_RESULT),
    (" 2 x 3+4=", NO_RESULT, NO_RESULT),
    (" 2x 3+4=", NO_RESULT, NO_RESULT),
    (" 2 X  3+4=", NO_RESULT, NO_RESULT),
    (" 10 \u2013 3+2=", NO_RESULT, NO_RESULT),
    (" 2 \u00b7 3+4=", NO_RESULT, NO_RESULT),
    (" \u221a 4+1=", NO_RESULT, NO_RESULT),
    # ... but '=' and words before the spaces still let a new expression start (D35).
    (" 1+1= 2+2=", " 1+1=2 2+2=4", " 1+1=2 2+2=4"),
    # RT5-A5 (D54): an '=' after spaces after a digit is a prose equality, so not after it.
    (" 2+2 = 3+4=", NO_RESULT, NO_RESULT),
    (" max 3+4=", " max 3+4=7", " max 3+4=7"),
    (" 2 max 3+4=", " 2 max 3+4=7", " 2 max 3+4=7"),
    # RT4-A2: U+2260 and friends have their own glyphs (HarfBuzz no longer decomposes them); '='
    # followed by a combining mark is not an '='.
    ("2+2\u22605", NO_RESULT, NO_RESULT),
    (" 2+2\u22605", NO_RESULT, NO_RESULT),
    (" 1+1\u22603", NO_RESULT, NO_RESULT),
    (" 2\u00d73\u22605", NO_RESULT, NO_RESULT),
    (" 2+2\u2260", NO_RESULT, NO_RESULT),
    (" 1+1\u2260 3", NO_RESULT, NO_RESULT),
    (" x\u22601+1=", NO_RESULT, NO_RESULT),
    (" 3\u226e2+1=", NO_RESULT, NO_RESULT),
    (" 3\u226f2+1=", NO_RESULT, NO_RESULT),
    (" a\u2260b", NO_RESULT, NO_RESULT),
    (" 2+2=\u03385", NO_RESULT, NO_RESULT),
    (" 2+2=\u0338", NO_RESULT, NO_RESULT),
    # RT4-A3: a written answer after '=' that starts with any visible character guards it.
    (" 3-5=\u20132", NO_RESULT, NO_RESULT),
    (" 7-9= \u20132", NO_RESULT, NO_RESULT),
    (" 3-5=\u20112", NO_RESULT, NO_RESULT),
    (" 3-5=\u20122", NO_RESULT, NO_RESULT),
    (" 3-5=\u20142", NO_RESULT, NO_RESULT),
    (" 3-5=\ufe632", NO_RESULT, NO_RESULT),
    (" 3-5=\uff0d2", NO_RESULT, NO_RESULT),
    (" 5+3=$9", NO_RESULT, NO_RESULT),
    (" 5+3= $9", NO_RESULT, NO_RESULT),
    (" 5+3=\u20ac9", NO_RESULT, NO_RESULT),
    (" 5+3= \u20ac9", NO_RESULT, NO_RESULT),
    (" 5+3=  \u00a39", NO_RESULT, NO_RESULT),
    (" 2+2=\u00a35", NO_RESULT, NO_RESULT),
    (" 2+2=\u00a55", NO_RESULT, NO_RESULT),
    (" 3*4=$12", NO_RESULT, NO_RESULT),
    (" 2+2=(5)", NO_RESULT, NO_RESULT),
    (" 2+2=(5", NO_RESULT, NO_RESULT),
    (" 2+2=#5", NO_RESULT, NO_RESULT),
    (" 2+2=,5", NO_RESULT, NO_RESULT),
    (" 2+2=\u00b75", NO_RESULT, NO_RESULT),
    (" 1+1=>2", NO_RESULT, NO_RESULT),
    (" 2+2=<3", NO_RESULT, NO_RESULT),
    (" 2+2=~5", NO_RESULT, NO_RESULT),
    (" 2+2=a2", NO_RESULT, NO_RESULT),
    (" 2+2=x3+4=", NO_RESULT, NO_RESULT),
    # ... but a visible character not followed by a digit still computes (D42 unchanged).
    (" 1+1=-x", " 1+1=2-x", " 1+1=2-x"),
    (" 2+2=-", " 2+2=4-", " 2+2=4-"),
    (" 1+1=)", " 1+1=2)", " 1+1=2)"),
    (" 2+2=?", " 2+2=4?", " 2+2=4?"),
    (" 7+5= ____", " 7+5=12 ____", " 7+5=12 ____"),
    (" 2+2=/=5", " 2+2=4/=5", " 2+2=4/=5"),
    (" 2+2= (5)", " 2+2=4 (5)", " 2+2=4 (5)"),
    # RT4-A4 (and RT4-C): look-alike operators, separators and math signs stay in the run and
    # are bad predecessors of A.
    ("2\u00b73+4=", NO_RESULT, NO_RESULT),
    ("2\u22c53+4=", NO_RESULT, NO_RESULT),
    ("2\u22193+4=", NO_RESULT, NO_RESULT),
    ("2\u22173+4=", NO_RESULT, NO_RESULT),
    ("2\u27153+4=", NO_RESULT, NO_RESULT),
    ("2\u2a2f3+4=", NO_RESULT, NO_RESULT),
    ("2\uff0a3+4=", NO_RESULT, NO_RESULT),
    ("10\u20133+2=", NO_RESULT, NO_RESULT),
    ("10\u20143+2=", NO_RESULT, NO_RESULT),
    ("10\u20123+2=", NO_RESULT, NO_RESULT),
    ("10\u20113+2=", NO_RESULT, NO_RESULT),
    ("10\u20103+2=", NO_RESULT, NO_RESULT),
    ("10\u20153+2=", NO_RESULT, NO_RESULT),
    ("10\ufe633+2=", NO_RESULT, NO_RESULT),
    ("10\uff0d3+2=", NO_RESULT, NO_RESULT),
    ("1\u20442+1=", NO_RESULT, NO_RESULT),
    ("3\u22154+1=", NO_RESULT, NO_RESULT),
    ("6\uff0f3+1=", NO_RESULT, NO_RESULT),
    ("1\uff0b2+3=", NO_RESULT, NO_RESULT),
    ("2\u00b75+1=", NO_RESULT, NO_RESULT),
    ("1\u02bc000+1=", NO_RESULT, NO_RESULT),
    ("1+2\uff1d3+4=", NO_RESULT, NO_RESULT),
    ("\u221a4+1=", NO_RESULT, NO_RESULT),
    ("\u221b8+1=", NO_RESULT, NO_RESULT),
    ("4\u203230+1=", NO_RESULT, NO_RESULT),
    ("4\u203330+1=", NO_RESULT, NO_RESULT),
    ("45\u00b03+1=", NO_RESULT, NO_RESULT),
    ("5\u20303+1=", NO_RESULT, NO_RESULT),
    ("\u00b12+1=", NO_RESULT, NO_RESULT),
    ("\u22132+1=", NO_RESULT, NO_RESULT),
    ("\u20ac5+3=", NO_RESULT, NO_RESULT),
    # RT4-A5: letters are drawn unlike digits (tests/test_outline_decoder.py checks the outlines);
    # as text they never guard '='.
    ("2+2=O", "2+2=4O", NO_RESULT),
    (" 2+2=OK", " 2+2=4OK", " 2+2=4OK"),
    (" 5+5=lO", " 5+5=10lO", " 5+5=10lO"),
    (" 1+1=S", " 1+1=2S", " 1+1=2S"),
    # RT4-A6: every Zs space is space-like (no fallback split in Firefox / CoreText).
    ("1\u2002000+1=", NO_RESULT, NO_RESULT),
    ("1\u2003000+1=", NO_RESULT, NO_RESULT),
    ("1\u2005000+1=", NO_RESULT, NO_RESULT),
    ("1\u2000000+1=", NO_RESULT, NO_RESULT),
    ("1\u2006000+1=", NO_RESULT, NO_RESULT),
    ("1\u205f000+1=", NO_RESULT, NO_RESULT),
    ("1\u3000000+1=", NO_RESULT, NO_RESULT),
    (" 2+2=\u20035", NO_RESULT, NO_RESULT),
    (" 2+2=\u30005", NO_RESULT, NO_RESULT),
    (" 2+2=\u20025", NO_RESULT, NO_RESULT),
    ("\u3000129+871=", "\u3000129+871=1000", "\u3000129+871=1000"),
    (" 1+1=\u30002+2=", " 1+1=2\u30002+2=4", " 1+1=2\u30002+2=4"),
    # RT4-A7: a TAB is a space.
    (" 2+2=\t5", NO_RESULT, NO_RESULT),
    (" 7+5=\t12", NO_RESULT, NO_RESULT),
    ("1\t000+1=", NO_RESULT, NO_RESULT),
    ("\t12+30=", "\t12+30=42", "\t12+30=42"),
    (" 1+1=\t2+2=", " 1+1=2\t2+2=4", " 1+1=2\t2+2=4"),
    # RT4-A8: in Strict, an '=' right after a digit ends an earlier equation; it is no start marker.
    (" 2+2=5+1=", NO_RESULT, NO_RESULT),
    (" 1+1=2+3=", NO_RESULT, NO_RESULT),
    (" 2\u00d73=6\u00d74=", NO_RESULT, NO_RESULT),
    (" 3*4=12+5=", NO_RESULT, NO_RESULT),
    (" 3+4=9+1=", NO_RESULT, NO_RESULT),
    (" 1+1=2+2=", NO_RESULT, NO_RESULT),
    (" 8/2=9/3=", NO_RESULT, NO_RESULT),
    ("2+2=5+1=", NO_RESULT, NO_RESULT),
    (" 1+1=21111111111111111111\u00d73=", NO_RESULT, NO_RESULT),
    (" 1+1=12222222222222222222/3=", NO_RESULT, NO_RESULT),
    ("=12+30=", NO_RESULT, "=12+30=42"),
    (" =12+30=", NO_RESULT, " =12+30=42"),
    ("x=12+3=", NO_RESULT, "x=12+3=15"),
    (" 2>=1+1=", NO_RESULT, " 2>=1+1=2"),
    (" 1+1= =2+2=", " 1+1=2 =2+2=", " 1+1=2 =2+2=4"),
    # RT4-A9: digits of other notations are covered, drawn like digits, never computed, and
    # digit-like for every guard.
    ("\U0001d7cf29+871=", NO_RESULT, NO_RESULT),
    ("\U0001d7d929+871=", NO_RESULT, NO_RESULT),
    ("\U0001d7ed29+871=", NO_RESULT, NO_RESULT),
    ("\u09673+4=", NO_RESULT, NO_RESULT),
    ("\u24603+4=", NO_RESULT, NO_RESULT),
    ("\u24ea+1=", NO_RESULT, NO_RESULT),
    ("\u00b93+4=", NO_RESULT, NO_RESULT),
    ("\u20813+4=", NO_RESULT, NO_RESULT),
    (" \U0001d7cf 000+1=", NO_RESULT, NO_RESULT),
    (" 2+2=\U0001d7d2", NO_RESULT, NO_RESULT),
    (" 2+2= \u2463", NO_RESULT, NO_RESULT),
    (" 2+2=\u2074", NO_RESULT, NO_RESULT),
    (" 2+2=\u0968", NO_RESULT, NO_RESULT),
    (" 2\u00b2+1=", NO_RESULT, NO_RESULT),
    # Arabic-Indic digits: HarfBuzz guesses an Arabic (right-to-left) run, so Strict never
    # computes there (D41); Regular computes in logical order and the digits guard like any digit.
    ("\u0661\u06623+4=", NO_RESULT, NO_RESULT),
    ("3+4=\u0667", NO_RESULT, NO_RESULT),
    ("\u06f13+4=", NO_RESULT, NO_RESULT),
    (" 12+3= \u06f5", NO_RESULT, NO_RESULT),
    ("\u0661a 3+4=", "\u0661a 3+4=7", NO_RESULT),
    # A keycap list bullet, then a sum: RT4 called it "not a bug" (2+3=5 in Regular). Since v3.0 (RT6-A A2,
    # RT6-B B2) U+20E3 and VS16 are inert covered glyphs, bad predecessors of A, so it shows nothing; a space
    # after the bullet computes (rt6_cases.py).
    ("1\ufe0f\u20e32+3=", NO_RESULT, NO_RESULT),
    # RT4-A10: a combining mark after '=' guards it.
    (" 2+2=\u034f5", NO_RESULT, NO_RESULT),
    (" 1+1=\u03365", NO_RESULT, NO_RESULT),
    (" 1+1=\u0301", NO_RESULT, NO_RESULT),
    # RT4-A11: uncovered default-ignorables are transparent in HarfBuzz (the line computes as the
    # reader sees it), and they never hide or show an extra character when decoded.
    (" 1\u200b29+871=", " 1\u200b29+871=1000", " 1\u200b29+871=1000"),
    (" 12\u00ad9+871=", " 12\u00ad9+871=1000", " 12\u00ad9+871=1000"),
    ("1\u00ad29+871=", "1\u00ad29+871=1000", NO_RESULT),
    (" 12\u200e9+871=", " 12\u200e9+871=1000", " 12\u200e9+871=1000"),
    (" 1\u200d2+3=", " 1\u200d2+3=15", " 1\u200d2+3=15"),
    (" 1\u200b+1=", " 1\u200b+1=2", " 1\u200b+1=2"),
    (" 1+1=\u200b", " 1+1=2\u200b", " 1+1=2\u200b"),
    (" 2+2=\u200b5", NO_RESULT, NO_RESULT),
    (" 2+2=\u200d5", NO_RESULT, NO_RESULT),
    (" 2+2=\ufe0f5", NO_RESULT, NO_RESULT),
    (" 2+2=\u20605", NO_RESULT, NO_RESULT),
    (" 2+2=\ufeff5", NO_RESULT, NO_RESULT),
    (" 129+871=\u200e5", NO_RESULT, NO_RESULT),
    (" 1\u2060 000+1=", NO_RESULT, NO_RESULT),
    # Checked and not a bug (report): correct answers to what was typed.
    (" 1920\u00d71080=", " 1920\u00d71080=2073600", " 1920\u00d71080=2073600"),
    (" 9-5=", " 9-5=4", " 9-5=4"),
    (" 1/2=", " 1/2=0.5", " 1/2=0.5"),
    (" 0\u00d75=", " 0\u00d75=0", " 0\u00d75=0"),
    (" 2+2= 3*12=", " 2+2=4 3*12=36", " 2+2=4 3*12=36"),
    (" 12\u00d734= 56", NO_RESULT, NO_RESULT),
    (" 5+5=10kg", NO_RESULT, NO_RESULT),
    (" 2026-12-23=", NO_RESULT, NO_RESULT),
    (" 192.168.1.1+1=", NO_RESULT, NO_RESULT),
    (" a[1+1=]", NO_RESULT, NO_RESULT),
    (" 1+1==2", NO_RESULT, NO_RESULT),
    (" $5+3=", NO_RESULT, NO_RESULT),
)


def rt4_lines_and_expected(mode):
    """Return (lines, hand-written expected renderings) of every RT4 case for a boundary mode.

    Args:
        mode: LOOSE or STRICT.
    """
    try:
        return [case[0] for case in RT4_CASES], [expected_line(case, mode) for case in RT4_CASES]
    except Exception as error:
        raise RuntimeError(f"rt4_lines_and_expected failed: {error}") from error
