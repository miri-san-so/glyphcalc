"""Build a test font that computes integer division by a single-digit divisor in GSUB.

Syntax: ``<A digits>/<d>=`` renders ``A/d=Q`` (or ``A/d=QrR`` when the remainder R is non-zero,
or ``A/0=E`` for division by zero). A has 1..MAX_DIGITS digits.

Architecture under test ("fixed-stride" design):
  1. TAG       (Type 8, right-to-left)  tag '=', divisor, '/', dividend digits with position-from-right.
  2. CONFIRM   (Type 6, left-to-right)  validate the left boundary, revert malformed chains.
  3. PAD       (Type 2)                 left-pad A to exactly MAX_DIGITS digits with invisible zeros,
                                        insert MAX_DIGITS result slots after '='.
  4. COPY      (Type 6)                 every slot reads the dividend digit at a FIXED backtrack
                                        distance (MAX_DIGITS + 3) -- no per-column transport passes.
  5. DIVIDE    (Type 6, left-to-right)  remainder-state transducer: 54 rules, 45 nested lookups.
  6. REMAINDER (Type 6 + Type 2)        append 'r' and the remainder digit after the last slot.
  7. ZEROS     (Type 6, left-to-right)  blank leading zeros of the quotient.

Usage: python3.12 build_divider.py <max_digits> <output.otf>
"""

import sys

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

DIGIT_NAMES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
RAW_CHARACTERS = {
    "space": 0x20, "period": 0x2E, "slash": 0x2F, "equal": 0x3D, "hyphen": 0x2D, "x": 0x78,
}
ADVANCE_WIDTH = 600


def build_glyph_inventory(max_digits):
    """Return an ordered list of glyph names and a dict of display strings per glyph.

    The display string is what the glyph would visually render (used by the test harness).
    """
    try:
        glyph_order = [".notdef"]
        display_text = {".notdef": "?"}

        def add_glyph(glyph_name, shown_text):
            """Append one glyph to the inventory with its rendered text."""
            try:
                glyph_order.append(glyph_name)
                display_text[glyph_name] = shown_text
            except Exception as error:
                raise RuntimeError(f"cannot add glyph {glyph_name}") from error

        for digit_value, digit_name in enumerate(DIGIT_NAMES):
            add_glyph(digit_name, str(digit_value))
        add_glyph("space", " ")
        add_glyph("period", ".")
        add_glyph("slash", "/")
        add_glyph("equal", "=")
        add_glyph("hyphen", "-")
        add_glyph("x", "x")
        for digit_value in range(10):
            for position in range(1, max_digits + 1):
                add_glyph(f"aT{digit_value}_{position}", str(digit_value))
                add_glyph(f"aF{digit_value}_{position}", str(digit_value))
            add_glyph(f"aO{digit_value}", str(digit_value))
            add_glyph(f"aV{digit_value}", str(digit_value))
            add_glyph(f"dT{digit_value}", str(digit_value))
            add_glyph(f"dV{digit_value}", str(digit_value))
            add_glyph(f"eq{digit_value}", "=")
            add_glyph(f"sa{digit_value}", "?")
            add_glyph(f"rd{digit_value}", str(digit_value))
        add_glyph("pad", "")
        add_glyph("slT", "/")
        add_glyph("slV", "/")
        add_glyph("eqT", "=")
        add_glyph("err", "E")
        add_glyph("slot", "?")
        add_glyph("bq", "")
        add_glyph("remsign", "r")
        for divisor in range(1, 10):
            for remainder in range(divisor):
                for quotient_digit in range(10):
                    add_glyph(f"q{divisor}_{remainder}_{quotient_digit}", str(quotient_digit))
        return glyph_order, display_text
    except Exception as error:
        raise RuntimeError("glyph inventory failed") from error


def glyph_class(glyph_names):
    """Format a list of glyph names as an inline feature-file glyph class."""
    try:
        return "[" + " ".join(glyph_names) + "]"
    except Exception as error:
        raise RuntimeError("glyph class formatting failed") from error


