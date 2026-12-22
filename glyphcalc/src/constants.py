"""Shared constants for the GlyphCalc v1 font: paths, metrics, glyph names, lookup names.

Every string used in more than one place (builder, GSUB generator, tests, measurement
scripts) lives here so that all of them agree on glyph names, file names and limits.
"""

import os

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SOURCE_DIR)
BUILD_DIR = os.path.join(PROJECT_DIR, "build")
FONTS_DIR = os.path.join(PROJECT_DIR, "fonts")
TESTS_DIR = os.path.join(PROJECT_DIR, "tests")
REPORTS_DIR = os.path.join(TESTS_DIR, "reports")
FONT_BASENAME = "GlyphCalc-Regular"
TTF_FILE_NAME = FONT_BASENAME + ".ttf"
WOFF2_FILE_NAME = FONT_BASENAME + ".woff2"
FEA_FILE_NAME = FONT_BASENAME + ".fea"
DISPLAY_MAP_FILE_NAME = FONT_BASENAME + ".display.json"
STATS_FILE_NAME = FONT_BASENAME + ".stats.json"
TTF_PATH = os.path.join(FONTS_DIR, TTF_FILE_NAME)
WOFF2_PATH = os.path.join(FONTS_DIR, WOFF2_FILE_NAME)
DISPLAY_MAP_PATH = os.path.join(BUILD_DIR, DISPLAY_MAP_FILE_NAME)
STATS_PATH = os.path.join(BUILD_DIR, STATS_FILE_NAME)
FEA_PATH = os.path.join(BUILD_DIR, FEA_FILE_NAME)

# ---------------------------------------------------------------------------
# External tools
# ---------------------------------------------------------------------------
HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"
CHROME_BINARY = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FIREFOX_BINARY = "/Applications/Firefox.app/Contents/MacOS/firefox"
SWIFT_COMPILER = "/usr/bin/swiftc"

# ---------------------------------------------------------------------------
# Font metadata and metrics
# ---------------------------------------------------------------------------
FAMILY_NAME = "GlyphCalc"
STYLE_NAME = "Regular"
FONT_VERSION = "Version 1.000"
FONT_VERSION_NUMBER = 1.0
UNITS_PER_EM = 1000
ADVANCE_WIDTH = 600
ZERO_WIDTH = 0
ASCENT = 800
DESCENT = -200
DEFAULT_MAX_DIGITS = 20
RADIX = 10
FEATURE_TAGS = ("rlig", "rclt", "calt")
LANGUAGE_SYSTEMS = (("DFLT", "dflt"), ("latn", "dflt"))
EXTENSION_LOOKUP_TYPE = 7

# COLRv0 "ghost 8" behind every result glyph: neutral grey at low alpha so that the
# digit 1 (two right-hand segments) reads clearly instead of looking like a faint box.
COLOR_GHOST_RGBA = (0.5, 0.5, 0.5, 0.09)
FOREGROUND_PALETTE_INDEX = 0xFFFF
GHOST_PALETTE_INDEX = 0

