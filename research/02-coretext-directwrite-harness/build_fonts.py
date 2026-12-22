"""Build tiny single-semantic OpenType test fonts for comparing shaping engines.

Each font isolates one GSUB semantic (reverse chaining ripple, forward backtrack
ripple, ignore rules, multiple substitution size, lookup ordering, inline class
substitution, default features, script/language systems, AAT morx precedence).

Every glyph gets a unique advance width so that a browser can identify the
shaping result purely by measuring the rendered width of a span.
"""

import os
import sys

from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen

OUTPUT_DIRECTORY = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts")
UNITS_PER_EM = 1000
LETTERS = "abcdefghijklmnopqrstuvwxyz"
DIGIT_NAMES = ["zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine"]
EXTRA_MAPPED = {"plus": 0x2B, "equal": 0x3D, "space": 0x20}
STATE_GLYPH_COUNT = 700


def build_glyph_order():
    """Return the shared glyph order used by every test font.

    Returns:
        list[str]: glyph names; letters, digits and punctuation are cmapped,
        the ``s0..sN`` state glyphs are unmapped (reachable only via GSUB).
    """
    try:
        glyph_order = [".notdef"] + list(LETTERS) + DIGIT_NAMES + list(EXTRA_MAPPED)
        glyph_order += [f"s{state_index}" for state_index in range(1, STATE_GLYPH_COUNT + 1)]
        glyph_order += ["morxonly"]
        return glyph_order
    except Exception as error:
        raise RuntimeError(f"glyph order construction failed: {error}") from error


def build_cmap():
    """Return the Unicode -> glyph name mapping shared by every test font.

    Returns:
        dict[int, str]: character map.
    """
    try:
        character_map = {ord(letter): letter for letter in LETTERS}
        for digit_value, digit_name in enumerate(DIGIT_NAMES):
            character_map[0x30 + digit_value] = digit_name
        for glyph_name, code_point in EXTRA_MAPPED.items():
            character_map[code_point] = glyph_name
        character_map[0x00A0] = "space"  # no-break space shares the space glyph
        character_map[0x2009] = "space"  # thin space shares the space glyph
        return character_map
    except Exception as error:
        raise RuntimeError(f"cmap construction failed: {error}") from error


def draw_box_glyph(advance_width):
    """Draw a simple rectangle glyph sized to its advance width.

    Args:
        advance_width (int): advance of the glyph in font units.

    Returns:
        fontTools.ttLib.tables._g_l_y_f.Glyph: compiled TrueType glyph.
    """
    try:
        pen = TTGlyphPen(None)
        inset = 10
        pen.moveTo((inset, 0))
        pen.lineTo((inset, 700))
        pen.lineTo((max(inset + 1, advance_width - inset), 700))
        pen.lineTo((max(inset + 1, advance_width - inset), 0))
        pen.closePath()
        return pen.glyph()
    except Exception as error:
        raise RuntimeError(f"glyph drawing failed: {error}") from error


def advance_for_index(glyph_index):
    """Return a unique advance width for a glyph index.

    Args:
        glyph_index (int): position in the glyph order.

    Returns:
        int: advance width (unique per glyph, so widths identify glyphs).
    """
    try:
        return 100 + glyph_index
    except Exception as error:
        raise RuntimeError(f"advance computation failed: {error}") from error


def build_font(family_name, feature_text, extra_table_builder=None):
    """Compile one test font from feature-file source and save it.

    Args:
        family_name (str): unique family name (avoids CoreText cache clashes).
        feature_text (str): OpenType feature file (.fea) source.
        extra_table_builder (callable | None): optional hook receiving the
            TTFont to add extra tables (e.g. AAT morx).

    Returns:
        str: path of the written .ttf file.
    """
    try:
        glyph_order = build_glyph_order()
        font_builder = FontBuilder(UNITS_PER_EM, isTTF=True)
        font_builder.setupGlyphOrder(glyph_order)
        font_builder.setupCharacterMap(build_cmap())
        glyphs = {}
        metrics = {}
        for glyph_index, glyph_name in enumerate(glyph_order):
            advance_width = advance_for_index(glyph_index)
            glyphs[glyph_name] = draw_box_glyph(advance_width)
            metrics[glyph_name] = (advance_width, 10)
        font_builder.setupGlyf(glyphs)
        font_builder.setupHorizontalMetrics(metrics)
        font_builder.setupHorizontalHeader(ascent=800, descent=-200)
        font_builder.setupNameTable({"familyName": family_name, "styleName": "Regular"})
        font_builder.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800, usWinDescent=200)
        font_builder.setupPost(keepGlyphNames=True)
        font = font_builder.font
        if feature_text:
            addOpenTypeFeaturesFromString(font, feature_text)
        if extra_table_builder is not None:
            extra_table_builder(font)
        os.makedirs(OUTPUT_DIRECTORY, exist_ok=True)
        output_path = os.path.join(OUTPUT_DIRECTORY, f"{family_name}.ttf")
        font.save(output_path)
        return output_path
    except Exception as error:
        raise RuntimeError(f"building {family_name} failed: {error}") from error


