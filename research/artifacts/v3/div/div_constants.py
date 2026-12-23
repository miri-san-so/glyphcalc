"""Constants of the v3 multi-digit division prototype (research/v3-research.md, item 1).

A / B with A <= N digits and B <= K digits, computed by a grid of Type 8 passes: one phase block
of five rows per digit of A (non-restoring trial rows 8B, 4B, 2B, B and one correction row), laid
out so that the first phase is the rightmost block and every read is a constant distance.

The prototype re-uses glyphcalc/src (constants, outlines, build helpers) and replaces only the
generator modules: div_glyph_inventory.py and div_gsub_program.py are edited copies of
glyph_inventory.py and gsub_program.py (``diff`` them against glyphcalc/src to see the patch).
"""

import os
import sys

PROTOTYPE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(PROTOTYPE_DIR))))
GLYPHCALC_SRC_DIR = os.path.join(REPO_DIR, "glyphcalc", "src")
GLYPHCALC_TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
if GLYPHCALC_SRC_DIR not in sys.path:
    sys.path.insert(0, GLYPHCALC_SRC_DIR)

import constants  # noqa: E402  (glyphcalc/src/constants.py)

BUILD_DIR = os.path.join(PROTOTYPE_DIR, "build")
RESULTS_DIR = os.path.join(PROTOTYPE_DIR, "results")
FONT_BASENAME_TEMPLATE = "GlyphCalcDiv-K{divisor_digits}-{style}"
HBOPS_BIN_DIR = os.path.join(os.path.dirname(REPO_DIR), "agent-ab14a85869d1b6179", "research", "artifacts",
                             "v2-mul", "hbops", "bin")
HBOPS_PREFIX = "hbops-"
SANITIZER_BIN_DIR = "/Users/miri/Desktop/apps/font-calculator/glyphcalc/tests/hb_versions/build/bin"
HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")

DEFAULT_DIV_DIGITS = 8
SWEEP_DIV_DIGITS = (2, 4, 8)

# Trial rows of one phase: weights of the non-restoring rows, then the correction row.
TRIAL_WEIGHTS = (8, 4, 2, 1)
ROW_TRIAL_KINDS = ("1", "2", "3", "4")
ROW_CORRECTION = "5"
ROW_FINAL = "F"              # the correction row of the last phase (block 1): its cells are base glyphs
ROW_KINDS = ROW_TRIAL_KINDS + (ROW_CORRECTION, ROW_FINAL)
ROW_WEIGHT = {"1": 8, "2": 4, "3": 2, "4": 1, ROW_CORRECTION: 1, ROW_FINAL: 1}
HEAD_KINDS = ("1", "2", "3", "4")

# Operation of a row, carried along the row with the signed carry.
OP_SUB = "S"
OP_ADD = "A"
OP_IDLE = "I"
CARRY_RANGE = range(-8, 9)

# Glyph name prefixes.
PREFIX_B_TAG = "dT"             # dT{v}_{p}: B digit of / with its position from the right (1..K)
PREFIX_B_FIRST = "dF"           # dF{v}_{p}: first (leftmost) B digit, nonzero
PREFIX_B_FIRST_ZERO = "dFz_"    # dFz_{p}: first B digit, zero
PREFIX_B_CONFIRMED = "dV"       # dV{v}: confirmed B digit (GDEF ligature)
GLYPH_B_ZERO_SO_FAR = "dVz"     # confirmed B digit 0 with only zeros to its left
GLYPH_B_PAD = "dpad"            # B padding (counts as 0, GDEF ligature)
PREFIX_SLOT = "dslot"           # dslot{t}: slot t after the operator (reads A position t)
PREFIX_COPIED = "dcp"           # dcp{v}: slot that read digit v; dcp1_{v}: the same for t = 1
PREFIX_COPIED_LAST = "dcpL"
GLYPH_NULL = "dnull"            # slot that read A's padding: no phase (GDEF mark)
PREFIX_BLANK = "vb"             # vb{row}: blank cell; vbt{row}: blank top cell (b = 0)
PREFIX_BLANK_TOP = "vbt"
PREFIX_FILLED = "vf"            # vf{row}_{b}
PREFIX_DIVIDEND = "dvd"         # dvd{a}: the phase's dividend digit
PREFIX_OUT = "vo"               # vo{d}_{op}{carry}: cell after CASCADE
PREFIX_FINAL_OUT = "vF"         # vF{d}_{op}{carry}: final-row cell after CASCADE (base)
PREFIX_HEAD_BLANK = "hb"        # hb{r}: blank row head
PREFIX_HEAD = "hd"              # hd{r}_{partial}_{sign}
GLYPH_EQ_DIV = "eqD1"           # '=' of a division by a nonzero B
GLYPH_EQ_DIV_ZERO = "eqD0"      # '=' of a division by zero
PREFIX_QUOTIENT_ROD = "qrod"    # qrod{p}: quotient rod of position p
PREFIX_QUOTIENT_DIGIT = "qr"    # qr{v}
GLYPH_REMAINDER_TOP = "rTop"    # placeholder that becomes 'r' or a blank
GLYPH_REMAINDER_ROD = "rrod"
PREFIX_REMAINDER_DIGIT = "rr"   # rr{v}{flag}: flag n = a nonzero digit at or right of this rod
FLAG_NONZERO = "n"
FLAG_ZERO = "z"
HIDDEN_NULL = "hNull"           # empty result glyph (leading zero of the remainder)
VISIBLE_NULL = "resNull"
SEALED_NULL = "hsNull"

# Lookups.
LOOKUP_DIV_EXPAND = "DIV_EXPAND"
LOOKUP_DIV_FILL_B = "DIV_FILL_B"
LOOKUP_DIV_CASCADE = "DIV_CASCADE"
LOOKUP_DIV_QREAD = "DIV_QREAD"
LOOKUP_DIV_RREAD = "DIV_RREAD"
DIV_GRID_LOOKUPS = (LOOKUP_DIV_EXPAND, LOOKUP_DIV_FILL_B, LOOKUP_DIV_CASCADE, LOOKUP_DIV_QREAD, LOOKUP_DIV_RREAD)
TOP_LEVEL_LOOKUPS = (
    constants.LOOKUP_GLUE, constants.LOOKUP_TAG, constants.LOOKUP_CONFIRM, constants.LOOKUP_PAD,
    constants.LOOKUP_COPY_A, constants.LOOKUP_FETCH_B, constants.LOOKUP_FETCH_A,
) + constants.MUL_GRID_LOOKUPS + DIV_GRID_LOOKUPS + (
    constants.LOOKUP_LOCAL, constants.LOOKUP_RIPPLE, constants.LOOKUP_ZEROS, constants.LOOKUP_SEAL,
    constants.LOOKUP_REVEAL, constants.LOOKUP_BEADS, constants.LOOKUP_CLOSURE,
)
LOOKUP_FLAG_IGNORE_MARKS = "IgnoreMarks"
