"""Test 5: duplicate lookup indices in a feature, lookup application order, fontTools subtable sharing."""
import sys
import subprocess
sys.path.insert(0, "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics")
from fontTools.ttLib import TTFont
from hbtest import build_font, shape_cli, shape_py, glyph_string

FONT_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/hb-semantics/fonts"
GLYPHS = ["a", "b", "c", "d", "p"]
CMAP = {ord(name): name for name in ["a", "b", "c", "d", "p"]}
HEADER = "languagesystem DFLT dflt;\n"


def feature_lookup_indices(font_path):
    """Return {feature_tag: [lookup indices]} from the compiled GSUB.

    Args:
        font_path: font file path.

    Returns:
        dict of feature tag to list of lookup indices.
    """
    try:
        font = TTFont(font_path)
        return {record.FeatureTag: list(record.Feature.LookupListIndex)
                for record in font["GSUB"].table.FeatureList.FeatureRecord}
    except Exception as error:
        raise RuntimeError(f"could not read features: {error}") from error


def set_feature_lookups(font_path, output_path, lookup_indices):
    """Rewrite the (single) feature's lookup index list verbatim, bypassing feaLib.

    Args:
        font_path: source font.
        output_path: destination font.
        lookup_indices: list of lookup indices to store.
    """
    try:
        font = TTFont(font_path)
        feature = font["GSUB"].table.FeatureList.FeatureRecord[0].Feature
        feature.LookupListIndex = list(lookup_indices)
        feature.LookupCount = len(lookup_indices)
        font.save(output_path)
    except Exception as error:
        raise RuntimeError(f"could not rewrite feature: {error}") from error


# 5a: same lookup listed twice in one feature. STEP: a->b, b->c, c->d.
base_path = f"{FONT_DIR}/t5a_base.ttf"
build_font(GLYPHS, CMAP, HEADER + "lookup STEP { sub a by b; sub b by c; sub c by d; } STEP;\n"
           "feature rlig { lookup STEP; lookup STEP; } rlig;", base_path)
print("5a feaLib feature lookups for 'lookup STEP; lookup STEP;':", feature_lookup_indices(base_path))
for indices in ([0], [0, 0], [0, 0, 0]):
    path = f"{FONT_DIR}/t5a_dup_{len(indices)}.ttf"
    set_feature_lookups(base_path, path, indices)
    print(f"  feature lookups={indices}: 'a' -> 14.2.1 {glyph_string(shape_cli(path, 'a'))} | 15.0.0 {glyph_string(shape_py(path, 'a')[0])}")

# 5a2: same lookup in two different features (rlig + calt), same stage.
path = f"{FONT_DIR}/t5a2_two_features.ttf"
build_font(GLYPHS, CMAP, HEADER + "lookup STEP { sub a by b; sub b by c; sub c by d; } STEP;\n"
           "feature rlig { lookup STEP; } rlig;\nfeature calt { lookup STEP; } calt;", path)
print("5a2 same lookup in rlig and calt: 'a' ->", glyph_string(shape_cli(path, "a")))
# Two identical copies (distinct lookup indices)
path = f"{FONT_DIR}/t5a3_two_copies.ttf"
build_font(GLYPHS, CMAP, HEADER + "lookup STEP1 { sub a by b; sub b by c; sub c by d; } STEP1;\n"
           "lookup STEP2 { sub a by b; sub b by c; sub c by d; } STEP2;\n"
           "feature rlig { lookup STEP1; lookup STEP2; } rlig;", path)
font = TTFont(path)
print("5a3 two identical lookups, distinct indices: 'a' ->", glyph_string(shape_cli(path, "a")),
      "| lookups:", len(font["GSUB"].table.LookupList.Lookup))

# 5b: order. Lookup TO_C (b->c) has index 0, TO_B (a->b) index 1. Feature lists TO_B then TO_C.
path = f"{FONT_DIR}/t5b_order.ttf"
build_font(GLYPHS, CMAP, HEADER + "lookup TO_C { sub b by c; } TO_C;\nlookup TO_B { sub a by b; } TO_B;\n"
           "feature rlig { lookup TO_B; lookup TO_C; } rlig;", path)
print("5b feature order [TO_B, TO_C], LookupList order [TO_C=0, TO_B=1]:", feature_lookup_indices(path),
      "'a' ->", glyph_string(shape_cli(path, "a")))
# 5b2: across features rlig (TO_B, index 1) and calt (TO_C, index 0)
path = f"{FONT_DIR}/t5b2_order_features.ttf"
build_font(GLYPHS, CMAP, HEADER + "lookup TO_C { sub b by c; } TO_C;\nlookup TO_B { sub a by b; } TO_B;\n"
           "feature ccmp { lookup TO_B; } ccmp;\nfeature calt { lookup TO_C; } calt;", path)
print("5b2 ccmp=[TO_B idx1], calt=[TO_C idx0]: 'a' ->", glyph_string(shape_cli(path, "a")))
