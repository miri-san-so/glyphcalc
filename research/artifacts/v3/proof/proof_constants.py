"""Constants of the v3 formal-verification prototype (docs/versions/v3.md §2.4, research/v3-proof.md).

The prototype proves, by symbolic simulation over multi-valued decision diagrams (MDDs), that the
compiled GSUB program of a GlyphCalc font computes exactly the oracle's result for EVERY input of a
slice of the + / - language up to an operand width. It re-uses glyphcalc/src (build_font, constants)
and glyphcalc/tests/testlib.py (the oracle, the uharfbuzz shaper) unchanged.
"""

import os
import sys

PROOF_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(PROOF_DIR))))
GLYPHCALC_SRC_DIR = os.path.join(REPO_DIR, "glyphcalc", "src")
GLYPHCALC_TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
for import_dir in (GLYPHCALC_SRC_DIR, GLYPHCALC_TESTS_DIR):
    if import_dir not in sys.path:
        sys.path.insert(0, import_dir)

import constants  # noqa: E402  (glyphcalc/src/constants.py)

BUILD_DIR = os.path.join(PROOF_DIR, "build")
RESULTS_DIR = os.path.join(PROOF_DIR, "results")
SHIPPED_TTF_PATH = constants.TTF_PATH
SHIPPED_DISPLAY_PATH = constants.DISPLAY_MAP_PATH
# Builds are kept per generator version (build/v2.0/W3, build/v2.1/W3), so a font built by an older
# glyphcalc/src is never mistaken for the current one.
# v3.0 with `=?` (D57, the generator's default since the v3-rc merge of item 2.8) is tagged v3.0-qmark, so the
# results of the tiered v3.0 font without the mark (d1e5bff) stay as they were and no build is reused.
GENERATOR_TAG = (f"v{constants.FONT_VERSION_NUMBER}" + ("-qmark" if constants.DEFAULT_QMARK_STYLE else "")
                 + (f"-div{constants.DEFAULT_DIV_DIGITS}" if constants.DEFAULT_DIV_DIGITS else ""))
SMALL_FONT_DIR_TEMPLATE = os.path.join(BUILD_DIR, GENERATOR_TAG, "W{width}")
SHIPPED_LABEL = f"shipped-{GENERATOR_TAG}"
SMALL_LABEL_TEMPLATE = "W{width}-" + GENERATOR_TAG
# Tiered small frames (W1 < W, both tiers reachable): build/v3.0/W3t1, label W3t1-v3.0.
TIERED_DIR_TEMPLATE = os.path.join(BUILD_DIR, GENERATOR_TAG, "W{width}t{tier1}")
TIERED_LABEL_TEMPLATE = "W{width}t{tier1}-" + GENERATOR_TAG
VARIANT_SINGLE_TEMPLATE = "W{width}"       # build_font variant_name of a single-frame small build
VARIANT_TIERED_TEMPLATE = "W{width}T{tier1}"  # ... and of a tiered small build
SMALL_FONT_STYLE = constants.STYLE_REGULAR
SOURCE_DATE_EPOCH = "1798000000"
SOURCE_DATE_EPOCH_VARIABLE = "SOURCE_DATE_EPOCH"

# The digit alphabet of every MDD variable.
RADIX = constants.RADIX
DIGIT_CHARS = "0123456789"

# MDD terminal node ids.
NODE_FALSE = 0
NODE_TRUE = 1
OPERATION_AND = "and"
OPERATION_OR = "or"

# OpenType lookup types and GDEF glyph classes (OpenType spec; HarfBuzz hb-ot-layout-common.hh).
LOOKUP_SINGLE = 1
LOOKUP_MULTIPLE = 2
LOOKUP_ALTERNATE = 3
LOOKUP_LIGATURE = 4
LOOKUP_CONTEXT = 5
LOOKUP_CHAIN_CONTEXT = 6
LOOKUP_EXTENSION = 7
LOOKUP_REVERSE_CHAIN = 8
SUPPORTED_LOOKUP_TYPES = (LOOKUP_SINGLE, LOOKUP_MULTIPLE, LOOKUP_ALTERNATE, LOOKUP_CHAIN_CONTEXT,
                          LOOKUP_REVERSE_CHAIN)
GDEF_CLASS_BASE = 1
GDEF_CLASS_LIGATURE = 2
GDEF_CLASS_MARK = 3
GDEF_CLASS_COMPONENT = 4
# HarfBuzz glyph_props bits: BASE_GLYPH 0x02, LIGATURE 0x04, MARK 0x08 (the same bits as the
# LookupFlag Ignore* flags, so `props & flags & IGNORE_FLAGS` is HarfBuzz's check_glyph_property).
GLYPH_PROPS_OF_CLASS = {GDEF_CLASS_BASE: 0x02, GDEF_CLASS_LIGATURE: 0x04, GDEF_CLASS_MARK: 0x08,
                        GDEF_CLASS_COMPONENT: 0x00}
LOOKUP_KIND_UNREACHABLE = "unreachable"  # a lookup no rlig lookup can reach: loaded as a stub that raises
LOOKUP_FLAG_IGNORE_FLAGS = 0x000E
LOOKUP_FLAG_USE_MARK_FILTERING_SET = 0x0010
LOOKUP_FLAG_MARK_ATTACHMENT_TYPE = 0xFF00
LOOKUP_FLAG_MARK_ATTACHMENT_SHIFT = 8
GLYPH_PROPS_MARK = 0x08

FEATURE_RLIG = "rlig"
# (rule-set attribute, rule attribute) of the context formats whose rules carry SubstLookupRecords.
RULE_SET_ATTRIBUTES = (("ChainSubClassSet", "ChainSubClassRule"), ("ChainSubRuleSet", "ChainSubRule"),
                       ("SubClassSet", "SubClassRule"), ("SubRuleSet", "SubRule"))
SCRIPT_DEFAULT = "DFLT"

# The slice of the language that is proven (research/v3-proof.md §2).
OPERATOR_CHARS = (constants.CHAR_PLUS, constants.CHAR_HYPHEN, constants.CHAR_MINUS)
NEGATIVE_SIGN_CHAR = constants.CHAR_HYPHEN
EQUAL_CHAR = constants.CHAR_EQUAL

# Report keys and messages used by more than one script.
KEY_FONT = "font"
KEY_TOP_LEVEL_LOOKUPS = "top_level_lookups"
KEY_TIER1_DIGITS = "tier1_digits"
KEY_WIDTH = "width"
KEY_SHAPES = "shapes"
KEY_SECONDS = "seconds"
KEY_PEAK_RSS_MB = "peak_rss_mb"
KEY_VERDICT = "verdict"
KEY_INPUTS = "inputs"
KEY_PATHS = "paths"
KEY_MDD_NODES = "mdd_nodes"
KEY_MISMATCHES = "mismatches"
KEY_BROKEN_CELLS = "broken_cell_partitions"
VERDICT_PROVEN = "PROVEN"
VERDICT_REFUTED = "REFUTED"
VERDICT_AGREE = "AGREE"
VERDICT_DISAGREE = "DISAGREE"

# Tier-overflow check (check_expand.py): the glyph FETCH writes when an operand's integer part exceeds W1.
GLYPH_TIER_OVERFLOW = "ovf1"
KEY_EXPAND_LENGTH_CHANGES = "expand_length_changes"
KEY_OVF1_REACHABLE_SHAPES = "shapes_with_ovf1"
