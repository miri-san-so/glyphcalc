"""Regression cases for the red-team round RT6 (research/RT6-A-tiers.md A2, research/RT6-B-div.md B2): the
combining enclosing keycap U+20E3 and VS16 U+FE0F inside or before an operand (v3.0, constants.KEYCAP_CHARS).

Before v3.0 neither was covered: in Regular U+20E3 was a valid left boundary (`1⃣000/7=` showed 000/7=0,
`12⃣22+1=` showed 22+1=23), and VS16 was transparent to HarfBuzz's context matching (`1️000/7=` showed
1000/7). Both are now inert covered glyphs, bad predecessors like every covered glyph.

Each case states, by hand and independently of the oracle, what each font must show (the same format as
rt1_cases.py, rt4_cases.py and rt5_cases.py):
    NO_RESULT        the line renders exactly as typed
    a result string  the full line with the result(s) after the '=' of every valid expression
"""

from rt1_cases import LOOSE, NO_RESULT, STRICT, expected_line  # noqa: F401  (re-exported for callers)

KEYCAP = "\u20e3"
VS16 = "\ufe0f"
KEYCAP_ONE = "1" + VS16 + KEYCAP
KEYCAP_BULLET_LINE = " " + KEYCAP_ONE + " 2+3="

# (input line, expected rendering in the loose Regular font, expected rendering in Strict).
RT6_CASES = (
    # The keycap, alone or in the full sequence, inside or right before operand A: no result.
    ("1" + KEYCAP + "000/7=", NO_RESULT, NO_RESULT),
    ("1" + KEYCAP + "+1=", NO_RESULT, NO_RESULT),
    ("12" + KEYCAP + "22+1=", NO_RESULT, NO_RESULT),
    ("12" + KEYCAP + "22222222222222222223+1=", NO_RESULT, NO_RESULT),
    (KEYCAP_ONE + "000/7=", NO_RESULT, NO_RESULT),
    (KEYCAP_ONE + "2+3=", NO_RESULT, NO_RESULT),
    (" " + KEYCAP_ONE + "2+3=", NO_RESULT, NO_RESULT),
    (KEYCAP + "1+1=", NO_RESULT, NO_RESULT),
    ("3" + KEYCAP + "*4=", NO_RESULT, NO_RESULT),
    # VS16 alone inside an operand, or between B and '=': no result.
    ("1" + VS16 + "000/7=", NO_RESULT, NO_RESULT),
    ("1" + VS16 + "+1=", NO_RESULT, NO_RESULT),
    (" 5+1" + VS16 + "=", NO_RESULT, NO_RESULT),
    (" 2.5" + VS16 + "5+1=", NO_RESULT, NO_RESULT),
    # Directly after '=' and before a digit, either one guards a written answer.
    (" 1+1=" + KEYCAP + "2", NO_RESULT, NO_RESULT),
    (" 1+1=" + VS16 + "2", NO_RESULT, NO_RESULT),
    # A keycap bullet, then a space: the expression after the space computes in both fonts.
    (KEYCAP_BULLET_LINE, KEYCAP_BULLET_LINE + "5", KEYCAP_BULLET_LINE + "5"),
)


def rt6_lines_and_expected(mode):
    """Return (lines, hand-written expected renderings) of every RT6 case for a boundary mode.

    Args:
        mode: LOOSE or STRICT.
    """
    try:
        return [case[0] for case in RT6_CASES], [expected_line(case, mode) for case in RT6_CASES]
    except Exception as error:
        raise RuntimeError(f"rt6_lines_and_expected failed: {error}") from error
