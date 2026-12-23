"""Constants of the v3 "tiered rods" prototype for + and - (research/artifacts/v3/tiers).

The prototype re-uses glyphcalc/src (constants, glyph outlines, the font builder helpers) and
replaces only the generator modules (tiers_glyph_inventory.py, tiers_gsub_program.py are edited
copies of glyph_inventory.py and gsub_program.py; ``diff`` them against glyphcalc/src to see the
exact patch). Every string used in more than one module lives here.

Design: every + / - expression gets a short tier of W1 rods (PAD). Only an expression with an
operand longer than W1 digits marks its '=' (eqAL / eqSL, tier-1 overflow ovfA1 / ovfS1 on the
top rod) and EXPAND inserts the W2 - W1 missing rods; FETCH_B_L / FETCH_A_L then read columns
W1+1 .. W2+1 at the W2 distances.
"""

import os
import sys

PROTOTYPE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(PROTOTYPE_DIR))))
GLYPHCALC_SRC_DIR = os.path.join(REPO_DIR, "glyphcalc", "src")
GLYPHCALC_TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
for import_dir in (GLYPHCALC_SRC_DIR, GLYPHCALC_TESTS_DIR):
    if import_dir not in sys.path:
        sys.path.insert(0, import_dir)

import constants  # noqa: E402  (glyphcalc/src/constants.py)

BUILD_DIR = os.path.join(PROTOTYPE_DIR, "build")
BASELINE_DIR = os.path.join(BUILD_DIR, "baseline")
RESULTS_DIR = os.path.join(PROTOTYPE_DIR, "results")
SCRATCH_DIR = os.path.join(BUILD_DIR, "scratch")
FONT_BASENAME_TEMPLATE = "GlyphCalcTiers-W1_{tier1}-{style}"
BASELINE_FONT = os.path.join(BASELINE_DIR, "GlyphCalc-Regular.ttf")
BASELINE_DISPLAY = os.path.join(BASELINE_DIR, "GlyphCalc-Regular.display.json")
BASELINE_LABEL = "baseline"

# Widths: W1 = short tier (every + / - expression), W2 = long tier (only expressions with an
# operand longer than W1), N = x / / operand width (unchanged).
DEFAULT_TIER1_DIGITS = 20
SWEEP_TIER1_DIGITS = (10, 20, 40)
DEFAULT_TIER2_DIGITS = constants.DEFAULT_ADDSUB_DIGITS
DEFAULT_MAX_DIGITS = constants.DEFAULT_MAX_DIGITS

# ---------------------------------------------------------------------------
# New glyphs
# ---------------------------------------------------------------------------
# Top rod of the short tier after it read a digit: "this operand is longer than W1, expansion
# pending". FETCH_B (B long) or FETCH_A (A long) writes it; '=' to its left then becomes eqAL / eqSL.
GLYPH_OVERFLOW_TIER1 = {
    constants.OPERATOR_ADD: "ovfA1",
    constants.OPERATOR_SUB: "ovfS1",
}
# '=' of a + / - expression that needs the long tier (displays '=', like eqA / eqS).
GLYPH_EQ_LONG = {
    constants.OPERATOR_ADD: "eqAL",
    constants.OPERATOR_SUB: "eqSL",
}
# Top rod of the long tier (column W2+1): the overflow detector of the long tier.
GLYPH_STOP_LONG = {
    constants.OPERATOR_ADD: "stopAL",
    constants.OPERATOR_SUB: "stopSL",
}

# ---------------------------------------------------------------------------
# Lookups
# ---------------------------------------------------------------------------
LOOKUP_EXPAND = "EXPAND"
LOOKUP_FETCH_B_LONG = "FETCH_B_L"
LOOKUP_FETCH_A_LONG = "FETCH_A_L"
WILDCARD_SUFFIX_LONG = "_L"
TOP_LEVEL_LOOKUPS = (
    constants.LOOKUP_GLUE, constants.LOOKUP_TAG, constants.LOOKUP_CONFIRM, constants.LOOKUP_PAD,
    constants.LOOKUP_COPY_A, constants.LOOKUP_FETCH_B, constants.LOOKUP_FETCH_A,
    LOOKUP_EXPAND, LOOKUP_FETCH_B_LONG, LOOKUP_FETCH_A_LONG,
) + constants.MUL_GRID_LOOKUPS + (
    constants.LOOKUP_LOCAL, constants.LOOKUP_RIPPLE, constants.LOOKUP_REMAINDER, constants.LOOKUP_ZEROS,
    constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL, constants.LOOKUP_BEADS, constants.LOOKUP_CLOSURE,
)
FORWARD_LOOKUPS = constants.FORWARD_LOOKUPS + (LOOKUP_EXPAND,)

# ---------------------------------------------------------------------------
# Measurement
# ---------------------------------------------------------------------------
HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
HBOPS_BIN_DIR = os.path.join(os.path.dirname(REPO_DIR), "agent-ab14a85869d1b6179", "research", "artifacts",
                             "v2-mul", "hbops", "bin")
HBOPS_PREFIX = "hbops-"
ENV_UNLIMITED = "HBOPS_UNLIMITED"
ENV_REPEAT = "HBOPS_REPEAT"
# Per-character budget factor of each version (research/v2-multiply.md §4): 2.6.4 charges nested
# calls only (64 x length); 3.4-11: 1024 x length; 12-15.1: 4096 x length; 15.2: 65536 x length.
BUDGET_FACTORS = {"2.6.4": 64, "3.4.0": 1024, "8.0.0": 1024, "11.0.0": 1024, "14.2.1": 4096, "15.2.0": 65536}
SANITIZER_VERSIONS = ("2.6.4", "3.4.0", "8.0.0")
# Sanitizer-patched hbshape drivers (built once in the main checkout, glyphcalc/tests/hb_versions).
SANITIZER_BIN_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(REPO_DIR))), "glyphcalc", "tests",
                                 "hb_versions", "build", "bin")
CORETEXT_GROWTH_TARGET = 64
CORETEXT_GROWTH_CAP = 128
HB2_BUFFER_FACTOR = 32
CORETEXT_SOURCE = os.path.join(GLYPHCALC_TESTS_DIR, "coretext", "ctbatch.swift")
CORETEXT_BINARY = os.path.join(BUILD_DIR, "ctbatch")
CHAR_PLUS = "+"
CHAR_MINUS = "-"
CHAR_EQUAL = "="
PACKED_UNIT = "1+1= "
PACKED_COUNTS = (1, 10, 40, 47, 48, 50, 60, 71, 77, 100, 200, 400)
PACKED_VERSIONS = ("2.6.4", "3.4.0", "15.2.0")
TIMING_VERSIONS = ("14.2.1", "15.2.0")
GROWTH_VERSION = "15.2.0"
TIMING_REPEAT = 21
FIELD_SEPARATOR = "\t"
GLYPH_SEPARATOR = "|"
CLUSTER_SEPARATOR = "="
VERSION_LINE_PREFIX = "VERSION\t"
JSON_SUFFIX = ".json"
TTF_SUFFIX = ".ttf"
DISPLAY_SUFFIX = ".display.json"
STATS_SUFFIX = ".stats.json"
