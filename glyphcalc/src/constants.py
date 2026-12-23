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

# Font variants (decision RT1-1/RT1-6). "loose" accepts an expression at the start of a run
# (`129+871=`); "strict" needs a space or an '=' sentinel right before A in the same run
# (`=129+871=`), so a run split inside A can only ever lose the result, never change it.
BOUNDARY_LOOSE = "loose"
BOUNDARY_STRICT = "strict"
BOUNDARY_MODES = (BOUNDARY_LOOSE, BOUNDARY_STRICT)
STYLE_REGULAR = "Regular"
STYLE_STRICT = "Strict"
STYLE_LCD = "LCD"
BOUNDARY_STYLE_NAMES = {BOUNDARY_LOOSE: STYLE_REGULAR, BOUNDARY_STRICT: STYLE_STRICT}


def font_basename(style_name):
    """Return the file base name of a font style, e.g. GlyphCalc-Strict.

    Args:
        style_name: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        return f"{FAMILY_NAME}-{style_name}"
    except Exception as error:
        raise RuntimeError(f"font_basename({style_name}) failed: {error}") from error


def font_paths(style_name):
    """Return a dict of every build artefact path of one font style.

    Keys: ttf, woff2, fea, display_map, stats.

    Args:
        style_name: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        basename = font_basename(style_name)
        return {
            "ttf": os.path.join(FONTS_DIR, basename + ".ttf"),
            "woff2": os.path.join(FONTS_DIR, basename + ".woff2"),
            "fea": os.path.join(BUILD_DIR, basename + ".fea"),
            "display_map": os.path.join(BUILD_DIR, basename + ".display.json"),
            "stats": os.path.join(BUILD_DIR, basename + ".stats.json"),
        }
    except Exception as error:
        raise RuntimeError(f"font_paths({style_name}) failed: {error}") from error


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
TTF_PATH = font_paths(STYLE_REGULAR)["ttf"]
WOFF2_PATH = font_paths(STYLE_REGULAR)["woff2"]
DISPLAY_MAP_PATH = font_paths(STYLE_REGULAR)["display_map"]
STATS_PATH = font_paths(STYLE_REGULAR)["stats"]
FEA_PATH = font_paths(STYLE_REGULAR)["fea"]
STRICT_TTF_PATH = font_paths(STYLE_STRICT)["ttf"]
STRICT_WOFF2_PATH = font_paths(STYLE_STRICT)["woff2"]
STRICT_DISPLAY_MAP_PATH = font_paths(STYLE_STRICT)["display_map"]
LCD_TTF_PATH = font_paths(STYLE_LCD)["ttf"]
LCD_WOFF2_PATH = font_paths(STYLE_LCD)["woff2"]
FONT_VERSION = "Version 1.000"
FONT_VERSION_NUMBER = 1.0
UNITS_PER_EM = 1000
ADVANCE_WIDTH = 600
ZERO_WIDTH = 0
ASCENT = 800
DESCENT = -200
DEFAULT_MAX_DIGITS = 20
# v2 (decision D36): + and - read their columns at a constant distance from fixed result rods
# (no padding, no position tags), so their width is independent of the x / ÷ width above. 169 is
# the CoreText growth budget of research/06 (`1+1=` grows to 4 + 170 glyphs = 43.75x the input,
# under the 64x target and the 128x cap of D29).
DEFAULT_ADDSUB_DIGITS = 169
RADIX = 10
# Decision D25: every lookup lives in rlig ONLY. Registering the pipeline under calt as well
# runs it twice when the script resolves to Arabic (result printed twice).
FEATURE_TAGS = ("rlig",)
# Decision D39: the optional soroban display of results. ONE display-only lookup (BEADS, Type 1,
# after REVEAL) lives under ss01; it maps visible result digits to bead rods and computes nothing.
BEAD_FEATURE_TAG = "ss01"
LANGUAGE_SYSTEMS = (("DFLT", "dflt"), ("latn", "dflt"))
# Decision D41: HarfBuzz <= 2.7 shapes an LTR run whose script is right-to-left in REVERSED order,
# so a backwards-typed `=99+21` is seen as `12+99=` and shows a false equation. The Strict font
# registers these OpenType script tags with NO features: it never computes in such runs, on any
# engine. The Regular font keeps computing there (correct on every engine from HarfBuzz 2.8).
RTL_SCRIPT_TAGS = (
    "adlm", "arab", "armi", "avst", "chrs", "cprt", "elym", "hatr", "hebr", "khar", "lydi", "mand",
    "mani", "mend", "nbat", "narb", "nko ", "ougr", "palm", "phli", "phlp", "phnx", "prti", "rohg",
    "samr", "sarb", "sogd", "sogo", "syrc", "thaa", "yezi",
)
NO_REQUIRED_FEATURE = 0xFFFF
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
# Decision D42: '=' followed (directly or across spaces) by one of these and then a digit is an
# answer already written down (`3-5=-2`, `7-9= -2`, `2+2=.5`): no result, like `2+2=4`.
SIGN_POINT_GLYPHS = ("plus", "hyphen", "minus", "period")
SIGN_POINT_CHARS = "+-\u2212."
GLYPH_COMMA = "comma"
GLYPH_SPACE = "space"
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
CHAR_NNBSP = "\u202f"
# Every space-like character maps to the one space glyph (research/03 rule 4.1.2, RT1-2):
# a font fallback at NBSP/NNBSP would otherwise split the run there.
SPACE_LIKE_CHARS = CHAR_SPACE + CHAR_NBSP + CHAR_NNBSP + "\u2007\u2008\u2009\u200a"
FULLWIDTH_DIGIT_CHARS = "".join(chr(0xFF10 + value) for value in range(10))
FULLWIDTH_DIGIT_NAMES = tuple(f"uni{0xFF10 + value:04X}" for value in range(10))
APOSTROPHE_LIKE = {"quoteleft": "\u2018", "quoteright": "\u2019"}
GLYPH_COMBINING_MARK = "combiningmark"
COMBINING_MARK_RANGE = range(0x0300, 0x0370)
# Space runs of ANY length are looked through (no bound): `1 000+1=` (a digit, spaces, then A) is
# not an expression, and `2+2= 5` ('=', spaces, then a digit) is left untouched. Two state glyphs
# carry the answer along a run so each decision reads only the adjacent glyph (D40): TAG marks
# every space that has a digit to its right across spaces (GLYPH_SPACE_BEFORE_DIGIT, right to
# left); CONFIRM marks every space that has a digit to its left across spaces
# (GLYPH_SPACE_AFTER_DIGIT, left to right). Both keep the space advance and an empty outline.
GLYPH_SPACE_BEFORE_DIGIT = "spG"
GLYPH_SPACE_AFTER_DIGIT = "spD"
SPACE_STATE_GLYPHS = (GLYPH_SPACE_BEFORE_DIGIT, GLYPH_SPACE_AFTER_DIGIT)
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

