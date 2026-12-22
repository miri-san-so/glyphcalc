"""Shared helpers for building tiny verification fonts and shaping them with hb-shape."""
import subprocess
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

DIGIT_NAMES = [f"d{index}" for index in range(10)]
BASE_CMAP = {ord(str(index)): f"d{index}" for index in range(10)}
BASE_CMAP.update({ord("+"): "plus", ord("-"): "minus", ord("*"): "times",
                  ord("="): "equal", ord(" "): "space", ord("."): "period"})


def build_font(path, glyph_order, cmap, fea_text):
    """Build an empty-outline TrueType font with the given glyphs, cmap and FEA code.

    :param path: output .ttf path
    :param glyph_order: list of glyph names ('.notdef' is prepended if missing)
    :param cmap: dict codepoint -> glyph name
    :param fea_text: OpenType feature file source
    """
    try:
        if ".notdef" not in glyph_order:
            glyph_order = [".notdef"] + glyph_order
        builder = FontBuilder(1000, isTTF=True)
        builder.setupGlyphOrder(glyph_order)
        builder.setupCharacterMap(cmap)
        empty_glyph = TTGlyphPen(None).glyph()
        builder.setupGlyf({name: empty_glyph for name in glyph_order})
        builder.setupHorizontalMetrics({name: (500, 0) for name in glyph_order})
        builder.setupHorizontalHeader(ascent=800, descent=-200)
        builder.setupNameTable({"familyName": "GsubTheory", "styleName": "Regular"})
        builder.setupOS2()
        builder.setupPost()
        addOpenTypeFeaturesFromString(builder.font, fea_text)
        builder.save(path)
    except Exception as error:
        raise RuntimeError(f"font build failed: {error}") from error


def shape(path, text, extra_args=None):
    """Shape text with hb-shape and return the list of output glyph names.

    :param path: font path
    :param text: input string
    :param extra_args: optional list of extra hb-shape args
    :return: list of glyph names
    """
    try:
        args = ["/opt/homebrew/bin/hb-shape", "--no-positions", "--no-clusters", path, text]
        if extra_args:
            args[1:1] = extra_args
        output = subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()
        return output.strip("[]").split("|") if output else []
    except subprocess.CalledProcessError as error:
        raise RuntimeError(f"hb-shape failed: {error.stderr}") from error


def cls(names):
    """Format a list of glyph names as an FEA inline class.

    :param names: iterable of glyph names
    :return: FEA class literal
    """
    try:
        return "[" + " ".join(names) + "]"
    except TypeError as error:
        raise ValueError("names must be iterable") from error
