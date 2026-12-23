"""Outlines for the text glyphs (printable ASCII, full-width digits, quotes, combining mark, and
the look-alike operators, dashes, currency signs and foreign digits of RT4-A).

A 14-segment LCD look that matches the 7-segment digits of glyph_outlines.py: the same
segment thickness, the same cell (x 90..510, y 0..700) and the same hexagonal bar tips.
Every glyph is a list of named segments (SEGMENT_SPECS) drawn on top of each other; the
letters and punctuation are table-driven (CHARACTER_SEGMENTS, keyed by the character).

No letter may look like a digit (RT4-A5: `2+2=OK` read `2+2=40K`): O and Q have large
rounded corners, S a diagonal lower stroke, G a low spur, l and i a foot. The digits themselves
are unchanged. tests/test_outline_decoder.py checks it from the outlines.
"""

import math

import constants
import glyph_outlines as outlines
import script_glyphs

# Segment kinds of SEGMENT_SPECS.
KIND_CLASSIC = "classic"
KIND_HORIZONTAL = "horizontal"
KIND_VERTICAL = "vertical"
KIND_DIAGONAL = "diagonal"
KIND_DOT = "dot"
KIND_RECTANGLE = "rectangle"
KIND_POLYGON = "polygon"

# Grid of the 14-segment cell (the axes of the bars; the digit cell is x 90..510, y 0..700).
GAP = outlines.SEGMENT_GAP
AXIS_LEFT = outlines.LEFT_AXIS
AXIS_RIGHT = outlines.RIGHT_AXIS
AXIS_TOP = outlines.TOP_AXIS
AXIS_BOTTOM = outlines.BOTTOM_AXIS
AXIS_MIDDLE = outlines.MIDDLE_AXIS
AXIS_CENTER = outlines.CENTER_X
AXIS_XHEIGHT = 415
AXIS_XMIDDLE = 225
AXIS_DESCENDER = -145
DOT_HEIGHT = 570
BAR_LEFT = AXIS_LEFT + GAP
BAR_RIGHT = AXIS_RIGHT - GAP
FULLWIDTH_SHIFT = 200
FULLWIDTH_TICK_LEFT = 20
FULLWIDTH_TICK_RIGHT = 980
FULLWIDTH_TICK_LENGTH = 110
COMBINING_LEFT = -420
COMBINING_RIGHT = -180
COMBINING_CENTER_Y = 760
COMBINING_HALF_THICKNESS = 30
THIN_HALF = 30
OCTAGON_CORNER = 70
BRACKET_TOP = 745
BRACKET_BOTTOM = -45
BRACKET_VERTICAL_TOP = 780
BRACKET_VERTICAL_BOTTOM = -80
COMMA_TAIL_LENGTH = 80
COMMA_HEAD_TOP = 700
COMMA_HEAD_BOTTOM = 620
COMMA_HALF_WIDTH = 40
BRACE_AXIS = AXIS_CENTER - 20
SEGMENT_SEPARATOR = " "
# RT4-A5 letter shapes (RT4-A5).
ROUND_CORNER = 150
G_SPUR_HEIGHT = 280
L_STEM_X = AXIS_CENTER - 60
I_SERIF_HALF = 140
# RT4-A look-alike glyphs (RT4-A2/A3/A4).
FULLWIDTH_OPERATOR_SHIFT = FULLWIDTH_SHIFT
MIDDLE_DOT_HALF = 40
OPERATOR_DOT_HALF = 32
BULLET_DOT_HALF = 55
FRACTION_SLASH_HALF_WIDTH = 110
DIVISION_SLASH_INSET = 60
ASTERISK_OPERATOR_ARM = 130
ASTERISK_SPOKE_HALF = 30
ASTERISK_ANGLES = (90, 30, 150)
LARGE_CROSS_DIAGONAL = 170
SMALL_CROSS_DIAGONAL = 110
NEGATION_HALF_WIDTH = 120
NEGATION_HALF_HEIGHT = 210
THIN_BAR_HALF = 25
PLUS_MINUS_ARM = 150
PLUS_MINUS_RAISE = 70
PLUS_MINUS_BAR_OFFSET = 200
PRIME_HALF_WIDTH = 30
PRIME_TOP = 720
PRIME_BOTTOM = 520
PRIME_SPACING = 90
DEGREE_CENTER_Y = 600
DEGREE_OUTER_HALF = 85
DEGREE_INNER_HALF = 40
RADICAL_INDEX_BOX = (40, 160, 430, 640)
RADICAL_INDEX_HALF = 15
RADICAL_INDEX_GAP = 4
APOSTROPHE_SHIFT = -40
# Dash half-lengths (U+2010 .. U+2015, U+FE63): each one differs, so the outline decoder can tell
# every dash from the hyphen and the minus by its outline alone.
DASH_SPECS = {
    "\u2010": (145, outlines.SEGMENT_HALF),
    "\u2011": (140, outlines.SEGMENT_HALF),
    "\u2012": (165, outlines.SEGMENT_HALF),
    "\u2013": (250, outlines.SEGMENT_HALF),
    "\u2014": (300, outlines.SEGMENT_HALF),
    "\u2015": (300, 28),
    "\ufe63": (100, outlines.SEGMENT_HALF),
}
# Foreign digits (RT4-A9): the 7-segment digit drawn in a box (left, right, bottom, top) with a bar
# half-thickness and a segment gap. Each notation has its own thickness or box, so no two share
# an outline with each other or with the ASCII digits.
DIGIT_BOX_FULL = (outlines.DIGIT_LEFT, outlines.DIGIT_RIGHT, outlines.DIGIT_BOTTOM, outlines.DIGIT_TOP)
DIGIT_BOX_SUPERSCRIPT = (195, 405, 400, 760)
DIGIT_BOX_SUBSCRIPT = (195, 405, -160, 200)
SCRIPT_DIGIT_HALF = 22
SCRIPT_DIGIT_GAP = 6
MATH_DIGIT_HALVES = (45, 24, 30, 42, 32)   # bold, double-struck, sans-serif, sans-serif bold, monospace
ARABIC_INDIC_DIGIT_HALF = 38
EXTENDED_ARABIC_INDIC_DIGIT_HALF = 40
DEVANAGARI_DIGIT_HALF = 28
CIRCLE_BOX = (50, 550, -60, 760)
CIRCLE_CORNER = 150
CIRCLE_HALF = 20
CIRCLED_DIGIT_HALF = 18
CIRCLED_DIGIT_GAP = 5
CIRCLED_SINGLE_BOX = (225, 375, 170, 530)
CIRCLED_PAIR_BOXES = ((140, 285, 170, 530), (315, 460, 170, 530))

