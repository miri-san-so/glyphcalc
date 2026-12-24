#!/usr/bin/env python3
"""Design pass on the one-cell `=?` mark (research/v3-qmark-v2.md section 13): build one Regular font per drawing,
render a contact sheet of real lines (hb-view: HarfBuzz + FreeType/cairo) at several sizes in black on white and
white on black, and measure each mark glyph against the plain '=' at 14 px.

Legibility metrics (own rasterizer: the glyph's outline filled at 16x and box-filtered down, no hinting, the cell
placed on whole pixels):
  * diff_vs_equal_px: sum over the cell of |mark - '='| coverage, in fully-different pixels;
  * diff_ratio: diff_vs_equal_px / ink of the plain '=' (how much of a '=' worth of ink differs);
  * diff_vs_question_px: the same against the '?' glyph (a mark must not read as a plain '?' either);
  * question_ink_height_units / _px: height of the mark's '?' part (the ink above the '=' part, or right of it);
  * ink_height_px: rows with coverage over 25 % at 14 px.

Usage:
    python3 research/artifacts/v3/qmark-v2/design_sheet.py --output-dir DIR [--report PATH] [--sheet PATH]
"""

import argparse
import json
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
GLYPHCALC_DIR = os.path.join(REPO_DIR, "glyphcalc")
sys.path.insert(0, os.path.join(GLYPHCALC_DIR, "src"))

import constants  # noqa: E402
from fontTools.pens.recordingPen import DecomposingRecordingPen  # noqa: E402
from fontTools.ttLib import TTFont  # noqa: E402

