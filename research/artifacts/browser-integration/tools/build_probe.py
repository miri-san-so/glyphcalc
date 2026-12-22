"""Build visible-semantics probe fonts for browser integration tests.

Glyph vocabulary: 7-segment digits, + - * / = . , space, marker squares.
Variants per digit/op/equal:
  .b  : reached by right-to-left Type 8 ripple starting at '=' (small notch top-right)
  .s  : forward ripple START (first glyph of a shaping context) -> overline bar
  .u  : forward ripple CONTINUATION (Type 6 backtrack saw .s/.u) -> underline bar
'=' that was reached by the forward ripple gets 5 marker squares inserted (Type 2).
"""
import argparse
import sys
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString

ADVANCE_WIDTH = 600
SEGMENT_THICKNESS = 70
DIGIT_LEFT = 100
DIGIT_RIGHT = 500
DIGIT_BOTTOM = 0
DIGIT_TOP = 700
DIGIT_MIDDLE = 350

SEGMENTS_FOR_DIGIT = {
    "0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc",
    "5": "afgcd", "6": "afgedc", "7": "abc", "8": "abcdefg", "9": "abcdfg",
}
DIGIT_NAMES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
OPERATOR_NAMES = {"plus": "+", "hyphen": "-", "asterisk": "*", "slash": "/", "period": ".", "comma": ","}


def draw_rectangle(pen, left, bottom, right, top):
    """Draw a clockwise rectangle contour (TrueType outer contour direction)."""
    try:
        pen.moveTo((left, bottom))
        pen.lineTo((left, top))
        pen.lineTo((right, top))
        pen.lineTo((right, bottom))
        pen.closePath()
    except Exception as error:
        raise RuntimeError(f"draw_rectangle failed: {error}")


def segment_rectangle(segment_letter):
    """Return the rectangle (left, bottom, right, top) of a 7-segment segment letter."""
    try:
        half = SEGMENT_THICKNESS // 2
        rectangles = {
            "a": (DIGIT_LEFT, DIGIT_TOP - SEGMENT_THICKNESS, DIGIT_RIGHT, DIGIT_TOP),
            "g": (DIGIT_LEFT, DIGIT_MIDDLE - half, DIGIT_RIGHT, DIGIT_MIDDLE + half),
            "d": (DIGIT_LEFT, DIGIT_BOTTOM, DIGIT_RIGHT, DIGIT_BOTTOM + SEGMENT_THICKNESS),
            "f": (DIGIT_LEFT, DIGIT_MIDDLE, DIGIT_LEFT + SEGMENT_THICKNESS, DIGIT_TOP),
            "b": (DIGIT_RIGHT - SEGMENT_THICKNESS, DIGIT_MIDDLE, DIGIT_RIGHT, DIGIT_TOP),
            "e": (DIGIT_LEFT, DIGIT_BOTTOM, DIGIT_LEFT + SEGMENT_THICKNESS, DIGIT_MIDDLE),
            "c": (DIGIT_RIGHT - SEGMENT_THICKNESS, DIGIT_BOTTOM, DIGIT_RIGHT, DIGIT_MIDDLE),
        }
        return rectangles[segment_letter]
    except KeyError as error:
        raise ValueError(f"unknown segment {segment_letter}") from error


def operator_rectangles(operator_char):
    """Return rectangles that draw a simple operator glyph."""
    try:
        half = SEGMENT_THICKNESS // 2
        shapes = {
            "+": [(150, DIGIT_MIDDLE - half, 450, DIGIT_MIDDLE + half), (300 - half, 200, 300 + half, 500)],
            "-": [(150, DIGIT_MIDDLE - half, 450, DIGIT_MIDDLE + half)],
            "*": [(200, 250, 400, 450)],
            "/": [(260, 0, 340, 700)],
            "=": [(150, 230, 450, 300), (150, 400, 450, 470)],
            ".": [(250, 0, 350, 100)],
            ",": [(250, -100, 330, 100)],
        }
        return shapes[operator_char]
    except KeyError as error:
        raise ValueError(f"unknown operator {operator_char}") from error


def decoration_rectangles(variant_suffix):
    """Return extra rectangles for the variant decorations (.b notch, .s overline, .u underline)."""
    try:
        rectangles = []
        if ".b" in variant_suffix:
            rectangles.append((430, 760, 550, 860))
        if ".s" in variant_suffix:
            rectangles.append((0, 900, ADVANCE_WIDTH, 960))
        if ".u" in variant_suffix:
            rectangles.append((0, -180, ADVANCE_WIDTH, -120))
        return rectangles
    except Exception as error:
        raise RuntimeError(f"decoration_rectangles failed: {error}")


def make_glyph(rectangle_list):
    """Build a TrueType glyph from a list of rectangles."""
    try:
        pen = TTGlyphPen(None)
        for rectangle in rectangle_list:
            draw_rectangle(pen, *rectangle)
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"make_glyph failed: {error}")


