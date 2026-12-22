"""Build a test font that adds two N-digit numbers and multiplies by one digit, purely in GSUB.

Syntax:
  ``A+B=``  (1 <= len(A), len(B) <= N)  renders ``A+B=<A+B>``
  ``A*d=``  (1 <= len(A) <= N, d one digit) renders ``A*d=<A*d>``

Pipeline ("fixed-stride" design, see build_divider.py):
  TAG_MUL, TAG_ADD (Type 8, right-to-left) -> CONFIRM (Type 6, left-to-right, reverts malformed chains)
  -> PAD (Type 2: left-pad operands to N digits, insert N+1 result slots)
  -> add:      COPY_A, COPY_B (fixed-distance wildcard reads + nested ADD_y lookups), CARRY_ADD (Type 8)
  -> multiply: COPY_M, BROADCAST (nested MB_d lookups), CARRY_MUL (Type 8)
  -> ZEROS (blank leading zeros).

Usage: python3.12 build_addmul.py <max_digits> <output.ttf>
"""

import sys

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

DIGIT_NAMES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
RAW_CHARACTERS = {
    "space": 0x20, "period": 0x2E, "slash": 0x2F, "equal": 0x3D, "hyphen": 0x2D, "x": 0x78,
    "plus": 0x2B, "asterisk": 0x2A,
}
ADVANCE_WIDTH = 600
DIGIT_RANGE = range(10)
MAX_ADD_SUM = 18
MAX_MUL_CARRY = 8
ZERO_WIDTH_GLYPHS = {"pad", "padB", "bq"}
PADDING_GLYPH_A = "pad"
PADDING_GLYPH_B = "padB"
BLANK_GLYPH = "bq"
LOOKUP_ORDER = [
    "TAG_MUL", "TAG_ADD", "CONFIRM", "PAD", "COPY_A", "COPY_B", "CARRY_ADD",
    "COPY_M", "BROADCAST", "CARRY_MUL", "ZEROS",
]


def build_glyph_inventory(max_digits):
    """Return an ordered list of glyph names and a dict of display strings per glyph."""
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
        for name, shown in [("space", " "), ("period", "."), ("slash", "/"), ("equal", "="),
                            ("hyphen", "-"), ("x", "x"), ("plus", "+"), ("asterisk", "*")]:
            add_glyph(name, shown)
        for value in DIGIT_RANGE:
            for position in range(1, max_digits + 1):
                for prefix in ("aT", "aF", "bT", "bF"):
                    add_glyph(f"{prefix}{value}_{position}", str(value))
            for prefix in ("aO", "bO", "aV", "bV", "dT", "dV"):
                add_glyph(f"{prefix}{value}", str(value))
            add_glyph(f"eqm{value}", "=")
            add_glyph(f"sa{value}", "?")
            add_glyph(f"ma{value}", "?")
        for total in range(MAX_ADD_SUM + 1):
            add_glyph(f"s{total}", "?")
        for value in DIGIT_RANGE:
            for carry in range(2):
                add_glyph(f"r{value}_{carry}", str(value))
            for multiplier in DIGIT_RANGE:
                add_glyph(f"sm{value}_{multiplier}", "?")
            for carry in range(MAX_MUL_CARRY + 1):
                add_glyph(f"rm{value}_{carry}", str(value))
        for name, shown in [(PADDING_GLYPH_A, ""), (PADDING_GLYPH_B, ""), ("opT", "+"), ("opV", "+"),
                            ("stT", "*"), ("stV", "*"), ("eqT", "="), ("eqmT", "="), ("eqV", "="),
                            ("slot", "?"), ("mslot", "?"), (BLANK_GLYPH, "")]:
            add_glyph(name, shown)
        return glyph_order, display_text
    except Exception as error:
        raise RuntimeError("glyph inventory failed") from error


def glyph_class(glyph_names):
    """Format a list of glyph names as an inline feature-file glyph class."""
    try:
        return "[" + " ".join(glyph_names) + "]"
    except Exception as error:
        raise RuntimeError("glyph class formatting failed") from error


