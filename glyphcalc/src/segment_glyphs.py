"""Outlines for the text glyphs (printable ASCII, full-width digits, quotes, combining mark).

A 14-segment LCD look that matches the 7-segment digits of glyph_outlines.py: the same
segment thickness, the same cell (x 90..510, y 0..700) and the same hexagonal bar tips.
Every glyph is a list of named segments (SEGMENT_SPECS) drawn on top of each other; the
letters and punctuation are table-driven (CHARACTER_SEGMENTS, keyed by the character).
"""

import constants
import glyph_outlines as outlines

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
    "G": "a c d e f g2",
    "H": "b c e f g",
    "I": "a d ci cl",
    "J": "b c d e",
    "K": "e f g1 j m",
    "L": "d e f",
    "M": "e f b c h j",
    "N": "e f b c h m",
    "O": "octagon_top octagon_bottom octagon_left octagon_right octagon_upper_left "
         "octagon_upper_right octagon_lower_left octagon_lower_right",
    "P": "a b e f g",
    "Q": "octagon_top octagon_bottom octagon_left octagon_right octagon_upper_left "
         "octagon_upper_right octagon_lower_left octagon_lower_right q_tail",
    "R": "a b e f g1 g2 m",
    "S": "a f s_middle_left s_middle_right c d",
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
    "i": "xci i_dot",
    "j": "j_stem j_hook j_dot",
    "k": "lw k_upper k_lower",
    "l": "tw",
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
        character = constants.TEXT_GLYPH_CHARS.get(glyph_name)
        if character not in CHARACTER_SEGMENTS:
            raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {glyph_name!r}")
        return segments_contours(CHARACTER_SEGMENTS[character])
    except Exception as error:
        raise RuntimeError(f"text_glyph_contours({glyph_name}) failed: {error}") from error
