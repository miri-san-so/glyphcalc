"""Placeholder TrueType outlines: seven-segment digits, operators, and soroban bead rods."""

from fontTools.pens.ttGlyphPen import TTGlyphPen

import constants as const

SEGMENT_LEFT = 100
SEGMENT_RIGHT = 500
SEGMENT_TOP = 700
SEGMENT_BOTTOM = 0
SEGMENT_MIDDLE = 350
STROKE = 80

# Seven-segment layout: segment letter -> (left, bottom, right, top)
SEGMENT_RECTANGLES = {
    "a": (SEGMENT_LEFT, SEGMENT_TOP - STROKE, SEGMENT_RIGHT, SEGMENT_TOP),
    "b": (SEGMENT_RIGHT - STROKE, SEGMENT_MIDDLE, SEGMENT_RIGHT, SEGMENT_TOP),
    "c": (SEGMENT_RIGHT - STROKE, SEGMENT_BOTTOM, SEGMENT_RIGHT, SEGMENT_MIDDLE),
    "d": (SEGMENT_LEFT, SEGMENT_BOTTOM, SEGMENT_RIGHT, SEGMENT_BOTTOM + STROKE),
    "e": (SEGMENT_LEFT, SEGMENT_BOTTOM, SEGMENT_LEFT + STROKE, SEGMENT_MIDDLE),
    "f": (SEGMENT_LEFT, SEGMENT_MIDDLE, SEGMENT_LEFT + STROKE, SEGMENT_TOP),
    "g": (SEGMENT_LEFT, SEGMENT_MIDDLE - STROKE // 2, SEGMENT_RIGHT, SEGMENT_MIDDLE + STROKE // 2),
}
DIGIT_SEGMENTS = ("abcdef", "bc", "abged", "abgcd", "fgbc", "afgcd", "afgedc", "abc", "abcdefg", "abcdfg")

SYMBOL_RECTANGLES = {
    const.GLYPH_PLUS: [(120, 310, 480, 390), (260, 170, 340, 530)],
    const.GLYPH_HYPHEN: [(120, 310, 480, 390)],
    const.GLYPH_EQUAL: [(120, 220, 480, 290), (120, 410, 480, 480)],
    const.GLYPH_PERIOD: [(250, 0, 350, 100)],
    const.GLYPH_COMMA: [(250, -100, 350, 100)],
    const.RESULT_MINUS: [(120, 310, 480, 390), (120, -150, 480, -110)],
}
RESULT_UNDERLINE = (100, -150, 500, -110)

# Soroban rod geometry (one rod per glyph; frame bars and beam join across glyphs).
BEAD_CENTER_X = 300
BEAD_HALF_WIDTH = 175
BEAD_HEIGHT = 80
BEAD_PITCH = 95
ROD_LEFT = 288
ROD_RIGHT = 312
FRAME_TOP = (0, 820, const.ADVANCE_WIDTH, 860)
FRAME_BOTTOM = (0, -200, const.ADVANCE_WIDTH, -160)
BEAM = (0, 540, const.ADVANCE_WIDTH, 570)
HEAVEN_ACTIVE_BOTTOM = 580
HEAVEN_RESTING_BOTTOM = 735
EARTH_ACTIVE_TOP = 532
EARTH_RESTING_BOTTOM = -152
EARTH_BEAD_COUNT = 4
HEAVEN_BEAD_VALUE = 5

def rectangle_contour(pen, left, bottom, right, top):
    """Draw one clockwise rectangle contour with the given pen."""
    try:
        pen.moveTo((left, bottom))
        pen.lineTo((left, top))
        pen.lineTo((right, top))
        pen.lineTo((right, bottom))
        pen.closePath()
    except Exception as error:
        raise RuntimeError(f"rectangle_contour({left}, {bottom}, {right}, {top}) failed: {error}") from error


def glyph_from_rectangles(rectangles):
    """Return a TrueType glyph made of the given rectangles (possibly none)."""
    try:
        pen = TTGlyphPen(None)
        for left, bottom, right, top in rectangles:
            rectangle_contour(pen, left, bottom, right, top)
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"glyph_from_rectangles failed: {error}") from error


def composite_glyph(base_glyph_name, glyph_set):
    """Return a composite glyph that references `base_glyph_name` with an identity transform.

    Args:
        base_glyph_name: the referenced glyph (must already be in `glyph_set`).
        glyph_set: mapping of glyph names already built (needed by TTGlyphPen).
    """
    try:
        pen = TTGlyphPen(glyph_set)
        pen.addComponent(base_glyph_name, (1, 0, 0, 1, 0, 0))
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"composite_glyph({base_glyph_name}) failed: {error}") from error


