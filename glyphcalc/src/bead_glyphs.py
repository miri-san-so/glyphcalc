"""Soroban bead outlines for the ss01 result display (v2, decision D38).

With the stylistic set ss01 on, every visible result digit is drawn as one rod of a soroban
(Japanese abacus) instead of a 7-segment digit: one heaven bead worth 5 above the beam and four
earth beads worth 1 below it; beads that count are pushed against the beam. The frame bars and
the beam run edge to edge, so a multi-digit result joins into one abacus. Geometry adapted from
prototype-abacus/glyph_outlines.py (research/08).
"""

import constants

BEAD_CENTER_X = constants.ADVANCE_WIDTH // 2
BEAD_HALF_WIDTH = 175
BEAD_HEIGHT = 80
BEAD_PITCH = 95
ROD_HALF_WIDTH = 12
# Everything fits inside the font's vertical metrics (-200..800, usWinAscent 800), so nothing clips.
FRAME_TOP = (0, 760, constants.ADVANCE_WIDTH, 800)
FRAME_BOTTOM = (0, -200, constants.ADVANCE_WIDTH, -160)
BEAM = (0, 500, constants.ADVANCE_WIDTH, 530)
ROD_BOTTOM = -160
ROD_TOP = 760
HEAVEN_ACTIVE_BOTTOM = 538
HEAVEN_RESTING_BOTTOM = 672
EARTH_ACTIVE_TOP = 492
EARTH_RESTING_BOTTOM = -152
EARTH_BEAD_COUNT = 4
HEAVEN_BEAD_VALUE = 5
BEAD_PREFIX = "bead"


def bead_glyph_name(digit_value):
    """Return the glyph name of the soroban rod showing one digit.

    Args:
        digit_value: integer 0..9.
    """
    try:
        return f"{BEAD_PREFIX}{digit_value}"
    except Exception as error:
        raise RuntimeError(f"bead_glyph_name({digit_value}) failed: {error}") from error


def bead_digit_value(glyph_name):
    """Return the digit shown by a bead glyph name, or None if it is not a bead glyph.

    Args:
        glyph_name: any glyph name.
    """
    try:
        suffix = glyph_name[len(BEAD_PREFIX):]
        if glyph_name.startswith(BEAD_PREFIX) and suffix.isdigit() and len(suffix) == 1:
            return int(suffix)
        return None
    except Exception as error:
        raise RuntimeError(f"bead_digit_value({glyph_name}) failed: {error}") from error


def rectangle(box):
    """Return a clockwise rectangle contour for a (left, bottom, right, top) box.

    Args:
        box: tuple of four integers.
    """
    try:
        left_x, bottom_y, right_x, top_y = box
        return [(left_x, bottom_y), (left_x, top_y), (right_x, top_y), (right_x, bottom_y)]
    except Exception as error:
        raise RuntimeError(f"rectangle({box}) failed: {error}") from error


def diamond(bottom_y):
    """Return one clockwise diamond (double-cone) bead whose lowest point is at ``bottom_y``.

    Args:
        bottom_y: y of the bead's lowest point.
    """
    try:
        middle_y = bottom_y + BEAD_HEIGHT // 2
        return [(BEAD_CENTER_X - BEAD_HALF_WIDTH, middle_y), (BEAD_CENTER_X, bottom_y + BEAD_HEIGHT),
                (BEAD_CENTER_X + BEAD_HALF_WIDTH, middle_y), (BEAD_CENTER_X, bottom_y)]
    except Exception as error:
        raise RuntimeError(f"diamond({bottom_y}) failed: {error}") from error


def bead_bottoms(digit_value):
    """Return the bottom y of every bead of a rod showing ``digit_value``.

    The heaven bead touches the beam when the digit is 5 or more; ``digit mod 5`` earth beads
    are pushed up against the beam and the others rest at the bottom.

    Args:
        digit_value: integer 0..9.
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


def bead_contours(digit_value):
    """Return every contour of the rod glyph for one digit (frame, beam, rod, five beads).

    Args:
        digit_value: integer 0..9.
    """
    try:
        rod = (BEAD_CENTER_X - ROD_HALF_WIDTH, ROD_BOTTOM, BEAD_CENTER_X + ROD_HALF_WIDTH, ROD_TOP)
        contours = [rectangle(box) for box in (FRAME_TOP, FRAME_BOTTOM, BEAM, rod)]
        contours += [diamond(bottom_y) for bottom_y in bead_bottoms(digit_value)]
        return contours
    except Exception as error:
        raise RuntimeError(f"bead_contours({digit_value}) failed: {error}") from error