# ---------------------------------------------------------------------------
# Raw (cmap-mapped) glyph names
# ---------------------------------------------------------------------------
NOTDEF = ".notdef"
DIGIT_NAMES = ("zero", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
GLYPH_PLUS = "plus"
GLYPH_HYPHEN = "hyphen"
GLYPH_MINUS = "minus"
GLYPH_ASTERISK = "asterisk"
GLYPH_MULTIPLY = "multiply"
GLYPH_SLASH = "slash"
GLYPH_DIVIDE = "divide"
GLYPH_EQUAL = "equal"
GLYPH_PERIOD = "period"
GLYPH_COMMA = "comma"
GLYPH_SPACE = "space"
GLYPH_NBSP = "nbspace"
GLYPH_LETTER_R = "r"
GLYPH_LETTER_E = "E"
GLYPH_GHOST = "ghost8"

CHAR_PLUS = "+"
CHAR_HYPHEN = "-"
CHAR_MINUS = "\u2212"
CHAR_ASTERISK = "*"
CHAR_MULTIPLY = "\u00d7"
CHAR_SLASH = "/"
CHAR_DIVIDE = "\u00f7"
CHAR_EQUAL = "="
CHAR_PERIOD = "."
CHAR_COMMA = ","
CHAR_SPACE = " "
CHAR_NBSP = "\u00a0"
CHAR_LETTER_R = "r"
CHAR_LETTER_E = "E"
DIGIT_CHARS = "0123456789"

# Raw glyph name -> the character it shows (used for cmap and for the test display map).
RAW_GLYPH_CHARS = {
    GLYPH_PLUS: CHAR_PLUS,
    GLYPH_HYPHEN: CHAR_HYPHEN,
    GLYPH_MINUS: CHAR_MINUS,
    GLYPH_ASTERISK: CHAR_ASTERISK,
    GLYPH_MULTIPLY: CHAR_MULTIPLY,
    GLYPH_SLASH: CHAR_SLASH,
    GLYPH_DIVIDE: CHAR_DIVIDE,
    GLYPH_EQUAL: CHAR_EQUAL,
    GLYPH_PERIOD: CHAR_PERIOD,
    GLYPH_COMMA: CHAR_COMMA,
    GLYPH_SPACE: CHAR_SPACE,
    GLYPH_NBSP: CHAR_NBSP,
    GLYPH_LETTER_R: CHAR_LETTER_R,
    GLYPH_LETTER_E: CHAR_LETTER_E,
}

# Operator families. Every raw operator glyph gets its own tagged/confirmed state glyphs so
# that a reverted expression shows exactly the character that was typed.
OPERATOR_ADD = "add"
OPERATOR_SUB = "sub"
OPERATOR_MUL = "mul"
OPERATOR_DIV = "div"
OPERATOR_GLYPHS = {
    OPERATOR_ADD: (GLYPH_PLUS,),
    OPERATOR_SUB: (GLYPH_HYPHEN, GLYPH_MINUS),
    OPERATOR_MUL: (GLYPH_ASTERISK, GLYPH_MULTIPLY),
    OPERATOR_DIV: (GLYPH_SLASH, GLYPH_DIVIDE),
}
ALL_OPERATOR_GLYPHS = tuple(glyph for family in OPERATOR_GLYPHS.values() for glyph in family)
OPERATOR_CHARS = {
    OPERATOR_ADD: CHAR_PLUS,
    OPERATOR_SUB: CHAR_HYPHEN + CHAR_MINUS,
    OPERATOR_MUL: CHAR_ASTERISK + CHAR_MULTIPLY,
    OPERATOR_DIV: CHAR_SLASH + CHAR_DIVIDE,
}

# Characters that, directly before the first digit of A, make the expression invalid
# (it is then left untouched). Letters, spaces, punctuation other than these and the
# start of the text are all valid left boundaries.
BAD_PREDECESSOR_CHARS = (
    DIGIT_CHARS + CHAR_PERIOD + CHAR_COMMA + CHAR_EQUAL
    + "".join(OPERATOR_CHARS.values())
)
BAD_PREDECESSOR_RAW_GLYPHS = DIGIT_NAMES + (GLYPH_PERIOD, GLYPH_COMMA, GLYPH_EQUAL) + ALL_OPERATOR_GLYPHS

# Code points mapped by the cmap.
CMAP_ENTRIES = {
    **{ord(digit_char): DIGIT_NAMES[index] for index, digit_char in enumerate(DIGIT_CHARS)},
    **{ord(character): glyph_name for glyph_name, character in RAW_GLYPH_CHARS.items()},
}

# ---------------------------------------------------------------------------
# Display strings used by the test harness
# ---------------------------------------------------------------------------
DISPLAY_EMPTY = ""
DISPLAY_UNFINISHED = "\u2047"   # "??" marker: an internal state glyph leaked to the output
DISPLAY_RESULT_MINUS = CHAR_HYPHEN
DISPLAY_REMAINDER = CHAR_LETTER_R
DISPLAY_ERROR = CHAR_LETTER_E

# ---------------------------------------------------------------------------
# Lookup names (top-level order = LookupList order = execution order)
# ---------------------------------------------------------------------------
LOOKUP_TAG = "TAG"
LOOKUP_CONFIRM = "CONFIRM"
LOOKUP_PAD = "PAD"
LOOKUP_COPY_A = "COPY_A"
LOOKUP_COPY_B = "COPY_B"
LOOKUP_LOCAL = "LOCAL"
LOOKUP_RIPPLE = "RIPPLE"
LOOKUP_REMAINDER = "REMAINDER"
LOOKUP_ZEROS = "ZEROS"
TOP_LEVEL_LOOKUPS = (
    LOOKUP_TAG, LOOKUP_CONFIRM, LOOKUP_PAD, LOOKUP_COPY_A, LOOKUP_COPY_B,
    LOOKUP_LOCAL, LOOKUP_RIPPLE, LOOKUP_REMAINDER, LOOKUP_ZEROS,
)
LOOKUP_REMAINDER_INSERT = "REM_INSERT"

# ---------------------------------------------------------------------------
# HarfBuzz sanitizer limits (research/01 section 7.4)
# ---------------------------------------------------------------------------
HB_SANITIZE_MAX_SUBTABLES = 16384
HB_SANITIZE_OPS_FACTOR = 64

# ---------------------------------------------------------------------------
# Canary expressions: if any of these does not compute, the GSUB was dropped or broken.
# ---------------------------------------------------------------------------
CANARY_CASES = (
    ("129+871=", "129+871=1000"),
    ("3-5=", "3-5=-2"),
    ("12\u00d79=", "12\u00d79=108"),
    ("17/5=", "17/5=3r2"),
    ("7\u00f70=", "7\u00f70=E"),
)