SEGMENT_SPECS = {
    "wide_middle_left": (KIND_HORIZONTAL, BAR_LEFT, AXIS_CENTER - GAP, AXIS_MIDDLE),
    "wide_middle_right": (KIND_HORIZONTAL, AXIS_CENTER + GAP, BAR_RIGHT, AXIS_MIDDLE),
    "left_full": (KIND_VERTICAL, AXIS_LEFT, AXIS_BOTTOM, AXIS_TOP),
    "right_full": (KIND_VERTICAL, AXIS_RIGHT, AXIS_BOTTOM, AXIS_TOP),
    "center_full": (KIND_VERTICAL, AXIS_CENTER, AXIS_BOTTOM, AXIS_TOP),
    "center_upper": (KIND_VERTICAL, AXIS_CENTER, AXIS_MIDDLE + GAP, AXIS_TOP - GAP),
    "center_lower": (KIND_VERTICAL, AXIS_CENTER, AXIS_BOTTOM + GAP, AXIS_MIDDLE - GAP),
    "diag_upper_left": (KIND_DIAGONAL, (AXIS_LEFT + 8, AXIS_TOP - 8), (AXIS_CENTER - 18, AXIS_MIDDLE + 20)),
    "diag_upper_right": (KIND_DIAGONAL, (AXIS_RIGHT - 8, AXIS_TOP - 8), (AXIS_CENTER + 18, AXIS_MIDDLE + 20)),
    "diag_lower_left": (KIND_DIAGONAL, (AXIS_LEFT + 8, AXIS_BOTTOM + 8), (AXIS_CENTER - 18, AXIS_MIDDLE - 20)),
    "diag_lower_right": (KIND_DIAGONAL, (AXIS_RIGHT - 8, AXIS_BOTTOM + 8), (AXIS_CENTER + 18, AXIS_MIDDLE - 20)),
    # Lowercase (x-height) bars.
    "x_top": (KIND_HORIZONTAL, BAR_LEFT, BAR_RIGHT, AXIS_XHEIGHT),
    "x_middle": (KIND_HORIZONTAL, BAR_LEFT, BAR_RIGHT, AXIS_XMIDDLE),
    "x_left": (KIND_VERTICAL, AXIS_LEFT, AXIS_BOTTOM, AXIS_XHEIGHT),
    "x_right": (KIND_VERTICAL, AXIS_RIGHT, AXIS_BOTTOM, AXIS_XHEIGHT),
    "x_center": (KIND_VERTICAL, AXIS_CENTER, AXIS_BOTTOM, AXIS_XHEIGHT),
    "x_left_lower": (KIND_VERTICAL, AXIS_LEFT, AXIS_BOTTOM + GAP, AXIS_XMIDDLE - GAP),
    "x_left_upper": (KIND_VERTICAL, AXIS_LEFT, AXIS_XMIDDLE + GAP, AXIS_XHEIGHT - GAP),
    "x_right_lower": (KIND_VERTICAL, AXIS_RIGHT, AXIS_BOTTOM + GAP, AXIS_XMIDDLE - GAP),
    "x_right_upper": (KIND_VERTICAL, AXIS_RIGHT, AXIS_XMIDDLE + GAP, AXIS_XHEIGHT - GAP),
    # Descenders.
    "desc_bottom": (KIND_HORIZONTAL, BAR_LEFT, BAR_RIGHT, AXIS_DESCENDER),
    "desc_left": (KIND_VERTICAL, AXIS_LEFT, AXIS_DESCENDER, AXIS_XHEIGHT),
    "desc_right": (KIND_VERTICAL, AXIS_RIGHT, AXIS_DESCENDER, AXIS_XHEIGHT),
    "j_stem": (KIND_VERTICAL, AXIS_CENTER + 40, AXIS_DESCENDER, AXIS_XHEIGHT),
    "j_hook": (KIND_HORIZONTAL, AXIS_LEFT + 20, AXIS_CENTER + 40, AXIS_DESCENDER),
    "j_dot": (KIND_DOT, AXIS_CENTER + 40, DOT_HEIGHT),
    "i_dot": (KIND_DOT, AXIS_CENTER, DOT_HEIGHT),
    # Individual lowercase pieces.
    "f_stem": (KIND_VERTICAL, AXIS_CENTER - 30, AXIS_BOTTOM, AXIS_TOP),
    "f_hook": (KIND_HORIZONTAL, AXIS_CENTER - 30, BAR_RIGHT, AXIS_TOP),
    "f_bar": (KIND_HORIZONTAL, BAR_LEFT, AXIS_CENTER + 90, AXIS_XHEIGHT),
    "t_stem": (KIND_VERTICAL, AXIS_CENTER - 30, AXIS_BOTTOM, 590),
    "t_bar": (KIND_HORIZONTAL, BAR_LEFT, AXIS_CENTER + 110, AXIS_XHEIGHT),
    "t_foot": (KIND_HORIZONTAL, AXIS_CENTER - 30, BAR_RIGHT, AXIS_BOTTOM),
    "k_upper": (KIND_DIAGONAL, (AXIS_LEFT + 25, AXIS_XMIDDLE - 10), (AXIS_RIGHT - 10, AXIS_XHEIGHT - 8)),
    "k_lower": (KIND_DIAGONAL, (AXIS_LEFT + 60, AXIS_XMIDDLE + 40), (AXIS_RIGHT - 10, AXIS_BOTTOM + 8)),
    "v_left": (KIND_DIAGONAL, (AXIS_LEFT + 5, AXIS_XHEIGHT - 5), (AXIS_CENTER - 10, AXIS_BOTTOM + 5)),
    "v_right": (KIND_DIAGONAL, (AXIS_RIGHT - 5, AXIS_XHEIGHT - 5), (AXIS_CENTER + 10, AXIS_BOTTOM + 5)),
    "w_left": (KIND_DIAGONAL, (AXIS_LEFT + 25, AXIS_XMIDDLE + 60), (AXIS_CENTER - 5, AXIS_BOTTOM + 20)),
    "w_right": (KIND_DIAGONAL, (AXIS_RIGHT - 25, AXIS_XMIDDLE + 60), (AXIS_CENTER + 5, AXIS_BOTTOM + 20)),
    "x_down": (KIND_DIAGONAL, (AXIS_LEFT + 8, AXIS_XHEIGHT - 8), (AXIS_RIGHT - 8, AXIS_BOTTOM + 8)),
    "x_up": (KIND_DIAGONAL, (AXIS_LEFT + 8, AXIS_BOTTOM + 8), (AXIS_RIGHT - 8, AXIS_XHEIGHT - 8)),
    "y_left": (KIND_DIAGONAL, (AXIS_LEFT + 5, AXIS_XHEIGHT - 5), (AXIS_CENTER + 25, AXIS_BOTTOM - 5)),
    "y_right": (KIND_DIAGONAL, (AXIS_RIGHT - 5, AXIS_XHEIGHT - 5), (AXIS_CENTER - 85, AXIS_DESCENDER + 5)),
    "z_slash": (KIND_DIAGONAL, (AXIS_RIGHT - 25, AXIS_XHEIGHT - 20), (AXIS_LEFT + 25, AXIS_BOTTOM + 20)),
    # Uppercase pieces that are not part of the classic 14 segments.
    "v_cap_left": (KIND_DIAGONAL, (AXIS_LEFT + 5, AXIS_TOP - 5), (AXIS_CENTER - 10, AXIS_BOTTOM + 5)),
    "v_cap_right": (KIND_DIAGONAL, (AXIS_RIGHT - 5, AXIS_TOP - 5), (AXIS_CENTER + 10, AXIS_BOTTOM + 5)),
    "w_cap_left": (KIND_DIAGONAL, (AXIS_LEFT + 25, AXIS_MIDDLE + 40), (AXIS_CENTER - 5, AXIS_BOTTOM + 60)),
    "w_cap_right": (KIND_DIAGONAL, (AXIS_RIGHT - 25, AXIS_MIDDLE + 40), (AXIS_CENTER + 5, AXIS_BOTTOM + 60)),
    "z_cap_slash": (KIND_DIAGONAL, (AXIS_RIGHT - 15, AXIS_TOP - 30), (AXIS_LEFT + 15, AXIS_BOTTOM + 30)),
    "octagon_top": (KIND_HORIZONTAL, AXIS_LEFT + OCTAGON_CORNER, AXIS_RIGHT - OCTAGON_CORNER, AXIS_TOP),
    "octagon_bottom": (KIND_HORIZONTAL, AXIS_LEFT + OCTAGON_CORNER, AXIS_RIGHT - OCTAGON_CORNER, AXIS_BOTTOM),
    "octagon_left": (KIND_VERTICAL, AXIS_LEFT, AXIS_BOTTOM + OCTAGON_CORNER, AXIS_TOP - OCTAGON_CORNER),
    "octagon_right": (KIND_VERTICAL, AXIS_RIGHT, AXIS_BOTTOM + OCTAGON_CORNER, AXIS_TOP - OCTAGON_CORNER),
    "octagon_upper_left": (KIND_DIAGONAL, (AXIS_LEFT + 4, AXIS_TOP - OCTAGON_CORNER - 4), (AXIS_LEFT + OCTAGON_CORNER + 4, AXIS_TOP - 4)),
    "octagon_upper_right": (KIND_DIAGONAL, (AXIS_RIGHT - 4, AXIS_TOP - OCTAGON_CORNER - 4), (AXIS_RIGHT - OCTAGON_CORNER - 4, AXIS_TOP - 4)),
    "octagon_lower_left": (KIND_DIAGONAL, (AXIS_LEFT + 4, AXIS_BOTTOM + OCTAGON_CORNER + 4), (AXIS_LEFT + OCTAGON_CORNER + 4, AXIS_BOTTOM + 4)),
    "octagon_lower_right": (KIND_DIAGONAL, (AXIS_RIGHT - 4, AXIS_BOTTOM + OCTAGON_CORNER + 4), (AXIS_RIGHT - OCTAGON_CORNER - 4, AXIS_BOTTOM + 4)),
    "round_top": (KIND_HORIZONTAL, AXIS_LEFT + ROUND_CORNER, AXIS_RIGHT - ROUND_CORNER, AXIS_TOP),
    "round_bottom": (KIND_HORIZONTAL, AXIS_LEFT + ROUND_CORNER, AXIS_RIGHT - ROUND_CORNER, AXIS_BOTTOM),
    "round_left": (KIND_VERTICAL, AXIS_LEFT, AXIS_BOTTOM + ROUND_CORNER, AXIS_TOP - ROUND_CORNER),
    "round_right": (KIND_VERTICAL, AXIS_RIGHT, AXIS_BOTTOM + ROUND_CORNER, AXIS_TOP - ROUND_CORNER),
    "round_upper_left": (KIND_DIAGONAL, (AXIS_LEFT + 4, AXIS_TOP - ROUND_CORNER - 4), (AXIS_LEFT + ROUND_CORNER + 4, AXIS_TOP - 4)),
    "round_upper_right": (KIND_DIAGONAL, (AXIS_RIGHT - 4, AXIS_TOP - ROUND_CORNER - 4), (AXIS_RIGHT - ROUND_CORNER - 4, AXIS_TOP - 4)),
    "round_lower_left": (KIND_DIAGONAL, (AXIS_LEFT + 4, AXIS_BOTTOM + ROUND_CORNER + 4), (AXIS_LEFT + ROUND_CORNER + 4, AXIS_BOTTOM + 4)),
    "round_lower_right": (KIND_DIAGONAL, (AXIS_RIGHT - 4, AXIS_BOTTOM + ROUND_CORNER + 4), (AXIS_RIGHT - ROUND_CORNER - 4, AXIS_BOTTOM + 4)),
    "g_spur_stem": (KIND_VERTICAL, AXIS_RIGHT, AXIS_BOTTOM + GAP, G_SPUR_HEIGHT - GAP),
    "g_spur_bar": (KIND_HORIZONTAL, AXIS_CENTER, BAR_RIGHT, G_SPUR_HEIGHT),
    "l_flag": (KIND_HORIZONTAL, BAR_LEFT + 40, L_STEM_X, AXIS_TOP),
    "l_stem": (KIND_VERTICAL, L_STEM_X, AXIS_BOTTOM, AXIS_TOP),
    "l_foot": (KIND_HORIZONTAL, L_STEM_X, BAR_RIGHT, AXIS_BOTTOM),
    "i_flag": (KIND_HORIZONTAL, AXIS_CENTER - I_SERIF_HALF, AXIS_CENTER, AXIS_XHEIGHT),
    "i_foot": (KIND_HORIZONTAL, AXIS_CENTER - I_SERIF_HALF, AXIS_CENTER + I_SERIF_HALF, AXIS_BOTTOM),
    "q_tail": (KIND_DIAGONAL, (AXIS_CENTER + 20, 180), (AXIS_RIGHT + 60, AXIS_BOTTOM - 25)),
    "s_middle_left": (KIND_HORIZONTAL, BAR_LEFT, AXIS_CENTER - 20, AXIS_MIDDLE),
    "s_middle_right": (KIND_HORIZONTAL, AXIS_CENTER + 20, BAR_RIGHT, AXIS_MIDDLE),
    "question_stem": (KIND_VERTICAL, AXIS_CENTER, 150, 330),
    "question_dot": (KIND_DOT, AXIS_CENTER, 50),
    "at_inner": (KIND_VERTICAL, AXIS_CENTER + 60, AXIS_BOTTOM + 90, AXIS_MIDDLE - GAP),
    # Punctuation.
    "exclam_stem": (KIND_VERTICAL, AXIS_CENTER, 210, 700),
    "exclam_dot": (KIND_DOT, AXIS_CENTER, 50),
    "quote_left_stem": (KIND_VERTICAL, AXIS_CENTER - 70, 470, 700),
    "quote_right_stem": (KIND_VERTICAL, AXIS_CENTER + 70, 470, 700),
    "single_stem": (KIND_VERTICAL, AXIS_CENTER, 470, 700),
    "hash_left": (KIND_VERTICAL, AXIS_CENTER - 85, 40, 660),
    "hash_right": (KIND_VERTICAL, AXIS_CENTER + 85, 40, 660),
    "hash_upper": (KIND_HORIZONTAL, AXIS_LEFT - 20, AXIS_RIGHT + 20, 470),
    "hash_lower": (KIND_HORIZONTAL, AXIS_LEFT - 20, AXIS_RIGHT + 20, 230),
    "dollar_stem": (KIND_VERTICAL, AXIS_CENTER, -70, 770),
    "percent_upper": (KIND_RECTANGLE, 100, 540, 220, 670),
    "percent_lower": (KIND_RECTANGLE, 380, 30, 500, 160),
    "percent_slash": (KIND_DIAGONAL, (130, 40), (470, 660)),
    "paren_top": (KIND_DIAGONAL, (AXIS_CENTER + 90, 740), (AXIS_CENTER - 20, 570)),
    "paren_stem_left": (KIND_VERTICAL, AXIS_CENTER - 30, 140, 600),
    "paren_bottom": (KIND_DIAGONAL, (AXIS_CENTER - 20, 170), (AXIS_CENTER + 90, -40)),
    "paren_top_right": (KIND_DIAGONAL, (AXIS_CENTER - 90, 740), (AXIS_CENTER + 20, 570)),
    "paren_stem_right": (KIND_VERTICAL, AXIS_CENTER + 30, 140, 600),
    "paren_bottom_right": (KIND_DIAGONAL, (AXIS_CENTER + 20, 170), (AXIS_CENTER - 90, -40)),
    "colon_upper": (KIND_DOT, AXIS_CENTER, 440),
    "colon_lower": (KIND_DOT, AXIS_CENTER, 140),
    "semicolon_upper": (KIND_DOT, AXIS_CENTER, 440),
    "semicolon_dot": (KIND_DOT, AXIS_CENTER, 120),
    "semicolon_tail": (KIND_POLYGON, (AXIS_CENTER - 40, -80), (AXIS_CENTER + 42, 80), (AXIS_CENTER + 42, -10)),
    "less_upper": (KIND_DIAGONAL, (AXIS_CENTER + 120, 520), (AXIS_CENTER - 110, AXIS_MIDDLE)),
    "less_lower": (KIND_DIAGONAL, (AXIS_CENTER - 110, AXIS_MIDDLE), (AXIS_CENTER + 120, 180)),
    "greater_upper": (KIND_DIAGONAL, (AXIS_CENTER - 120, 520), (AXIS_CENTER + 110, AXIS_MIDDLE)),
    "greater_lower": (KIND_DIAGONAL, (AXIS_CENTER + 110, AXIS_MIDDLE), (AXIS_CENTER - 120, 180)),
    "bracket_left_stem": (KIND_VERTICAL, AXIS_CENTER - 90, BRACKET_VERTICAL_BOTTOM, BRACKET_VERTICAL_TOP),
    "bracket_left_top": (KIND_HORIZONTAL, AXIS_CENTER - 90, AXIS_CENTER + 100, BRACKET_TOP),
    "bracket_left_bottom": (KIND_HORIZONTAL, AXIS_CENTER - 90, AXIS_CENTER + 100, BRACKET_BOTTOM),
    "bracket_right_stem": (KIND_VERTICAL, AXIS_CENTER + 90, BRACKET_VERTICAL_BOTTOM, BRACKET_VERTICAL_TOP),
    "bracket_right_top": (KIND_HORIZONTAL, AXIS_CENTER - 100, AXIS_CENTER + 90, BRACKET_TOP),
    "bracket_right_bottom": (KIND_HORIZONTAL, AXIS_CENTER - 100, AXIS_CENTER + 90, BRACKET_BOTTOM),
    "backslash_bar": (KIND_DIAGONAL, (outlines.DIGIT_LEFT + 40, outlines.DIGIT_TOP), (outlines.DIGIT_RIGHT - 40, outlines.DIGIT_BOTTOM)),
    "caret_left": (KIND_DIAGONAL, (AXIS_CENTER - 150, 520), (AXIS_CENTER, 700)),
    "caret_right": (KIND_DIAGONAL, (AXIS_CENTER, 700), (AXIS_CENTER + 150, 520)),
    "underscore_bar": (KIND_HORIZONTAL, 80, 520, -30),
    "grave_tick": (KIND_DIAGONAL, (AXIS_CENTER - 70, 740), (AXIS_CENTER + 40, 600)),
    "brace_left_top": (KIND_HORIZONTAL, BRACE_AXIS, BAR_RIGHT - 30, AXIS_TOP),
    "brace_left_upper": (KIND_VERTICAL, BRACE_AXIS, AXIS_MIDDLE + GAP, AXIS_TOP),
    "brace_left_middle": (KIND_HORIZONTAL, AXIS_LEFT, BRACE_AXIS, AXIS_MIDDLE),
    "brace_left_lower": (KIND_VERTICAL, BRACE_AXIS, AXIS_BOTTOM, AXIS_MIDDLE - GAP),
    "brace_left_bottom": (KIND_HORIZONTAL, BRACE_AXIS, BAR_RIGHT - 30, AXIS_BOTTOM),
    "brace_right_top": (KIND_HORIZONTAL, BAR_LEFT + 30, AXIS_CENTER + 20, AXIS_TOP),
    "brace_right_upper": (KIND_VERTICAL, AXIS_CENTER + 20, AXIS_MIDDLE + GAP, AXIS_TOP),
    "brace_right_middle": (KIND_HORIZONTAL, AXIS_CENTER + 20, AXIS_RIGHT, AXIS_MIDDLE),
    "brace_right_lower": (KIND_VERTICAL, AXIS_CENTER + 20, AXIS_BOTTOM, AXIS_MIDDLE - GAP),
    "brace_right_bottom": (KIND_HORIZONTAL, BAR_LEFT + 30, AXIS_CENTER + 20, AXIS_BOTTOM),
    "bar_stem": (KIND_VERTICAL, AXIS_CENTER, -170, 780),
    "tilde_left": (KIND_DIAGONAL, (110, 300), (230, 395)),
    "tilde_middle": (KIND_DIAGONAL, (230, 395), (370, 305)),
    "tilde_right": (KIND_DIAGONAL, (370, 305), (490, 400)),
    "quoteright_head": (KIND_RECTANGLE, AXIS_CENTER - COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM, AXIS_CENTER + COMMA_HALF_WIDTH, COMMA_HEAD_TOP),
    "quoteright_tail": (KIND_POLYGON, (AXIS_CENTER - COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM - COMMA_TAIL_LENGTH), (AXIS_CENTER + COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM), (AXIS_CENTER + COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM - 60)),
    "quoteleft_head": (KIND_RECTANGLE, AXIS_CENTER - COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM, AXIS_CENTER + COMMA_HALF_WIDTH, COMMA_HEAD_TOP),
    "quoteleft_tail": (KIND_POLYGON, (AXIS_CENTER + COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM - COMMA_TAIL_LENGTH), (AXIS_CENTER - COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM), (AXIS_CENTER - COMMA_HALF_WIDTH, COMMA_HEAD_BOTTOM - 60)),
}

