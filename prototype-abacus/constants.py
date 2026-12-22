"""Shared constants for the fixed-frame ("abacus rods") calculator font prototype.

Every string or number that is used by more than one module (builder, feature
generator, tests, benchmarks) lives here so that glyph names stay consistent.
"""

import os

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROTOTYPE_DIR = os.path.dirname(os.path.abspath(__file__))
BUILD_DIR = os.path.join(PROTOTYPE_DIR, "build")
DEMO_DIR = os.path.join(PROTOTYPE_DIR, "demo")
RESULTS_DIR = os.path.join(PROTOTYPE_DIR, "results")
FONT_FILE_TEMPLATE = "AbacusCalc-W{width}-{variant}.ttf"
FEA_FILE_TEMPLATE = "AbacusCalc-W{width}-{variant}.fea"
STATS_FILE_TEMPLATE = "AbacusCalc-W{width}-{variant}.stats.json"
HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"
CHROME_BINARY = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# ---------------------------------------------------------------------------
# Font metadata and metrics
# ---------------------------------------------------------------------------
FAMILY_NAME = "AbacusCalc"
STYLE_NAME = "Regular"
FONT_VERSION = "Version 0.1"
UNITS_PER_EM = 1000
ADVANCE_WIDTH = 600
ZERO_WIDTH = 0
ASCENT = 900
DESCENT = -250
DEFAULT_FRAME_WIDTH = 16
COMPUTE_FEATURE_TAGS = ("calt", "rlig")
BEAD_FEATURE_TAG = "ss01"
LANGUAGE_SYSTEMS = (("DFLT", "dflt"), ("latn", "dflt"))

# ---------------------------------------------------------------------------
# Raw (cmap-mapped) glyphs
# ---------------------------------------------------------------------------
NOTDEF = ".notdef"
DIGIT_NAMES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
GLYPH_PLUS = "plus"
GLYPH_HYPHEN = "hyphen"
GLYPH_EQUAL = "equal"
GLYPH_PERIOD = "period"
GLYPH_COMMA = "comma"
GLYPH_SPACE = "space"

CHAR_PLUS = "+"
CHAR_MINUS = "-"
CHAR_EQUAL = "="
CHAR_PERIOD = "."
CHAR_COMMA = ","
CHAR_SPACE = " "
DIGIT_CHARS = "0123456789"
DIGIT_VALUES = tuple(range(10))

# Operators: key -> raw glyph name, tagged glyph name, rod glyph name, character
OPERATOR_PLUS = "plus"
OPERATOR_MINUS = "minus"
OPERATORS = (OPERATOR_PLUS, OPERATOR_MINUS)
OPERATOR_RAW_GLYPH = {OPERATOR_PLUS: GLYPH_PLUS, OPERATOR_MINUS: GLYPH_HYPHEN}
OPERATOR_CHAR = {OPERATOR_PLUS: CHAR_PLUS, OPERATOR_MINUS: CHAR_MINUS}