def build_feature_code(max_digits, glyph_order):
    """Generate the feature-file source implementing the division pipeline."""
    try:
        digit_range = range(10)
        raw_digits = glyph_class(DIGIT_NAMES)
        lines = []
        lines.append(f"@RAW_DIGIT = {raw_digits};")
        tagged_dividend_by_position = {}
        for position in range(1, max_digits + 1):
            tagged_dividend_by_position[position] = [f"aT{value}_{position}" for value in digit_range]
            lines.append(f"@AT_{position} = {glyph_class(tagged_dividend_by_position[position])};")
        lines.append(f"@AO = {glyph_class([f'aO{value}' for value in digit_range])};")
        lines.append(f"@DT = {glyph_class([f'dT{value}' for value in digit_range])};")
        lines.append(f"@DV = {glyph_class([f'dV{value}' for value in digit_range])};")
        lines.append(f"@SA = {glyph_class([f'sa{value}' for value in digit_range])};")
        lines.append(f"@ANY = {glyph_class(glyph_order[1:])};")
        all_quotient_glyphs = []
        zero_quotient_glyphs = []
        for divisor in range(1, 10):
            for remainder in range(divisor):
                state_glyphs = [f"q{divisor}_{remainder}_{digit}" for digit in digit_range]
                lines.append(f"@Q_{divisor}_{remainder} = {glyph_class(state_glyphs)};")
                all_quotient_glyphs.extend(state_glyphs)
                zero_quotient_glyphs.append(f"q{divisor}_{remainder}_0")
        lines.append(f"@Q = {glyph_class(all_quotient_glyphs)};")
        lines.append(f"@QZERO = {glyph_class(zero_quotient_glyphs)};")

        # 1. TAG: right-to-left reverse chaining single substitution.
        all_tagged_names = [f"aT{value}_{position}" for position in range(1, max_digits + 1) for value in digit_range]
        lines.append(f"@DIGIT_LIKE = [@RAW_DIGIT @AO @DT {' '.join(all_tagged_names)}];")
        lines.append("lookup TAG {")
        lines.append("    rsub equal' @DIGIT_LIKE by equal;")
        lines.append("    rsub @RAW_DIGIT slash @RAW_DIGIT equal' by eqT;")
        lines.append("    rsub slash @RAW_DIGIT' eqT by @DT;")
        lines.append("    rsub @RAW_DIGIT slash' @DT by slT;")
        lines.append("    rsub @RAW_DIGIT' slT by @AT_1;")
        for position in range(1, max_digits):
            lines.append(f"    rsub @RAW_DIGIT' @AT_{position} by @AT_{position + 1};")
        lines.append(f"    rsub @RAW_DIGIT' @AT_{max_digits} by @AO;")
        lines.append("} TAG;")

        # 2. CONFIRM: left-to-right; backtrack sees already-confirmed (or reverted) glyphs.
        all_tagged = []
        reverted_digits = []
        continued_digits = []
        first_digits = []
        for position in range(1, max_digits + 1):
            for value in digit_range:
                all_tagged.append(f"aT{value}_{position}")
                reverted_digits.append(DIGIT_NAMES[value])
                continued_digits.append(f"aV{value}")
                first_digits.append(f"aF{value}_{position}")
        lines.append(f"@ALL_AT = {glyph_class(all_tagged)};")
        lines.append("@BAD_PREDECESSOR = [@RAW_DIGIT @AO period hyphen slash equal slV " + " ".join(f"eq{value}" for value in digit_range) + "];")
        first_or_continued = glyph_class(
            [f"aV{value}" for value in digit_range]
            + [f"aF{value}_{position}" for value in digit_range for position in range(1, max_digits + 1)]
        )
        lines.append(f"@A_VALID = {first_or_continued};")
        lines.append("lookup CONFIRM {")
        lines.append(f"    sub @AO' by {raw_digits};")
        lines.append(f"    sub @BAD_PREDECESSOR @ALL_AT' by {glyph_class(reverted_digits)};")
        lines.append(f"    sub @A_VALID @ALL_AT' by {glyph_class(continued_digits)};")
        lines.append(f"    sub @ALL_AT' by {glyph_class(first_digits)};")
        lines.append("    sub @RAW_DIGIT slT' by slash;")
        lines.append("    sub slT' by slV;")
        lines.append(f"    sub slash @DT' by {raw_digits};")
        lines.append("    sub slV @DT' by @DV;")
        lines.append("    sub @RAW_DIGIT eqT' by equal;")
        for value in digit_range:
            lines.append(f"    sub dV{value} eqT' by eq{value};")
        lines.append("} CONFIRM;")

        # 3. PAD: left-pad the dividend to exactly max_digits; insert result slots.
        lines.append("lookup PAD {")
        for position in range(1, max_digits + 1):
            padding = " ".join(["pad"] * (max_digits - position))
            for value in digit_range:
                lines.append(f"    sub aF{value}_{position} by {padding} aV{value};")
        slots = " ".join(["slot"] * max_digits)
        for divisor in range(1, 10):
            lines.append(f"    sub eq{divisor} by eq{divisor} {slots};")
        lines.append("    sub eq0 by eq0 err;")
        lines.append("} PAD;")

        # 4. COPY: fixed-distance read. Slot i sits exactly max_digits + 3 glyphs after A digit i.
        wildcard_run = " ".join(["@ANY"] * (max_digits + 2))
        lines.append("lookup COPY {")
        for value in digit_range:
            source = f"[aV{value} pad]" if value == 0 else f"aV{value}"
            lines.append(f"    sub {source} {wildcard_run} slot' by sa{value};")
        lines.append("} COPY;")

        # 5. DIVIDE: nested lookups DIV_d_r map sa{x} -> q{d}_{(10r+x)%d}_{(10r+x)//d}.
        for divisor in range(1, 10):
            for remainder in range(divisor):
                lines.append(f"lookup DIV_{divisor}_{remainder} {{")
                for value in digit_range:
                    partial = 10 * remainder + value
                    lines.append(
                        f"    sub sa{value} by q{divisor}_{partial % divisor}_{partial // divisor};"
                    )
                lines.append(f"}} DIV_{divisor}_{remainder};")
        lines.append("lookup DIVIDE {")
        for divisor in range(1, 10):
            lines.append(f"    sub eq{divisor} @SA' lookup DIV_{divisor}_0;")
            for remainder in range(divisor):
                lines.append(f"    sub @Q_{divisor}_{remainder} @SA' lookup DIV_{divisor}_{remainder};")
        lines.append("} DIVIDE;")

        # 6. REMAINDER: last quotient glyph gets 'r' + remainder digit appended (if non-zero).
        lines.append("lookup REM_INSERT {")
        for divisor in range(1, 10):
            for remainder in range(1, divisor):
                for digit in digit_range:
                    state = f"q{divisor}_{remainder}_{digit}"
                    lines.append(f"    sub {state} by {state} remsign rd{remainder};")
        lines.append("} REM_INSERT;")
        lines.append("lookup REMAINDER {")
        lines.append("    ignore sub @Q' @Q;")
        lines.append("    sub @Q' lookup REM_INSERT;")
        lines.append("} REMAINDER;")

        # 7. ZEROS: blank leading zero quotient digits (but never the last one).
        eq_classes = " ".join(f"eq{divisor}" for divisor in range(1, 10))
        lines.append("lookup ZEROS {")
        lines.append(f"    sub [{eq_classes} bq] @QZERO' @Q by bq;")
        lines.append("} ZEROS;")

        lines.append("feature calt {")
        for lookup_name in ["TAG", "CONFIRM", "PAD", "COPY", "DIVIDE", "REMAINDER", "ZEROS"]:
            lines.append(f"    lookup {lookup_name};")
        lines.append("} calt;")
        return "\n".join(lines) + "\n"
    except Exception as error:
        raise RuntimeError("feature generation failed") from error