def tagged_names(prefix, max_digits):
    """Return glyph names ``{prefix}{value}_{position}`` ordered by position then value."""
    try:
        return [f"{prefix}{value}_{position}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE]
    except Exception as error:
        raise RuntimeError("tagged names failed") from error


def digit_family(prefix):
    """Return glyph names ``{prefix}0..{prefix}9``."""
    try:
        return [f"{prefix}{value}" for value in DIGIT_RANGE]
    except Exception as error:
        raise RuntimeError("digit family failed") from error


def build_class_definitions(max_digits):
    """Return feature-file lines that define every named glyph class used by the lookups."""
    try:
        lines = [f"@RAW_DIGIT = {glyph_class(DIGIT_NAMES)};"]
        for prefix, label in (("aT", "AT"), ("bT", "BT")):
            for position in range(1, max_digits + 1):
                members = [f"{prefix}{value}_{position}" for value in DIGIT_RANGE]
                lines.append(f"@{label}_{position} = {glyph_class(members)};")
            lines.append(f"@ALL_{label} = {glyph_class(tagged_names(prefix, max_digits))};")
        lines.append(f"@AO = {glyph_class(digit_family('aO'))};")
        lines.append(f"@BO = {glyph_class(digit_family('bO'))};")
        lines.append(f"@DT = {glyph_class(digit_family('dT'))};")
        lines.append(f"@DV = {glyph_class(digit_family('dV'))};")
        lines.append(f"@SA = {glyph_class(digit_family('sa'))};")
        lines.append(f"@MA = {glyph_class(digit_family('ma'))};")
        lines.append(f"@EQM = {glyph_class(digit_family('eqm'))};")
        lines.append(f"@S_ALL = {glyph_class([f's{total}' for total in range(MAX_ADD_SUM + 1)])};")
        lines.append(f"@DIGIT_LIKE = [@RAW_DIGIT @AO @BO @DT @ALL_AT @ALL_BT];")
        first_a = [f"aF{value}_{position}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE]
        first_b = [f"bF{value}_{position}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE]
        lines.append(f"@A_VALID = {glyph_class(digit_family('aV') + first_a)};")
        lines.append(f"@B_VALID = {glyph_class(digit_family('bV') + first_b)};")
        lines.append(
            "@BAD_PREDECESSOR = [@RAW_DIGIT period hyphen plus slash equal asterisk opV stV eqV @EQM];"
        )
        lines.append(f"@R_CARRY_1 = {glyph_class([f'r{value}_1' for value in DIGIT_RANGE])};")
        lines.append(f"@R_ANY = {glyph_class([f'r{value}_{carry}' for value in DIGIT_RANGE for carry in range(2)])};")
        lines.append("@R_ZERO = [r0_0 r0_1];")
        lines.append(f"@RM_ANY = {glyph_class([f'rm{value}_{carry}' for value in DIGIT_RANGE for carry in range(MAX_MUL_CARRY + 1)])};")
        lines.append(f"@RM_ZERO = {glyph_class([f'rm0_{carry}' for carry in range(MAX_MUL_CARRY + 1)])};")
        for carry in range(1, MAX_MUL_CARRY + 1):
            lines.append(f"@RM_CARRY_{carry} = {glyph_class([f'rm{value}_{carry}' for value in DIGIT_RANGE])};")
        for multiplier in DIGIT_RANGE:
            lines.append(f"@SM_{multiplier} = {glyph_class([f'sm{value}_{multiplier}' for value in DIGIT_RANGE])};")
        lines.append(f"@SM_ALL = {glyph_class([f'sm{value}_{multiplier}' for value in DIGIT_RANGE for multiplier in DIGIT_RANGE])};")
        lines.append("@MSRC = [mslot @MA];")
        # Wildcard classes: only glyphs that can legally sit inside the padded layout of each operator.
        add_layout = (
            [PADDING_GLYPH_A, PADDING_GLYPH_B, "opV", "eqV", "slot"] + digit_family("aV")
            + digit_family("bV") + digit_family("sa") + [f"s{total}" for total in range(MAX_ADD_SUM + 1)]
        )
        mul_layout = (
            [PADDING_GLYPH_A, "stV", "mslot"] + digit_family("aV") + digit_family("dV")
            + digit_family("eqm") + digit_family("ma")
        )
        lines.append(f"@LAYOUT_ADD = {glyph_class(add_layout)};")
        lines.append(f"@LAYOUT_MUL = {glyph_class(mul_layout)};")
        return lines
    except Exception as error:
        raise RuntimeError("class definitions failed") from error


def build_tag_lines(max_digits):
    """Return TAG_MUL and TAG_ADD lookups (Type 8 reverse chaining, right-to-left)."""
    try:
        lines = ["lookup TAG_MUL {"]
        lines.append("    rsub equal' @DIGIT_LIKE by equal;")
        lines.append("    rsub @RAW_DIGIT asterisk @RAW_DIGIT equal' by eqmT;")
        lines.append("    rsub asterisk @RAW_DIGIT' eqmT by @DT;")
        lines.append("    rsub @RAW_DIGIT asterisk' @DT by stT;")
        lines.append("    rsub @RAW_DIGIT' stT by @AT_1;")
        for position in range(1, max_digits):
            lines.append(f"    rsub @RAW_DIGIT' @AT_{position} by @AT_{position + 1};")
        lines.append(f"    rsub @RAW_DIGIT' @AT_{max_digits} by @AO;")
        lines.append("} TAG_MUL;")
        lines.append("lookup TAG_ADD {")
        lines.append("    rsub equal' @DIGIT_LIKE by equal;")
        lines.append("    rsub @RAW_DIGIT equal' by eqT;")
        lines.append("    rsub @RAW_DIGIT' eqT by @BT_1;")
        for position in range(1, max_digits):
            lines.append(f"    rsub @RAW_DIGIT' @BT_{position} by @BT_{position + 1};")
        lines.append(f"    rsub @RAW_DIGIT' @BT_{max_digits} by @BO;")
        lines.append("    rsub @RAW_DIGIT plus' @ALL_BT by opT;")
        lines.append("    rsub @RAW_DIGIT' opT by @AT_1;")
        for position in range(1, max_digits):
            lines.append(f"    rsub @RAW_DIGIT' @AT_{position} by @AT_{position + 1};")
        lines.append(f"    rsub @RAW_DIGIT' @AT_{max_digits} by @AO;")
        lines.append("} TAG_ADD;")
        return lines
    except Exception as error:
        raise RuntimeError("tag lookups failed") from error


def build_confirm_lines(max_digits):
    """Return the CONFIRM lookup: validate left boundaries, revert malformed chains to raw glyphs."""
    try:
        raw_run = [DIGIT_NAMES[value] for position in range(1, max_digits + 1) for value in DIGIT_RANGE]
        raw_digits = glyph_class(DIGIT_NAMES)
        raw_per_tag = glyph_class(raw_run)
        first_a = glyph_class([f"aF{value}_{position}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE])
        first_b = glyph_class([f"bF{value}_{position}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE])
        continued_a = glyph_class([f"aV{value}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE])
        continued_b = glyph_class([f"bV{value}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE])
        lines = ["lookup CONFIRM {"]
        lines.append(f"    sub @AO' by {raw_digits};")
        lines.append(f"    sub @BO' by {raw_digits};")
        lines.append(f"    sub @BAD_PREDECESSOR @ALL_AT' by {raw_per_tag};")
        lines.append(f"    sub @A_VALID @ALL_AT' by {continued_a};")
        lines.append(f"    sub @ALL_AT' by {first_a};")
        lines.append("    sub @RAW_DIGIT opT' by plus;")
        lines.append("    sub opT' by opV;")
        lines.append("    sub @RAW_DIGIT stT' by asterisk;")
        lines.append("    sub stT' by stV;")
        lines.append(f"    sub stV @DT' by @DV;")
        lines.append(f"    sub @DT' by {raw_digits};")
        lines.append(f"    sub opV @ALL_BT' by {first_b};")
        lines.append(f"    sub @B_VALID @ALL_BT' by {continued_b};")
        lines.append(f"    sub @ALL_BT' by {raw_per_tag};")
        lines.append("    sub @B_VALID eqT' by eqV;")
        lines.append("    sub eqT' by equal;")
        for value in DIGIT_RANGE:
            lines.append(f"    sub dV{value} eqmT' by eqm{value};")
        lines.append("    sub eqmT' by equal;")
        lines.append("} CONFIRM;")
        return lines
    except Exception as error:
        raise RuntimeError("confirm lookup failed") from error


def build_pad_lines(max_digits):
    """Return the PAD lookup: left-pad operands to max_digits and insert result slots."""
    try:
        lines = ["lookup PAD {"]
        for position in range(1, max_digits + 1):
            pad_a = " ".join([PADDING_GLYPH_A] * (max_digits - position))
            pad_b = " ".join([PADDING_GLYPH_B] * (max_digits - position))
            for value in DIGIT_RANGE:
                lines.append(f"    sub aF{value}_{position} by {pad_a} aV{value};")
                lines.append(f"    sub bF{value}_{position} by {pad_b} bV{value};")
        add_slots = " ".join(["slot"] * (max_digits + 1))
        lines.append(f"    sub eqV by eqV {add_slots};")
        mul_slots = " ".join(["mslot"] * (max_digits + 1))
        for value in DIGIT_RANGE:
            lines.append(f"    sub eqm{value} by eqm{value} {mul_slots};")
        lines.append("} PAD;")
        return lines
    except Exception as error:
        raise RuntimeError("pad lookup failed") from error


def build_add_lines(max_digits):
    """Return COPY_A, ADD_y, COPY_B and CARRY_ADD lookups for the addition pipeline."""
    try:
        lines = []
        # Slot q (q >= 1) is at index 2N+2+q; a-digit at q-1 (distance 2N+3); b-digit at N+q (distance N+2).
        wildcards_a = " ".join(["@LAYOUT_ADD"] * (2 * max_digits + 2))
        wildcards_b = " ".join(["@LAYOUT_ADD"] * (max_digits + 1))
        lines.append("lookup COPY_A {")
        for value in DIGIT_RANGE:
            source = f"[aV{value} {PADDING_GLYPH_A}]" if value == 0 else f"aV{value}"
            lines.append(f"    sub {source} {wildcards_a} slot' by sa{value};")
        lines.append("} COPY_A;")
        for addend in DIGIT_RANGE:
            lines.append(f"lookup ADD_{addend} {{")
            for value in DIGIT_RANGE:
                lines.append(f"    sub sa{value} by s{value + addend};")
            lines.append(f"}} ADD_{addend};")
        lines.append("lookup COPY_B {")
        for addend in DIGIT_RANGE:
            source = f"[bV{addend} {PADDING_GLYPH_B}]" if addend == 0 else f"bV{addend}"
            lines.append(f"    sub {source} {wildcards_b} @SA' lookup ADD_{addend};")
        lines.append("} COPY_B;")
        increment = [f"r{(total + 1) % 10}_{(total + 1) // 10}" for total in range(MAX_ADD_SUM + 1)]
        plain = [f"r{total % 10}_{total // 10}" for total in range(MAX_ADD_SUM + 1)]
        lines.append("lookup CARRY_ADD {")
        lines.append(f"    rsub @S_ALL' @R_CARRY_1 by {glyph_class(increment)};")
        lines.append(f"    rsub @S_ALL' by {glyph_class(plain)};")
        lines.append("    rsub slot' @R_CARRY_1 by r1_0;")
        lines.append("    rsub slot' by r0_0;")
        lines.append("} CARRY_ADD;")
        return lines
    except Exception as error:
        raise RuntimeError("add lookups failed") from error


def build_mul_lines(max_digits):
    """Return COPY_M, MB_d (broadcast), BROADCAST and CARRY_MUL lookups for multiplication."""
    try:
        lines = []
        # Slot q is at index N+3+q; a-digit at q-1 -> distance N+4.
        wildcards = " ".join(["@LAYOUT_MUL"] * (max_digits + 3))
        lines.append("lookup COPY_M {")
        for value in DIGIT_RANGE:
            source = f"[aV{value} {PADDING_GLYPH_A}]" if value == 0 else f"aV{value}"
            lines.append(f"    sub {source} {wildcards} mslot' by ma{value};")
        lines.append("} COPY_M;")
        for multiplier in DIGIT_RANGE:
            lines.append(f"lookup MB_{multiplier} {{")
            for value in DIGIT_RANGE:
                lines.append(f"    sub ma{value} by sm{value}_{multiplier};")
            lines.append(f"    sub mslot by sm0_{multiplier};")
            lines.append(f"}} MB_{multiplier};")
        lines.append("lookup BROADCAST {")
        for multiplier in DIGIT_RANGE:
            lines.append(f"    sub eqm{multiplier} @MSRC' lookup MB_{multiplier};")
            lines.append(f"    sub @SM_{multiplier} @MSRC' lookup MB_{multiplier};")
        lines.append("} BROADCAST;")
        lines.append("lookup CARRY_MUL {")
        for carry in range(1, MAX_MUL_CARRY + 1):
            for multiplier in DIGIT_RANGE:
                outputs = [
                    f"rm{(value * multiplier + carry) % 10}_{(value * multiplier + carry) // 10}"
                    for value in DIGIT_RANGE
                ]
                lines.append(f"    rsub @SM_{multiplier}' @RM_CARRY_{carry} by {glyph_class(outputs)};")
        for multiplier in DIGIT_RANGE:
            outputs = [f"rm{(value * multiplier) % 10}_{(value * multiplier) // 10}" for value in DIGIT_RANGE]
            lines.append(f"    rsub @SM_{multiplier}' by {glyph_class(outputs)};")
        lines.append("} CARRY_MUL;")
        return lines
    except Exception as error:
        raise RuntimeError("mul lookups failed") from error


def build_zero_lines():
    """Return the ZEROS lookup that blanks leading zero digits (never the last digit)."""
    try:
        lines = ["lookup ZEROS {"]
        lines.append(f"    sub [eqV {BLANK_GLYPH}] @R_ZERO' @R_ANY by {BLANK_GLYPH};")
        lines.append(f"    sub [@EQM {BLANK_GLYPH}] @RM_ZERO' @RM_ANY by {BLANK_GLYPH};")
        lines.append("} ZEROS;")
        return lines
    except Exception as error:
        raise RuntimeError("zero lookup failed") from error


def build_feature_code(max_digits):
    """Generate the complete feature-file source for the add/multiply font."""
    try:
        lines = build_class_definitions(max_digits)
        lines += build_tag_lines(max_digits)
        lines += build_confirm_lines(max_digits)
        lines += build_pad_lines(max_digits)
        lines += build_add_lines(max_digits)
        lines += build_mul_lines(max_digits)
        lines += build_zero_lines()
        lines.append("feature calt {")
        for lookup_name in LOOKUP_ORDER:
            lines.append(f"    lookup {lookup_name};")
        lines.append("} calt;")
        return "\n".join(lines) + "\n"
    except Exception as error:
        raise RuntimeError("feature generation failed") from error


def build_font(max_digits, output_path):
    """Assemble glyphs, cmap and GSUB into a font file; return the glyph display-text map."""
    try:
        glyph_order, display_text = build_glyph_inventory(max_digits)
        font_builder = FontBuilder(1000, isTTF=True)
        font_builder.setupGlyphOrder(glyph_order)
        character_map = {0x30 + value: name for value, name in enumerate(DIGIT_NAMES)}
        for glyph_name, codepoint in RAW_CHARACTERS.items():
            character_map[codepoint] = glyph_name
        font_builder.setupCharacterMap(character_map)
        empty_glyph = TTGlyphPen(None).glyph()
        font_builder.setupGlyf({name: empty_glyph for name in glyph_order})
        metrics = {name: (0 if name in ZERO_WIDTH_GLYPHS else ADVANCE_WIDTH, 0) for name in glyph_order}
        font_builder.setupHorizontalMetrics(metrics)
        font_builder.setupHorizontalHeader(ascent=800, descent=-200)
        font_builder.setupNameTable({"familyName": f"AddMul{max_digits}", "styleName": "Regular"})
        font_builder.setupOS2()
        font_builder.setupPost(keepGlyphNames=True)
        feature_code = build_feature_code(max_digits)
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