BUILD_SCRIPT = os.path.join(GLYPHCALC_DIR, "src", "build_font.py")
VARIANT_MAIN = "main"
VARIANTS = (VARIANT_MAIN, constants.QMARK_STYLE_WIDE, constants.QMARK_STYLE_STACKED) + constants.QMARK_VARIANT_STYLES
SIZES = (12, 14, 16, 20, 24, 48)
METRIC_SIZE = 14
SUPERSAMPLE = 16
INK_THRESHOLD = 0.25
LINE_TEXT = "x1=y 129+871= 3\u00d7" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "= end"
SCHEMES = (("000000", "FFFFFF"), ("FFFFFF", "000000"))
MARK_GLYPH = "uni003D.eqDone"
EQUAL_GLYPH = "equal"
QUESTION_GLYPH = "question"
UNITS_PER_EM = 1000
DESCENT_UNITS = 200
EQUAL_TOP_UNITS = 480
LABEL_WIDTH = 150
ZOOM = 3
REPORT_DEFAULT = os.path.join(HERE, "results", "design_metrics.json")
SHEET_DEFAULT = os.path.join(HERE, "results", "design_sheet.png")
ZOOM_SHEET_DEFAULT = os.path.join(HERE, "results", "design_sheet_14px_zoom.png")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--output-dir", required=True)
        parser.add_argument("--report", default=REPORT_DEFAULT)
        parser.add_argument("--sheet", default=SHEET_DEFAULT)
        parser.add_argument("--zoom-sheet", default=ZOOM_SHEET_DEFAULT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_variant(output_dir, variant):
    """Build the Regular font of one drawing; return its TTF path.

    Args:
        output_dir: parent directory.
        variant: VARIANT_MAIN or a constants.QMARK_STYLES entry.
    """
    try:
        directory = os.path.join(output_dir, variant.replace(":", "-"))
        command = [sys.executable, BUILD_SCRIPT, "--boundary", constants.BOUNDARY_LOOSE, "--output-dir", directory]
        if variant != VARIANT_MAIN:
            command += ["--qmark", variant]
        subprocess.run(command, check=True, capture_output=True, text=True)
        return os.path.join(directory, constants.font_basename(constants.STYLE_REGULAR) + ".ttf")
    except Exception as error:
        raise RuntimeError(f"build_variant({variant}) failed: {error}") from error


def render_line(font_path, size, foreground, background, png_path):
    """Render LINE_TEXT with hb-view and return the image.

    Args:
        font_path: TTF path.
        size: font size in pixels.
        foreground: rrggbb.
        background: rrggbb.
        png_path: output PNG path.
    """
    try:
        subprocess.run(["hb-view", f"--font-size={size}", f"--margin={max(2, size // 4)}",
                        f"--foreground={foreground}", f"--background={background}", "-o", png_path,
                        font_path, LINE_TEXT], check=True, capture_output=True)
        return Image.open(png_path).convert("RGB")
    except Exception as error:
        raise RuntimeError(f"render_line({size}) failed: {error}") from error


def glyph_polygons(font, glyph_name):
    """Return the glyph's contours as lists of (x, y) font units (all glyphs here are straight-sided).

    Args:
        font: TTFont.
        glyph_name: glyph name in the font.
    """
    try:
        glyph_set = font.getGlyphSet()
        pen = DecomposingRecordingPen(glyph_set)
        glyph_set[glyph_name].draw(pen)
        polygons, current = [], []
        for operation, arguments in pen.value:
            if operation == "moveTo":
                current = [arguments[0]]
            elif operation in ("lineTo", "qCurveTo", "curveTo"):
                current.extend(point for point in arguments if point is not None)
            elif operation in ("closePath", "endPath") and current:
                polygons.append(current)
                current = []
        return polygons
    except Exception as error:
        raise RuntimeError(f"glyph_polygons({glyph_name}) failed: {error}") from error


def rasterize(polygons, size, advance=constants.ADVANCE_WIDTH):
    """Return the coverage image (mode L) of one glyph at a pixel size: 16x supersampled, box-filtered.

    Args:
        polygons: contours in font units.
        size: pixels per em.
        advance: width of the canvas in font units (the glyph's advance).
    """
    try:
        scale = size * SUPERSAMPLE / UNITS_PER_EM
        width = -(-advance * size // UNITS_PER_EM) * SUPERSAMPLE
        height = size * SUPERSAMPLE
        image = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(image)
        for polygon in polygons:
            draw.polygon([(point_x * scale, height - (point_y + DESCENT_UNITS) * scale)
                          for point_x, point_y in polygon], fill=255)
        return image.reduce(SUPERSAMPLE)
    except Exception as error:
        raise RuntimeError(f"rasterize failed: {error}") from error


def coverage_difference(first, second):
    """Return the summed absolute coverage difference of two images, in fully-different pixels.

    Args:
        first: mode L image.
        second: mode L image of the same size.
    """
    try:
        return sum(abs(left - right) for left, right in zip(first.getdata(), second.getdata())) / 255
    except Exception as error:
        raise RuntimeError(f"coverage_difference failed: {error}") from error


def ink_rows(image):
    """Return the number of pixel rows with any coverage over INK_THRESHOLD.

    Args:
        image: mode L image.
    """
    try:
        width, height = image.size
        pixels = image.load()
        return sum(1 for row in range(height)
                   if any(pixels[column, row] > INK_THRESHOLD * 255 for column in range(width)))
    except Exception as error:
        raise RuntimeError(f"ink_rows failed: {error}") from error


def question_part_height(polygons, variant):
    """Return the ink height (font units) of the '?' part of a mark: the contours that lie above the plain '='
    (stacked and A..C) or right of the cell centre (D, wide).

    Args:
        polygons: contours of the mark glyph.
        variant: drawing name.
    """
    try:
        if variant in (constants.QMARK_STYLE_WIDE, constants.QMARK_STYLE_STACKED_D):
            parts = [polygon for polygon in polygons if min(x for x, _ in polygon) >= constants.ADVANCE_WIDTH // 2]
        else:
            # The '=' part: horizontal bars (wider than tall) at or under the plain '=' top; the '?' dot is square.
            equal_top = max((max(y for _, y in polygon) for polygon in polygons
                             if max(y for _, y in polygon) <= EQUAL_TOP_UNITS
                             and (max(x for x, _ in polygon) - min(x for x, _ in polygon))
                             > (max(y for _, y in polygon) - min(y for _, y in polygon))), default=0)
            parts = [polygon for polygon in polygons if min(y for _, y in polygon) > equal_top]
        if not parts:
            return 0
        return max(y for polygon in parts for _, y in polygon) - min(y for polygon in parts for _, y in polygon)
    except Exception as error:
        raise RuntimeError(f"question_part_height({variant}) failed: {error}") from error


def measure(font_path, variant):
    """Return the 14 px metrics of one drawing's mark glyph against '=' and '?'.

    Args:
        font_path: TTF path.
        variant: drawing name.
    """
    try:
        font = TTFont(font_path)
        equal = rasterize(glyph_polygons(font, EQUAL_GLYPH), METRIC_SIZE)
        question = rasterize(glyph_polygons(font, QUESTION_GLYPH), METRIC_SIZE)
        if MARK_GLYPH not in font.getGlyphOrder():
            return {"advance": font["hmtx"][EQUAL_GLYPH][0]}
        mark_polygons = glyph_polygons(font, MARK_GLYPH)
        advance = font["hmtx"][MARK_GLYPH][0]
        mark = rasterize(mark_polygons, METRIC_SIZE, advance)
        equal_ink = sum(equal.getdata()) / 255
        # A two-cell mark is compared with '=' followed by an empty cell.
        equal_wide = rasterize(glyph_polygons(font, EQUAL_GLYPH), METRIC_SIZE, advance)
        difference = coverage_difference(mark, equal_wide)
        units = question_part_height(mark_polygons, variant)
        return {
            "advance": font["hmtx"][MARK_GLYPH][0],
            "diff_vs_equal_px": round(difference, 1),
            "diff_ratio": round(difference / equal_ink, 2),
            "diff_vs_question_px": round(coverage_difference(mark, question), 1) if mark.size == question.size else None,
            "question_ink_height_units": units,
            "question_ink_height_px": round(units * METRIC_SIZE / UNITS_PER_EM, 1),
            "ink_height_px": ink_rows(mark),
            "equal_ink_px": round(equal_ink, 1),
        }
    except Exception as error:
        raise RuntimeError(f"measure({variant}) failed: {error}") from error


def label_image(text, height, foreground, background):
    """Return a label cell.

    Args:
        text: label.
        height: cell height.
        foreground: RGB tuple.
        background: RGB tuple.
    """
    try:
        image = Image.new("RGB", (LABEL_WIDTH, height), background)
        ImageDraw.Draw(image).text((4, max(0, height // 2 - 6)), text, fill=foreground, font=ImageFont.load_default())
        return image
    except Exception as error:
        raise RuntimeError(f"label_image failed: {error}") from error


def stack(rows, background):
    """Return the rows (images) stacked vertically, left-aligned.

    Args:
        rows: list of images.
        background: RGB tuple.
    """
    try:
        sheet = Image.new("RGB", (max(row.width for row in rows), sum(row.height for row in rows)), background)
        offset = 0
        for row in rows:
            sheet.paste(row, (0, offset))
            offset += row.height
        return sheet
    except Exception as error:
        raise RuntimeError(f"stack failed: {error}") from error


def side_by_side(images, background):
    """Return images joined horizontally, top-aligned.

    Args:
        images: list of images.
        background: RGB tuple.
    """
    try:
        joined = Image.new("RGB", (sum(image.width for image in images), max(image.height for image in images)),
                           background)
        offset = 0
        for image in images:
            joined.paste(image, (offset, 0))
            offset += image.width
        return joined
    except Exception as error:
        raise RuntimeError(f"side_by_side failed: {error}") from error


def main(argv=None):
    """Build the drawings, write the metrics report and the contact sheets.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        os.makedirs(arguments.output_dir, exist_ok=True)
        fonts = {variant: build_variant(arguments.output_dir, variant) for variant in VARIANTS}
        metrics = {variant: measure(path, variant) for variant, path in fonts.items()}
        for variant, values in metrics.items():
            print(f"{variant:10s} {values}")
        grey, white = (128, 128, 128), (255, 255, 255)
        rows, zoom_rows = [], []
        scratch_png = os.path.join(arguments.output_dir, "line.png")
        for size in SIZES:
            rows.append(label_image(f"{size} px", 18, (0, 0, 0), (230, 230, 230)))
            for variant in VARIANTS:
                renders = [render_line(fonts[variant], size, foreground, background, scratch_png)
                           for foreground, background in SCHEMES]
                line = side_by_side([label_image(f"{variant} {size}px", renders[0].height, (0, 0, 0), white)]
                                    + renders, grey)
                rows.append(line)
                if size == METRIC_SIZE:
                    zoomed = [render.resize((render.width * ZOOM, render.height * ZOOM), Image.NEAREST)
                              for render in renders]
                    zoom_rows.append(side_by_side([label_image(variant, zoomed[0].height, (0, 0, 0), white)]
                                                  + zoomed[:1], grey))
                    zoom_rows.append(side_by_side([label_image("", zoomed[1].height, (0, 0, 0), white)]
                                                  + zoomed[1:], grey))
        os.makedirs(os.path.dirname(arguments.sheet), exist_ok=True)
        stack(rows, white).save(arguments.sheet)
        stack(zoom_rows, white).save(arguments.zoom_sheet)
        with open(arguments.report, "w", encoding="utf-8") as handle:
            json.dump({"line": LINE_TEXT, "metric_size_px": METRIC_SIZE, "metrics": metrics,
                       "fonts": fonts}, handle, indent=1, ensure_ascii=False)
        print(f"sheet -> {arguments.sheet}\nzoom sheet -> {arguments.zoom_sheet}\nreport -> {arguments.report}")
        return 0
    except Exception as error:
        raise RuntimeError(f"design_sheet main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