# Classic segment names a..g are the 7-segment bars of glyph_outlines; the 14-segment names are
# the diag_*, center_*, wide_* entries above. This map shortens them in the glyph table.
SHORT_NAMES = {
    "g1": "wide_middle_left",
    "g2": "wide_middle_right",
    "lw": "left_full",
    "rw": "right_full",
    "tw": "center_full",
    "ci": "center_upper",
    "cl": "center_lower",
    "h": "diag_upper_left",
    "j": "diag_upper_right",
    "k": "diag_lower_left",
    "m": "diag_lower_right",
    "xa": "x_top",
    "xg": "x_middle",
    "xlw": "x_left",
    "xrw": "x_right",
    "xci": "x_center",
    "xe": "x_left_lower",
    "xf": "x_left_upper",
    "xc": "x_right_lower",
    "xb": "x_right_upper",
    "xd": "d",
    "dd": "desc_bottom",
    "dl": "desc_left",
    "dr": "desc_right",
}
CLASSIC_NAMES = "abcdefg"

CHARACTER_SEGMENTS = {
    "A": "a b c e f g",
    "B": "a b c d g2 ci cl",
    "C": "a d e f",
    "D": "a b c d ci cl",
    "F": "a e f g",
    "G": "a f e d g_spur_stem g_spur_bar",
    "H": "b c e f g",
    "I": "a d ci cl",
    "J": "b c d e",
    "K": "e f g1 j m",
    "L": "d e f",
    "M": "e f b c h j",
    "N": "e f b c h m",
    "O": "round_top round_bottom round_left round_right round_upper_left "
         "round_upper_right round_lower_left round_lower_right",
    "P": "a b e f g",
    "Q": "round_top round_bottom round_left round_right round_upper_left "
         "round_upper_right round_lower_left round_lower_right q_tail",
    "R": "a b e f g1 g2 m",
    "S": "a f g1 m d",
    "T": "a ci cl",
    "U": "b c d e f",
    "V": "v_cap_left v_cap_right",
    "W": "e f b c w_cap_left w_cap_right",
    "X": "h j k m",
    "Y": "h j cl",
    "Z": "a d j k",
    "a": "xa xrw xd xe xg",
    "b": "lw xa xd xrw",
    "c": "xa xd xlw",
    "d": "rw xa xd xlw",
    "e": "xa xd xlw xg xb",
    "f": "f_stem f_hook f_bar",
    "g": "xa xf xg dr dd",
    "h": "lw xa xrw",
    "i": "xci i_dot i_flag i_foot",
    "j": "j_stem j_hook j_dot",
    "k": "lw k_upper k_lower",
    "l": "l_flag l_stem l_foot",
    "m": "xlw xa xrw xci",
    "n": "xlw xa xrw",
    "o": "xa xd xlw xrw",
    "p": "dl xa xrw xd",
    "q": "dr xa xlw xd",
    "s": "xa xf xg xc xd",
    "t": "t_stem t_bar t_foot",
    "u": "xlw xd xrw",
    "v": "v_left v_right",
    "w": "xlw xrw w_left w_right",
    "x": "x_down x_up",
    "y": "y_left y_right",
    "z": "xa xd z_slash",
    "!": "exclam_stem exclam_dot",
    '"': "quote_left_stem quote_right_stem",
    "#": "hash_left hash_right hash_upper hash_lower",
    "$": "a f g1 g2 c d dollar_stem",
    "%": "percent_upper percent_lower percent_slash",
    "&": "a f b g e d m",
    "'": "single_stem",
    "(": "paren_top paren_stem_left paren_bottom",
    ")": "paren_top_right paren_stem_right paren_bottom_right",
    ":": "colon_upper colon_lower",
    ";": "semicolon_upper semicolon_dot semicolon_tail",
    "<": "less_upper less_lower",
    ">": "greater_upper greater_lower",
    "?": "a b g2 question_stem question_dot",
    "@": "a b d e f g2 at_inner",
    "[": "bracket_left_stem bracket_left_top bracket_left_bottom",
    "\\": "backslash_bar",
    "]": "bracket_right_stem bracket_right_top bracket_right_bottom",
    "^": "caret_left caret_right",
    "_": "underscore_bar",
    "`": "grave_tick",
    "{": "brace_left_top brace_left_upper brace_left_middle brace_left_lower brace_left_bottom",
    "|": "bar_stem",
    "}": "brace_right_top brace_right_upper brace_right_middle brace_right_lower brace_right_bottom",
    "~": "tilde_left tilde_middle tilde_right",
}
# Glyphs that are not keyed by an ASCII character.
QUOTE_SEGMENTS = {
    "quoteleft": "quoteleft_head quoteleft_tail",
    "quoteright": "quoteright_head quoteright_tail",
}
ERROR_UNKNOWN_SEGMENT = "unknown segment"
ERROR_UNKNOWN_GLYPH = "unknown glyph"