# ---------------------------------------------------------------------------
# Internal glyph name templates
# ---------------------------------------------------------------------------
# Operand digits tagged with value and position-from-right (1-based).
OPERAND_A = "A"
OPERAND_B = "B"
# Compact variant: B digits of a subtraction, re-tagged during CONFIRM.
OPERAND_B_MINUS = "Bm"
TAGGED_DIGIT_TEMPLATE = "{operand}.{value}.p{position}"
TAGGED_OPERATOR_TEMPLATE = "op.{operator}"
EQUAL_TAGGED = "eq.tag"
# Rods inserted after "=", one glyph per operator.
ROD_TEMPLATE = "rod.{operator}"
# Rod that has read its B digit.
ROD_WITH_B_TEMPLATE = "rb.{operator}.{value}"
# Rod that has read both digits (split variant only).
ROD_WITH_AB_TEMPLATE = "rab.{operator}.{a_value}.{b_value}"
# Rod holding the column value (after reading A), with sign mode.
SIGN_POSITIVE = "P"
SIGN_NEGATIVE = "N"
SIGN_UNDECIDED = "U"
COLUMN_TEMPLATE = "m.{sign}.{value}"
# Rod after the carry ripple: digit, carry-out and sign flag.
CARRIED_TEMPLATE = "d.{sign}.c{carry}.{digit}"
# Displayed result glyphs.
RESULT_DIGIT_TEMPLATE = "res.{digit}"
RESULT_BLANK = "res.blank"
RESULT_MINUS = "res.minus"
# Compact variant: result glyphs in negative mode (same outlines, carry the sign state).
RESULT_NEGATIVE_SUFFIX = ".N"
RESULT_BLANK_NEGATIVE = "res.blank.N"
# Compact variant: rod after the fused read-A + carry pass: digit, carry-out, zero-flag.
COMPUTED_TEMPLATE = "k.c{carry}.z{zero_flag}.{digit}"
BEAD_DIGIT_TEMPLATE = "bead.{digit}"

# Ranges of column values s = a +/- b (before and after sign normalisation).
COLUMN_VALUE_MIN = -9
COLUMN_VALUE_MAX = 18
CARRY_VALUES = (-1, 0, 1)

# ---------------------------------------------------------------------------
# Lookup names
# ---------------------------------------------------------------------------
LOOKUP_TAG = "TAG"
LOOKUP_CONFIRM = "CONFIRM"
LOOKUP_RODS = "RODS"
LOOKUP_INSERT_TEMPLATE = "INSERT_{operator}"
LOOKUP_READ_B = "READ_B"
LOOKUP_READ_A = "READ_A"
LOOKUP_COMBINE = "COMBINE"
LOOKUP_COMPUTE = "COMPUTE"
LOOKUP_CARRY = "CARRY"
LOOKUP_FINAL = "FINAL"
LOOKUP_BEADS = "BEADS"
# Two variants of the same construction:
#   merged: READ_A also reads the previous rod's sign mode (7 passes, ~46 long rules)
#   split:  READ_A only moves a_c onto the rod; COMBINE (window 1) adds and decides
#           the sign (8 passes, 11 long rules -> smaller lookups, supports larger W)
VARIANT_MERGED = "merged"
VARIANT_SPLIT = "split"
#   compact: CONFIRM also re-tags B digits of a subtraction and inserts the rods;
#           COMPUTE (Type 8) fuses READ_A with the carry/borrow ripple and a
#           "all lower digits are zero" flag; FINAL picks |a-b| by ten's complement
#           when the top borrow is -1 (5 passes).
VARIANT_COMPACT = "compact"
VARIANTS = (VARIANT_MERGED, VARIANT_SPLIT, VARIANT_COMPACT)
DEFAULT_VARIANT = VARIANT_MERGED
LOOKUP_ORDER_BY_VARIANT = {
    VARIANT_MERGED: (LOOKUP_TAG, LOOKUP_CONFIRM, LOOKUP_RODS, LOOKUP_READ_B, LOOKUP_READ_A,
                     LOOKUP_CARRY, LOOKUP_FINAL),
    VARIANT_SPLIT: (LOOKUP_TAG, LOOKUP_CONFIRM, LOOKUP_RODS, LOOKUP_READ_B, LOOKUP_READ_A,
                    LOOKUP_COMBINE, LOOKUP_CARRY, LOOKUP_FINAL),
    VARIANT_COMPACT: (LOOKUP_TAG, LOOKUP_CONFIRM, LOOKUP_READ_B, LOOKUP_COMPUTE, LOOKUP_FINAL),
}

# ---------------------------------------------------------------------------
# Test harness
# ---------------------------------------------------------------------------
TEXT_FOR_GLYPH_UNKNOWN = "?"
DEFAULT_RANDOM_SEED = 20261223

