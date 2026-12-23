"""Regression cases for the red-team round RT7 (research/RT7-rc.md F1): HarfBuzz's hidden default-ignorables
(constants.HIDDEN_IGNORABLE_CHARS: the Mongolian free variation selectors U+180B..U+180D and U+180F, the TAG
characters U+E0020..U+E007F) inside an operand, between B and '=', or between '=' and a written answer.

HarfBuzz does not skip these in GSUB matching but draws them with no outline and no advance. Uncovered, each one
was an invisible boundary inside one run: `1234\\u180b5678+1=` showed 12345678+1=5679 and `2+2=\\u180b5` showed
2+2=45, in both styles. They are now covered by one inert glyph, a bad predecessor and a guard after '=' like
the other covered glyphs (rt6_cases.py, VS16).

Each case states, by hand and independently of the oracle, what each font must show (the same format as
rt1_cases.py and rt6_cases.py):
    NO_RESULT        the line renders exactly as typed
    a result string  the full line with the result(s) after the '=' of every valid expression
"""

from rt1_cases import LOOSE, NO_RESULT, STRICT, expected_line  # noqa: F401  (re-exported for callers)

FVS1 = "\u180b"
FVS2 = "\u180c"
FVS3 = "\u180d"
FVS4 = "\u180f"
TAG_SPACE = "\U000e0020"
TAG_DIGIT_ONE = "\U000e0031"
TAG_SMALL_A = "\U000e0061"
CANCEL_TAG = "\U000e007f"
# U+E0001 is default-ignorable but not hidden: HarfBuzz skips it, so the line is matched without it.
LANGUAGE_TAG = "\U000e0001"
TAG_SPACE_BULLET_LINE = TAG_SPACE + " 1+1="
STRICT_ANSWER_LINE = "=1+1=" + FVS1
SKIPPED_TAG_LINE = "1234" + LANGUAGE_TAG + "5678+1="
STRICT_SKIPPED_TAG_LINE = "=" + SKIPPED_TAG_LINE

# (input line, expected rendering in the loose Regular font, expected rendering in Strict).
RT7_CASES = (
    # RT7 F1 lines: a hidden character inside operand A (Regular showed the tail: 1234+1=5, 1000/7=0, 5679).
    ("123" + TAG_SPACE + "4+1=", NO_RESULT, NO_RESULT),
    ("1" + TAG_DIGIT_ONE + "000/7=", NO_RESULT, NO_RESULT),
    ("1234" + FVS1 + "5678+1=", NO_RESULT, NO_RESULT),
    ("1234" + FVS2 + "5678+1=", NO_RESULT, NO_RESULT),
    ("1234" + FVS3 + "5678+1=", NO_RESULT, NO_RESULT),
    ("1234" + FVS4 + "5678+1=", NO_RESULT, NO_RESULT),
    ("=12" + TAG_SMALL_A + "34+1=", NO_RESULT, NO_RESULT),
    (" 1.5" + TAG_SPACE + "2+1=", NO_RESULT, NO_RESULT),
    # Before A, in B, around the operator, between B and '=': no result.
    (TAG_SPACE + "1+1=", NO_RESULT, NO_RESULT),
    ("1" + CANCEL_TAG + "+1=", NO_RESULT, NO_RESULT),
    (" 3" + FVS1 + "\u00d74=", NO_RESULT, NO_RESULT),
    (" 8/" + TAG_DIGIT_ONE + "2=", NO_RESULT, NO_RESULT),
    (" 5+1" + TAG_SPACE + "=", NO_RESULT, NO_RESULT),
    # Multi-digit division (K = 2 grid): a hidden character in A or B, no result.
    ("1" + FVS1 + "000/37=", NO_RESULT, NO_RESULT),
    ("1/9" + FVS1 + "7=", NO_RESULT, NO_RESULT),
    ("1000/3" + TAG_DIGIT_ONE + "7=", NO_RESULT, NO_RESULT),
    ("=1000/3" + TAG_DIGIT_ONE + "7=", NO_RESULT, NO_RESULT),
    # RT7 F1 written answers (both styles showed 2+2=45): directly after '=' a hidden character guards the answer.
    ("2+2=" + FVS1 + "5", NO_RESULT, NO_RESULT),
    ("=2+2=" + TAG_DIGIT_ONE + "5", NO_RESULT, NO_RESULT),
    ("=2+2=" + FVS4 + "5", NO_RESULT, NO_RESULT),
    (" 1+1=" + FVS3 + "2", NO_RESULT, NO_RESULT),
    ("2+2=5" + CANCEL_TAG, NO_RESULT, NO_RESULT),
    # After the last '=' with nothing visible after it, the expression computes (the result goes before it).
    (STRICT_ANSWER_LINE, NO_RESULT, "=1+1=2" + FVS1),
    (" 2+2=" + FVS1, " 2+2=4" + FVS1, " 2+2=4" + FVS1),
    # A hidden character, then a space: the expression after the space computes in both fonts.
    (TAG_SPACE_BULLET_LINE, TAG_SPACE_BULLET_LINE + "2", TAG_SPACE_BULLET_LINE + "2"),
    # LANGUAGE TAG is skipped by HarfBuzz (not hidden): the operand reads as 12345678, as drawn.
    (SKIPPED_TAG_LINE, SKIPPED_TAG_LINE + "12345679", NO_RESULT),
    (STRICT_SKIPPED_TAG_LINE, NO_RESULT, STRICT_SKIPPED_TAG_LINE + "12345679"),
)


def rt7_lines_and_expected(mode):
    """Return (lines, hand-written expected renderings) of every RT7 case for a boundary mode.

    Args:
        mode: LOOSE or STRICT.
    """
    try:
        return [case[0] for case in RT7_CASES], [expected_line(case, mode) for case in RT7_CASES]
    except Exception as error:
        raise RuntimeError(f"rt7_lines_and_expected failed: {error}") from error