def resolve_segment_name(segment_name):
    """Return the SEGMENT_SPECS key (or classic letter) a table token stands for.

    Args:
        segment_name: a token of CHARACTER_SEGMENTS (short or long name).
    """
    try:
        return SHORT_NAMES.get(segment_name, segment_name)
    except Exception as error:
        raise RuntimeError(f"resolve_segment_name failed: {error}") from error


def segment_contour(segment_name):
    """Return the clockwise contour of one named segment.

    Args:
        segment_name: a classic letter 'a'..'g', a SHORT_NAMES key or a SEGMENT_SPECS key.
    """
    try:
        resolved = resolve_segment_name(segment_name)
        if resolved in CLASSIC_NAMES and len(resolved) == 1:
            return outlines.segment_polygon(resolved)
        if resolved not in SEGMENT_SPECS:
            raise KeyError(f"{ERROR_UNKNOWN_SEGMENT} {segment_name!r}")
        spec = SEGMENT_SPECS[resolved]
        kind = spec[0]
        if kind == KIND_HORIZONTAL:
            return outlines.horizontal_segment(spec[1], spec[2], spec[3])
        if kind == KIND_VERTICAL:
            return outlines.vertical_segment(spec[1], spec[2], spec[3])
        if kind == KIND_DIAGONAL:
            return outlines.slanted_bar(spec[1], spec[2])
        if kind == KIND_DOT:
            return outlines.dot(spec[1], spec[2])
        if kind == KIND_RECTANGLE:
            return outlines.rectangle(spec[1], spec[2], spec[3], spec[4])
        if kind == KIND_POLYGON:
            return outlines.clockwise(list(spec[1:]))
        raise KeyError(f"{ERROR_UNKNOWN_SEGMENT} kind {kind!r}")
    except Exception as error:
        raise RuntimeError(f"segment_contour({segment_name!r}) failed: {error}") from error


