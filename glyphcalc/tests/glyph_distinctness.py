#!/usr/bin/env python3
"""No letter of a GlyphCalc font may be drawn like a digit (RT4-A5: `2+2=OK` read `2+2=40K`).

Usage:
    python3 tests/glyph_distinctness.py [FONT.ttf ...]      (default: Regular and Strict)

Reads only the font's outlines (cmap -> glyph, composites decomposed), like the outline decoder.
Every letter A-Z a-z, every Greek and Cyrillic letter (constants.SCRIPT_LETTER_CHARS), every Roman
numeral (constants.ROMAN_NUMERAL_CHARS) and every digit 0-9 is rasterised (0.1 px per unit, the em box), and for each
(letter, digit) pair the symmetric difference of the two bitmaps is computed at every horizontal
offset of up to MAX_SHIFT_UNITS (a reader recognises a bar wherever it stands in the cell: the
old 'l', a centred bar, read as the right-hand '1'). The largest 4-connected component of that
difference is what tells the two apart. It must be at least one whole stroke, MIN_STROKE_LENGTH
units long at the font's bar thickness, for EVERY offset and digit. The old fonts fail on O/0,
l/1, S/5, Q/0, i/1 and G/6; standard 7-segment letters (A, E, H, U ...) differ from the nearest
digit by a full segment and pass.

Exits 1 if any letter is too close to a digit.
"""

import os
import sys

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(TESTS_DIR), "src"))

import constants  # noqa: E402
import glyph_outlines  # noqa: E402

LETTERS = ("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
           + constants.SCRIPT_LETTER_CHARS + constants.ROMAN_NUMERAL_CHARS)
RASTER_SCALE = 0.1
RASTER_WIDTH = round(constants.ADVANCE_WIDTH * RASTER_SCALE)
RASTER_TOP_UNITS = 800
RASTER_HEIGHT = round((RASTER_TOP_UNITS - (-200)) * RASTER_SCALE)
MAX_SHIFT_UNITS = 200
MIN_STROKE_LENGTH = 180
MIN_DIFFERENCE_PIXELS = round(MIN_STROKE_LENGTH * glyph_outlines.SEGMENT_THICKNESS * RASTER_SCALE * RASTER_SCALE)
BITMAP_MODE = "1"
MOVE_OPERATION = "moveTo"
DRAW_OPERATIONS = ("lineTo", "qCurveTo", "curveTo")
CLOSE_OPERATIONS = ("closePath", "endPath")
NEIGHBOUR_STEPS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def rasterise(font, character):
    """Return the set of inked pixels (x, y) of one character's glyph.

    Args:
        font: TTFont.
        character: the character (must be in the cmap).
    """
    try:
        glyph_set = font.getGlyphSet()
        pen = DecomposingRecordingPen(glyph_set)
        glyph_set[font.getBestCmap()[ord(character)]].draw(pen)
        image = Image.new(BITMAP_MODE, (RASTER_WIDTH, RASTER_HEIGHT), 0)
        drawing = ImageDraw.Draw(image)
        points = []
        for operation, arguments in pen.value:
            if operation == MOVE_OPERATION:
                points = [arguments[0]]
            elif operation in DRAW_OPERATIONS:
                points.extend(point for point in arguments if point is not None)
            elif operation in CLOSE_OPERATIONS:
                drawing.polygon([(point_x * RASTER_SCALE, (RASTER_TOP_UNITS - point_y) * RASTER_SCALE)
                                 for point_x, point_y in points], fill=1)
                points = []
        return frozenset((index % RASTER_WIDTH, index // RASTER_WIDTH)
                         for index, value in enumerate(image.getdata()) if value)
    except Exception as error:
        raise RuntimeError(f"rasterise({character!r}) failed: {error}") from error


def largest_component(pixels):
    """Return the size of the largest 4-connected component of a pixel set.

    Args:
        pixels: set of (x, y).
    """
    try:
        remaining = set(pixels)
        largest = 0
        while remaining:
            stack = [remaining.pop()]
            size = 0
            while stack:
                pixel_x, pixel_y = stack.pop()
                size += 1
                for step_x, step_y in NEIGHBOUR_STEPS:
                    neighbour = (pixel_x + step_x, pixel_y + step_y)
                    if neighbour in remaining:
                        remaining.remove(neighbour)
                        stack.append(neighbour)
            largest = max(largest, size)
        return largest
    except Exception as error:
        raise RuntimeError(f"largest_component failed: {error}") from error


def closest_digit(letter_pixels, digit_bitmaps):
    """Return (smallest largest-difference component, digit, shift in units) over digits and shifts.

    Args:
        letter_pixels: rasterised letter.
        digit_bitmaps: {digit character: rasterised digit}.
    """
    try:
        shift_limit = round(MAX_SHIFT_UNITS * RASTER_SCALE)
        best = None
        for digit, digit_pixels in digit_bitmaps.items():
            for shift in range(-shift_limit, shift_limit + 1):
                shifted = frozenset((pixel_x + shift, pixel_y) for pixel_x, pixel_y in letter_pixels)
                component = largest_component(shifted ^ digit_pixels)
                if best is None or component < best[0]:
                    best = (component, digit, round(shift / RASTER_SCALE))
        return best
    except Exception as error:
        raise RuntimeError(f"closest_digit failed: {error}") from error


def check_font(font_path):
    """Return {"font", "threshold_pixels", "closest": [...], "failures": [...]} for one font.

    Args:
        font_path: path of the TTF.
    """
    try:
        font = TTFont(font_path)
        digit_bitmaps = {digit: rasterise(font, digit) for digit in constants.DIGIT_CHARS}
        closest = []
        for letter in LETTERS:
            component, digit, shift = closest_digit(rasterise(font, letter), digit_bitmaps)
            closest.append({"letter": letter, "digit": digit, "shift_units": shift, "difference_pixels": component})
        closest.sort(key=lambda entry: entry["difference_pixels"])
        failures = [entry for entry in closest if entry["difference_pixels"] < MIN_DIFFERENCE_PIXELS]
        return {"font": font_path, "threshold_pixels": MIN_DIFFERENCE_PIXELS, "closest": closest[:8],
                "failures": failures}
    except Exception as error:
        raise RuntimeError(f"check_font({font_path}) failed: {error}") from error


def describe(result):
    """Return a one-line summary of check_font's result.

    Args:
        result: from check_font.
    """
    try:
        nearest = result["closest"][0]
        failed = ", ".join(f"{entry['letter']}~{entry['digit']} ({entry['difference_pixels']}px)"
                           for entry in result["failures"])
        return (f"letters vs digits: {len(LETTERS) - len(result['failures'])}/{len(LETTERS)} distinct "
                f"(need >= {result['threshold_pixels']}px; nearest {nearest['letter']}~{nearest['digit']} "
                f"{nearest['difference_pixels']}px){'; TOO CLOSE: ' + failed if failed else ''}")
    except Exception as error:
        raise RuntimeError(f"describe failed: {error}") from error


def main(argv=None):
    """Check the given fonts (default Regular and Strict); return the exit status.

    Args:
        argv: font paths (defaults to sys.argv[1:]).
    """
    try:
        font_paths = (argv if argv is not None else sys.argv[1:]) or [
            constants.font_paths(style)["ttf"] for style in (constants.STYLE_REGULAR, constants.STYLE_STRICT)]
        failures = 0
        for font_path in font_paths:
            result = check_font(font_path)
            failures += len(result["failures"])
            print(f"[{os.path.basename(font_path)}] {describe(result)}")
        return 0 if failures == 0 else 1
    except Exception as error:
        raise RuntimeError(f"glyph_distinctness main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
