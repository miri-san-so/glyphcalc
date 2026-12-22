"""Shared constants for the GlyphCalc prototype (font builder, tests, measurements).

Every string that is used in more than one place lives here so that the builder,
the feature generator and the test harness agree on glyph names and file names.
"""

import os

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROTOTYPE_DIR = os.path.dirname(os.path.abspath(__file__))
BUILD_DIR = os.path.join(PROTOTYPE_DIR, "build")
DEMO_DIR = os.path.join(PROTOTYPE_DIR, "demo")
FEA_FILE_NAME = "glyphcalc.fea"
FONT_FILE_TEMPLATE = "GlyphCalc-N{max_digits}.ttf"
WOFF2_FILE_TEMPLATE = "GlyphCalc-N{max_digits}.woff2"
DISPLAY_MAP_TEMPLATE = "GlyphCalc-N{max_digits}.display.json"
STATS_FILE_TEMPLATE = "GlyphCalc-N{max_digits}.stats.json"

# ---------------------------------------------------------------------------
# Font metadata and metrics
# ---------------------------------------------------------------------------
FAMILY_NAME = "GlyphCalc"
STYLE_NAME = "Regular"
FONT_VERSION = "Version 0.1"
UNITS_PER_EM = 1000
ADVANCE_WIDTH = 600
ZERO_WIDTH = 0
ASCENT = 800
DESCENT = -200
DEFAULT_MAX_DIGITS = 20
FEATURE_TAGS = ("calt", "rlig")
LANGUAGE_SYSTEMS = (("DFLT", "dflt"), ("latn", "dflt"))

# ---------------------------------------------------------------------------
# Raw (cmap-mapped) glyph names
# ---------------------------------------------------------------------------
NOTDEF = ".notdef"
DIGIT_NAMES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
GLYPH_PLUS = "plus"
GLYPH_MINUS = "hyphen"
GLYPH_EQUAL = "equal"
GLYPH_PERIOD = "period"
GLYPH_COMMA = "comma"
GLYPH_SPACE = "space"

CHAR_PLUS = "+"
CHAR_MINUS = "-"
CHAR_MINUS_SIGN = "\u2212"
CHAR_EQUAL = "="
CHAR_PERIOD = "."
CHAR_COMMA = ","
CHAR_SPACE = " "
DIGIT_CHARS = "0123456789"

# Operators: internal key -> (raw glyph name, displayed character)
OPERATOR_PLUS = "plus"
OPERATOR_MINUS = "minus"
OPERATORS = (OPERATOR_PLUS, OPERATOR_MINUS)
OPERATOR_RAW_GLYPH = {OPERATOR_PLUS: GLYPH_PLUS, OPERATOR_MINUS: GLYPH_MINUS}
OPERATOR_CHAR = {OPERATOR_PLUS: CHAR_PLUS, OPERATOR_MINUS: CHAR_MINUS}

# Code points mapped by the cmap (minus sign U+2212 shares the hyphen glyph).
CMAP_ENTRIES = {
    **{ord(digit_char): DIGIT_NAMES[index] for index, digit_char in enumerate(DIGIT_CHARS)},
    ord(CHAR_PLUS): GLYPH_PLUS,
    ord(CHAR_MINUS): GLYPH_MINUS,
    ord(CHAR_MINUS_SIGN): GLYPH_MINUS,
    ord(CHAR_EQUAL): GLYPH_EQUAL,
    ord(CHAR_PERIOD): GLYPH_PERIOD,
    ord(CHAR_COMMA): GLYPH_COMMA,
    ord(CHAR_SPACE): GLYPH_SPACE,
}

# Characters that make a preceding-context "bad" for the start of operand A
# (the expression is then left untouched): digits are handled separately.
BAD_PREDECESSOR_GLYPHS = (GLYPH_PLUS, GLYPH_MINUS, GLYPH_EQUAL, GLYPH_PERIOD, GLYPH_COMMA)
BAD_PREDECESSOR_CHARS = CHAR_PLUS + CHAR_MINUS + CHAR_MINUS_SIGN + CHAR_EQUAL + CHAR_PERIOD + CHAR_COMMA