def segments_contours(segment_text):
    """Return the contours of a space-separated list of segment names.

    Args:
        segment_text: tokens joined by SEGMENT_SEPARATOR.
    """
    try:
        return [segment_contour(segment_name) for segment_name in segment_text.split(SEGMENT_SEPARATOR)
                if segment_name]
    except Exception as error:
        raise RuntimeError(f"segments_contours failed: {error}") from error


def shift_contour(contour, shift_x):
    """Return a contour moved horizontally.

    Args:
        contour: list of (x, y) points.
        shift_x: units to add to every x.
    """
    try:
        return [(point_x + shift_x, point_y) for point_x, point_y in contour]
    except Exception as error:
        raise RuntimeError(f"shift_contour failed: {error}") from error


def fullwidth_digit_contours(glyph_name):
    """Return a full-width digit: the 7-segment digit centred in 1000 units plus two corner ticks.

    Args:
        glyph_name: one of constants.FULLWIDTH_DIGIT_NAMES.
    """
    try:
        value = constants.FULLWIDTH_DIGIT_NAMES.index(glyph_name)
        contours = [shift_contour(contour, FULLWIDTH_SHIFT) for contour in outlines.digit_contours(value)]
        contours.append(outlines.horizontal_segment(
            FULLWIDTH_TICK_LEFT, FULLWIDTH_TICK_LEFT + FULLWIDTH_TICK_LENGTH, AXIS_TOP))
        contours.append(outlines.horizontal_segment(
            FULLWIDTH_TICK_RIGHT - FULLWIDTH_TICK_LENGTH, FULLWIDTH_TICK_RIGHT, AXIS_BOTTOM))
        return contours
    except Exception as error:
        raise RuntimeError(f"fullwidth_digit_contours({glyph_name}) failed: {error}") from error


