"""Self-drawn 7-segment style outlines for GlyphCalc (TrueType quadratic, UPM 1000).

All visible glyphs share the monospace advance width ``ADVANCE_WIDTH``. Internal state
glyphs are produced as TrueType composites of these base outlines (see build_font.py).
"""

from fontTools.pens.ttGlyphPen import TTGlyphPen

import constants

SEGMENT_THICKNESS = 70
SEGMENT_HALF = SEGMENT_THICKNESS // 2
SEGMENT_GAP = 10
DIGIT_LEFT = 90
DIGIT_RIGHT = 510
DIGIT_BOTTOM = 0
DIGIT_TOP = 700
LEFT_AXIS = DIGIT_LEFT + SEGMENT_HALF
RIGHT_AXIS = DIGIT_RIGHT - SEGMENT_HALF
BOTTOM_AXIS = DIGIT_BOTTOM + SEGMENT_HALF
TOP_AXIS = DIGIT_TOP - SEGMENT_HALF
MIDDLE_AXIS = (DIGIT_TOP + DIGIT_BOTTOM) // 2
CENTER_X = constants.ADVANCE_WIDTH // 2

# Classic 7-segment assignment: a=top, b=upper right, c=lower right, d=bottom,
# e=lower left, f=upper left, g=middle.
DIGIT_SEGMENTS = {
    0: "abcdef",
    1: "bc",
    2: "abged",
    3: "abgcd",
    4: "fgbc",
    5: "afgcd",
    6: "afgedc",
    7: "abc",
    8: "abcdefg",
    9: "abcdfg",
}


def horizontal_segment(left_x, right_x, center_y, half_thickness=SEGMENT_HALF):
    """Return a clockwise hexagonal horizontal bar as a list of (x, y) points.

    Args:
        left_x: x coordinate of the left tip.
        right_x: x coordinate of the right tip.
        center_y: y coordinate of the bar axis.
        half_thickness: half of the bar thickness.
    """
    try:
        return [
            (left_x, center_y),
            (left_x + half_thickness, center_y + half_thickness),
            (right_x - half_thickness, center_y + half_thickness),
            (right_x, center_y),
            (right_x - half_thickness, center_y - half_thickness),
            (left_x + half_thickness, center_y - half_thickness),
        ]
    except Exception as error:
        raise RuntimeError(f"horizontal_segment failed: {error}") from error


def vertical_segment(center_x, bottom_y, top_y, half_thickness=SEGMENT_HALF):
    """Return a clockwise hexagonal vertical bar as a list of (x, y) points.

    Args:
        center_x: x coordinate of the bar axis.
        bottom_y: y coordinate of the bottom tip.
        top_y: y coordinate of the top tip.
        half_thickness: half of the bar thickness.
    """
    try:
        return [
            (center_x, bottom_y),
            (center_x - half_thickness, bottom_y + half_thickness),
            (center_x - half_thickness, top_y - half_thickness),
            (center_x, top_y),
            (center_x + half_thickness, top_y - half_thickness),
            (center_x + half_thickness, bottom_y + half_thickness),
        ]
    except Exception as error:
        raise RuntimeError(f"vertical_segment failed: {error}") from error


def rectangle(left_x, bottom_y, right_x, top_y):
    """Return a clockwise axis-aligned rectangle contour.

    Args:
        left_x: minimum x.
        bottom_y: minimum y.
        right_x: maximum x.
        top_y: maximum y.
    """
    try:
        return [(left_x, bottom_y), (left_x, top_y), (right_x, top_y), (right_x, bottom_y)]
    except Exception as error:
        raise RuntimeError(f"rectangle failed: {error}") from error