# ---------------------------------------------------------------------------
# Internal glyph name prefixes (state glyphs of the GSUB machine)
# ---------------------------------------------------------------------------
SEP = "."
PREFIX_TAG_EQ = "tag.eqc"          # '=' candidate after a digit (TAG pass)
PREFIX_TAG_B = "tag.b"             # digit of operand B (TAG pass)
PREFIX_TAG_OP = "tag.op"           # operator before B (TAG pass)
PREFIX_TAG_A = "tag.a"             # non-leading digit of operand A (TAG pass)
PREFIX_TAG_A_START = "tag.as"      # leading digit of A with a valid predecessor
PREFIX_A_UNPROCESSED = "au"        # confirmed A digit, not yet consumed
PREFIX_A_DONE = "ad"               # confirmed A digit, consumed
PREFIX_A_CARRIER = "adc"           # consumed A digit carrying value t (transport)
PREFIX_OP = "op"                   # confirmed operator
PREFIX_OP_CARRIER = "opc"          # operator carrying value t
PREFIX_B_UNPROCESSED = "bu"        # confirmed B digit (with sign flag), not consumed
PREFIX_B_CARRIER = "buc"           # unconsumed B digit carrying value t
PREFIX_B_DONE = "bd"               # consumed B digit
PREFIX_B_SUM_CARRIER = "bdc"       # consumed B digit carrying column sum s (0..18)
PREFIX_EQ = "eq"                   # confirmed '=' (knows the operator)
PREFIX_RESULT = "r"                # result digit d with carry-out c
PREFIX_RESULT_NEGATIVE = "rn"      # result digit of a negative result (pre-complement)
PREFIX_RESULT_COMPLEMENT = "rd"    # complemented digit (negative result magnitude)
GLYPH_RESULT_ZERO_RUN = "rz"       # trailing zero during ten's complement
GLYPH_RESULT_MINUS = "rminus"      # minus sign placed in front of a negative result
GLYPH_BLANK = "blank"              # zero-width empty glyph (suppressed digit / slot)
PREFIX_RESULT_FINAL = "res"        # final displayed result digit
GLYPH_RESULT_FINAL_MINUS = "res.minus"
SIGN_FLAG_POSITIVE = "p"           # B digit belongs to an addition
SIGN_FLAG_NEGATIVE = "m"           # B digit belongs to a subtraction (value = 9 - digit)
SIGN_FLAGS = (SIGN_FLAG_POSITIVE, SIGN_FLAG_NEGATIVE)

MAX_DIGIT_SUM = 18                 # 9 + 9, the largest column sum before carry-in
RADIX = 10

# ---------------------------------------------------------------------------
# Lookup names
# ---------------------------------------------------------------------------
LOOKUP_TAG = "TAG"
LOOKUP_CONFIRM = "CONFIRM"
LOOKUP_PASS_TEMPLATE = "PASS_{index:03d}"
LOOKUP_CLEAN_TEMPLATE = "CLEAN_{index:03d}"
LOOKUP_OVERFLOW_LEFT = "OVERFLOW_RTL"
LOOKUP_OVERFLOW_RIGHT = "OVERFLOW_LTR"
LOOKUP_SIGN = "SIGN"
LOOKUP_COMPLEMENT = "COMPLEMENT"
LOOKUP_LEADING = "LEADING"
LOOKUP_FINAL = "FINAL"
LOOKUP_SANITIZER_PADDING = "SANITIZER_PADDING"

# HarfBuzz sanitizer-budget padding (see fea_generator.emit_sanitizer_padding)
PADDING_FREE_MAX_DIGITS = 100
PADDING_GLYPHS_PER_PASS = 100
PADDING_MAX_SEQUENCE = 500  # must stay below the glyph count (OTS limit)

# ---------------------------------------------------------------------------
# Display / test harness
# ---------------------------------------------------------------------------
DISPLAY_EMPTY = ""
HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"
CHROME_BINARY = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FIREFOX_BINARY = "/Applications/Firefox.app/Contents/MacOS/firefox"