# ---------------------------------------------------------------------------
# Multiplication prototype (2-D soroban grid, constant number of passes)
# ---------------------------------------------------------------------------
MULTIPLY_FONT_FILE_TEMPLATE = "AbacusMul-W{width}.ttf"
MULTIPLY_FEA_FILE_TEMPLATE = "AbacusMul-W{width}.fea"
MULTIPLY_STATS_FILE_TEMPLATE = "AbacusMul-W{width}.stats.json"
MULTIPLY_FAMILY_NAME = "AbacusMul"
GLYPH_ASTERISK = "asterisk"
GLYPH_TIMES = "multiply"
CHAR_ASTERISK = "*"
CHAR_TIMES = "\u00d7"
OPERATOR_TIMES = "times"
# Grid row parities: last row (j = 0), odd rows, even rows (j >= 2). Adjacent rows
# always differ, so a window can never confuse a same-row cell with the row above.
PARITY_LAST = "L"
PARITY_ODD = "O"
PARITY_EVEN = "E"
PARITIES = (PARITY_LAST, PARITY_ODD, PARITY_EVEN)
PARITY_ABOVE = {PARITY_LAST: PARITY_ODD, PARITY_ODD: PARITY_EVEN, PARITY_EVEN: PARITY_ODD}
CELL_TEMPLATE = "cell.{parity}"
CELL_WITH_B_TEMPLATE = "fb.{parity}.{b_value}"
CELL_WITH_AB_TEMPLATE = "fa.{parity}.{a_value}.{b_value}"
CELL_SUM_TEMPLATE = "s.{parity}.{low}.{high}"
CELL_CARRIED_TEMPLATE = "t.{digit}.c{carry}.h{high}"
HIDDEN_DIGIT_TEMPLATE = "hid.{digit}"
HIDDEN_CELL = "hid.cell"
ROD_TIMES = "rod.times"
LOOKUP_INSERT_ROW = "INSERT_ROW"
LOOKUP_INSERT_PRODUCT_RODS = "INSERT_PRODUCT_RODS"
LOOKUP_FILL_B = "FILL_B"
LOOKUP_FILL_A = "FILL_A"
LOOKUP_CSA = "CSA"
LOOKUP_GRID_CARRY = "GRID_CARRY"
MULTIPLY_LOOKUP_ORDER = (LOOKUP_TAG, LOOKUP_CONFIRM, LOOKUP_FILL_B, LOOKUP_FILL_A, LOOKUP_CSA,
                         LOOKUP_GRID_CARRY, LOOKUP_FINAL)

# ---------------------------------------------------------------------------
# Multi-board prototype (frame split into boards; per-board mark-filtered reads)
# ---------------------------------------------------------------------------
BOARDS_FONT_FILE_TEMPLATE = "AbacusBoards-{boards}x{board_width}.ttf"
BOARDS_FEA_FILE_TEMPLATE = "AbacusBoards-{boards}x{board_width}.fea"
BOARDS_STATS_FILE_TEMPLATE = "AbacusBoards-{boards}x{board_width}.stats.json"
BOARDS_FAMILY_NAME = "AbacusBoards"
BOARD_ROD_TEMPLATE = "rod.g{board}.{operator}"
BOARD_ROD_WITH_B_TEMPLATE = "rb.g{board}.{operator}.{b_value}"
LOOKUP_INSERT_BOARDS_TEMPLATE = "INSERT_BOARDS_{operator}"
LOOKUP_READ_B_BOARD_TEMPLATE = "READ_B_G{board}"
LOOKUP_READ_A_BOARD_TEMPLATE = "READ_A_G{board}"
CLASS_SET_B_TEMPLATE = "SET_B_G{board}"
CLASS_SET_A_TEMPLATE = "SET_A_G{board}"
CLASS_ROD_BOARD_TEMPLATE = "ROD_G{board}"
CLASS_RB_BOARD_TEMPLATE = "RB_G{board}"