# Every other printable ASCII character gets a 16-segment glyph (RT1-2): it then stays in the
# same shaping run as the digits and can be rejected as a left neighbour of A (`0x10+1=`,
# `a1+1=`, `4:30+1=`), instead of falling back to another font and silently starting a new run.
ASCII_PRINTABLE = "".join(chr(code) for code in range(0x21, 0x7F))
ASCII_GLYPH_NAMES = {
    "!": "exclam", '"': "quotedbl", "#": "numbersign", "$": "dollar", "%": "percent",
    "&": "ampersand", "'": "quotesingle", "(": "parenleft", ")": "parenright", ":": "colon",
    ";": "semicolon", "<": "less", ">": "greater", "?": "question", "@": "at",
    "[": "bracketleft", "\\": "backslash", "]": "bracketright", "^": "asciicircum",
    "_": "underscore", "`": "grave", "{": "braceleft", "|": "bar", "}": "braceright",
    "~": "asciitilde",
    **{letter: letter for letter in "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"},
}
TEXT_GLYPH_CHARS = {
    **{glyph_name: character for character, glyph_name in ASCII_GLYPH_NAMES.items()
       if glyph_name not in RAW_GLYPH_CHARS},
    **dict(zip(FULLWIDTH_DIGIT_NAMES, FULLWIDTH_DIGIT_CHARS)),
    **APOSTROPHE_LIKE,
}