def build_feature_code(feature_tag, space_in_ripple, include_back_ripple):
    """Return feature-file source for the probe lookups registered under feature_tag."""
    try:
        base_names = DIGIT_NAMES + list(OPERATOR_NAMES.keys())
        ripple_bases = base_names + (["space"] if space_in_ripple else [])
        lines = []
        lines.append("@BASE = [" + " ".join(base_names) + "];")
        lines.append("@BASE_B = [" + " ".join(name + ".b" for name in base_names) + "];")
        all_plain = ripple_bases + [name + ".b" for name in base_names] + ["equal", "equal.b"]
        lines.append("@PLAIN = [" + " ".join(all_plain) + "];")
        lines.append("@PLAIN_U = [" + " ".join(name + ".u" for name in all_plain) + "];")
        lines.append("@PLAIN_S = [" + " ".join(name + ".s" for name in all_plain) + "];")
        lines.append("lookup BACK {")
        lines.append("    rsub @BASE' [equal @BASE_B] by @BASE_B;")
        lines.append("} BACK;")
        lines.append("lookup TO_U { sub @PLAIN by @PLAIN_U; } TO_U;")
        lines.append("lookup TO_S { sub @PLAIN by @PLAIN_S; } TO_S;")
        lines.append("lookup FORWARD {")
        lines.append("    sub [@PLAIN_U @PLAIN_S] @PLAIN' lookup TO_U;")
        lines.append("    sub @PLAIN' lookup TO_S;")
        lines.append("} FORWARD;")
        lines.append("lookup INSERT_MARKERS {")
        lines.append("    sub equal.u by equal.u marker marker marker marker marker;")
        lines.append("    sub equal.b.u by equal.b.u marker marker marker marker marker;")
        lines.append("} INSERT_MARKERS;")
        lines.append("lookup INSERT_CHAIN {")
        lines.append("    sub [equal.u equal.b.u]' lookup INSERT_MARKERS;")
        lines.append("} INSERT_CHAIN;")
        lines.append(f"feature {feature_tag} {{")
        lines.append("    script DFLT; language dflt;")
        if include_back_ripple:
            lines.append("    lookup BACK;")
        lines.append("    lookup FORWARD;")
        lines.append("    lookup INSERT_CHAIN;")
        lines.append("    script latn; language dflt;")
        if include_back_ripple:
            lines.append("    lookup BACK;")
        lines.append("    lookup FORWARD;")
        lines.append("    lookup INSERT_CHAIN;")
        lines.append(f"}} {feature_tag};")
        return "\n".join(lines)
    except Exception as error:
        raise RuntimeError(f"build_feature_code failed: {error}")


def build_font(output_path, family_name, feature_tag, space_in_ripple, include_back_ripple, zero_width_markers):
    """Assemble the probe font and write it to output_path."""
    try:
        glyph_shapes = {".notdef": [(50, 0, 550, 700)], "space": []}
        character_map = {0x20: "space"}
        for digit_index, digit_name in enumerate(DIGIT_NAMES):
            glyph_shapes[digit_name] = [segment_rectangle(letter) for letter in SEGMENTS_FOR_DIGIT[str(digit_index)]]
            character_map[0x30 + digit_index] = digit_name
        for operator_name, operator_char in OPERATOR_NAMES.items():
            glyph_shapes[operator_name] = operator_rectangles(operator_char)
            character_map[ord(operator_char)] = operator_name
        glyph_shapes["equal"] = operator_rectangles("=")
        character_map[ord("=")] = "equal"
        base_glyphs = list(glyph_shapes.keys())
        base_glyphs.remove(".notdef")
        variant_shapes = {}
        for glyph_name in base_glyphs:
            for suffix in [".b", ".u", ".s", ".b.u", ".b.s"]:
                if glyph_name == "space" and ".b" in suffix:
                    continue
                variant_shapes[glyph_name + suffix] = glyph_shapes[glyph_name] + decoration_rectangles(suffix)
        glyph_shapes.update(variant_shapes)
        glyph_shapes["marker"] = [(100, 100, 500, 600)]
        glyph_order = list(glyph_shapes.keys())
        font_builder = FontBuilder(1000, isTTF=True)
        font_builder.setupGlyphOrder(glyph_order)
        font_builder.setupCharacterMap(character_map)
        font_builder.setupGlyf({name: make_glyph(shapes) for name, shapes in glyph_shapes.items()})
        metrics = {}
        for name in glyph_order:
            advance = ADVANCE_WIDTH
            if name == "marker" and zero_width_markers:
                advance = 0
            metrics[name] = (advance, 0)
        font_builder.setupHorizontalMetrics(metrics)
        font_builder.setupHorizontalHeader(ascent=1000, descent=-250)
        font_builder.setupNameTable({"familyName": family_name, "styleName": "Regular"})
        font_builder.setupOS2(sTypoAscender=1000, sTypoDescender=-250, usWinAscent=1000, usWinDescent=250)
        font_builder.setupPost()
        addOpenTypeFeaturesFromString(font_builder.font, build_feature_code(feature_tag, space_in_ripple, include_back_ripple))
        font_builder.save(output_path)
    except Exception as error:
        raise RuntimeError(f"build_font failed for {output_path}: {error}")


def main():
    """Command line entry point."""
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("output")
        parser.add_argument("--family", required=True)
        parser.add_argument("--tag", default="calt")
        parser.add_argument("--space", action="store_true", help="include space in the forward ripple")
        parser.add_argument("--no-back", action="store_true")
        parser.add_argument("--zero-width-markers", action="store_true")
        arguments = parser.parse_args()
        build_font(arguments.output, arguments.family, arguments.tag, arguments.space, not arguments.no_back, arguments.zero_width_markers)
    except Exception as error:
        print(error, file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
