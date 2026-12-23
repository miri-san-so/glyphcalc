"""Constants of the v2 multi-digit multiplication prototype (research/v2-multiply.md).

The prototype re-uses glyphcalc/src (constants, glyph outlines, the font builder helpers) and
replaces only the generator modules (mul_glyph_inventory.py, mul_gsub_program.py are edited
copies of glyph_inventory.py and gsub_program.py; ``diff`` them against glyphcalc/src to see the
exact integration patch). Every string used in more than one module lives here.
"""

import os
import sys

PROTOTYPE_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(PROTOTYPE_DIR)))
GLYPHCALC_SRC_DIR = os.path.join(REPO_DIR, "glyphcalc", "src")
GLYPHCALC_TESTS_DIR = os.path.join(REPO_DIR, "glyphcalc", "tests")
if GLYPHCALC_SRC_DIR not in sys.path:
    sys.path.insert(0, GLYPHCALC_SRC_DIR)

import constants  # noqa: E402  (glyphcalc/src/constants.py)

BUILD_DIR = os.path.join(PROTOTYPE_DIR, "build")
RESULTS_DIR = os.path.join(PROTOTYPE_DIR, "results")
HBOPS_BIN_DIR = os.path.join(PROTOTYPE_DIR, "hbops", "bin")
CORETEXT_SOURCE = os.path.join(GLYPHCALC_TESTS_DIR, "coretext", "ctbatch.swift")
CORETEXT_BINARY = os.path.join(BUILD_DIR, "ctbatch")
FONT_BASENAME_TEMPLATE = "GlyphCalcMul-N{width}-{style}"

# Grid widths measured in the report (digits of A and of B).
SWEEP_WIDTHS = (2, 4, 8, 12, 16)
DEFAULT_MUL_DIGITS = 16

# ---------------------------------------------------------------------------
# Glyph families of the soroban grid (see mul_glyph_inventory.py for the full scheme)
# ---------------------------------------------------------------------------
# Row kinds. A row is inserted after every confirmed B digit of a multiplication:
#   L  row 0 (multiplier digit b_0, next to '='), when B has 2 or more digits
#   M  a middle row (b_1 .. b_{q-2})
#   T  the top row (b_{q-1}, next to the operator), when B has 2 or more digits
#   U  the only row, when B has one digit (both L and T)
ROW_KINDS = ("L", "M", "T", "U")
ROW_LOW = "L"
ROW_MIDDLE = "M"
ROW_TOP = "T"
ROW_SINGLE = "U"
# Cell kinds after FILL (they no longer need the row kind, only the cell's role):
#   R  body cell of a non-top row (its CSA state is a GDEF mark: hidden from READ)
#   Q  tail cell (k' = 0) of a non-top row: holds a final product digit (GDEF base)
#   P  cell of the top / single row: resolved by CARRY and read by READ (GDEF base)
CELL_BODY = "R"
CELL_TAIL = "Q"
CELL_TOP = "P"
CELL_KINDS = (CELL_BODY, CELL_TAIL, CELL_TOP)
# Blank cell kinds inserted by PAD: (row kind, role). Lb/Lt/U are read by FILL_A0 (GDEF base);
# Mb/Mt/T are filled from the row to their right by FILL_A (GDEF mark, so FILL_A0 skips them).
BLANK_LOW_BODY = "Lb"
BLANK_LOW_TAIL = "Lt"
BLANK_MIDDLE_BODY = "Mb"
BLANK_MIDDLE_TAIL = "Mt"
BLANK_TOP = "T"
BLANK_SINGLE = "U"
BLANKS_READING_A = (BLANK_LOW_BODY, BLANK_LOW_TAIL, BLANK_SINGLE)
BLANKS_READING_ROW = (BLANK_MIDDLE_BODY, BLANK_MIDDLE_TAIL, BLANK_TOP)
BLANK_TO_CELL = {
    BLANK_LOW_BODY: CELL_BODY, BLANK_LOW_TAIL: CELL_TAIL, BLANK_SINGLE: CELL_TOP,
    BLANK_MIDDLE_BODY: CELL_BODY, BLANK_MIDDLE_TAIL: CELL_TAIL, BLANK_TOP: CELL_TOP,
}

PREFIX_B_CONFIRMED = "bx"     # bx{row kind}{v}: confirmed B digit of x, GDEF ligature (row head)
PREFIX_BLANK = "xb"           # xb{blank kind}{b}
PREFIX_FILLED = "xf"          # xf{cell kind}_{a}_{b}
PREFIX_SUM = "xs"             # xs{cell kind}_{low}_{high}  (carry-save pair)
PREFIX_CARRIED = "xc"         # xc_{digit}_{carry}_{high}    (top row after CARRY)
PREFIX_ROD_DIGIT = "xr"       # xr{v}: product rod holding digit v (READ)
GLYPH_EQ_MUL = "eqX"          # confirmed '=' of a multiplication
GLYPH_ROD_MUL = "rodX"        # empty product rod
GLYPH_TOP_ROD_MUL = "topX"    # rod of column 2N: overflow detector (B longer than N digits)
GLYPH_OVERFLOW_MUL = "ovfX"
MAX_CARRY_SAVE_SUM = 99       # low_prev + a*b + high_prev <= 9 + 81 + 9

# ---------------------------------------------------------------------------
# Lookups of the grid (all Type 8, see mul_gsub_program.py)
# ---------------------------------------------------------------------------
LOOKUP_FILL_A0 = "MUL_FILL_A0"
LOOKUP_FILL_A = "MUL_FILL_A"
LOOKUP_CSA = "MUL_CSA"
LOOKUP_CARRY = "MUL_CARRY"
LOOKUP_READ = "MUL_READ"
LOOKUP_FLAG_VIEW = "IgnoreLigatures IgnoreMarks"
TOP_LEVEL_LOOKUPS = (
    constants.LOOKUP_GLUE, constants.LOOKUP_TAG, constants.LOOKUP_CONFIRM, constants.LOOKUP_PAD,
    constants.LOOKUP_COPY_A, constants.LOOKUP_FETCH_B, constants.LOOKUP_FETCH_A,
    LOOKUP_FILL_A0, LOOKUP_FILL_A, LOOKUP_CSA, LOOKUP_CARRY, LOOKUP_READ,
    constants.LOOKUP_LOCAL, constants.LOOKUP_RIPPLE, constants.LOOKUP_REMAINDER, constants.LOOKUP_ZEROS,
    constants.LOOKUP_SEAL, constants.LOOKUP_REVEAL, constants.LOOKUP_CLOSURE,
)

# ---------------------------------------------------------------------------
# Measurement
# ---------------------------------------------------------------------------
HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
HBOPS_PREFIX = "hbops-"
ENV_UNLIMITED = "HBOPS_UNLIMITED"
ENV_REPEAT = "HBOPS_REPEAT"
OPS_TARGET_PER_CHAR_OLD = 64      # HarfBuzz 2.6.4: max_ops = max(64 x len, 1024), nested calls only
CORETEXT_GROWTH_TARGET = 64
CORETEXT_GROWTH_CAP = 128
MUL_CHARS = (constants.CHAR_ASTERISK, constants.CHAR_MULTIPLY)
