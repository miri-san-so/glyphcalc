"""Build a test font that multiplies an N-digit number by an N-digit number purely in GSUB.

Syntax: ``A*B=`` (1 <= len(A), len(B) <= N) renders ``A*B=<A*B>``.

Pipeline (carry-save schoolbook multiplication on a fixed-stride layout):
  TAG (Type 8) -> CONFIRM (Type 6) -> PAD (Type 2: pad operands to N digits, insert 2N slots P0_0)
  For every B digit j (0 = rightmost), three top-level lookups:
    BCAST_j  (Type 8)  broadcast B digit j into the operator glyph and every A digit (ab{a}_{b})
    FETCH_j  (Type 6)  slot at column k reads a_(k-j) at fixed backtrack distance 3N+2-j; slot -> F{d}_{c}_{p}
    MAC_j    (Type 6)  carry-save multiply-accumulate: slot digit += product + old carry of right neighbour
  RESOLVE (Type 8, right-to-left) propagates the leftover carry-save carries; ZEROS blanks leading zeros.

Usage: python3.12 build_mulnn.py <max_digits> <output.ttf>
"""

import sys

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

from build_addmul import DIGIT_NAMES, RAW_CHARACTERS, ADVANCE_WIDTH, DIGIT_RANGE, glyph_class, tagged_names, digit_family