def text_glyph_contours(glyph_name):
    """Return the contours (closed clockwise polygons) of one text glyph.

    Args:
        glyph_name: a name from constants.TEXT_GLYPH_CHARS or constants.GLYPH_COMBINING_MARK.
    """
    try:
        if glyph_name == constants.GLYPH_COMBINING_MARK:
            return [outlines.horizontal_segment(
                COMBINING_LEFT, COMBINING_RIGHT, COMBINING_CENTER_Y, COMBINING_HALF_THICKNESS)]
        if glyph_name in constants.FULLWIDTH_DIGIT_NAMES:
            return fullwidth_digit_contours(glyph_name)
        if glyph_name in QUOTE_SEGMENTS:
            return segments_contours(QUOTE_SEGMENTS[glyph_name])
        if glyph_name in constants.LOOKALIKE_GLYPH_NAMES:
            return lookalike_contours(constants.LOOKALIKE_GLYPH_NAMES[glyph_name])
        if glyph_name in constants.FOREIGN_DIGIT_NAMES:
            return foreign_digit_contours(constants.FOREIGN_DIGIT_CHARS[constants.FOREIGN_DIGIT_NAMES.index(glyph_name)])
        if glyph_name in constants.INERT_TEXT_GLYPH_NAMES:
            return script_glyphs.inert_glyph_contours(constants.INERT_TEXT_GLYPH_NAMES[glyph_name])
        character = constants.TEXT_GLYPH_CHARS.get(glyph_name)
        if character not in CHARACTER_SEGMENTS:
            raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {glyph_name!r}")
        return segments_contours(CHARACTER_SEGMENTS[character])
    except Exception as error:
        raise RuntimeError(f"text_glyph_contours({glyph_name}) failed: {error}") from error



def qmark_shape_contour(shape):
    """Return the contour of one shape of a one-cell qmark variant (constants.QMARK_VARIANT_SHAPES).

    Args:
        shape: ("h", left, right, center_y, half), ("v", center_x, bottom, top, half) or
            ("r", left, bottom, right, top).
    """
    try:
        kind, *values = shape
        if kind == "h":
            return outlines.horizontal_segment(*values)
        if kind == "v":
            return outlines.vertical_segment(*values)
        if kind == "r":
            return outlines.rectangle(*values)
        raise ValueError(f"unknown qmark shape kind {kind!r}")
    except Exception as error:
        raise RuntimeError(f"qmark_shape_contour({shape}) failed: {error}") from error


def qmark_tail_contours(style=constants.QMARK_STYLE_WIDE):
    """Return the outline of the `=?` mark's tail (v3 item 2.8 prototype).

    wide: the '?' text glyph with the result underbar, both one cell to the right, so that '=' + this tail
    draws `=?` over two cells; the underbar marks the '?' as the font's result slot, unlike a typed '?'.
    stacked: a small '?' of solid bars centred above the '=' bars, in the same cell (like U+225F).
    stacked:A .. stacked:D: the whole one-cell mark, its own '=' included (constants.QMARK_VARIANT_SHAPES).

    Args:
        style: one of constants.QMARK_STYLES.
    """
    try:
        if style == constants.QMARK_STYLE_STACKED:
            return [outlines.rectangle(*bounds) for bounds in constants.QMARK_STACKED_RECTANGLES]
        if style in constants.QMARK_VARIANT_SHAPES:
            return [qmark_shape_contour(shape) for shape in constants.QMARK_VARIANT_SHAPES[style]]
        offset = constants.QMARK_TAIL_OFFSET
        contours = text_glyph_contours(constants.GLYPH_QUESTION) + outlines.underbar_contours()
        return [[(point_x + offset, point_y) for point_x, point_y in contour] for contour in contours]
    except Exception as error:
        raise RuntimeError(f"qmark_tail_contours({style}) failed: {error}") from error

def boxed_digit_contours(digit_value, box, half_thickness, gap=GAP):
    """Return a 7-segment digit drawn in any box, with any bar thickness (foreign digits, RT4-A9).

    The geometry is glyph_outlines.segment_polygon's, with the box and thickness as parameters.

    Args:
        digit_value: integer 0..9.
        box: (left, right, bottom, top) of the digit's ink.
        half_thickness: half of the bar thickness.
        gap: gap between neighbouring segments.
    """
    try:
        left, right, bottom, top = box
        left_axis, right_axis = left + half_thickness, right - half_thickness
        bottom_axis, top_axis = bottom + half_thickness, top - half_thickness
        middle_axis = (top + bottom) // 2
        polygons = {
            "a": outlines.horizontal_segment(left_axis + gap, right_axis - gap, top_axis, half_thickness),
            "b": outlines.vertical_segment(right_axis, middle_axis + gap, top_axis - gap, half_thickness),
            "c": outlines.vertical_segment(right_axis, bottom_axis + gap, middle_axis - gap, half_thickness),
            "d": outlines.horizontal_segment(left_axis + gap, right_axis - gap, bottom_axis, half_thickness),
            "e": outlines.vertical_segment(left_axis, bottom_axis + gap, middle_axis - gap, half_thickness),
            "f": outlines.vertical_segment(left_axis, middle_axis + gap, top_axis - gap, half_thickness),
            "g": outlines.horizontal_segment(left_axis + gap, right_axis - gap, middle_axis, half_thickness),
        }
        return [polygons[segment_letter] for segment_letter in outlines.DIGIT_SEGMENTS[digit_value]]
    except Exception as error:
        raise RuntimeError(f"boxed_digit_contours({digit_value}) failed: {error}") from error