LANGSYS = "languagesystem DFLT dflt;\nlanguagesystem latn dflt;\n"

# (a) Type 8: lookahead must see glyphs already substituted in this pass.
FEA_RSUB = LANGSYS + """
lookup RIPPLE_RTL {
    reversesub a' [b c] by c;
} RIPPLE_RTL;
feature calt { lookup RIPPLE_RTL; } calt;
"""

# (b) Type 6 forward: backtrack must see glyphs already substituted in this pass.
FEA_CHAIN_FORWARD = LANGSYS + """
lookup TO_C { sub a by c; } TO_C;
lookup RIPPLE_LTR {
    sub [b c] a' lookup TO_C;
} RIPPLE_LTR;
feature calt { lookup RIPPLE_LTR; } calt;
"""

# (c) ignore rules: a matched rule without actions must stop later rules/subtables.
FEA_IGNORE = LANGSYS + """
lookup IGNORE_SAME_SUBTABLE {
    ignore sub z a';
    sub a' by c;
} IGNORE_SAME_SUBTABLE;
lookup IGNORE_SEPARATE_SUBTABLE {
    ignore sub y e';
    subtable;
    sub e' by f;
} IGNORE_SEPARATE_SUBTABLE;
feature calt { lookup IGNORE_SAME_SUBTABLE; lookup IGNORE_SEPARATE_SUBTABLE; } calt;
"""


def multiple_substitution_fea():
    """Return fea source for Type 2 expansions of 21, 101, 255, 256 and 1000 glyphs.

    Returns:
        str: feature file source.
    """
    try:
        expansion_sizes = {"e": 21, "g": 101, "h": 255, "i": 256, "j": 1000}
        rules = "\n".join(
            f"    sub {source_glyph} by {' '.join(['f'] * expansion_size)};"
            for source_glyph, expansion_size in expansion_sizes.items()
        )
        return LANGSYS + f"""
lookup EXPAND {{
{rules}
}} EXPAND;
lookup EXPAND_IN_CONTEXT_INNER {{ sub k by k m m m; }} EXPAND_IN_CONTEXT_INNER;
lookup EXPAND_IN_CONTEXT {{ sub x k' lookup EXPAND_IN_CONTEXT_INNER; }} EXPAND_IN_CONTEXT;
lookup AFTER_EXPAND {{ sub b f' by c; sub c f' by c; }} AFTER_EXPAND;
feature calt {{ lookup EXPAND; lookup EXPAND_IN_CONTEXT; }} calt;
feature calt {{ lookup AFTER_EXPAND; }} calt;
"""
    except Exception as error:
        raise RuntimeError(f"multiple substitution fea failed: {error}") from error


def lookup_order_fea(lookup_count):
    """Return fea source with ``lookup_count`` chained single-substitution lookups.

    Lookup k maps s(k-1) -> s(k) (with s0 = 'a'); only strict LookupList-order
    execution turns 'a' into s<lookup_count> in one shaping call.  Also adds
    lookups that distinguish LookupList order from feature-reference order and
    from per-feature order (calt vs liga).

    Args:
        lookup_count (int): number of chained lookups.

    Returns:
        str: feature file source.
    """
    try:
        lookup_blocks = []
        for lookup_index in range(1, lookup_count + 1):
            source_glyph = "a" if lookup_index == 1 else f"s{lookup_index - 1}"
            lookup_blocks.append(f"lookup STEP{lookup_index} {{ sub {source_glyph} by s{lookup_index}; }} STEP{lookup_index};")
        references = " ".join(f"lookup STEP{lookup_index};" for lookup_index in range(1, lookup_count + 1))
        return LANGSYS + "\n".join(lookup_blocks) + f"""
# LookupList order vs feature-reference order: X (q->r) is defined before Y (p->q).
lookup ORDER_X {{ sub q by r; }} ORDER_X;
lookup ORDER_Y {{ sub p by q; }} ORDER_Y;
# Cross-feature: pair1 calt has lower index, pair2 liga has lower index.
lookup PAIR1_CALT {{ sub d by e; }} PAIR1_CALT;
lookup PAIR1_LIGA {{ sub b by d; }} PAIR1_LIGA;
lookup PAIR2_LIGA {{ sub u by v; }} PAIR2_LIGA;
lookup PAIR2_CALT {{ sub t by u; }} PAIR2_CALT;
feature calt {{ {references} lookup ORDER_Y; lookup ORDER_X; lookup PAIR1_CALT; lookup PAIR2_CALT; }} calt;
feature liga {{ lookup PAIR1_LIGA; lookup PAIR2_LIGA; }} liga;
"""
    except Exception as error:
        raise RuntimeError(f"lookup order fea failed: {error}") from error