def digit_rectangles(digit_value):
    """Return the seven-segment rectangles of a digit."""
    try:
        return [SEGMENT_RECTANGLES[letter] for letter in DIGIT_SEGMENTS[digit_value]]
    except Exception as error:
        raise RuntimeError(f"digit_rectangles({digit_value}) failed: {error}") from error


def diamond_contour(pen, bottom):
    """Draw one clockwise diamond-shaped (double-cone) bead whose lowest point is at `bottom`."""
    try:
        middle = bottom + BEAD_HEIGHT // 2
        pen.moveTo((BEAD_CENTER_X - BEAD_HALF_WIDTH, middle))
        pen.lineTo((BEAD_CENTER_X, bottom + BEAD_HEIGHT))
        pen.lineTo((BEAD_CENTER_X + BEAD_HALF_WIDTH, middle))
        pen.lineTo((BEAD_CENTER_X, bottom))
        pen.closePath()
    except Exception as error:
        raise RuntimeError(f"diamond_contour({bottom}) failed: {error}") from error


def bead_bottoms(digit_value):
    """Return the bottom y of every bead of a soroban rod showing `digit_value`.

    One heaven bead (worth 5) touches the beam when digit >= 5; `digit mod 5` earth
    beads (worth 1 each) are pushed up against the beam, the rest rest at the bottom.
    """
    try:
        bottoms = [HEAVEN_ACTIVE_BOTTOM if digit_value >= HEAVEN_BEAD_VALUE else HEAVEN_RESTING_BOTTOM]
        active_earth = digit_value % HEAVEN_BEAD_VALUE
        for bead_index in range(active_earth):
            bottoms.append(EARTH_ACTIVE_TOP - bead_index * BEAD_PITCH - BEAD_HEIGHT)
        for bead_index in range(EARTH_BEAD_COUNT - active_earth):
            bottoms.append(EARTH_RESTING_BOTTOM + bead_index * BEAD_PITCH)
        return bottoms
    except Exception as error:
        raise RuntimeError(f"bead_bottoms({digit_value}) failed: {error}") from error


def bead_glyph(digit_value):
    """Return the TrueType glyph of a soroban rod (frame, beam, rod, five beads) showing a digit."""
    try:
        pen = TTGlyphPen(None)
        for left, bottom, right, top in (FRAME_TOP, FRAME_BOTTOM, BEAM, (ROD_LEFT, -160, ROD_RIGHT, 820)):
            rectangle_contour(pen, left, bottom, right, top)
        for bottom in bead_bottoms(digit_value):
            diamond_contour(pen, bottom)
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"bead_glyph({digit_value}) failed: {error}") from error


def notdef_rectangles():
    """Return a hollow-looking box for .notdef (four bars)."""
    try:
        return [(80, 0, 520, 60), (80, 640, 520, 700), (80, 0, 140, 700), (460, 0, 520, 700)]
    except Exception as error:
        raise RuntimeError(f"notdef_rectangles failed: {error}") from error


def polygon_contour(pen, points):
    """Draw one closed polygon contour through `points` (list of (x, y))."""
    try:
        pen.moveTo(points[0])
        for point in points[1:]:
            pen.lineTo(point)
        pen.closePath()
    except Exception as error:
        raise RuntimeError(f"polygon_contour failed: {error}") from error


def diagonal_bar(center_x, center_y, half_length, half_thickness, rising):
    """Return the four corners of a 45-degree bar (rising or falling) around a centre point."""
    try:
        direction = 1 if rising else -1
        return [
            (center_x - half_length, center_y - direction * half_length - half_thickness),
            (center_x - half_length, center_y - direction * half_length + half_thickness),
            (center_x + half_length, center_y + direction * half_length + half_thickness),
            (center_x + half_length, center_y + direction * half_length - half_thickness),
        ]
    except Exception as error:
        raise RuntimeError(f"diagonal_bar failed: {error}") from error


def multiply_sign_glyph(with_horizontal_bar):
    """Return a multiplication sign (two diagonals); with a horizontal bar it reads as an asterisk."""
    try:
        pen = TTGlyphPen(None)
        center_y = 450 if with_horizontal_bar else 350
        for rising in (True, False):
            corners = diagonal_bar(300, center_y, 150, 40, rising)
            # Clockwise order for TrueType outer contours.
            polygon_contour(pen, corners if rising else list(reversed(corners)))
        if with_horizontal_bar:
            rectangle_contour(pen, 280, center_y - 190, 320, center_y + 190)
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"multiply_sign_glyph failed: {error}") from error