def foreign_digit_contours(character):
    """Return the outline of a foreign digit: the matching digit, in its notation's box and weight.

    Args:
        character: one of constants.FOREIGN_DIGIT_CHARS.
    """
    try:
        if character in constants.MATH_DIGIT_CHARS:
            index = constants.MATH_DIGIT_CHARS.index(character)
            return boxed_digit_contours(index % 10, DIGIT_BOX_FULL, MATH_DIGIT_HALVES[index // 10])
        if character in constants.SUPERSCRIPT_DIGIT_CHARS:
            return boxed_digit_contours(constants.SUPERSCRIPT_DIGIT_CHARS.index(character), DIGIT_BOX_SUPERSCRIPT,
                                        SCRIPT_DIGIT_HALF, SCRIPT_DIGIT_GAP)
        if character in constants.SUBSCRIPT_DIGIT_CHARS:
            return boxed_digit_contours(constants.SUBSCRIPT_DIGIT_CHARS.index(character), DIGIT_BOX_SUBSCRIPT,
                                        SCRIPT_DIGIT_HALF, SCRIPT_DIGIT_GAP)
        if character in constants.CIRCLED_NUMBER_CHARS:
            return circled_number_contours(constants.CIRCLED_NUMBER_CHARS.index(character))
        notations = (
            (constants.ARABIC_INDIC_DIGIT_CHARS, ARABIC_INDIC_DIGIT_HALF),
            (constants.EXTENDED_ARABIC_INDIC_DIGIT_CHARS, EXTENDED_ARABIC_INDIC_DIGIT_HALF),
            (constants.DEVANAGARI_DIGIT_CHARS, DEVANAGARI_DIGIT_HALF),
        )
        for digit_chars, half_thickness in notations:
            if character in digit_chars:
                return boxed_digit_contours(digit_chars.index(character), DIGIT_BOX_FULL, half_thickness)
        raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {character!r}")
    except Exception as error:
        raise RuntimeError(f"foreign_digit_contours({character!r}) failed: {error}") from error


def shifted_symbol(glyph_name, shift_x=FULLWIDTH_OPERATOR_SHIFT):
    """Return a raw symbol's contours moved right (the full-width forms of + - * / =).

    Args:
        glyph_name: raw glyph name known to glyph_outlines.symbol_contours.
        shift_x: units to move right.
    """
    try:
        return [shift_contour(contour, shift_x) for contour in outlines.symbol_contours(glyph_name)]
    except Exception as error:
        raise RuntimeError(f"shifted_symbol({glyph_name}) failed: {error}") from error


def centered_dot(half_size):
    """Return a square dot centred on the operator axis (middle dots, bullet operator).

    Args:
        half_size: half the side of the square.
    """
    try:
        return [outlines.rectangle(AXIS_CENTER - half_size, AXIS_MIDDLE - half_size,
                                   AXIS_CENTER + half_size, AXIS_MIDDLE + half_size)]
    except Exception as error:
        raise RuntimeError(f"centered_dot failed: {error}") from error


def cross(diagonal):
    """Return a multiplication cross of the given half-diagonal, centred on the operator axis.

    Args:
        diagonal: half the horizontal (and vertical) extent of each bar.
    """
    try:
        return [
            outlines.slanted_bar((AXIS_CENTER - diagonal, AXIS_MIDDLE - diagonal),
                                 (AXIS_CENTER + diagonal, AXIS_MIDDLE + diagonal)),
            outlines.slanted_bar((AXIS_CENTER - diagonal, AXIS_MIDDLE + diagonal),
                                 (AXIS_CENTER + diagonal, AXIS_MIDDLE - diagonal)),
        ]
    except Exception as error:
        raise RuntimeError(f"cross({diagonal}) failed: {error}") from error


def asterisk_operator():
    """Return the asterisk operator U+2217: a six-spoke star centred on the operator axis."""
    try:
        spokes = []
        for angle_degrees in ASTERISK_ANGLES:
            angle = math.radians(angle_degrees)
            offset_x = ASTERISK_OPERATOR_ARM * math.cos(angle)
            offset_y = ASTERISK_OPERATOR_ARM * math.sin(angle)
            spokes.append(outlines.slanted_bar((AXIS_CENTER - offset_x, AXIS_MIDDLE - offset_y),
                                               (AXIS_CENTER + offset_x, AXIS_MIDDLE + offset_y),
                                               half_thickness=ASTERISK_SPOKE_HALF))
        return spokes
    except Exception as error:
        raise RuntimeError(f"asterisk_operator failed: {error}") from error


def negation_slash():
    """Return the slash that negates a relation (U+2260, U+226E, U+226F)."""
    try:
        return outlines.slanted_bar((AXIS_CENTER - NEGATION_HALF_WIDTH, AXIS_MIDDLE - NEGATION_HALF_HEIGHT),
                                    (AXIS_CENTER + NEGATION_HALF_WIDTH, AXIS_MIDDLE + NEGATION_HALF_HEIGHT))
    except Exception as error:
        raise RuntimeError(f"negation_slash failed: {error}") from error


def thin_bar(left_x, right_x, center_y):
    """Return a thin horizontal bar (the strokes of currency signs).

    Args:
        left_x: left tip.
        right_x: right tip.
        center_y: bar axis.
    """
    try:
        return outlines.horizontal_segment(left_x, right_x, center_y, THIN_BAR_HALF)
    except Exception as error:
        raise RuntimeError(f"thin_bar failed: {error}") from error


def lookalike_contours(character):
    """Return the outline of an RT4-A look-alike glyph (operators, dashes, currency, negated relations).

    Args:
        character: one of constants.LOOKALIKE_CHARS.
    """
    try:
        if character in constants.POINT_LOOKALIKE_CHARS + constants.DIGIT_SEPARATOR_LOOKALIKE_CHARS:
            return script_glyphs.separator_lookalike_contours(character)
        if character in DASH_SPECS:
            half_length, half_thickness = DASH_SPECS[character]
            return [outlines.horizontal_segment(AXIS_CENTER - half_length, AXIS_CENTER + half_length,
                                                AXIS_MIDDLE, half_thickness)]
        fullwidth = {"\uff0b": constants.GLYPH_PLUS, "\uff0d": constants.GLYPH_MINUS,
                     "\uff0a": constants.GLYPH_ASTERISK, "\uff0f": constants.GLYPH_SLASH,
                     constants.CHAR_FULLWIDTH_EQUAL: constants.GLYPH_EQUAL}
        if character in fullwidth:
            return shifted_symbol(fullwidth[character])
        builders = {
            "\u00b7": lambda: centered_dot(MIDDLE_DOT_HALF),
            "\u22c5": lambda: centered_dot(OPERATOR_DOT_HALF),
            "\u2219": lambda: centered_dot(BULLET_DOT_HALF),
            "\u2044": lambda: [outlines.slanted_bar((AXIS_CENTER - FRACTION_SLASH_HALF_WIDTH, outlines.DIGIT_BOTTOM),
                                                    (AXIS_CENTER + FRACTION_SLASH_HALF_WIDTH, outlines.DIGIT_TOP))],
            "\u2215": lambda: [outlines.slanted_bar((outlines.DIGIT_LEFT + DIVISION_SLASH_INSET, outlines.DIGIT_BOTTOM),
                                                    (outlines.DIGIT_RIGHT - DIVISION_SLASH_INSET, outlines.DIGIT_TOP))],
            "\u2217": asterisk_operator,
            "\u2715": lambda: cross(LARGE_CROSS_DIAGONAL),
            "\u2a2f": lambda: cross(SMALL_CROSS_DIAGONAL),
            "\u2260": lambda: outlines.symbol_contours(constants.GLYPH_EQUAL) + [negation_slash()],
            "\u226e": lambda: segments_contours(CHARACTER_SEGMENTS["<"]) + [negation_slash()],
            "\u226f": lambda: segments_contours(CHARACTER_SEGMENTS[">"]) + [negation_slash()],
            "\u20ac": lambda: segments_contours("a d e f") + [thin_bar(AXIS_LEFT - 60, AXIS_CENTER + 60, 420),
                                                             thin_bar(AXIS_LEFT - 60, AXIS_CENTER + 60, 280)],
            "\u00a3": lambda: [outlines.vertical_segment(AXIS_CENTER - 60, AXIS_BOTTOM, AXIS_TOP),
                               outlines.horizontal_segment(AXIS_CENTER - 60, BAR_RIGHT, AXIS_TOP),
                               thin_bar(BAR_LEFT, AXIS_CENTER + 80, AXIS_MIDDLE),
                               outlines.horizontal_segment(BAR_LEFT, BAR_RIGHT, AXIS_BOTTOM)],
            "\u00a5": lambda: segments_contours("h j cl") + [thin_bar(BAR_LEFT, BAR_RIGHT, 260),
                                                            thin_bar(BAR_LEFT, BAR_RIGHT, 130)],
            "\u00a2": lambda: segments_contours("xa xd xlw") + [outlines.vertical_segment(AXIS_CENTER, -60, 480)],
            "\u20b9": lambda: segments_contours("a b g") + [
                thin_bar(BAR_LEFT, BAR_RIGHT, 520),
                outlines.slanted_bar((AXIS_LEFT + 60, AXIS_MIDDLE - 20), (AXIS_RIGHT - 10, AXIS_BOTTOM + 8))],
            "\u20a9": lambda: segments_contours(CHARACTER_SEGMENTS["W"]) + [
                thin_bar(AXIS_LEFT - 40, AXIS_RIGHT + 40, 430)],
            "\u20bd": lambda: segments_contours(CHARACTER_SEGMENTS["P"]) + [
                thin_bar(AXIS_LEFT - 60, AXIS_CENTER + 60, 180)],
            "\u02bc": lambda: [shift_contour(contour, APOSTROPHE_SHIFT)
                               for contour in segments_contours(QUOTE_SEGMENTS["quoteright"])],
            "\u221a": lambda: radical_contours(None),
            "\u221b": lambda: radical_contours(3),
            "\u221c": lambda: radical_contours(4),
            "\u00b1": lambda: plus_minus_contours(True),
            "\u2213": lambda: plus_minus_contours(False),
            "\u2032": lambda: prime_contours(1),
            "\u2033": lambda: prime_contours(2),
            "\u2034": lambda: prime_contours(3),
            "\u00b0": degree_contours,
            "\u2030": lambda: segments_contours("percent_upper percent_slash") + [
                outlines.rectangle(250, 30, 350, 150), outlines.rectangle(420, 30, 520, 150)],
        }
        if character not in builders:
            raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {character!r}")
        return builders[character]()
    except Exception as error:
        raise RuntimeError(f"lookalike_contours({character!r}) failed: {error}") from error


def radical_contours(index_digit):
    """Return a radical sign (U+221A), with a small index digit for the cube and fourth roots.

    Args:
        index_digit: None, 3 or 4.
    """
    try:
        contours = [
            outlines.slanted_bar((AXIS_LEFT - 20, 330), (AXIS_LEFT + 60, 40)),
            outlines.slanted_bar((AXIS_LEFT + 60, 40), (AXIS_CENTER + 60, AXIS_TOP)),
            outlines.horizontal_segment(AXIS_CENTER + 60, BAR_RIGHT + 20, AXIS_TOP),
        ]
        if index_digit is not None:
            contours += boxed_digit_contours(index_digit, RADICAL_INDEX_BOX, RADICAL_INDEX_HALF, RADICAL_INDEX_GAP)
        return contours
    except Exception as error:
        raise RuntimeError(f"radical_contours({index_digit}) failed: {error}") from error


def plus_minus_contours(plus_on_top):
    """Return U+00B1 (plus above a bar) or U+2213 (bar above a plus).

    Args:
        plus_on_top: True for U+00B1, False for U+2213.
    """
    try:
        plus_y = AXIS_MIDDLE + PLUS_MINUS_RAISE if plus_on_top else AXIS_MIDDLE - PLUS_MINUS_RAISE
        bar_y = plus_y - PLUS_MINUS_BAR_OFFSET if plus_on_top else plus_y + PLUS_MINUS_BAR_OFFSET
        return [
            outlines.horizontal_segment(AXIS_CENTER - PLUS_MINUS_ARM, AXIS_CENTER + PLUS_MINUS_ARM, plus_y),
            outlines.vertical_segment(AXIS_CENTER, plus_y - PLUS_MINUS_ARM + 20, plus_y + PLUS_MINUS_ARM - 20),
            outlines.horizontal_segment(AXIS_CENTER - PLUS_MINUS_ARM, AXIS_CENTER + PLUS_MINUS_ARM, bar_y),
        ]
    except Exception as error:
        raise RuntimeError(f"plus_minus_contours failed: {error}") from error


def prime_contours(count):
    """Return one, two or three prime strokes (U+2032, U+2033, U+2034).

    Args:
        count: number of strokes.
    """
    try:
        first_x = AXIS_CENTER - PRIME_SPACING * (count - 1) // 2
        return [outlines.slanted_bar((first_x + index * PRIME_SPACING + PRIME_HALF_WIDTH, PRIME_TOP),
                                     (first_x + index * PRIME_SPACING - PRIME_HALF_WIDTH, PRIME_BOTTOM))
                for index in range(count)]
    except Exception as error:
        raise RuntimeError(f"prime_contours({count}) failed: {error}") from error


def degree_contours():
    """Return the degree sign U+00B0: a small square ring (the inner contour is a hole)."""
    try:
        outer = outlines.rectangle(AXIS_CENTER - DEGREE_OUTER_HALF, DEGREE_CENTER_Y - DEGREE_OUTER_HALF,
                                   AXIS_CENTER + DEGREE_OUTER_HALF, DEGREE_CENTER_Y + DEGREE_OUTER_HALF)
        inner = list(reversed(outlines.rectangle(AXIS_CENTER - DEGREE_INNER_HALF, DEGREE_CENTER_Y - DEGREE_INNER_HALF,
                                                 AXIS_CENTER + DEGREE_INNER_HALF, DEGREE_CENTER_Y + DEGREE_INNER_HALF)))
        return [outer, inner]
    except Exception as error:
        raise RuntimeError(f"degree_contours failed: {error}") from error


def circled_number_contours(number):
    """Return a circled number 0..20: a thin rounded ring around one or two small digits.

    Args:
        number: integer 0..20.
    """
    try:
        left, right, bottom, top = CIRCLE_BOX
        corner, half = CIRCLE_CORNER, CIRCLE_HALF
        contours = [
            outlines.horizontal_segment(left + corner, right - corner, top - half, half),
            outlines.horizontal_segment(left + corner, right - corner, bottom + half, half),
            outlines.vertical_segment(left + half, bottom + corner, top - corner, half),
            outlines.vertical_segment(right - half, bottom + corner, top - corner, half),
            outlines.slanted_bar((left + half, top - corner), (left + corner, top - half), half),
            outlines.slanted_bar((right - half, top - corner), (right - corner, top - half), half),
            outlines.slanted_bar((left + half, bottom + corner), (left + corner, bottom + half), half),
            outlines.slanted_bar((right - half, bottom + corner), (right - corner, bottom + half), half),
        ]
        digits = [int(digit_text) for digit_text in str(number)]
        boxes = (CIRCLED_SINGLE_BOX,) if len(digits) == 1 else CIRCLED_PAIR_BOXES
        for digit_value, box in zip(digits, boxes):
            contours += boxed_digit_contours(digit_value, box, CIRCLED_DIGIT_HALF, CIRCLED_DIGIT_GAP)
        return contours
    except Exception as error:
        raise RuntimeError(f"circled_number_contours({number}) failed: {error}") from error
