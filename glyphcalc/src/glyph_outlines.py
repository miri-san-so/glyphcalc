"""Self-drawn 7-segment style outlines for GlyphCalc (TrueType, UPM 1000, monospace 600).

Adapted from the spike prototype (prototype/glyph_outlines.py) and extended with the
operators x, /, divide sign, asterisk and the letters r and E used in results.
Internal state glyphs are TrueType composites of these base outlines (see build_font.py).
"""

import math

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
OPERATOR_ARM = 180
DOT_HALF = 42
# The underline bar of every visible result glyph (RT1-6: results are marked as computed without
# COLR). It spans the whole advance so that the bars of neighbouring result glyphs join.
UNDERBAR_BOTTOM = -130
UNDERBAR_TOP = -80
# D55: the bar over a repeating result digit. Full cell width, so the bars of a repetend join into one
# line; 50 units above the digit top and inside the ascent (no clipping by winAscent).
OVERBAR_BOTTOM = 750
OVERBAR_TOP = 800
# RT5-B4: the gap that cuts the pending block into four triangles along its diagonals.
PENDING_CROSS_INSET = 55
# Sealed cut marker (v3 prototype, display option (c)): three squares at the ellipsis dot centres.
PENDING_CUT_SQUARE = 110
PENDING_CUT_CENTERS = (150, 300, 450)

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
LETTER_SEGMENTS = {
    constants.GLYPH_LETTER_R: "eg",
    constants.GLYPH_LETTER_E: "adefg",
}


def signed_area(points):
    """Return the signed area of a closed polygon (positive = counter-clockwise, y up).

    Args:
        points: list of (x, y) tuples.
    """
    try:
        area_twice = 0
        for index, (first_x, first_y) in enumerate(points):
            second_x, second_y = points[(index + 1) % len(points)]
            area_twice += first_x * second_y - second_x * first_y
        return area_twice / 2.0
    except Exception as error:
        raise RuntimeError(f"signed_area failed: {error}") from error


def clockwise(points):
    """Return the polygon with clockwise winding (TrueType outer-contour direction).

    Args:
        points: list of (x, y) tuples.
    """
    try:
        return list(reversed(points)) if signed_area(points) > 0 else list(points)
    except Exception as error:
        raise RuntimeError(f"clockwise failed: {error}") from error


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


def slanted_bar(start_point, end_point, half_thickness=SEGMENT_HALF):
    """Return a clockwise hexagonal bar between two tips in any direction.

    Args:
        start_point: (x, y) of the first tip.
        end_point: (x, y) of the second tip.
        half_thickness: half of the bar thickness.
    """
    try:
        start_x, start_y = start_point
        end_x, end_y = end_point
        length = math.hypot(end_x - start_x, end_y - start_y)
        unit_x, unit_y = (end_x - start_x) / length, (end_y - start_y) / length
        normal_x, normal_y = -unit_y, unit_x
        shoulder = half_thickness

        def offset(base_x, base_y, along, across):
            """Return a rounded point moved along the bar axis and across it."""
            try:
                return (round(base_x + unit_x * along + normal_x * across),
                        round(base_y + unit_y * along + normal_y * across))
            except Exception as inner_error:
                raise RuntimeError(f"offset failed: {inner_error}") from inner_error

        points = [
            offset(start_x, start_y, 0, 0),
            offset(start_x, start_y, shoulder, half_thickness),
            offset(end_x, end_y, -shoulder, half_thickness),
            offset(end_x, end_y, 0, 0),
            offset(end_x, end_y, -shoulder, -half_thickness),
            offset(start_x, start_y, shoulder, -half_thickness),
        ]
        return clockwise(points)
    except Exception as error:
        raise RuntimeError(f"slanted_bar failed: {error}") from error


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
    """Return a TrueType glyph without contours (space, blanks, invisible state glyphs)."""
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


def dot(center_x, center_y):
    """Return a square dot contour centred on the given point.

    Args:
        center_x: x of the centre.
        center_y: y of the centre.
    """
    try:
        return rectangle(center_x - DOT_HALF, center_y - DOT_HALF, center_x + DOT_HALF, center_y + DOT_HALF)
    except Exception as error:
        raise RuntimeError(f"dot failed: {error}") from error