def build_font(max_digits, output_path):
    """Assemble glyphs, cmap and GSUB into an OpenType (CFF-less TrueType-outline) font file."""
    try:
        glyph_order, display_text = build_glyph_inventory(max_digits)
        font_builder = FontBuilder(1000, isTTF=True)
        font_builder.setupGlyphOrder(glyph_order)
        character_map = {0x30 + value: name for value, name in enumerate(DIGIT_NAMES)}
        for glyph_name, codepoint in RAW_CHARACTERS.items():
            character_map[codepoint] = glyph_name
        font_builder.setupCharacterMap(character_map)
        empty_pen = TTGlyphPen(None)
        empty_glyph = empty_pen.glyph()
        font_builder.setupGlyf({name: empty_glyph for name in glyph_order})
        zero_width_glyphs = {"pad", "bq"}
        metrics = {
            name: (0 if name in zero_width_glyphs else ADVANCE_WIDTH, 0) for name in glyph_order
        }
        font_builder.setupHorizontalMetrics(metrics)
        font_builder.setupHorizontalHeader(ascent=800, descent=-200)
        font_builder.setupNameTable({"familyName": f"DivTest{max_digits}", "styleName": "Regular"})
        font_builder.setupOS2()
        font_builder.setupPost(keepGlyphNames=True)
        feature_code = build_feature_code(max_digits, glyph_order)
        with open(output_path + ".fea", "w", encoding="utf-8") as feature_file:
            feature_file.write(feature_code)
        addOpenTypeFeaturesFromString(font_builder.font, feature_code)
        font_builder.save(output_path)
        return display_text
    except Exception as error:
        raise RuntimeError(f"font build failed for N={max_digits}") from error


if __name__ == "__main__":
    build_font(int(sys.argv[1]), sys.argv[2])
    print("built", sys.argv[2])