def segment_polygon(segment_letter):
    """Return the contour of one named 7-segment element ('a'..'g').

    Args:
        segment_letter: one of 'abcdefg'.
    """
    try:
        gap = SEGMENT_GAP
        polygons = {
            "a": horizontal_segment(LEFT_AXIS + gap, RIGHT_AXIS - gap, TOP_AXIS),
            "b": vertical_segment(RIGHT_AXIS, MIDDLE_AXIS + gap, TOP_AXIS - gap),
            "c": vertical_segment(RIGHT_AXIS, BOTTOM_AXIS + gap, MIDDLE_AXIS - gap),
            "d": horizontal_segment(LEFT_AXIS + gap, RIGHT_AXIS - gap, BOTTOM_AXIS),
            "e": vertical_segment(LEFT_AXIS, BOTTOM_AXIS + gap, MIDDLE_AXIS - gap),
            "f": vertical_segment(LEFT_AXIS, MIDDLE_AXIS + gap, TOP_AXIS - gap),
            "g": horizontal_segment(LEFT_AXIS + gap, RIGHT_AXIS - gap, MIDDLE_AXIS),
        }
        return polygons[segment_letter]
    except Exception as error:
        raise RuntimeError(f"segment_polygon({segment_letter!r}) failed: {error}") from error


def draw_contours(contours):
    """Draw closed polygon contours into a new TrueType glyph.

    Args:
        contours: iterable of point lists; each list is one closed contour.
    """
    try:
        pen = TTGlyphPen(None)
        for contour in contours:
            pen.moveTo(contour[0])
            for point in contour[1:]:
                pen.lineTo(point)
            pen.closePath()
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"draw_contours failed: {error}") from error


def empty_glyph():
    """Return a TrueType glyph without contours (used for space, blanks, .notdef base)."""
    try:
        return TTGlyphPen(None).glyph()
    except Exception as error:
        raise RuntimeError(f"empty_glyph failed: {error}") from error


def digit_contours(digit_value):
    """Return the 7-segment contours for a decimal digit.

    Args:
        digit_value: integer 0..9.
    """
    try:
        return [segment_polygon(segment_letter) for segment_letter in DIGIT_SEGMENTS[digit_value]]
    except Exception as error:
        raise RuntimeError(f"digit_contours({digit_value}) failed: {error}") from error


def symbol_contours(glyph_name):
    """Return the contours for a raw non-digit symbol glyph.

    Args:
        glyph_name: one of the raw symbol glyph names defined in constants.
    """
    try:
        if glyph_name == constants.GLYPH_PLUS:
            return [
                horizontal_segment(CENTER_X - 180, CENTER_X + 180, MIDDLE_AXIS),
                vertical_segment(CENTER_X, MIDDLE_AXIS - 180, MIDDLE_AXIS + 180),
            ]
        if glyph_name == constants.GLYPH_MINUS:
            return [horizontal_segment(CENTER_X - 160, CENTER_X + 160, MIDDLE_AXIS)]
        if glyph_name == constants.GLYPH_EQUAL:
            return [
                horizontal_segment(CENTER_X - 180, CENTER_X + 180, MIDDLE_AXIS + 95),
                horizontal_segment(CENTER_X - 180, CENTER_X + 180, MIDDLE_AXIS - 95),
            ]
        if glyph_name == constants.GLYPH_PERIOD:
            return [rectangle(CENTER_X - 40, 0, CENTER_X + 40, 80)]
        if glyph_name == constants.GLYPH_COMMA:
            return [
                rectangle(CENTER_X - 40, 0, CENTER_X + 40, 80),
                [(CENTER_X - 40, -120), (CENTER_X + 40, 0), (CENTER_X + 40, -60)],
            ]
        if glyph_name == constants.NOTDEF:
            outer = rectangle(60, 0, 540, 700)
            inner = list(reversed(rectangle(130, 70, 470, 630)))
            return [outer, inner]
        if glyph_name == constants.GLYPH_SPACE:
            return []
        raise KeyError(glyph_name)
    except Exception as error:
        raise RuntimeError(f"symbol_contours({glyph_name!r}) failed: {error}") from error


def ghost_eight_contours():
    """Return the contours of an all-segments-on '8' used as an LCD 'ghost' layer."""
    try:
        return digit_contours(8)
    except Exception as error:
        raise RuntimeError(f"ghost_eight_contours failed: {error}") from error