def symbol_contours(glyph_name):
    """Return the contours for a raw non-digit glyph.

    Args:
        glyph_name: one of the raw symbol glyph names defined in constants.
    """
    try:
        arm = OPERATOR_ARM
        diagonal = round(arm * 0.78)
        if glyph_name == constants.GLYPH_PLUS:
            return [
                horizontal_segment(CENTER_X - arm, CENTER_X + arm, MIDDLE_AXIS),
                vertical_segment(CENTER_X, MIDDLE_AXIS - arm, MIDDLE_AXIS + arm),
            ]
        if glyph_name in (constants.GLYPH_HYPHEN, constants.GLYPH_MINUS):
            half_length = 150 if glyph_name == constants.GLYPH_HYPHEN else arm
            return [horizontal_segment(CENTER_X - half_length, CENTER_X + half_length, MIDDLE_AXIS)]
        if glyph_name == constants.GLYPH_MULTIPLY:
            return [
                slanted_bar((CENTER_X - diagonal, MIDDLE_AXIS - diagonal), (CENTER_X + diagonal, MIDDLE_AXIS + diagonal)),
                slanted_bar((CENTER_X - diagonal, MIDDLE_AXIS + diagonal), (CENTER_X + diagonal, MIDDLE_AXIS - diagonal)),
            ]
        if glyph_name == constants.GLYPH_ASTERISK:
            star_center_y = MIDDLE_AXIS + 120
            star_arm = 150
            spokes = []
            for angle_degrees in (90, 30, 150):
                angle = math.radians(angle_degrees)
                spokes.append(slanted_bar(
                    (CENTER_X - star_arm * math.cos(angle), star_center_y - star_arm * math.sin(angle)),
                    (CENTER_X + star_arm * math.cos(angle), star_center_y + star_arm * math.sin(angle)),
                    half_thickness=30,
                ))
            return spokes
        if glyph_name == constants.GLYPH_SLASH:
            return [slanted_bar((DIGIT_LEFT + 40, DIGIT_BOTTOM), (DIGIT_RIGHT - 40, DIGIT_TOP))]
        if glyph_name == constants.GLYPH_DIVIDE:
            return [
                horizontal_segment(CENTER_X - arm, CENTER_X + arm, MIDDLE_AXIS),
                dot(CENTER_X, MIDDLE_AXIS + 150),
                dot(CENTER_X, MIDDLE_AXIS - 150),
            ]
        if glyph_name == constants.GLYPH_EQUAL:
            return [
                horizontal_segment(CENTER_X - arm, CENTER_X + arm, MIDDLE_AXIS + 95),
                horizontal_segment(CENTER_X - arm, CENTER_X + arm, MIDDLE_AXIS - 95),
            ]
        if glyph_name == constants.GLYPH_PERIOD:
            return [rectangle(CENTER_X - 40, 0, CENTER_X + 40, 80)]
        if glyph_name == constants.GLYPH_COMMA:
            return [
                rectangle(CENTER_X - 40, 0, CENTER_X + 40, 80),
                [(CENTER_X - 40, -120), (CENTER_X + 40, 0), (CENTER_X + 40, -60)],
            ]
        if glyph_name in LETTER_SEGMENTS:
            return [segment_polygon(segment_letter) for segment_letter in LETTER_SEGMENTS[glyph_name]]
        if glyph_name == constants.NOTDEF:
            outer = rectangle(60, 0, 540, 700)
            inner = list(reversed(rectangle(130, 70, 470, 630)))
            return [outer, inner]
        if glyph_name == constants.GLYPH_SPACE:
            return []
        raise KeyError(glyph_name)
    except Exception as error:
        raise RuntimeError(f"symbol_contours({glyph_name!r}) failed: {error}") from error


def underbar_contours():
    """Return the full-width underline bar used as the second component of result glyphs."""
    try:
        return [rectangle(0, UNDERBAR_BOTTOM, constants.ADVANCE_WIDTH, UNDERBAR_TOP)]
    except Exception as error:
        raise RuntimeError(f"underbar_contours failed: {error}") from error


def overbar_contours():
    """Return the full-width bar drawn over a repeating (repetend) result digit (D55)."""
    try:
        return [rectangle(0, OVERBAR_BOTTOM, constants.ADVANCE_WIDTH, OVERBAR_TOP)]
    except Exception as error:
        raise RuntimeError(f"overbar_contours failed: {error}") from error


def pending_block_contours():
    """Return the crossed block drawn by a sealed result glyph that REVEAL has not reached yet (D50).

    It fills the digit cell, cut into four solid triangles by both diagonals (RT5-B4): a plain solid
    block next to a revealed point (`▮.5`) could pass for an unreadable digit; a crossed-out cell
    reads as "not shown". It has no segment gaps of a digit and is not the hollow .notdef box. With
    the underbar it marks one result position whose digit is not shown.
    """
    try:
        center_x = (DIGIT_LEFT + DIGIT_RIGHT) // 2
        center_y = (DIGIT_BOTTOM + DIGIT_TOP) // 2
        inset = PENDING_CROSS_INSET
        return [
            clockwise([(DIGIT_LEFT + inset, DIGIT_BOTTOM), (DIGIT_RIGHT - inset, DIGIT_BOTTOM),
                       (center_x, center_y - inset)]),
            clockwise([(DIGIT_LEFT + inset, DIGIT_TOP), (DIGIT_RIGHT - inset, DIGIT_TOP),
                       (center_x, center_y + inset)]),
            clockwise([(DIGIT_LEFT, DIGIT_BOTTOM + inset), (DIGIT_LEFT, DIGIT_TOP - inset),
                       (center_x - inset, center_y)]),
            clockwise([(DIGIT_RIGHT, DIGIT_BOTTOM + inset), (DIGIT_RIGHT, DIGIT_TOP - inset),
                       (center_x + inset, center_y)]),
        ]
    except Exception as error:
        raise RuntimeError(f"pending_block_contours failed: {error}") from error


def pending_cut_contours():
    """Return the sealed form of the cut marker (display option (c) of research/v3-div-v2.md): three
    small solid squares on the baseline where the marker's dots will be.

    It is not a digit-sized block, so a cut REVEAL shows one block per hidden digit and this glyph
    for the marker (a block would read as one more digit, the hsNull lesson), and three squares do not
    read as a point.
    """
    try:
        half = PENDING_CUT_SQUARE // 2
        return [rectangle(center_x - half, 0, center_x + half, PENDING_CUT_SQUARE)
                for center_x in PENDING_CUT_CENTERS]
    except Exception as error:
        raise RuntimeError(f"pending_cut_contours failed: {error}") from error


def ghost_eight_contours():
    """Return the contours of an all-segments-on '8' used as the LCD 'ghost' layer."""
    try:
        return digit_contours(8)
    except Exception as error:
        raise RuntimeError(f"ghost_eight_contours failed: {error}") from error