PADDING_GLYPH_A = "pad"
PADDING_GLYPH_B = "padB"
BLANK_GLYPH = "bq"
ZERO_WIDTH_GLYPHS = {PADDING_GLYPH_A, PADDING_GLYPH_B, BLANK_GLYPH}
SLOT_INITIAL = "P0_0"
MAX_PENDING_CARRY = 9
MAX_RESOLVE_CARRY = 10
PRODUCT_VALUES = sorted({left * right for left in range(1, 10) for right in range(1, 10)})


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
            for prefix in ("aO", "bO", "aV", "bV"):
                add_glyph(f"{prefix}{value}", str(value))
            add_glyph(f"opb{value}", "*")
            for broadcast in DIGIT_RANGE:
                add_glyph(f"ab{value}_{broadcast}", str(value))
            for carry in range(MAX_PENDING_CARRY + 1):
                add_glyph(f"P{value}_{carry}", "?")
                for product in PRODUCT_VALUES:
                    add_glyph(f"F{value}_{carry}_{product}", "?")
            for carry in range(MAX_RESOLVE_CARRY + 1):
                add_glyph(f"R{value}_{carry}", str(value))
        for name, shown in [(PADDING_GLYPH_A, ""), (PADDING_GLYPH_B, ""), ("opT", "*"), ("opV", "*"),
                            ("eqT", "="), ("eqV", "="), (BLANK_GLYPH, "")]:
            add_glyph(name, shown)
        return glyph_order, display_text
    except Exception as error:
        raise RuntimeError("glyph inventory failed") from error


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
        lines.append("@DIGIT_LIKE = [@RAW_DIGIT @AO @BO @ALL_AT @ALL_BT];")
        first_a = [f"aF{value}_{position}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE]
        first_b = [f"bF{value}_{position}" for position in range(1, max_digits + 1) for value in DIGIT_RANGE]
        lines.append(f"@A_VALID = {glyph_class(digit_family('aV') + first_a)};")
        lines.append(f"@B_VALID = {glyph_class(digit_family('bV') + first_b)};")
        lines.append("@BAD_PREDECESSOR = [@RAW_DIGIT period hyphen plus slash equal asterisk opV eqV];")
        slot_glyphs = [f"P{value}_{carry}" for value in DIGIT_RANGE for carry in range(MAX_PENDING_CARRY + 1)]
        fetched_glyphs = [
            f"F{value}_{carry}_{product}" for value in DIGIT_RANGE
            for carry in range(MAX_PENDING_CARRY + 1) for product in PRODUCT_VALUES
        ]
        lines.append(f"@P_ALL = {glyph_class(slot_glyphs)};")
        lines.append(f"@SLOT_ANY = {glyph_class(slot_glyphs + fetched_glyphs)};")
        for carry in range(MAX_PENDING_CARRY + 1):
            members = [f"P{value}_{carry}" for value in DIGIT_RANGE]
            members += [f"F{value}_{carry}_{product}" for value in DIGIT_RANGE for product in PRODUCT_VALUES]
            lines.append(f"@SLOT_CARRY_{carry} = {glyph_class(members)};")
        lines.append(f"@OPB = {glyph_class(digit_family('opb'))};")
        lines.append("@OP_ANY = [opV @OPB];")
        lines.append(f"@B_REGION = {glyph_class([PADDING_GLYPH_B] + digit_family('bV'))};")
        all_broadcast = [f"ab{value}_{broadcast}" for value in DIGIT_RANGE for broadcast in DIGIT_RANGE]
        lines.append(f"@AB_ALL = {glyph_class(all_broadcast)};")
        for broadcast in DIGIT_RANGE:
            carriers = [f"opb{broadcast}"] + [f"ab{value}_{broadcast}" for value in DIGIT_RANGE]
            lines.append(f"@CARRIER_{broadcast} = {glyph_class(carriers)};")
        for product in PRODUCT_VALUES:
            members = [
                f"ab{left}_{right}" for left in range(1, 10) for right in range(1, 10) if left * right == product
            ]
            lines.append(f"@AB_PRODUCT_{product} = {glyph_class(members)};")
        lines.append(f"@R_ANY = {glyph_class([f'R{value}_{carry}' for value in DIGIT_RANGE for carry in range(MAX_RESOLVE_CARRY + 1)])};")
        lines.append(f"@R_ZERO = {glyph_class([f'R0_{carry}' for carry in range(MAX_RESOLVE_CARRY + 1)])};")
        for carry in range(1, MAX_RESOLVE_CARRY + 1):
            lines.append(f"@R_CARRY_{carry} = {glyph_class([f'R{value}_{carry}' for value in DIGIT_RANGE])};")
        layout = (
            [PADDING_GLYPH_A, PADDING_GLYPH_B, "opV", "eqV"] + digit_family("aV") + digit_family("bV")
            + all_broadcast + digit_family("opb") + slot_glyphs + fetched_glyphs
        )
        lines.append(f"@LAYOUT = {glyph_class(layout)};")
        return lines
    except Exception as error:
        raise RuntimeError("class definitions failed") from error


def build_tag_lines(max_digits):
    """Return the TAG lookup (Type 8 reverse chaining, right-to-left)."""
    try:
        lines = ["lookup TAG {"]
        lines.append("    rsub equal' @DIGIT_LIKE by equal;")
        lines.append("    rsub @RAW_DIGIT equal' by eqT;")
        lines.append("    rsub @RAW_DIGIT' eqT by @BT_1;")
        for position in range(1, max_digits):
            lines.append(f"    rsub @RAW_DIGIT' @BT_{position} by @BT_{position + 1};")
        lines.append(f"    rsub @RAW_DIGIT' @BT_{max_digits} by @BO;")
        lines.append("    rsub @RAW_DIGIT asterisk' @ALL_BT by opT;")
        lines.append("    rsub @RAW_DIGIT' opT by @AT_1;")
        for position in range(1, max_digits):
            lines.append(f"    rsub @RAW_DIGIT' @AT_{position} by @AT_{position + 1};")
        lines.append(f"    rsub @RAW_DIGIT' @AT_{max_digits} by @AO;")
        lines.append("} TAG;")
        return lines
    except Exception as error:
        raise RuntimeError("tag lookup failed") from error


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
        lines.append("    sub @RAW_DIGIT opT' by asterisk;")
        lines.append("    sub opT' by opV;")
        lines.append(f"    sub opV @ALL_BT' by {first_b};")
        lines.append(f"    sub @B_VALID @ALL_BT' by {continued_b};")
        lines.append(f"    sub @ALL_BT' by {raw_per_tag};")
        lines.append("    sub @B_VALID eqT' by eqV;")
        lines.append("    sub eqT' by equal;")
        lines.append("} CONFIRM;")
        return lines
    except Exception as error:
        raise RuntimeError("confirm lookup failed") from error


def build_pad_lines(max_digits):
    """Return the PAD lookup: left-pad operands to max_digits and insert 2N result slots."""
    try:
        lines = ["lookup PAD {"]
        for position in range(1, max_digits + 1):
            pad_a = " ".join([PADDING_GLYPH_A] * (max_digits - position))
            pad_b = " ".join([PADDING_GLYPH_B] * (max_digits - position))
            for value in DIGIT_RANGE:
                lines.append(f"    sub aF{value}_{position} by {pad_a} aV{value};")
                lines.append(f"    sub bF{value}_{position} by {pad_b} bV{value};")
        slots = " ".join([SLOT_INITIAL] * (2 * max_digits))
        lines.append(f"    sub eqV by eqV {slots};")
        lines.append("} PAD;")
        return lines
    except Exception as error:
        raise RuntimeError("pad lookup failed") from error


def build_shared_nested_lines():
    """Return the nested lookups shared by every pass: SETP_p (slot -> F) and ADDC_c (accumulate)."""
    try:
        lines = []
        for product in PRODUCT_VALUES:
            lines.append(f"lookup SETP_{product} {{")
            for value in DIGIT_RANGE:
                for carry in range(MAX_PENDING_CARRY + 1):
                    lines.append(f"    sub P{value}_{carry} by F{value}_{carry}_{product};")
            lines.append(f"}} SETP_{product};")
        for right_carry in range(MAX_PENDING_CARRY + 1):
            lines.append(f"lookup ADDC_{right_carry} {{")
            for value in DIGIT_RANGE:
                for carry in range(MAX_PENDING_CARRY + 1):
                    total = value + right_carry
                    lines.append(f"    sub P{value}_{carry} by P{total % 10}_{total // 10};")
                    for product in PRODUCT_VALUES:
                        total = value + product + right_carry
                        lines.append(f"    sub F{value}_{carry}_{product} by P{total % 10}_{total // 10};")
            lines.append(f"}} ADDC_{right_carry};")
        return lines
    except Exception as error:
        raise RuntimeError("shared nested lookups failed") from error


def build_pass_lines(max_digits, digit_index):
    """Return BCAST_j, FETCH_j and MAC_j lookups for B digit ``digit_index`` (0 = rightmost)."""
    try:
        lines = []
        gap_wildcards = " ".join(["@B_REGION"] * (max_digits - digit_index - 1))
        lines.append(f"lookup BCAST_{digit_index} {{")
        for broadcast in DIGIT_RANGE:
            target = f"[bV{broadcast} {PADDING_GLYPH_B}]" if broadcast == 0 else f"bV{broadcast}"
            lines.append(f"    rsub @OP_ANY' {gap_wildcards} {target} by opb{broadcast};")
        sources = digit_family("aV") + [f"ab{value}_{other}" for value in DIGIT_RANGE for other in DIGIT_RANGE]
        for broadcast in DIGIT_RANGE:
            outputs = [f"ab{value}_{broadcast}" for value in DIGIT_RANGE]
            outputs += [f"ab{value}_{broadcast}" for value in DIGIT_RANGE for _ in DIGIT_RANGE]
            lines.append(f"    rsub {glyph_class(sources)}' @CARRIER_{broadcast} by {glyph_class(outputs)};")
        lines.append(f"}} BCAST_{digit_index};")
        wildcards = " ".join(["@LAYOUT"] * (3 * max_digits + 1 - digit_index))
        lines.append(f"lookup FETCH_{digit_index} {{")
        for product in PRODUCT_VALUES:
            lines.append(f"    sub @AB_PRODUCT_{product} {wildcards} @P_ALL' lookup SETP_{product};")
        lines.append(f"}} FETCH_{digit_index};")
        lines.append(f"lookup MAC_{digit_index} {{")
        for right_carry in range(MAX_PENDING_CARRY + 1):
            lines.append(f"    sub @SLOT_ANY' lookup ADDC_{right_carry} @SLOT_CARRY_{right_carry};")
        lines.append("    sub @SLOT_ANY' lookup ADDC_0;")
        lines.append(f"}} MAC_{digit_index};")
        return lines
    except Exception as error:
        raise RuntimeError("pass lookups failed") from error


def build_resolve_lines():
    """Return the RESOLVE (carry propagation) and ZEROS (blank leading zeros) lookups."""
    try:
        lines = ["lookup RESOLVE {"]
        for incoming in range(MAX_RESOLVE_CARRY, -1, -1):
            outputs = []
            for value in DIGIT_RANGE:
                for carry in range(MAX_PENDING_CARRY + 1):
                    total = value + incoming
                    outputs.append(f"R{total % 10}_{carry + total // 10}")
            if incoming == 0:
                lines.append(f"    rsub @P_ALL' by {glyph_class(outputs)};")
            else:
                lines.append(f"    rsub @P_ALL' @R_CARRY_{incoming} by {glyph_class(outputs)};")
        lines.append("} RESOLVE;")
        lines.append("lookup ZEROS {")
        lines.append(f"    sub [eqV {BLANK_GLYPH}] @R_ZERO' @R_ANY by {BLANK_GLYPH};")
        lines.append("} ZEROS;")
        return lines
    except Exception as error:
        raise RuntimeError("resolve lookups failed") from error


def build_feature_code(max_digits):
    """Generate the complete feature-file source for the N-by-N multiplier font."""
    try:
        lines = build_class_definitions(max_digits)
        lines += build_tag_lines(max_digits)
        lines += build_confirm_lines(max_digits)
        lines += build_pad_lines(max_digits)
        lines += build_shared_nested_lines()
        lookup_names = ["TAG", "CONFIRM", "PAD"]
        for digit_index in range(max_digits):
            lines += build_pass_lines(max_digits, digit_index)
            lookup_names += [f"BCAST_{digit_index}", f"FETCH_{digit_index}", f"MAC_{digit_index}"]
        lines += build_resolve_lines()
        lookup_names += ["RESOLVE", "ZEROS"]
        lines.append("feature calt {")
        for lookup_name in lookup_names:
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
        font_builder.setupNameTable({"familyName": f"MulNN{max_digits}", "styleName": "Regular"})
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