# Characters that, directly before the first digit of A, make the expression invalid in the
# loose font: every character the font covers except the spaces (a space is a valid boundary
# unless a digit precedes it). Characters the font does not cover never reach GSUB in the same
# run (browsers fall back to another font, which starts a new run).
BAD_PREDECESSOR_RAW_GLYPHS = (
    DIGIT_NAMES + (GLYPH_PERIOD, GLYPH_COMMA, GLYPH_EQUAL) + ALL_OPERATOR_GLYPHS
    + (GLYPH_LETTER_R, GLYPH_LETTER_E) + tuple(TEXT_GLYPH_CHARS) + (GLYPH_COMBINING_MARK,)
)

# Code points mapped by the cmap.
CMAP_ENTRIES = {
    **{ord(digit_char): DIGIT_NAMES[index] for index, digit_char in enumerate(DIGIT_CHARS)},
    **{ord(character): glyph_name for glyph_name, character in RAW_GLYPH_CHARS.items()},
    **{ord(character): glyph_name for glyph_name, character in TEXT_GLYPH_CHARS.items()},
    **{ord(character): GLYPH_SPACE for character in SPACE_LIKE_CHARS},
    **{code: GLYPH_COMBINING_MARK for code in COMBINING_MARK_RANGE},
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
LOOKUP_GLUE = "GLUE"
LOOKUP_GLUE_IDENTITY = "GLUE_IDENTITY"
LOOKUP_TAG = "TAG"
LOOKUP_CONFIRM = "CONFIRM"
LOOKUP_PAD = "PAD"
LOOKUP_COPY_A = "COPY_A"
LOOKUP_FETCH_B = "FETCH_B"
LOOKUP_FETCH_A = "FETCH_A"
LOOKUP_LOCAL = "LOCAL"
LOOKUP_RIPPLE = "RIPPLE"
LOOKUP_REMAINDER = "REMAINDER"
LOOKUP_ZEROS = "ZEROS"
LOOKUP_SEAL = "SEAL"
LOOKUP_REVEAL = "REVEAL"
# Type 3 closure anchor: 'zero' -> [zero, every other glyph]. At run time rlig picks alternate 0
# (zero -> zero, a no-op); subsetters (hb-subset's bounded GSUB closure) reach every glyph in one
# step, so a subset font keeps the whole engine.
LOOKUP_CLOSURE = "CLOSURE"
LOOKUP_BEADS = "BEADS"
CLOSURE_ANCHOR_GLYPH = "zero"
TOP_LEVEL_LOOKUPS = (
    LOOKUP_GLUE, LOOKUP_TAG, LOOKUP_CONFIRM, LOOKUP_PAD, LOOKUP_COPY_A, LOOKUP_FETCH_B,
    LOOKUP_FETCH_A, LOOKUP_LOCAL, LOOKUP_RIPPLE, LOOKUP_REMAINDER, LOOKUP_ZEROS, LOOKUP_SEAL,
    LOOKUP_REVEAL, LOOKUP_BEADS, LOOKUP_CLOSURE,
)
# Lookups registered under the optional display feature instead of rlig (D39).
DISPLAY_LOOKUPS = (LOOKUP_BEADS,)
# Forward lookups that may still be running when a HarfBuzz budget abort happens. SEAL is the
# last forward pass; REVEAL (Type 8) shows digits only next to a sealed '=' (D33 fail-closed).
FORWARD_LOOKUPS = (
    LOOKUP_GLUE, LOOKUP_CONFIRM, LOOKUP_PAD, LOOKUP_COPY_A, LOOKUP_LOCAL,
    LOOKUP_REMAINDER, LOOKUP_ZEROS, LOOKUP_SEAL,
)
# FETCH_A reads operand A of + and - with B hidden (decision D36): the confirmed B digits are in the
# GDEF ligature class and FETCH_A carries this lookup flag, so every result rod is a constant
# number of visible glyphs after its A digit, whatever the length of B.
LOOKUP_FLAG_IGNORE_LIGATURES = "IgnoreLigatures"
GDEF_CLASS_BASE = "base"
GDEF_CLASS_LIGATURE = "ligature"
GDEF_CLASS_MARK = "mark"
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
    # Long cases: the deepest pipeline glyphs (hb-subset's bounded closure used to drop them).
    ("9999999999999-99999999=", "9999999999999-99999999=9999900000000"),
    ("99999999999999999999+1=", "99999999999999999999+1=100000000000000000000"),
)