# (f) inline class -> class substitution inside a chain rule.
FEA_INLINE_CLASS = LANGSYS + """
lookup INLINE_CLASS {
    sub [x y] [a e]' [z w] by [c f];
} INLINE_CLASS;
feature calt { lookup INLINE_CLASS; } calt;
"""

# Default-feature probe: each feature maps a different letter to s<k>.
FEATURE_PROBES = [
    ("calt", "a"), ("rlig", "b"), ("ccmp", "d"), ("liga", "e"), ("clig", "f"),
    ("rclt", "g"), ("dlig", "h"), ("locl", "i"), ("salt", "k"), ("ss01", "l"),
    ("rvrn", "m"), ("kern", "n"), ("init", "o"), ("isol", "p"), ("frac", "q"),
    ("pnum", "r"), ("tnum", "t"), ("onum", "u"), ("zero", "v"), ("swsh", "w"),
]


def feature_probe_fea():
    """Return fea source where every probed feature substitutes a distinct letter.

    Returns:
        str: feature file source.
    """
    try:
        blocks = []
        for probe_index, (feature_tag, letter) in enumerate(FEATURE_PROBES, start=1):
            blocks.append(f"lookup PROBE_{feature_tag} {{ sub {letter} by s{probe_index}; }} PROBE_{feature_tag};")
            blocks.append(f"feature {feature_tag} {{ lookup PROBE_{feature_tag}; }} {feature_tag};")
        return LANGSYS + "\n".join(blocks) + "\n"
    except Exception as error:
        raise RuntimeError(f"feature probe fea failed: {error}") from error


def script_probe_fea(language_systems):
    """Return fea source registering a calt lookup under the given language systems only.

    Args:
        language_systems (list[tuple[str, str]]): (script, language) tags.

    Returns:
        str: feature file source.
    """
    try:
        header = "".join(f"languagesystem {script_tag} {language_tag};\n" for script_tag, language_tag in language_systems)
        return header + """
lookup SCRIPT_PROBE { sub [a one plus] by [s1 s2 s3]; } SCRIPT_PROBE;
feature calt { lookup SCRIPT_PROBE; } calt;
"""
    except Exception as error:
        raise RuntimeError(f"script probe fea failed: {error}") from error


def add_noncontextual_morx(font):
    """Add an AAT 'morx' table with one noncontextual subtable mapping a -> morxonly.

    Args:
        font (fontTools.ttLib.TTFont): font to modify in place.

    Returns:
        None
    """
    try:
        from fontTools.ttLib import newTable
        from fontTools.ttLib.tables import otTables

        morx_table = newTable("morx")
        morx_table.table = otTables.morx()
        morx_table.table.Version = 2
        morx_table.table.Reserved = 0
        chain = otTables.MorxChain()
        chain.DefaultFlags = 0x00000001
        chain.MorphFeature = []
        feature = otTables.MorphFeature()
        feature.FeatureType = 0
        feature.FeatureSetting = 1
        feature.EnableFlags = 0x00000001
        feature.DisableFlags = 0xFFFFFFFF
        chain.MorphFeature.append(feature)
        chain.MorphFeatureCount = 1
        subtable = otTables.MorxSubtable()
        subtable.StructLength = 0
        subtable.TextDirection = "Horizontal"
        subtable.ProcessingOrder = "LayoutOrder"
        subtable.MorphType = 4
        subtable.Reserved = 0
        subtable.SubFeatureFlags = 0x00000001
        noncontextual = otTables.NoncontextualMorph()
        noncontextual.Substitution = {"a": "morxonly"}
        subtable.SubStruct = noncontextual
        chain.MorphSubtable = [subtable]
        chain.MorphSubtableCount = 1
        morx_table.table.MorphChain = [chain]
        morx_table.table.MorphChainCount = 1
        font["morx"] = morx_table
    except Exception as error:
        raise RuntimeError(f"morx construction failed: {error}") from error


FEA_MORX_PRECEDENCE = LANGSYS + """
lookup GSUB_A { sub a by c; } GSUB_A;
feature calt { lookup GSUB_A; } calt;
"""

FEA_MORX_PLUS_OTHER = LANGSYS + """
lookup GSUB_B { sub b by c; } GSUB_B;
feature calt { lookup GSUB_B; } calt;
"""

# Extension (Type 7) wrapped variants of the ripple lookups: large fonts overflow
# 16-bit offsets and need extension lookups, so the engine must support them.
FEA_EXTENSION = LANGSYS + """
lookup RIPPLE_RTL_EXT {
    reversesub a' [b c] by c;
} RIPPLE_RTL_EXT;
lookup TO_D_EXT { sub e by d; } TO_D_EXT;
lookup RIPPLE_LTR_EXT {
    sub [x d] e' lookup TO_D_EXT;
} RIPPLE_LTR_EXT;
feature calt { lookup RIPPLE_RTL_EXT; lookup RIPPLE_LTR_EXT; } calt;
"""


def wrap_lookups_in_extension(font):
    """Rewrite every GSUB lookup as LookupType 7 (Extension) wrapping its subtables.

    feaLib ignores ``useExtension`` unless offsets overflow, so this forces it.

    Args:
        font (fontTools.ttLib.TTFont): font to modify in place.

    Returns:
        None
    """
    try:
        from fontTools.ttLib.tables import otTables

        for lookup in font["GSUB"].table.LookupList.Lookup:
            wrapped_subtables = []
            for original_subtable in lookup.SubTable:
                extension_subtable = otTables.ExtensionSubst()
                extension_subtable.Format = 1
                extension_subtable.ExtensionLookupType = lookup.LookupType
                extension_subtable.ExtSubTable = original_subtable
                wrapped_subtables.append(extension_subtable)
            lookup.LookupType = 7
            lookup.SubTable = wrapped_subtables
    except Exception as error:
        raise RuntimeError(f"extension wrapping failed: {error}") from error


def many_rules_fea(rule_count):
    """Return fea source with one chain lookup holding ``rule_count`` rules.

    Only the rule with backtrack s(rule_count - 1) fires, so the engine must
    scan deep into a large rule set.

    Args:
        rule_count (int): number of chain rules in the lookup.

    Returns:
        str: feature file source.
    """
    try:
        target_state = rule_count - 1
        rules = "\n".join(
            f"    sub s{state_index} b' by {'c' if state_index == target_state else 'd'};"
            for state_index in range(1, rule_count + 1)
        )
        return LANGSYS + f"""
lookup PRE {{ sub a by s{target_state}; }} PRE;
lookup MANY_RULES {{
{rules}
}} MANY_RULES;
feature calt {{ lookup PRE; lookup MANY_RULES; }} calt;
"""
    except Exception as error:
        raise RuntimeError(f"many rules fea failed: {error}") from error



def main():
    """Build every test font into the fonts/ directory and print their paths.

    Returns:
        None
    """
    try:
        built_paths = [
            build_font("TRsub", FEA_RSUB),
            build_font("TChainFwd", FEA_CHAIN_FORWARD),
            build_font("TIgnore", FEA_IGNORE),
            build_font("TMulti", multiple_substitution_fea()),
            build_font("TOrder120", lookup_order_fea(120)),
            build_font("TOrder650", lookup_order_fea(650)),
            build_font("TInline", FEA_INLINE_CLASS),
            build_font("TFeatures", feature_probe_fea()),
            build_font("TScriptDflt", script_probe_fea([("DFLT", "dflt")])),
            build_font("TScriptLatn", script_probe_fea([("latn", "dflt")])),
            build_font("TScriptBoth", script_probe_fea([("DFLT", "dflt"), ("latn", "dflt")])),
            build_font("TMorxPrec", FEA_MORX_PRECEDENCE, add_noncontextual_morx),
            build_font("TMorxOnly", "", add_noncontextual_morx),
            build_font("TMorxPlusOther", FEA_MORX_PLUS_OTHER, add_noncontextual_morx),
            build_font("TExtension", FEA_EXTENSION, wrap_lookups_in_extension),
            build_font("TManyRules", many_rules_fea(600)),
        ]
        for built_path in built_paths:
            print(built_path)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
