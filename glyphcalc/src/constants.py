"""Shared constants for the GlyphCalc v1 font: paths, metrics, glyph names, lookup names.

Every string used in more than one place (builder, GSUB generator, tests, measurement
scripts) lives here so that all of them agree on glyph names, file names and limits.
"""

import os
import re

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
SOURCE_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(SOURCE_DIR)
BUILD_DIR = os.path.join(PROJECT_DIR, "build")
FONTS_DIR = os.path.join(PROJECT_DIR, "fonts")
TESTS_DIR = os.path.join(PROJECT_DIR, "tests")
# Test-run switches (environment, unset by default): GLYPHCALC_REPORTS_DIR sends every report elsewhere;
# GLYPHCALC_TIERS_DIR makes font_paths() name the variant builds in that directory (GlyphCalcTiers-<style>.*,
# `build_font.py --variant-name Tiers --output-dir DIR`, any W1), so `tests/run_all.sh --tiers-dir DIR` runs
# every step on them. Neither changes anything when unset.
REPORTS_DIR_ENV = "GLYPHCALC_REPORTS_DIR"
TIERS_DIR_ENV = "GLYPHCALC_TIERS_DIR"
REPORTS_DIR = os.environ.get(REPORTS_DIR_ENV) or os.path.join(TESTS_DIR, "reports")
TIERS_DIR = os.environ.get(TIERS_DIR_ENV) or None
TIERS_FAMILY_SUFFIX = "Tiers"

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


# v3-size B: a build with shared or no post names writes its internal glyph names by glyph ID here (beside the
# display map); the harness reads glyph IDs through it.
GLYPH_IDS_SUFFIX = ".glyphids.json"


def font_paths(style_name):
    """Return a dict of every build artefact path of one font style.

    Keys: ttf, woff2, fea, display_map, stats, glyph_ids. With GLYPHCALC_TIERS_DIR set: the tiered-rod builds there.

    Args:
        style_name: STYLE_REGULAR, STYLE_STRICT or STYLE_LCD.
    """
    try:
        if TIERS_DIR is not None:
            stem = os.path.join(TIERS_DIR, f"{FAMILY_NAME}{TIERS_FAMILY_SUFFIX}-{style_name}")
            return {"ttf": stem + ".ttf", "woff2": stem + ".woff2", "fea": stem + ".fea",
                    "display_map": stem + ".display.json", "stats": stem + ".stats.json",
                    "glyph_ids": stem + GLYPH_IDS_SUFFIX}
        basename = font_basename(style_name)
        return {
            "ttf": os.path.join(FONTS_DIR, basename + ".ttf"),
            "woff2": os.path.join(FONTS_DIR, basename + ".woff2"),
            "fea": os.path.join(BUILD_DIR, basename + ".fea"),
            "display_map": os.path.join(BUILD_DIR, basename + ".display.json"),
            "stats": os.path.join(BUILD_DIR, basename + ".stats.json"),
            "glyph_ids": os.path.join(BUILD_DIR, basename + GLYPH_IDS_SUFFIX),
        }
    except Exception as error:
        raise RuntimeError(f"font_paths({style_name}) failed: {error}") from error


# ---------------------------------------------------------------------------
# External tools
# ---------------------------------------------------------------------------
HB_SHAPE_BINARY = "/opt/homebrew/bin/hb-shape"

# ---------------------------------------------------------------------------
# Test scratch folders (testlib.scratch_dir)
# ---------------------------------------------------------------------------
# GLYPHCALC_SCRATCH, when set, is the parent of every scratch folder; otherwise the system temp folder is.
SCRATCH_ENVIRONMENT_VARIABLE = "GLYPHCALC_SCRATCH"
SCRATCH_PREFIX = "glyphcalc"
# Labels of the scratch folders (one per test script that needs files outside the repo).
SCRATCH_LABEL_BROWSERS = "browsers"
SCRATCH_LABEL_TYPING = "typing"
SCRATCH_LABEL_BUDGET = "budget"
SCRATCH_LABEL_CANARY = "canary"
SCRATCH_LABEL_CORETEXT = "coretext"
SCRATCH_LABEL_HARFBUZZ = "harfbuzz"
SCRATCH_LABEL_DECODER = "decoder"
SCRATCH_LABEL_EXPLAINER = "explainer"
SCRATCH_LABEL_EXPLAINER_SHOTS = "explainer-shots"
CHROME_BINARY = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
FIREFOX_BINARY = "/Applications/Firefox.app/Contents/MacOS/firefox"
SWIFT_COMPILER = "/usr/bin/swiftc"

# ---------------------------------------------------------------------------
# Font metadata and metrics
# ---------------------------------------------------------------------------
FAMILY_NAME = "GlyphCalc"

# Font metadata for the name table (user decision, v3.0 release): designer, manufacturer and copyright holder, and the
# SIL Open Font License 1.1 (no Reserved Font Name). Designer and vendor URLs stay empty while the repository is private.
FONT_AUTHOR = "miri-san-so"
FONT_COPYRIGHT = f"Copyright 2026 {FONT_AUTHOR}"
FONT_DESCRIPTION = "Arithmetic in OpenType GSUB: type 129+871= and the result appears."
FONT_LICENSE_DESCRIPTION = ("This Font Software is licensed under the SIL Open Font License, Version 1.1. "
                            "This license is available with a FAQ at: https://openfontlicense.org")
FONT_LICENSE_URL = "https://openfontlicense.org"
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
FONT_VERSION = "Version 4.000"
FONT_VERSION_NUMBER = 4.0
UNITS_PER_EM = 1000
ADVANCE_WIDTH = 600
ZERO_WIDTH = 0
ASCENT = 800
DESCENT = -200
DEFAULT_MAX_DIGITS = 20
# v2 (decision D36): + and - read their columns at a constant distance from fixed result rods
# (no position tags), so their width is independent of the x / ÷ width above. W = 160 integer
# digits (169 before the v2 syntax, D-SYNTAX) keeps `1+1=` inside the CoreText growth budget of
# research/06 now that the fraction rods and the operand padding are added (see below).
DEFAULT_ADDSUB_DIGITS = 160
# v2 syntax (decisions D-SYNTAX/D-CHAIN, research/v2-syntax.md): + and - take decimals (at most F fraction
# digits per operand), a negative first operand and left-to-right chains of up to M operands. Every
# operand is padded to exactly F fraction glyphs, so the rods are W + F + 1 = 169 columns (integer
# digits, the point, the fraction): `1+1=` grows to 193 glyphs = 48.25x (CoreText target 64x, D29).
DEFAULT_FRACTION_DIGITS = 8
DEFAULT_CHAIN_OPERANDS = 4
RADIX = 10
# Decision D25: every lookup lives in rlig ONLY. Registering the pipeline under calt as well
# runs it twice when the script resolves to Arabic (result printed twice).
FEATURE_TAGS = ("rlig",)
# Decision D39: the optional soroban display of results. ONE display-only lookup (BEADS, Type 1,
# after REVEAL) lives under ss01; it maps visible result digits to bead rods and computes nothing.
BEAD_FEATURE_TAG = "ss01"
# D55 (v2.1): a division shows its exact decimal by default (`17/5=3.4`, `10/3=3.3\u0305`); ss02 shows the
# v2 remainder form instead (`17/5=3r2`): two lookups on the still hidden result, before SEAL
# (LOOKUP_REMAINDER_FORM_*).
REMAINDER_FORM_FEATURE_TAG = "ss02"
# RT4-C (C-2): display-only caps features (see LOOKUP_CAPS_LOWER). Small caps and petite caps
# draw lowercase letters as the capital glyphs; c2sc / c2pc keep capitals as they are.
FEATURE_SMALL_CAPS = "smcp"
FEATURE_PETITE_CAPS = "pcap"
FEATURE_CAPS_TO_SMALL_CAPS = "c2sc"
FEATURE_CAPS_TO_PETITE_CAPS = "c2pc"
CAPS_LOWER_FEATURE_TAGS = (FEATURE_SMALL_CAPS, FEATURE_PETITE_CAPS)
CAPS_UPPER_FEATURE_TAGS = (FEATURE_CAPS_TO_SMALL_CAPS, FEATURE_CAPS_TO_PETITE_CAPS)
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
# v2 syntax (D-SYNTAX): only - and U+2212 can be the sign of a first operand (`-3+5=`); they are the
# signs that can release the '=' guard across spaces when the signed number starts a valid chain.
GUARD_SIGN_CHARS = "+-\u2212"
LEADING_SIGN_CHARS = "-\u2212"
LEADING_SIGN_GLYPHS = ("hyphen", "minus")
ADDITIVE_OPERATOR_GLYPHS = ("plus", "hyphen", "minus")
GLYPH_COMMA = "comma"
GLYPH_SPACE = "space"
GLYPH_LETTER_R = "r"
GLYPH_LETTER_E = "E"
GLYPH_GHOST = "ghost8"
# Outline helper (component only, never shaped): the solid block that a sealed but not yet revealed
# result glyph draws (D50), so that a reveal cut short by an abort shows blocks, never a bare number.
GLYPH_PENDING_BLOCK = "pendingBlock"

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
CHAR_TAB = "\t"
# Every space-like character maps to the one space glyph (research/03 rule 4.1.2, RT1-2):
# a font fallback at NBSP/NNBSP would otherwise split the run there. RT4-A6/A7 adds the
# other Zs spaces (U+2000-2006, U+205F, U+3000: HarfBuzz already drew them with the space glyph,
# Firefox and CoreText fell back to another font and split the run) and the TAB.
SPACE_LIKE_CHARS = (CHAR_SPACE + CHAR_NBSP + CHAR_NNBSP + "\u2007\u2008\u2009\u200a" + CHAR_TAB
                    + "".join(chr(code) for code in range(0x2000, 0x2007)) + "\u205f\u3000")
FULLWIDTH_DIGIT_CHARS = "".join(chr(0xFF10 + value) for value in range(10))
FULLWIDTH_DIGIT_NAMES = tuple(f"uni{0xFF10 + value:04X}" for value in range(10))
APOSTROPHE_LIKE = {"quoteleft": "\u2018", "quoteright": "\u2019"}


def codepoint_glyph_name(code_point):
    """Return the AGL-style glyph name of a code point: uniXXXX, or uXXXXX above the BMP.

    Args:
        code_point: integer code point.
    """
    try:
        return f"uni{code_point:04X}" if code_point <= 0xFFFF else f"u{code_point:05X}"
    except Exception as error:
        raise RuntimeError(f"codepoint_glyph_name({code_point}) failed: {error}") from error


# RT4-A: look-alike characters get visible glyphs, so they stay in the run (no
# fallback split) and never compute. Each one is a bad predecessor of A like every covered glyph.
# Operator look-alikes (A4): `2·3+4=`, `10–3+2=`, `1⁄2+1=` showed the last link alone.
LOOKALIKE_OPERATOR_CHARS = "\u00b7\u22c5\u2219\u2044\u2215\u2217\u2715\u2a2f\uff0b\uff0d\uff0a\uff0f"
# Dashes used as a minus (A3/A4): U+2010-2015 and the small hyphen-minus U+FE63.
DASH_CHARS = "".join(chr(code) for code in range(0x2010, 0x2016)) + "\ufe63"
CHAR_FULLWIDTH_EQUAL = "\uff1d"
# Currency signs (A3): `5+3=$9` and `5+3= €9` are written answers. '$' is ASCII and already covered.
CHAR_DOLLAR = "$"
CURRENCY_CHARS = CHAR_DOLLAR + "\u20ac\u00a3\u00a5\u00a2\u20b9\u20a9\u20bd"
# Negated relations (A2): HarfBuzz decomposed an uncovered U+2260 into '=' + U+0338 and computed.
NEGATED_RELATION_CHARS = "\u2260\u226e\u226f"
# A modifier apostrophe used as a thousands separator (`1ʼ000+1=`).
# RT5-A3: full-width, ideographic, Arabic and leader points and separators. A Chinese IME types
# `1，000+1=` and a Japanese one `1．5+2=`; with v2's decimals a reader takes them as numbers. They
# are covered and never a point or a digit-group separator: `1．5+2=`, `12，345+1=` and `1+1=．5` show
# nothing. The point look-alikes also act as a point in the written-answer guards (`1+1= -．5`).
POINT_LOOKALIKE_CHARS = "\uff0e\u066b\u2024\ufe52"
DIGIT_SEPARATOR_LOOKALIKE_CHARS = "\uff0c\u066c\u3001\u3002\u060c\ufe50\u201a"
SEPARATOR_LOOKALIKE_CHARS = "\u02bc" + POINT_LOOKALIKE_CHARS + DIGIT_SEPARATOR_LOOKALIKE_CHARS
# Math signs, primes and number suffixes (RT4-C): `√4+1=5`, `4′30+1=31`, `±2+1=` showed a result.
MATH_SIGN_CHARS = "\u221a\u221b\u221c\u00b1\u2213\u2032\u2033\u2034\u00b0\u2030"
# Digits of other notations (A9): drawn like the matching digit, never computed. They are
# digit-like everywhere a guard reads a digit: `𝟏 000+1=`, `2+2=𝟓`, `2+2= ٥` stay untouched.
MATH_DIGIT_FIRST = 0x1D7CE
MATH_DIGIT_STYLES = 5
MATH_DIGIT_CHARS = "".join(chr(MATH_DIGIT_FIRST + index) for index in range(10 * MATH_DIGIT_STYLES))
SUPERSCRIPT_DIGIT_CHARS = "\u2070\u00b9\u00b2\u00b3" + "".join(chr(code) for code in range(0x2074, 0x207A))
SUBSCRIPT_DIGIT_CHARS = "".join(chr(code) for code in range(0x2080, 0x208A))
ARABIC_INDIC_DIGIT_CHARS = "".join(chr(code) for code in range(0x0660, 0x066A))
EXTENDED_ARABIC_INDIC_DIGIT_CHARS = "".join(chr(code) for code in range(0x06F0, 0x06FA))
DEVANAGARI_DIGIT_CHARS = "".join(chr(code) for code in range(0x0966, 0x0970))
# Circled numbers 0..20 (`①3+4=` read 13+4=7 in Regular).
CIRCLED_NUMBER_CHARS = "\u24ea" + "".join(chr(code) for code in range(0x2460, 0x2474))
FOREIGN_DIGIT_CHARS = (MATH_DIGIT_CHARS + SUPERSCRIPT_DIGIT_CHARS + SUBSCRIPT_DIGIT_CHARS
                       + ARABIC_INDIC_DIGIT_CHARS + EXTENDED_ARABIC_INDIC_DIGIT_CHARS + DEVANAGARI_DIGIT_CHARS
                       + CIRCLED_NUMBER_CHARS)
FOREIGN_DIGIT_NAMES = tuple(codepoint_glyph_name(ord(character)) for character in FOREIGN_DIGIT_CHARS)
LOOKALIKE_CHARS = (LOOKALIKE_OPERATOR_CHARS + DASH_CHARS + CHAR_FULLWIDTH_EQUAL + CURRENCY_CHARS[1:]
                   + NEGATED_RELATION_CHARS + SEPARATOR_LOOKALIKE_CHARS + MATH_SIGN_CHARS)
LOOKALIKE_GLYPH_NAMES = {codepoint_glyph_name(ord(character)): character for character in LOOKALIKE_CHARS}


def code_point_chars(*code_points_or_ranges):
    """Return the characters of the given code points and ranges, in order, as one string.

    Args:
        code_points_or_ranges: integers and range objects.
    """
    try:
        characters = []
        for item in code_points_or_ranges:
            characters.extend(chr(code) for code in (item if isinstance(item, range) else (item,)))
        return "".join(characters)
    except Exception as error:
        raise RuntimeError(f"code_point_chars failed: {error}") from error


# RT5-A2: characters that end a math operand or a word are covered by inert glyphs. Uncovered, a
# browser shapes them in a fallback font, so the sign or digit after them starts a new run:
# `π-0.14+1=` showed 0.86, `½-1+1=` showed 0. Covered, they draw plainly, never compute, and are
# bad predecessors of A like every other covered glyph.
# Number forms are also digit-like for every guard (like the foreign digits): `1+1=½` reads 2½,
# `½ 3+5=` reads ½ 3 + 5.
VULGAR_FRACTION_CHARS = code_point_chars(range(0x00BC, 0x00BF), range(0x2150, 0x2160), 0x2189)
ROMAN_NUMERAL_CHARS = code_point_chars(range(0x2160, 0x2189))
CHAR_INFINITY = "\u221e"
NUMBER_FORM_CHARS = VULGAR_FRACTION_CHARS + ROMAN_NUMERAL_CHARS + CHAR_INFINITY
NUMBER_FORM_NAMES = tuple(codepoint_glyph_name(ord(character)) for character in NUMBER_FORM_CHARS)
# Greek (with tonos, and the letter-like symbols ϐ ϑ ϕ ϖ ϰ ϱ ϵ ...) and Cyrillic letters (U+0400-045F, Ґ ґ).
GREEK_LETTER_CHARS = code_point_chars(0x0386, range(0x0388, 0x038B), 0x038C, range(0x038E, 0x03A2),
                                      range(0x03A3, 0x03CF), range(0x03D0, 0x03D7), range(0x03F0, 0x03F6))
CYRILLIC_LETTER_CHARS = code_point_chars(range(0x0400, 0x0460), 0x0490, 0x0491)
SCRIPT_LETTER_CHARS = GREEK_LETTER_CHARS + CYRILLIC_LETTER_CHARS
# Full-width and half-width punctuation and brackets (U+FF0A-FF0F, FF1D are look-alikes above).
FULLWIDTH_PUNCTUATION_CHARS = code_point_chars(range(0xFF01, 0xFF0A), 0xFF1A, 0xFF1B, 0xFF1C, 0xFF1E, 0xFF1F,
                                               0xFF20, range(0xFF3B, 0xFF41), range(0xFF5B, 0xFF61))
HALFWIDTH_PUNCTUATION_CHARS = code_point_chars(range(0xFF61, 0xFF66))
# Curly and low quotes, guillemets, the Greek ano teleia and the ellipsis (U+2018/2019 are covered).
QUOTE_PUNCTUATION_CHARS = "\u201b\u201c\u201d\u201e\u201f\u00ab\u00bb\u2039\u203a\u2026\u0387"
# RT6-A A2 / RT6-B B2 (v3.0): the combining enclosing keycap and VS16 (emoji presentation selector) of a keycap
# sequence `1️⃣` are inert glyphs too. Uncovered, U+20E3 was a valid left boundary in Regular (`1⃣000/7=` showed
# 000/7=0) and VS16 was transparent to HarfBuzz's context matching (`1️000/7=` showed 1000/7). Covered, both are
# bad predecessors like every covered glyph: `1⃣000/7=`, `1⃣+1=`, `1️000/7=` show nothing. VS16 has no
# outline and no advance (it only selects a presentation); the keycap is drawn as a key frame.
CHAR_COMBINING_KEYCAP = "\u20e3"
CHAR_EMOJI_PRESENTATION_SELECTOR = "\ufe0f"
KEYCAP_CHARS = CHAR_COMBINING_KEYCAP + CHAR_EMOJI_PRESENTATION_SELECTOR
ZERO_ADVANCE_INERT_CHARS = CHAR_EMOJI_PRESENTATION_SELECTOR
INERT_TEXT_CHARS = (NUMBER_FORM_CHARS + SCRIPT_LETTER_CHARS + FULLWIDTH_PUNCTUATION_CHARS
                    + HALFWIDTH_PUNCTUATION_CHARS + QUOTE_PUNCTUATION_CHARS + KEYCAP_CHARS)
INERT_TEXT_GLYPH_NAMES = {codepoint_glyph_name(ord(character)): character for character in INERT_TEXT_CHARS}
# Glyphs drawn on a full-width (1000 unit) advance.
FULLWIDTH_ADVANCE_CHARS = (FULLWIDTH_DIGIT_CHARS + "\uff0b\uff0d\uff0a\uff0f" + CHAR_FULLWIDTH_EQUAL
                           + FULLWIDTH_PUNCTUATION_CHARS + "\uff0c\uff0e\u3001\u3002")
GLYPH_COMBINING_MARK = "combiningmark"
COMBINING_MARK_RANGE = range(0x0300, 0x0370)
# RT7 F1 (v3.0): HarfBuzz's hidden default-ignorables. HarfBuzz marks the Mongolian free variation selectors
# FVS1..FVS3 (U+180B..U+180D), FVS4 (U+180F, from the HarfBuzz release whose is_default_ignorable includes it; 15.2.0
# here, not 14.2.1) and the TAG characters (U+E0020..U+E007F) as hidden: GSUB matching does NOT skip them, but they
# are drawn with no outline and no advance. Uncovered, each one was an invisible boundary inside one run:
# `1234\u180b5678+1=` drew 12345678+1=5679 and `2+2=\u180b5` drew 2+2=45, in both styles. Covered, they are bad
# predecessors and guards after '=' like the other inert glyphs (VS16 above), through ONE shared glyph with no
# outline and no advance (many code points, one glyph, like the combining marks). CGJ (U+034F), the fourth hidden
# character, is already covered by the combining-mark glyph.
GLYPH_HIDDEN_IGNORABLE = "hiddenignorable"
HIDDEN_IGNORABLE_CHARS = code_point_chars(range(0x180B, 0x180E), 0x180F, range(0xE0020, 0xE0080))
# Space runs of ANY length are looked through (no bound): `1 000+1=` (a digit, spaces, then A) is
# not an expression, and `2+2= 5` ('=', spaces, then a digit) is left untouched. Two state glyphs
# carry the answer along a run so each decision reads only the adjacent glyph (D40): TAG marks
# every space that has a digit to its right across spaces (GLYPH_SPACE_BEFORE_DIGIT, right to
# left); CONFIRM marks every space that has a digit to its left across spaces
# (GLYPH_SPACE_AFTER_DIGIT, left to right). Both keep the space advance and an empty outline.
GLYPH_SPACE_BEFORE_DIGIT = "spG"
GLYPH_SPACE_AFTER_DIGIT = "spD"
# RT5-A1: TAG marks every space of a run that ends right before a tagged sign (`(2+3) -3+5=`), right to
# left; CONFIRM turns each one into a space (the glyph before the run is a hard boundary, so the
# signed chain may start) or into spD (it may not). It never survives a finished CONFIRM.
GLYPH_SPACE_BEFORE_SIGN = "spS"
SPACE_STATE_GLYPHS = (GLYPH_SPACE_BEFORE_DIGIT, GLYPH_SPACE_AFTER_DIGIT, GLYPH_SPACE_BEFORE_SIGN)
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
    # RT4-A: look-alikes, then the foreign digits (one contiguous glyph-ID range, class FOREIGN_DIGIT).
    **LOOKALIKE_GLYPH_NAMES,
    **dict(zip(FOREIGN_DIGIT_NAMES, FOREIGN_DIGIT_CHARS)),
    # RT5-A2: number forms, Greek and Cyrillic letters, full-width punctuation, quotes (inert).
    **INERT_TEXT_GLYPH_NAMES,
}

# Decision D42, widened by RT4-A3: '=' followed across spaces by one of these and then a
# digit is an answer already written down (`3-5=-2`, `7-9= -2`, `2+2=.5`, `7-9= –2`, `5+3= $9`): no
# result, like `2+2=4`. Directly after '=' EVERY visible glyph followed by a digit guards it
# (`5+3=$9`, `2+2=,5`, `1+1=>2`), see GUARD_VISIBLE in gsub_program.
# RT5-A3 adds the point and separator look-alikes (`1+1= ．5`).
SIGN_POINT_CHARS = (CHAR_PLUS + CHAR_HYPHEN + CHAR_MINUS + CHAR_PERIOD + DASH_CHARS + "\uff0b\uff0d" + CURRENCY_CHARS
                    + POINT_LOOKALIKE_CHARS + DIGIT_SEPARATOR_LOOKALIKE_CHARS)
# A point in `[sign] point digit` (D42, D-SYNTAX): the period and its RT5-A3 look-alikes (`1+1=-．5`).
POINT_LIKE_CHARS = CHAR_PERIOD + POINT_LOOKALIKE_CHARS
SIGN_POINT_GLYPHS = tuple(
    {**{character: name for name, character in RAW_GLYPH_CHARS.items()},
     **{character: name for name, character in TEXT_GLYPH_CHARS.items()}}[character]
    for character in SIGN_POINT_CHARS)
# RT4-A1: a space run that follows one of these cannot be the left boundary of A,
# like a run after a digit (D40): `1 + 2*3=` and `10 - 3+2=` showed the last link alone. '=' and
# its full-width look-alike are not in it: `1+1= 2+2=` computes both (D35).
SPACE_RUN_BLOCKER_CHARS = "".join(OPERATOR_CHARS.values()) + LOOKALIKE_OPERATOR_CHARS + DASH_CHARS + MATH_SIGN_CHARS
# A letter x / X used as "times" blocks the run after it when a blocker or a blocked space run
# stands right before it (`2 x 3+4=`, `2x 3+4=`): the same chain, one more context glyph.
TIMES_LETTER_CHARS = "xX"
# RT5-A1 (signed first operand after a space run): the glyph before the run must be a hard boundary.
# Hard: the start of the run, '=' (not one that itself follows a digit across spaces, RT5-A5), the
# punctuation that ends a clause (`Total: -3+5=`, `a, -3+5=`; not '.', which ends numbers and
# abbreviations, and not '!', a factorial), a character the font does not cover (a browser starts a
# new run there anyway), or a word of at least two letters (`Balance -3+5=`). A single letter is a
# variable (`x -1.5+0.5=`); so is a letter run that follows a digit or another non-word glyph within
# WORD_LOOKBACK_LETTERS letters (`2ab -3+5=`, `a+bc -3+5=`). Anything else (`) ] } ! | % ' "`, a
# digit, an operator, any symbol) is no boundary for a signed chain.
HARD_PUNCTUATION_CHARS = ",;:?"
WORD_LETTER_CHARS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz" + SCRIPT_LETTER_CHARS
WORD_LOOKBACK_LETTERS = 8

# Characters that, directly before the first digit of A, make the expression invalid in the
# loose font: every character the font covers except the spaces (a space is a valid boundary
# unless a digit precedes it). Characters the font does not cover never reach GSUB in the same
# run (browsers fall back to another font, which starts a new run).
BAD_PREDECESSOR_RAW_GLYPHS = (
    DIGIT_NAMES + (GLYPH_PERIOD, GLYPH_COMMA, GLYPH_EQUAL) + ALL_OPERATOR_GLYPHS
    + (GLYPH_LETTER_R, GLYPH_LETTER_E) + tuple(TEXT_GLYPH_CHARS) + (GLYPH_COMBINING_MARK, GLYPH_HIDDEN_IGNORABLE)
)

# Code points mapped by the cmap.
CMAP_ENTRIES = {
    **{ord(digit_char): DIGIT_NAMES[index] for index, digit_char in enumerate(DIGIT_CHARS)},
    **{ord(character): glyph_name for glyph_name, character in RAW_GLYPH_CHARS.items()},
    **{ord(character): glyph_name for glyph_name, character in TEXT_GLYPH_CHARS.items()},
    **{ord(character): GLYPH_SPACE for character in SPACE_LIKE_CHARS},
    **{code: GLYPH_COMBINING_MARK for code in COMBINING_MARK_RANGE},
    **{ord(character): GLYPH_HIDDEN_IGNORABLE for character in HIDDEN_IGNORABLE_CHARS},
}
SPACE_RUN_BLOCKER_GLYPHS = tuple(CMAP_ENTRIES[ord(character)] for character in SPACE_RUN_BLOCKER_CHARS)
TIMES_LETTER_GLYPHS = tuple(CMAP_ENTRIES[ord(character)] for character in TIMES_LETTER_CHARS)
HARD_PUNCTUATION_GLYPHS = tuple(CMAP_ENTRIES[ord(character)] for character in HARD_PUNCTUATION_CHARS)
WORD_LETTER_GLYPHS = tuple(CMAP_ENTRIES[ord(character)] for character in WORD_LETTER_CHARS)
POINT_LIKE_GLYPHS = tuple(CMAP_ENTRIES[ord(character)] for character in POINT_LIKE_CHARS)

# ---------------------------------------------------------------------------
# Display strings used by the test harness
# ---------------------------------------------------------------------------
DISPLAY_EMPTY = ""
DISPLAY_UNFINISHED = "\u2047"   # "??" marker: an internal state glyph leaked to the output
DISPLAY_PENDING = "\u25ae"   # a sealed result glyph not yet revealed: drawn as a solid block (D50)
# From this HarfBuzz version on, an ops abort stops EVERY later lookup and the running pass, Type 8
# included (RT4-B F1); before it, Type 8 passes always finish, so pending blocks never stay (D50).
HARFBUZZ_ABORT_STOPS_TYPE8 = (15, 2, 0)
DISPLAY_RESULT_MINUS = CHAR_HYPHEN
DISPLAY_REMAINDER = CHAR_LETTER_R
# D55 (v2.1): a repeating (repetend) result digit of a division is drawn with a bar over it; decoded text
# (testlib, outline decoder) writes it as the digit followed by U+0305 COMBINING OVERLINE.
CHAR_COMBINING_OVERLINE = "\u0305"
# The division forms a font (display map key DIVISION_FORM_KEY) or a test oracle uses. Display maps
# written before D55 have no key: their fonts show the remainder form.
DIVISION_FORM_KEY = "division_form"
DIVISION_FORM_DECIMAL = "decimal"
DIVISION_FORM_REMAINDER = "remainder"
DIVISION_FORMS = (DIVISION_FORM_DECIMAL, DIVISION_FORM_REMAINDER)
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
LOOKUP_PAD_OPERANDS = "PAD_OPERANDS"
# One FETCH pass per chain operand index t (D-CHAIN): FETCH_1 reads the last operand, FETCH_M the first.
LOOKUP_FETCH_PREFIX = "FETCH_"
LOOKUP_FETCH_PASSES = tuple(f"{LOOKUP_FETCH_PREFIX}{index}" for index in range(1, DEFAULT_CHAIN_OPERANDS + 1))
LOOKUP_NORMALIZE = "NORMALIZE"
LOOKUP_PAD_OPERAND_PREFIX = "PADOP_"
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
# RT4-C (C-2): display-only caps lookups. A font without smcp/pcap/c2sc/c2pc makes every browser
# SYNTHESIZE small caps, shaping each letter as its own scaled run, which splits `0x10+1=` into
# `0x` | `10+1=`. With the features present no synthesis happens. CAPS_LOWER maps a-z to the A-Z
# glyphs (smcp, pcap); CAPS_UPPER maps A-Z to themselves (c2sc, c2pc). Letters only, after REVEAL.
LOOKUP_CAPS_LOWER = "CAPS_LOWER"
LOOKUP_CAPS_UPPER = "CAPS_UPPER"
# D55 (v2.1): the remainder form of a division under ss02, after ZEROS and before SEAL. JOIN (Type 4) turns
# the hidden division point and its fraction digits into one hidden ligature; SPLIT (Type 2) expands it
# into the v2 glyphs hRem and the remainder digit, which SEAL and REVEAL show as usual. They work on hidden
# glyphs because a ligature is not atomic under a HarfBuzz >= 12 budget abort (the first component is
# replaced in place, the others stay): there the leftover is invisible and SEAL never runs.
LOOKUP_REMAINDER_FORM_JOIN = "REMFORM_JOIN"
LOOKUP_REMAINDER_FORM_SPLIT = "REMFORM_SPLIT"
CLOSURE_ANCHOR_GLYPH = "zero"
# The multiplication grid (decision D43, research/v2-multiply.md): Type 8 lookups only.
LOOKUP_MUL_FILL_A0 = "MUL_FILL_A0"
LOOKUP_MUL_FILL_A = "MUL_FILL_A"
LOOKUP_MUL_CSA = "MUL_CSA"
LOOKUP_MUL_CARRY = "MUL_CARRY"
LOOKUP_MUL_READ = "MUL_READ"
# v3.4 (research/mul-ripple.md): MUL_CSA's cell rule. ripple (the default) adds the carry of the right
# neighbour in the same row, which Type 8 has already rewritten (s = digit(j-1, k'+1) + a*b + carry(j, k'-1)),
# so every row is resolved inside MUL_CSA and MUL_CARRY is gone. csa is v3.3's carry-save grid
# (s = low(j-1, k'+1) + a*b + high(j-1, k'), then MUL_CARRY on the top row): `--mul-grid csa --variant-name X`.
# v4 (D67, research/v4-mul-register.md): register (the default) replaces the grid by a running-total register of
# 2N+1 cells after '=' (mul_register.py); ripple is v3.4's grid (`--mul-grid ripple --variant-name X`).
MUL_GRID_REGISTER = "register"
MUL_GRID_RIPPLE = "ripple"
MUL_GRID_CSA = "csa"
MUL_GRID_CHOICES = (MUL_GRID_REGISTER, MUL_GRID_RIPPLE, MUL_GRID_CSA)
DEFAULT_MUL_GRID = MUL_GRID_REGISTER
# v4 (D67): the engines a shipped-name build may use; ripple stays so that `--mul-grid ripple` rebuilds
# the v3.4 / v4-merge80 fonts byte for byte (csa still needs --variant-name).
MUL_GRID_SHIPPED_NAME = (MUL_GRID_REGISTER, MUL_GRID_RIPPLE)
DISPLAY_KEY_MUL_GRID = "mul_grid"
DISPLAY_KEY_MUL_ORDER = "mul_order"
# Set by build_font before the inventory and the FEA are made: the grid mode, and the MUL_CSA rule keys of a
# --mul-order file (None: the fixed default order, gsub_program.default_ripple_keys).
# "digits" is N of the build (the register's lookups depend on it; mul_register.lookup_names).
MUL_GRID_STATE = {"mode": DEFAULT_MUL_GRID, "order": None, "digits": DEFAULT_MAX_DIGITS}
# Rule keys of the ripple MUL_CSA subtables (research/mul-ripple.md section 4): full:c{C}:d{D} reads the
# right neighbour's carry C and the previous row's digit D; row0:c{C} is the fallback of a row with no
# previous row. Only row0:c{C} after every full:c{C}:d* keeps the program's meaning (exclusivity).
MUL_KEY_FULL_TEMPLATE = "full:c{carry}:d{digit}"
MUL_KEY_ROW0_TEMPLATE = "row0:c{carry}"
MUL_KEY_SEPARATOR = ":"
MUL_KEY_KIND_FULL = "full"
MUL_KEY_KIND_ROW0 = "row0"
# Ripple MUL_CSA: class MCARRY_{C} holds every glyph that passes carry C to its left neighbour.
MUL_RIPPLE_CARRY_CLASS_PREFIX = "MCARRY_"
# The shipped MUL_CSA order (mul-freq, research/mul-ripple.md section 4): the 110 keys, most often met first, tuned
# on a 60/25/15 mix of random 1..20-digit, 1..6-digit and 20x20 lines. build_font --mul-order PATH replaces it.
DEFAULT_MUL_ORDER_PATH = os.path.join(SOURCE_DIR, "mul_order.json")
# The ripple grid's lookups (shipped) and v3.3's carry-save grid (csa builds and the pre-D50 control font).
MUL_GRID_LOOKUPS = (LOOKUP_MUL_FILL_A0, LOOKUP_MUL_FILL_A, LOOKUP_MUL_CSA, LOOKUP_MUL_READ)
MUL_GRID_LOOKUPS_CSA = (LOOKUP_MUL_FILL_A0, LOOKUP_MUL_FILL_A, LOOKUP_MUL_CSA, LOOKUP_MUL_CARRY, LOOKUP_MUL_READ)
# The single-frame (v2) pipeline. The shipped fonts are tiered (v3, D56): TOP_LEVEL_LOOKUPS below.
CHAIN_TOP_LEVEL_LOOKUPS = (
    LOOKUP_GLUE, LOOKUP_TAG, LOOKUP_CONFIRM, LOOKUP_PAD_OPERANDS, LOOKUP_PAD, LOOKUP_COPY_A,
) + LOOKUP_FETCH_PASSES + (LOOKUP_NORMALIZE,) + MUL_GRID_LOOKUPS + (
    LOOKUP_LOCAL, LOOKUP_RIPPLE, LOOKUP_REMAINDER, LOOKUP_ZEROS, LOOKUP_REMAINDER_FORM_JOIN,
    LOOKUP_REMAINDER_FORM_SPLIT, LOOKUP_SEAL, LOOKUP_REVEAL, LOOKUP_BEADS,
    LOOKUP_CAPS_LOWER, LOOKUP_CAPS_UPPER, LOOKUP_CLOSURE,
)
# Lookups registered under the optional display features instead of rlig (D39, RT4-C C-2, D55). The ss02
# pair runs before SEAL (it picks the form of a still hidden result); the others run after REVEAL.
DISPLAY_LOOKUPS = (LOOKUP_REMAINDER_FORM_JOIN, LOOKUP_REMAINDER_FORM_SPLIT, LOOKUP_BEADS, LOOKUP_CAPS_LOWER,
                   LOOKUP_CAPS_UPPER)
# Forward lookups that may still be running when a HarfBuzz budget abort happens. SEAL is the
# last forward pass; REVEAL (Type 8) shows digits only next to a sealed '=' (D33 fail-closed).
CHAIN_FORWARD_LOOKUPS = (
    LOOKUP_GLUE, LOOKUP_CONFIRM, LOOKUP_PAD_OPERANDS, LOOKUP_PAD, LOOKUP_COPY_A, LOOKUP_LOCAL,
    LOOKUP_REMAINDER, LOOKUP_ZEROS, LOOKUP_SEAL,
)
# FETCH_t reads operand t of a + / - chain with operands 1..t-1 hidden (decisions D36, D-CHAIN): the
# operand glyphs already read are in the GDEF ligature class and FETCH_t carries this lookup flag,
# so every rod is a constant number of visible glyphs after its digit, whatever the other lengths.
LOOKUP_FLAG_IGNORE_LIGATURES = "IgnoreLigatures"
# The fill and read views of the multiplication grid (D43) also hide GDEF marks: the B row heads
# are ligatures, the blank cells of rows above row 0 and the carry-save body cells are marks.
LOOKUP_FLAG_GRID_VIEW = "IgnoreLigatures IgnoreMarks"
# v3 tiered + / - rods (D56, research/v3-tiers-v2.md), the default since v3.0 (W1 = 20): PAD gives every
# chain only the short tier (R1 = W1 + F + 1 rods), FETCH_1..FETCH_M read it, an expression whose integer
# part is longer than W1 gets the rest of the frame from EXPAND, UNHIDE makes the operands readable again,
# and FETCH_1L..FETCH_ML read the columns R1+1..R+1. `build_font.py --tier1-digits 0` builds the v2
# single frame (None here) for comparisons.
DEFAULT_TIER1_DIGITS = 20
UNTIERED_TIER1_ARGUMENT = 0
LOOKUP_EXPAND = "EXPAND"
LOOKUP_UNHIDE = "UNHIDE"
LOOKUP_FETCH_LONG_SUFFIX = "L"
LOOKUP_FETCH_LONG_PASSES = tuple(f"{name}{LOOKUP_FETCH_LONG_SUFFIX}" for name in LOOKUP_FETCH_PASSES)
# Derived from the single-frame lists, so every change to them (e.g. D55's ss02 pair before SEAL) carries over:
# EXPAND, UNHIDE and FETCH_1L..FETCH_ML follow the last short FETCH; EXPAND and UNHIDE are forward passes.
_LAST_SHORT_FETCH = CHAIN_TOP_LEVEL_LOOKUPS.index(LOOKUP_FETCH_PASSES[-1]) + 1
TIERED_TOP_LEVEL_LOOKUPS = (CHAIN_TOP_LEVEL_LOOKUPS[:_LAST_SHORT_FETCH] + (LOOKUP_EXPAND, LOOKUP_UNHIDE)
                            + LOOKUP_FETCH_LONG_PASSES + CHAIN_TOP_LEVEL_LOOKUPS[_LAST_SHORT_FETCH:])
_AFTER_COPY_A = CHAIN_FORWARD_LOOKUPS.index(LOOKUP_COPY_A) + 1
TIERED_FORWARD_LOOKUPS = (CHAIN_FORWARD_LOOKUPS[:_AFTER_COPY_A] + (LOOKUP_EXPAND, LOOKUP_UNHIDE)
                          + CHAIN_FORWARD_LOOKUPS[_AFTER_COPY_A:])
# The shipped fonts' forward lists (tiered since v3.0); TOP_LEVEL_LOOKUPS (with `=?`'s REVEAL_EQ) follows the
# v3 item 2.8 constants below.
FORWARD_LOOKUPS = TIERED_FORWARD_LOOKUPS
# Key of the display map that lists the top-level lookups of a build (tests name truncated fonts by it).
DISPLAY_KEY_TOP_LEVEL_LOOKUPS = "top_level_lookups"
DISPLAY_KEY_TIER1_DIGITS = "tier1_digits"


def forward_lookups(tier1_digits=None):
    """Return the forward (Type 1/2/6) top-level lookup names, in order, of a build with or without tiers.

    Args:
        tier1_digits: W1 of a tiered build, or None for the single-frame (v2) pipeline.
    """
    try:
        names = CHAIN_FORWARD_LOOKUPS if tier1_digits is None else TIERED_FORWARD_LOOKUPS
        if MUL_GRID_STATE["mode"] == MUL_GRID_REGISTER:
            # v4 (D67): the register's SHIFT and XB passes are forward passes, between NORMALIZE and LOCAL.
            local_at = names.index(LOOKUP_LOCAL)
            names = names[:local_at] + mul_register_forward_lookups() + names[local_at:]
        return names
    except Exception as error:
        raise RuntimeError(f"forward_lookups({tier1_digits}) failed: {error}") from error


def mul_register_places(max_digits=None):
    """Return the places p = 0 .. N-1 of the register (v4, D67): one per possible digit of B.

    Args:
        max_digits: N, or None for the build's N (MUL_GRID_STATE["digits"]).
    """
    try:
        return range(MUL_GRID_STATE["digits"] if max_digits is None else max_digits)
    except Exception as error:
        raise RuntimeError(f"mul_register_places({max_digits}) failed: {error}") from error


def mul_register_place_lookups(place):
    """Return the top-level lookup names of one register place, in order: (SHIFT_p,) XB_p, ACC_p.

    Args:
        place: p (place 0 has no SHIFT: the window is where LOAD_A put it).
    """
    try:
        names = [MULR_SHIFT_TEMPLATE.format(place=place)] if place else []
        return tuple(names + [MULR_XB_TEMPLATE.format(place=place), MULR_ACC_TEMPLATE.format(place=place)])
    except Exception as error:
        raise RuntimeError(f"mul_register_place_lookups({place}) failed: {error}") from error


def mul_register_lookups(max_digits=None):
    """Return the register's top-level lookup names in LookupList order (v4, D67).

    Args:
        max_digits: N, or None for the build's N.
    """
    try:
        names = [LOOKUP_MULR_LOAD_A, LOOKUP_MULR_B_OPEN]
        for place in mul_register_places(max_digits):
            names += mul_register_place_lookups(place)
        return tuple(names + [LOOKUP_MULR_READ])
    except Exception as error:
        raise RuntimeError(f"mul_register_lookups({max_digits}) failed: {error}") from error


def mul_register_forward_lookups(max_digits=None):
    """Return the register's forward (Type 1 / 6) lookup names in order: B_OPEN, XB_0, SHIFT_1, XB_1, ...

    Args:
        max_digits: N, or None for the build's N.
    """
    try:
        return tuple(name for name in mul_register_lookups(max_digits)
                     if name == LOOKUP_MULR_B_OPEN
                     or name.startswith((MULR_SHIFT_TEMPLATE.split("{")[0], MULR_XB_TEMPLATE.split("{")[0])))
    except Exception as error:
        raise RuntimeError(f"mul_register_forward_lookups({max_digits}) failed: {error}") from error


GDEF_CLASS_BASE = "base"
GDEF_CLASS_LIGATURE = "ligature"
GDEF_CLASS_MARK = "mark"
LOOKUP_REMAINDER_INSERT = "REM_INSERT"

# ---------------------------------------------------------------------------
# Multiplication grid glyph families (decision D43, research/v2-multiply.md)
# ---------------------------------------------------------------------------
# A row of N+1 cells (k' = N .. 0, left to right) follows every confirmed B digit of x:
#   L  row 0 (b_0, next to '='), when B has 2 or more digits
#   M  a middle row (b_1 .. b_{q-2})
#   T  the top row (b_{q-1}, next to the operator), when B has 2 or more digits
#   U  the only row, when B has one digit
MUL_ROW_LOW = "L"
MUL_ROW_MIDDLE = "M"
MUL_ROW_TOP = "T"
MUL_ROW_SINGLE = "U"
MUL_ROW_KINDS = (MUL_ROW_LOW, MUL_ROW_MIDDLE, MUL_ROW_TOP, MUL_ROW_SINGLE)
# Cell kinds after FILL:
#   R  body cell of a non-top row (its carry-save state is a GDEF mark: hidden from READ)
#   Q  tail cell (k' = 0) of a non-top row: its low digit is a final product digit
#   P  cell of the top / single row: read by READ (resolved by CARRY in a csa build; ripple resolves it in CSA)
MUL_CELL_BODY = "R"
MUL_CELL_TAIL = "Q"
MUL_CELL_TOP = "P"
MUL_CELL_KINDS = (MUL_CELL_BODY, MUL_CELL_TAIL, MUL_CELL_TOP)
# Blank cells inserted by PAD. Lb / Lt / U are read by FILL_A0 (GDEF base); Mb / Mt / T are
# filled from the row to their right by FILL_A (GDEF mark, so FILL_A0's view skips them).
MUL_BLANK_LOW_BODY = "Lb"
MUL_BLANK_LOW_TAIL = "Lt"
MUL_BLANK_MIDDLE_BODY = "Mb"
MUL_BLANK_MIDDLE_TAIL = "Mt"
MUL_BLANK_TOP = "T"
MUL_BLANK_SINGLE = "U"
MUL_BLANKS_READING_A = (MUL_BLANK_LOW_BODY, MUL_BLANK_LOW_TAIL, MUL_BLANK_SINGLE)
MUL_BLANKS_READING_ROW = (MUL_BLANK_MIDDLE_BODY, MUL_BLANK_MIDDLE_TAIL, MUL_BLANK_TOP)
MUL_BLANK_TO_CELL = {
    MUL_BLANK_LOW_BODY: MUL_CELL_BODY, MUL_BLANK_LOW_TAIL: MUL_CELL_TAIL, MUL_BLANK_SINGLE: MUL_CELL_TOP,
    MUL_BLANK_MIDDLE_BODY: MUL_CELL_BODY, MUL_BLANK_MIDDLE_TAIL: MUL_CELL_TAIL, MUL_BLANK_TOP: MUL_CELL_TOP,
}
MUL_PREFIX_B_CONFIRMED = "bx"   # bx{row kind}{v}: confirmed B digit of x, GDEF ligature (row head)
MUL_PREFIX_BLANK = "xb"         # xb{blank kind}{b}
MUL_PREFIX_FILLED = "xf"        # xf{cell kind}_{a}_{b}
MUL_PREFIX_SUM = "xs"           # xs{cell kind}_{low}_{high}: carry-save pair
MUL_PREFIX_CARRIED = "xc"       # xc_{digit}_{carry}_{high}: top row after CARRY (csa builds only)
MUL_PREFIX_ROD_DIGIT = "xr"     # xr{v}: product rod holding digit v (READ)
GLYPH_EQ_MUL = "eqX"            # confirmed '=' of a multiplication
GLYPH_ROD_MUL = "rodX"          # empty product rod
GLYPH_TOP_ROD_MUL = "topX"      # rod of column 2N: overflow detector (B longer than N digits)
GLYPH_OVERFLOW_MUL = "ovfX"

# ---------------------------------------------------------------------------
# v4 (D67, research/v4-mul-register.md): the running-total register of x (mul_register.py, --mul-grid register)
# ---------------------------------------------------------------------------
LOOKUP_MULR_LOAD_A = "MUL_LOAD_A"           # Type 8, grid view: register cells read A (window M, above it Z)
LOOKUP_MULR_B_OPEN = "MUL_B_OPEN"           # Type 1: the B digits (ligatures for LOAD_A) -> base mBo{v}
LOOKUP_MULR_READ = "MUL_REG_READ"           # Type 8: completion chain from END; '=' -> eqXV only when all final
MULR_SHIFT_TEMPLATE = "MUL_SHIFT_{place}"   # Type 6 F2: a moves one cell up, the bottom cell retires
MULR_XB_TEMPLATE = "MUL_XB_{place}"         # Type 6 F2, grid view: takes b_{p-1} out, the window reads b_p
MULR_ACC_TEMPLATE = "MUL_ACC_{place}"       # Type 8: s = r + x*a + carry-in, one subtable per carry-in
MULR_NESTED_X_TEMPLATE = "MULR_X{value}"        # nested: M -> P (x = value)
MULR_NESTED_XL_TEMPLATE = "MULR_XL{value}"      # nested: M -> L (x = value, last place)
MULR_NESTED_SHIFT_TEMPLATE = "MULR_SHIFT{value}"  # nested: C -> M (a = value), Z -> M (a = 0)
LOOKUP_MULR_RETIRE = "MULR_RETIRE"              # nested: C -> F (final digit)
LOOKUP_MULR_TAKE_B = "MULR_TAKE_B"              # nested: mBo{v} -> mBd{v} (b_{p-1} is used up)
MULR_PREFIX_B_OPEN = "mBo"      # mBo{v}: B digit not used yet (GDEF base, draws v)
MULR_PREFIX_B_DONE = "mBd"      # mBd{v}: B digit already used (GDEF ligature, draws v)
MULR_PREFIX_WINDOW = "mM"       # mM{a}_{r}: window cell waiting for x (a of A, running digit r)
MULR_PREFIX_PRODUCT = "mP"      # mP{x}_{a}_{r}: window cell with x = b_p
MULR_PREFIX_LAST = "mL"         # mL{x}_{a}_{r}: the same at B's top place
MULR_PREFIX_CARRIED = "mC"      # mC{c}_{a}_{d}: after ACC: carry out c, a, digit d
MULR_PREFIX_FINAL = "mF"        # mF{d}: retired cell, final digit d
MULR_PREFIX_KEPT = "mK"         # mK{c}_{d}: cell of the top place after ACC (final digit d, carry c kept)
GLYPH_MULR_ZERO = "mZ"          # zero cell above the window (GDEF mark)
GLYPH_MULR_BLANK = "mBL"        # unloaded low cell (cells N-1 .. 0)
GLYPH_MULR_BLANK_TOP = "mBLT"   # unloaded cell N (the window's top cell when |A| = N)
GLYPH_MULR_END = "mEND"         # closes the register
GLYPH_EQ_MUL_DONE = "eqXV"      # '=' of x once every register cell is final (MUL_REG_READ); SEAL seals from it
# Most subtables the x lane may use (LOAD_A, B_OPEN, SHIFT, XB, ACC, READ and their nested lookups, after
# compaction). build_font fails the build above it.
MULR_SUBTABLE_BUDGET = 310
DISPLAY_KEY_MUL_SUBTABLES = "mul_subtables"

# ---------------------------------------------------------------------------
# v3 item 2.1 (D58 draft, research/v3-div-v2.md): division by a multi-digit divisor
# ---------------------------------------------------------------------------
# In the shipped fonts since v3.0 (K = 2), K = 3 since v3.1 (DEFAULT_DIV_DIGITS); `--div-digits 0` builds without it.
# A / B with A of 1..N digits and B of 2..K digits runs on a grid of Type 8 passes: one phase block
# of five rows per digit of A (non-restoring trial rows 8B, +-4B, +-2B, +-B and one correction row),
# the first phase rightmost, so every read is a constant distance (research/v3-research.md §1). A
# one-digit B keeps the v2.1 path (exact decimal, D55). Display option (c) (the user's decision): the
# long division continues into KDIV_FRACTION_DIGITS fraction phases; the exact decimal (bar over the
# repetend) when the expansion ends or repeats within them, else the truncated digits and the cut
# marker `…`. Under ss02 every division shows `quotient r remainder`.
# The shipped fonts divide by up to K = 3 digits since v3.1 (K = 2 in v3.0, D58); `build_font.py --div-digits 0`
# builds one-digit division only (None here), for comparisons.
DEFAULT_DIV_DIGITS = 3
NO_DIV_GRID_ARGUMENT = 0
# v3-compact (research/v3-compact.md): the grid trims of research/v3-div-v2.md §7 (A unpadded for a grid
# division; no dividend glyph, row 1's c_0 carries the dividend digit). On in the shipped fonts since v3.1.
DEFAULT_DIV_TRIM = True
DISPLAY_KEY_DIV_TRIM = "div_trim"
KDIV_PREFIX_C0_BLANK = "kdvz"           # kdvz{d}: row 1's c_0 holding the dividend digit d (trim)
KDIV_PREFIX_C0_FILLED = "kdvzf"         # kdvzf{d}_{b}: the same after FILL_B (divisor digit b)
LOOKUP_KDIV_UNPAD_A = "KDIV_UNPAD_A"    # nested Type 1 (PAD_OPERANDS): aF{v}_{p} -> aV{v} (no padding)
# v3-compact: post-feaLib GSUB compaction (src/gsub_compact.py). off: the GSUB as feaLib writes it (v3.0);
# reverse: same-context Type 8 merges only; all (shipped since v3.1): also Type 6 format 3 runs -> format 2.
COMPACT_OFF = "off"
COMPACT_REVERSE = "reverse"
COMPACT_V3 = "v3"
COMPACT_ALL = "all"
COMPACT_CHOICES = (COMPACT_OFF, COMPACT_REVERSE, COMPACT_V3, COMPACT_ALL)
DEFAULT_COMPACT_GSUB = COMPACT_ALL
DISPLAY_KEY_COMPACT_GSUB = "compact_gsub"
DISPLAY_KEY_DIV_DIGITS = "div_digits"
# grid-b (research/grid-b.md, B0): the order of KDIV_CASCADE's subtables inside each group of mutually exclusive
# rules. v31: as v3.1 (carries -8..8, digits 0..9). frequency: the (operation, carry) tags and the digits most
# often met first (MEASURED over 300 random divisions, research/grid-b.md §2); the rules of a group are exclusive
# (disjoint neighbour and digit classes), so the order changes the time per glyph, never the output. Shipped
# (the default) since v3.2; `--grid-order v31 --variant-name ...` rebuilds the v3.1 order.
GRID_ORDER_V31 = "v31"
GRID_ORDER_FREQUENCY = "frequency"
GRID_ORDER_CHOICES = (GRID_ORDER_V31, GRID_ORDER_FREQUENCY)
DEFAULT_GRID_ORDER = GRID_ORDER_FREQUENCY
DISPLAY_KEY_GRID_ORDER = "grid_order"
KDIV_FREQUENT_TAGS = (("A", 0), ("A", 1), ("S", -1), ("S", 0), ("A", 2), ("S", -2), ("A", 3), ("S", -4),
                      ("S", -3), ("S", -6), ("S", -5), ("S", -7), ("A", 4), ("S", -8), ("I", 0))
KDIV_FREQUENT_DIGITS = (9, 0, 8, 6, 2, 4, 7, 1, 5, 3)
# speed-copy (research/speed-copy.md): how a grid division's null slots (t > |A|, v3-compact trim 1) are made.
# v32: KDIV_COPY's 11 rules of the slot all fail, each walking back across A, before its context-free fallback
# (v3.2). prepass: KDIV_NULLS, a forward Type 6 pass right before KDIV_COPY, tests once per slot whether KDIV_COPY
# would find A's padding or a digit at distance 2t (an ignore rule with KDIV_COPY's own context) and otherwise
# calls KDIV_NULL_SLOT; KDIV_COPY then meets only the slots that read a digit. chain: prepass, plus a first rule
# that nulls a slot whose left neighbour the pass has already nulled (no walk at all).
COPY_NULL_V32 = "v32"
COPY_NULL_PREPASS = "prepass"
COPY_NULL_CHAIN = "chain"
COPY_NULL_CHOICES = (COPY_NULL_V32, COPY_NULL_PREPASS, COPY_NULL_CHAIN)
DEFAULT_COPY_NULL = COPY_NULL_PREPASS
DISPLAY_KEY_COPY_NULL = "copy_null"
LOOKUP_KDIV_NULLS = "KDIV_NULLS"          # top-level Type 6 (copy_null prepass / chain), right before KDIV_COPY
LOOKUP_KDIV_NULL_SLOT = "KDIV_NULL_SLOT"  # nested Type 1 (KDIV_NULLS): kdslot{t} -> kdnull
KDIV_CLASS_WILD_NULL = "WILD_KNULL"       # KDIV_COPY's wildcard plus kdnull (KDIV_NULLS and KDIV_COPY)
KDIV_CLASS_COPY_SOURCE = "KCOPY_SOURCE"   # what a slot can read at distance 2t: A's padding or a digit aV{v}
KDIV_MIN_DIVISOR_DIGITS = 2
KDIV_TRIAL_WEIGHTS = (8, 4, 2, 1)
KDIV_ROW_TRIAL_KINDS = ("1", "2", "3", "4")
KDIV_ROW_CORRECTION = "5"
KDIV_ROW_FINAL = "F"           # the correction row of slot 1 and of every fraction phase: GDEF marks
KDIV_ROW_KINDS = KDIV_ROW_TRIAL_KINDS + (KDIV_ROW_CORRECTION, KDIV_ROW_FINAL)
KDIV_ROW_WEIGHT = {"1": 8, "2": 4, "3": 2, "4": 1, KDIV_ROW_CORRECTION: 1, KDIV_ROW_FINAL: 1}
KDIV_HEAD_KINDS = ("1", "2", "3", "4")
KDIV_OP_SUB = "S"
KDIV_OP_ADD = "A"
KDIV_OP_IDLE = "I"
KDIV_CARRY_MIN = -8
KDIV_CARRY_MAX = 8
KDIV_NEGATIVE_TOP_DIGIT = 5    # ten's complement over K+2 digits: a top digit >= 5 means negative
# Glyph name prefixes of the grid (all start with "kd": no clash with the shipped families).
KDIV_PREFIX_B_TAG = "kdT"           # kdT{v}_{p}: B digit with its position p from the right (TAG)
KDIV_PREFIX_B_FIRST = "kdF"         # kdF{v}_{p}: confirmed first (leftmost) B digit, nonzero
KDIV_PREFIX_B_FIRST_ZERO = "kdFz"   # kdFz{p}: confirmed first B digit 0
KDIV_PREFIX_B_CONFIRMED = "kdV"     # kdV{v}: confirmed B digit (GDEF ligature, keeps its look)
KDIV_GLYPH_B_ZERO_SO_FAR = "kdVz"   # confirmed B digit 0 with only zeros to its left
KDIV_GLYPH_B_PAD = "kdpad"          # B padding up to K digits (counts as 0)
KDIV_PREFIX_OPERATOR = "kdOp_"      # kdOp_{raw}: confirmed operator of a grid division
KDIV_GLYPH_EQ_TAG = "kdEqT"         # tagged '=' of A / B with 2..K digits of B
KDIV_GLYPH_EQ = "kdEq"              # confirmed '=' (B > 0)
KDIV_GLYPH_EQ_ZERO = "kdEq0"        # confirmed '=' (B = 0): shows E
KDIV_PREFIX_SLOT = "kdslot"         # kdslot{t}: slot t after the operator (reads A position t)
KDIV_PREFIX_COPIED = "kdcp"         # kdcp{v}: slot that read digit v
KDIV_PREFIX_COPIED_LAST = "kdcpL"   # kdcpL{v}: the same for slot 1 (its block has the final row)
KDIV_GLYPH_NULL = "kdnull"          # slot that read A's padding: no phase (GDEF mark)
KDIV_PREFIX_BLANK = "kdvb"          # kdvb{row}: blank cell
KDIV_PREFIX_BLANK_TOP = "kdvbt"     # kdvbt{row}: blank top cell (b = 0)
KDIV_PREFIX_FILLED = "kdvf"         # kdvf{row}_{b}: cell that knows its divisor digit
KDIV_PREFIX_DIVIDEND = "kddvd"      # kddvd{a}: the phase's dividend digit
KDIV_PREFIX_OUT = "kdvo"            # kdvo{d}_{op}{carry}: cell after CASCADE
KDIV_PREFIX_FINAL_OUT = "kdvF"      # kdvF{d}_{op}{carry}: final-row cell after CASCADE (GDEF mark)
KDIV_PREFIX_HEAD_BLANK = "kdhb"     # kdhb{r}: blank row head
KDIV_PREFIX_HEAD = "kdhd"           # kdhd{r}_{partial}_{sign}
KDIV_PREFIX_QUOTIENT_ROD = "kdqrod"  # kdqrod{p}: quotient rod of position p
KDIV_PREFIX_QUOTIENT_DIGIT = "kdqr"  # kdqr{v}
KDIV_GLYPH_REMAINDER_TOP = "kdrTop"  # becomes 'r' or a blank
KDIV_GLYPH_REMAINDER_ROD = "kdrrod"
KDIV_PREFIX_REMAINDER_DIGIT = "kdrr"  # kdrr{v}{flag}: flag n = a nonzero digit at or right of this rod
KDIV_FLAG_NONZERO = "n"
KDIV_FLAG_ZERO = "z"
# An empty result glyph: a leading zero of the remainder after 'r'. It is sealed and revealed like a
# digit, so a result is one unbroken run for SEAL and REVEAL; all three forms draw nothing (zero
# advance), so a cut result shows exactly one D51 block per character still to be revealed.
KDIV_HIDDEN_NULL = "hNull"
KDIV_SEALED_NULL = "hsNull"
KDIV_VISIBLE_NULL = "resNull"
KDIV_CARRY_NEGATIVE = "m"
LOOKUP_KDIV_COPY = "KDIV_COPY"
LOOKUP_KDIV_EXPAND = "KDIV_EXPAND"
LOOKUP_KDIV_FILL_B = "KDIV_FILL_B"
LOOKUP_KDIV_CASCADE = "KDIV_CASCADE"
LOOKUP_KDIV_QREAD = "KDIV_QREAD"
LOOKUP_KDIV_RREAD = "KDIV_RREAD"
# Display option (c): the fraction phases, the remainder comparisons and the fraction rods.
KDIV_FRACTION_DIGITS = 8            # F: fraction phases after the last integer phase
KDIV_GLYPH_EQ_REMAINDER = "kdEqR"   # confirmed '=' under ss02 (KDIV_FORM): the remainder form layout
KDIV_PREFIX_CELL = "kdc"            # kdc{v}_{e}: remainder cell after an EQ pass (e: equal so far)
KDIV_PREFIX_SUMMARY = "kdS"         # kdS{state}: the phase's c_K cell, which earlier remainder r_j equals
KDIV_PREFIX_DECISION = "kdD"        # kdD{state}: the phase's c_{K+1} cell, first event so far
KDIV_PREFIX_FRACTION_HOLDER = "kdfd"  # kdfd{v}{status}: a fraction phase's quotient holder with its status
KDIV_PREFIX_POINT_HOLDER = "kdpt"   # kdpt{status}: slot 1's quotient holder, integer (I) or not (F)
KDIV_GLYPH_POINT_ROD = "kdptrod"    # becomes the point or a blank
KDIV_PREFIX_FRACTION_ROD = "kdfrod"  # kdfrod{k}: fraction digit k
KDIV_GLYPH_MARKER_ROD = "kdmkrod"   # becomes the cut marker or a blank
KDIV_SUMMARY_NONE = "n"             # r_j matches no earlier remainder and is not 0
KDIV_SUMMARY_ZERO = "z"             # r_j = 0
KDIV_DECISION_PRE = "pre"           # no event at or before this phase
KDIV_DECISION_ZERO = "evZ"          # first event here: r_j = 0 (the decimal ends)
KDIV_DECISION_REPEAT = "ev"         # ev{p}: first event here: r_j = r_{j-p} (repetend of p digits)
KDIV_DECISION_POST = "post"         # the first event was at an earlier phase
KDIV_STATUS_HIDDEN = "H"            # fraction digit after the end of the shown decimal: blank
KDIV_STATUS_PLAIN = "P"             # shown digit
KDIV_STATUS_BARRED = "B"            # shown digit of the repetend
KDIV_STATUS_CUT = "C"               # last fraction digit, the expansion goes on: the marker follows
KDIV_STATUSES = (KDIV_STATUS_HIDDEN, KDIV_STATUS_PLAIN, KDIV_STATUS_BARRED, KDIV_STATUS_CUT)
KDIV_POINT_INTEGER = "I"
KDIV_POINT_FRACTION = "F"
# Barred digits v2.1 lacks (its repetends use 1..8 only); added to the hidden/sealed/visible families.
KDIV_EXTRA_BARRED_DIGITS = (0, 9)
# The cut marker (U+2026, drawn in the result style with the underline). Its sealed form draws three
# small blocks (GLYPH_PENDING_CUT), never a digit-sized block or a point, and decodes as
# DISPLAY_PENDING_CUT, so a cut REVEAL shows one block per hidden digit plus the pending marker.
KDIV_HIDDEN_CUT = "hCut"
KDIV_SEALED_CUT = "hsCut"
KDIV_VISIBLE_CUT = "resCut"
GLYPH_ELLIPSIS = "uni2026"
CHAR_ELLIPSIS = "\u2026"
GLYPH_PENDING_CUT = "pendingCut"
DISPLAY_PENDING_CUT = "\u22ef"     # decoded text of the sealed marker (one pending unit)
# Oracle form of a divisor of 2..K digits (testlib): exact decimal when the expansion ends or repeats
# within KDIV_FRACTION_DIGITS digits, else those digits truncated plus CHAR_ELLIPSIS.
DIVISION_FORM_CUT = "cut"
# v4 serial division (D68, decisions J1, J2, J5): a typed divisor of 4..20 digits shows the exact decimal when it ends
# within SERIAL_FRACTION_PLACES digits (no bars), else those digits truncated plus CHAR_ELLIPSIS.
DIVISION_FORM_LONG = "long"
LOOKUP_KDIV_FORM = "KDIV_FORM"      # ss02 only, between CONFIRM and PAD: kdEq -> kdEqR
LOOKUP_KDIV_EQ_PREFIX = "KDIV_EQ"   # KDIV_EQ0 (r_j = 0?), KDIV_EQ1 .. KDIV_EQ8 (r_j = r_{j-p}?)
LOOKUP_KDIV_DECIDE = "KDIV_DECIDE"
LOOKUP_KDIV_STATUS = "KDIV_STATUS"
LOOKUP_KDIV_FREAD = "KDIV_FREAD"
KDIV_GRID_LOOKUPS = (LOOKUP_KDIV_COPY, LOOKUP_KDIV_EXPAND, LOOKUP_KDIV_FILL_B, LOOKUP_KDIV_CASCADE,
                     LOOKUP_KDIV_QREAD, LOOKUP_KDIV_RREAD) + tuple(
    f"{LOOKUP_KDIV_EQ_PREFIX}{shift}" for shift in range(KDIV_FRACTION_DIGITS + 1)) + (
    LOOKUP_KDIV_DECIDE, LOOKUP_KDIV_STATUS, LOOKUP_KDIV_FREAD)
# Display-only lookups of a grid build (registered under ss02, not rlig).
KDIV_DISPLAY_LOOKUPS = (LOOKUP_KDIV_FORM,)
# grid-a (research/grid-a.md): a divisor-sized grid (`--div-grid sized`, variant builds only). A 2-digit
# divisor runs on K = 2 blocks (5K+14 = 24 glyphs) with its own operator, slot, cell and head-blank family
# (the `kd2` names); a 3-digit divisor keeps the K = 3 grid of v3.1. The two families share every CASCADE
# output, so from KDIV_SPACER on (a K = 2 final row gains one zero cell) both look the same to every later pass.
DIV_GRID_UNIFORM = "uniform"
DIV_GRID_SIZED = "sized"      # a separate small grid: K = 2 blocks, its own FILL_B rules and KDIV_CASCADE2
DIV_GRID_SHARED = "shared"    # K = 2 inside the K = 3 lookups: the K = 3 block with its top column a dummy
DIV_GRID_CHOICES = (DIV_GRID_UNIFORM, DIV_GRID_SIZED, DIV_GRID_SHARED)
# speed-dummy (research/speed-dummy.md): shared is the default build; uniform rebuilds v3.2's grid
# (`--div-grid uniform --variant-name ...`).
DEFAULT_DIV_GRID = DIV_GRID_SHARED
DISPLAY_KEY_DIV_GRID = "div_grid"
KDIV_GRID_STATE = {"mode": DEFAULT_DIV_GRID}   # set by build_font before the inventory and the FEA are made
KDIV_SMALL_DIGITS = 2                          # K of the small grid (|B| = 2)
KDIV_PREFIX_FAMILY = "kd"                      # every grid glyph name starts with it
KDIV_PREFIX_SMALL = "kd2"                      # the small grid's copy of a family: kdvb1 -> kd2vb1
KDIV_GLYPH_SPACER = "kd2sp"                    # leftmost glyph of a small final row (GDEF mark), -> kdvF0_I0
LOOKUP_KDIV_CASCADE_SMALL = "KDIV_CASCADE2"    # CASCADE of the small grid (marks: kdnull and the final cells)
LOOKUP_KDIV_SPACER = "KDIV_SPACER"             # Type 1: kd2sp -> a zero final cell (after both CASCADEs)
KDIV_GLYPH_DUMMY = "kd2x"                      # shared mode: c_{K+1} of a small block's non-final row
KDIV_GLYPH_DUMMY_FINAL = "kd2xF"               # shared mode: c_{K+1} of a small block's final row
KDIV_SIZED_LOOKUPS = (LOOKUP_KDIV_CASCADE_SMALL, LOOKUP_KDIV_SPACER)
# v4 serial long division (research/v4-div-serial.md, D68, v4 work in progress): `--div-path serial` (the default)
# replaces the K grid with one long-division register that walks 28 places (20 integer, 8 fraction) for every
# typed divisor of 2..20 digits; `--div-path grid` rebuilds v4-merge80's K = 3 grid byte for byte.
DIV_PATH_SERIAL = "serial"
DIV_PATH_GRID = "grid"
DIV_PATH_CHOICES = (DIV_PATH_SERIAL, DIV_PATH_GRID)
DEFAULT_DIV_PATH = DIV_PATH_SERIAL
DISPLAY_KEY_DIV_PATH = "div_path"
KDIV_PATH_STATE = {"path": DEFAULT_DIV_PATH}   # set by build_font before the inventory and the FEA are made
SERIAL_MAX_DIVISOR_DIGITS = 20      # typed divisor digits (leading zeros count); more shows nothing (J4)
SERIAL_SHORT_DIVISOR_DIGITS = 3     # typed 2..3 digits: v3.4's display with repetend bars; 4..20: no bars (J2)
SERIAL_INTEGER_PLACES = 20          # one place per dividend digit position
SERIAL_FRACTION_PLACES = 8          # = KDIV_FRACTION_DIGITS
SERIAL_PLACES = SERIAL_INTEGER_PLACES + SERIAL_FRACTION_PLACES
SERIAL_RAW_CELLS = SERIAL_MAX_DIVISOR_DIGITS + 1   # the register: B's digits and one leading zero
SERIAL_TRIAL_WEIGHTS = (5, 2, 2, 1)  # trial subtractions per place: 5B, 2B, 2B, B (digit = sum of the passes)
SERIAL_SNAPSHOT_DIGITS = 3          # remainder digits kept per phase for the repetend test (B < 1000)
SERIAL_SNAPSHOT_WIDTHS = (2, 3)     # typed divisor lengths with snapshots (2 holders + a zero cell, 3 holders)
SERIAL_GROUP_SIZE = 4               # a phase group in the comparison view: decision/summary cell, c2, c1, c0
# HarfBuzz skips a lookup when its coverage digest misses the buffer's: the v4 shared layout (glyph_blocks.py) gives
# the serial machine glyphs (category D) digest residues no other category uses (research/v4-div-serial.md).
SERIAL_LAYOUT_SUB_REGISTER = "C"   # v4 layout: the register and trial cells, D/C (div_serial.layout_categories)
SERIAL_LAYOUT_SUB_MACHINE = "S"    # v4 layout: the other serial machine glyphs, D/S
# Glyph names of the serial path (the front end reuses the grid's kd names where the meaning is the same).
SERIAL_PREFIX_B_TAG = "kdT"         # kdT{v}: tagged B digit (no position: the register needs none)
SERIAL_PREFIX_EQ_TAG = "kdEqT"      # kdEqT{b}: tagged '=' after a typed divisor of b digits
SERIAL_PREFIX_EQ = "kdEq"           # kdEq{b}: confirmed '=' (plain), b typed divisor digits
SERIAL_PREFIX_EQ_REMAINDER = "kdEqR"  # kdEqR{b}: confirmed '=' under ss02
SERIAL_GLYPH_RAW_CELL = "ksX"       # a raw register cell (PAD); it reads its divisor digit in KS_LOADB
SERIAL_PREFIX_LOADED_B = "ksxb"     # ksxb{d}: a raw cell that read divisor digit d
SERIAL_PREFIX_CELL = "ksc"          # ksc{b}{n}{r}: register cell (own divisor digit, right neighbour's, value)
SERIAL_PREFIX_TRIAL = "kst"         # kst{k}{b}{n}{r}: a cell during a trial subtraction (k: borrow in)
SERIAL_GLYPH_SLOT = "ksQ"           # queue glyph of an integer place (A's digit not loaded yet, or 0)
SERIAL_GLYPH_ZERO_SLOT = "ksZ"      # queue glyph of a place that brings a 0 (fraction places; ss02's lead)
SERIAL_PREFIX_LOADED_A = "ksqv"     # ksqv{d}: a queue glyph that read dividend digit d (1..9)
SERIAL_READY_SUFFIX = "R"           # the queue head: the only queue glyph SLIDE's cell rules take
SERIAL_PREFIX_QUOTIENT = "ksqs"     # ksqs{d}{seen}: quotient slot (digit, a nonzero digit to its left)
SERIAL_GLYPH_REM_UNSEEN = "ksrU"    # remainder cell, 0 with only zeros to its left
SERIAL_PREFIX_REM_SEEN = "ksrS"     # ksrS{d}: remainder cell at or after the first nonzero digit
SERIAL_GLYPH_REM_ZERO = "ksrZ"      # remainder cell of a zero remainder (plain 4..20 digits: SHOW's exact test)
SERIAL_GLYPH_END = "ksEnd"          # right end of a plain serial division
SERIAL_GLYPH_END_ZERO = "ksEndZ"    # ... after KS_FIN: the remainder is 0
SERIAL_GLYPH_END_NONZERO = "ksEndN"  # ... after KS_FIN: the remainder is not 0
SERIAL_GLYPH_END_REMAINDER = "ksEndR"  # right end of an ss02 serial division
SERIAL_GLYPH_END_REMAINDER_ZERO = "ksEndRZ"
SERIAL_GLYPH_END_REMAINDER_NONZERO = "ksEndRN"
SERIAL_PREFIX_TOKEN = "kstk"        # kstk{n}: completion token, right after '='; every gated pass advances it
SERIAL_PREFIX_HOLDER = "kshd"       # kshd{w}_{j}_{t}: snapshot holder, divisor width w, phase j, remainder digit t
SERIAL_GLYPH_SUMMARY_BLANK = "kdSb"  # a phase's summary cell before KS_EQ0
SERIAL_GLYPH_POINT = "ksP"          # plain 4..20 digits: the point position (a mark after place 20)
SERIAL_GLYPH_MARKER = "ksM"         # plain 4..20 digits: the marker position (a mark after place 28)
SERIAL_GLYPH_R = "ksR"              # ss02: the 'r' position (a mark after place 28)
SERIAL_GLYPH_EXACT = "ksMx"         # SHOW: the marker of an exact decimal (no marker shown)
SERIAL_GLYPH_STRIPPED = "ksfz"      # SHOW: a trailing fraction zero of an exact decimal (not shown)
SERIAL_PREFIX_FRACTION = "ksf"      # ksf{d}: a shown fraction digit of a 4..20-digit divisor (KS_DELM: h{d})
SERIAL_GLYPH_NO_POINT = "kspb"      # SHOW: the point position of an integer result (a blank ligature)
SERIAL_GLYPH_NO_R = "kspr"          # SHOW: the 'r' position of a zero remainder (a blank ligature)
SERIAL_CLASS_PREFIX = "KS_"         # every serial glyph class name starts with it
# Lookups of the serial path (top level: KS_LOADB .. KS_DELM, every one a gated pass; the rest nested).
LOOKUP_SERIAL_LOADB = "KS_LOADB"
LOOKUP_SERIAL_LOADA = "KS_LOADA"
LOOKUP_SERIAL_DELX = "KS_DELX"
LOOKUP_SERIAL_NLOAD = "KS_NLOAD"
LOOKUP_SERIAL_SLIDE = "KS_SLIDE"     # KS_SLIDE{p}
LOOKUP_SERIAL_RIPPLE = "KS_RIPPLE"   # KS_RIPPLE{p}_{i}
LOOKUP_SERIAL_COMMIT = "KS_COMMIT"   # KS_COMMIT{p}_{i}
LOOKUP_SERIAL_SNAP = "KS_SNAP"       # KS_SNAP{j}, after place 20 + j
LOOKUP_SERIAL_LZ = "KS_LZ"
LOOKUP_SERIAL_FIN = "KS_FIN"
LOOKUP_SERIAL_EQ = "KS_EQ"           # KS_EQ0 .. KS_EQ8
LOOKUP_SERIAL_DECIDE = "KS_DECIDE"
LOOKUP_SERIAL_STATUS = "KS_STATUS"
LOOKUP_SERIAL_SHOW = "KS_SHOW"
LOOKUP_SERIAL_DELM = "KS_DELM"
LOOKUP_SERIAL_ADVANCE = "KS_ADVANCE"   # nested: token n -> n + 1
LOOKUP_SERIAL_SHIFT = "KS_SHIFT"       # nested KS_SHIFT{b}: a register glyph moves right, its left neighbour's b
LOOKUP_SERIAL_TOP_SEEN = "KS_TOPS"     # nested: the top cell becomes a seen quotient slot
LOOKUP_SERIAL_TOP_UNSEEN = "KS_TOPU"   # nested: the top cell becomes an unseen quotient slot
LOOKUP_SERIAL_READY = "KS_READY"       # nested: the next queue glyph becomes the queue head
LOOKUP_SERIAL_INC = "KS_INC"           # nested KS_INC{w}: quotient slot + w
LOOKUP_SERIAL_APPLY = "KS_APPLY"       # nested KS_APPLY{w}: a trial cell commits (r - w B digit - borrow)
LOOKUP_SERIAL_FILL = "KS_FILL"         # nested KS_FILL{v}: a holder takes the value v
LOOKUP_SERIAL_LZ_UNSEEN = "KS_LZU"     # nested: remainder cell, only zeros to its left so far
LOOKUP_SERIAL_LZ_SEEN = "KS_LZS"       # nested: remainder cell after a nonzero digit
LOOKUP_SERIAL_FIN_ZERO = "KS_FINZ"     # nested: end -> remainder 0
LOOKUP_SERIAL_FIN_NONZERO = "KS_FINN"  # nested: end -> remainder not 0
LOOKUP_SERIAL_TO_POST = "KS_TOPOST"    # nested: summary -> decision post
LOOKUP_SERIAL_TO_DECISION = "KS_TODEC"  # nested: summary -> its own decision (pre, evZ, ev{p})


def serial_lookups():
    """Return the top-level lookups of the serial division path in execution order (every one is a gated pass:
    it advances the completion token, and KS_DELM, the last, removes the token only at its final value)."""
    try:
        names = [LOOKUP_SERIAL_LOADB, LOOKUP_SERIAL_LOADA, LOOKUP_SERIAL_DELX, LOOKUP_SERIAL_NLOAD]
        for place in range(1, SERIAL_PLACES + 1):
            names.append(f"{LOOKUP_SERIAL_SLIDE}{place}")
            for trial_index in range(len(SERIAL_TRIAL_WEIGHTS)):
                names.append(f"{LOOKUP_SERIAL_RIPPLE}{place}_{trial_index}")
                names.append(f"{LOOKUP_SERIAL_COMMIT}{place}_{trial_index}")
            if place >= SERIAL_INTEGER_PLACES:
                names.append(f"{LOOKUP_SERIAL_SNAP}{place - SERIAL_INTEGER_PLACES}")
        names += [LOOKUP_SERIAL_LZ, LOOKUP_SERIAL_FIN]
        names += [f"{LOOKUP_SERIAL_EQ}{shift}" for shift in range(SERIAL_FRACTION_PLACES + 1)]
        names += [LOOKUP_SERIAL_DECIDE, LOOKUP_SERIAL_STATUS, LOOKUP_SERIAL_SHOW, LOOKUP_SERIAL_DELM]
        return tuple(names)
    except Exception as error:
        raise RuntimeError(f"serial_lookups failed: {error}") from error


def serial_path():
    """Return True when the build uses the serial division path (KDIV_PATH_STATE)."""
    try:
        return KDIV_PATH_STATE["path"] == DIV_PATH_SERIAL
    except Exception as error:
        raise RuntimeError(f"serial_path failed: {error}") from error


LOOKUP_FLAG_IGNORE_MARKS = "IgnoreMarks"


def top_level_lookups(tier1_digits=None, qmark=False, div_digits=None, copy_null=None):
    """Return the top-level lookup names, in LookupList order, of a build with or without tiers, `=?` and the
    multi-digit division grid.

    Args:
        tier1_digits: W1 of a tiered build, or None for the single-frame (v2) pipeline.
        qmark: truthy (a QMARK_STYLES name) for a `=?` build (v3 item 2.8, D57): REVEAL_EQ follows REVEAL.
        div_digits: K of a grid build (v3 item 2.1, D58): KDIV_FORM follows CONFIRM and the grid passes come
            right before LOCAL; None for one-digit division only.
        copy_null: COPY_NULL_CHOICES (speed-copy); None means DEFAULT_COPY_NULL. Anything but v32 puts KDIV_NULLS
            right before KDIV_COPY.
    """
    try:
        if copy_null is None:
            copy_null = DEFAULT_COPY_NULL
        names = list(CHAIN_TOP_LEVEL_LOOKUPS if tier1_digits is None else TIERED_TOP_LEVEL_LOOKUPS)
        if MUL_GRID_STATE["mode"] == MUL_GRID_REGISTER:
            # v4 (D67): the register's lookups take the grid's place (research/v4-mul-register.md).
            grid_at = names.index(MUL_GRID_LOOKUPS[0])
            names[grid_at:grid_at + len(MUL_GRID_LOOKUPS)] = mul_register_lookups()
        if MUL_GRID_STATE["mode"] == MUL_GRID_CSA:
            # v3.3's carry-save grid resolves its top row in MUL_CARRY, right after MUL_CSA (research/mul-ripple.md).
            names.insert(names.index(LOOKUP_MUL_CSA) + 1, LOOKUP_MUL_CARRY)
        if div_digits is not None:
            form_at = names.index(LOOKUP_CONFIRM) + 1
            names[form_at:form_at] = KDIV_DISPLAY_LOOKUPS
            grid_at = names.index(LOOKUP_LOCAL)
            if serial_path():
                # v4 serial division (D68): its passes replace the grid's, at the same place.
                names[grid_at:grid_at] = serial_lookups()
                if qmark:
                    names.insert(names.index(LOOKUP_REVEAL) + 1, LOOKUP_REVEAL_EQ)
                return tuple(names)
            grid_lookups = list(KDIV_GRID_LOOKUPS)
            if KDIV_GRID_STATE["mode"] == DIV_GRID_SIZED:
                cascade_at = grid_lookups.index(LOOKUP_KDIV_CASCADE) + 1
                grid_lookups[cascade_at:cascade_at] = KDIV_SIZED_LOOKUPS
            names[grid_at:grid_at] = grid_lookups
            if copy_null != COPY_NULL_V32:
                names.insert(names.index(LOOKUP_KDIV_COPY), LOOKUP_KDIV_NULLS)
        if qmark:
            names.insert(names.index(LOOKUP_REVEAL) + 1, LOOKUP_REVEAL_EQ)
        return tuple(names)
    except Exception as error:
        raise RuntimeError(f"top_level_lookups({tier1_digits}, {qmark}, {div_digits}) failed: {error}") from error


def display_lookups(div_digits=None):
    """Return the display-only lookup names of a build (never under rlig).

    Args:
        div_digits: K of the multi-digit division grid (adds KDIV_FORM), or None (no grid).
    """
    try:
        return DISPLAY_LOOKUPS if div_digits is None else DISPLAY_LOOKUPS + KDIV_DISPLAY_LOOKUPS
    except Exception as error:
        raise RuntimeError(f"display_lookups({div_digits}) failed: {error}") from error


def display_features(div_digits=None):
    """Return (feature tag, lookup names) of the display features of a build.

    Args:
        div_digits: K of the multi-digit division grid (KDIV_FORM joins ss02, first), or None.
    """
    try:
        if div_digits is None:
            return DISPLAY_FEATURES
        return tuple((feature_tag, KDIV_DISPLAY_LOOKUPS + lookup_names)
                     if feature_tag == REMAINDER_FORM_FEATURE_TAG else (feature_tag, lookup_names)
                     for feature_tag, lookup_names in DISPLAY_FEATURES)
    except Exception as error:
        raise RuntimeError(f"display_features({div_digits}) failed: {error}") from error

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
    ("512*512=", "512*512=262144"),
    ("17/5=", "17/5=3.4"),
    # D55: the repetend digits of a division carry a bar (decoded as the digit + U+0305).
    ("22/7=", "22/7=3.1\u03054\u03052\u03058\u03055\u03057\u0305"),
    ("7\u00f70=", "7\u00f70=E"),
    # v2 syntax (D-SYNTAX): decimal, negative first operand and chain glyph families.
    # RT5-B1 (D54): a leading sign needs a space (or Strict's '=') inside the run before it.
    (" -1.25+0.5\u22123+9.99999999=", " -1.25+0.5\u22123+9.99999999=6.24999999"),
    # Long cases: the deepest pipeline glyphs (hb-subset's bounded closure used to drop them).
    ("9999999999999-99999999=", "9999999999999-99999999=9999900000000"),
    ("99999999999999999999+1=", "99999999999999999999+1=100000000000000000000"),
)

# ---------------------------------------------------------------------------
# Display-only feature registration (D25 refined by D39 and RT4-C): every computing lookup lives
# in rlig only; each display feature holds only display lookups. (feature tag, lookup names)
# ---------------------------------------------------------------------------
DISPLAY_FEATURES = (
    (BEAD_FEATURE_TAG, (LOOKUP_BEADS,)),
    (REMAINDER_FORM_FEATURE_TAG, (LOOKUP_REMAINDER_FORM_JOIN, LOOKUP_REMAINDER_FORM_SPLIT)),
    (FEATURE_SMALL_CAPS, (LOOKUP_CAPS_LOWER,)),
    (FEATURE_PETITE_CAPS, (LOOKUP_CAPS_LOWER,)),
    (FEATURE_CAPS_TO_SMALL_CAPS, (LOOKUP_CAPS_UPPER,)),
    (FEATURE_CAPS_TO_PETITE_CAPS, (LOOKUP_CAPS_UPPER,)),
)
DISPLAY_FEATURE_TAGS = tuple(feature_tag for feature_tag, _lookups in DISPLAY_FEATURES)
LATIN_LOWERCASE_RANGE = range(ord("a"), ord("z") + 1)
LATIN_CASE_OFFSET = ord("a") - ord("A")

# ---------------------------------------------------------------------------
# Vertical metrics (RT4-C C-7): without vhea/vmtx every engine gives every glyph a 1 em vertical
# advance, so the ~170 zero-width rods of an expression push its result ~170 em down a vertical
# (`text-orientation: upright`) line. Glyphs with a horizontal advance get 1 em, internal
# (zero-advance) glyphs get 0, exactly like their horizontal advance (D33).
# ---------------------------------------------------------------------------
VERTICAL_ADVANCE = UNITS_PER_EM
VERTICAL_ASCENT = UNITS_PER_EM // 2
VERTICAL_DESCENT = -(UNITS_PER_EM // 2)

# ---------------------------------------------------------------------------
# PDF export glyph names (RT4-C C-1). Quartz (CoreGraphics), which writes the PDFs of Safari /
# WebKit and of Firefox on macOS, draws glyph IDs without their text and builds the PDF ToUnicode
# map from the cmap and, for glyphs the cmap does not reach, from the post-table glyph NAME (Adobe
# Glyph List rules: `uni0031.anything` -> "1"). Internal names (`aP1`, `eqDone`, rods, results)
# mean nothing to it, so a computed line extracted as `!"#$%&'()`. The shipped fonts therefore name
# every glyph that the cmap does not reach `uniXXXX.<internal name>`: XXXX is the typed character
# the glyph stands for (a state glyph of a typed digit, operator, '=', space), and U+0020 for
# everything else (rods, padding, grid cells, result digits), so the drawn result and the engine's
# working glyphs extract as whitespace, never as digits. Shaping never reads glyph names.
# Tools that read names (fontTools, hb-shape, CoreText) map them back with internal_glyph_name().
# ---------------------------------------------------------------------------
EXPORT_NAME_PREFIX = "uni"
EXPORT_NAME_SEPARATOR = "."
EXPORT_FILLER_CODE_POINT = 0x20
TABLE_POST = "post"
POST_FORMAT_NAMES = 2.0
# v3-size B: a name-free build (--post-format 3) writes its glyph names (by glyph ID) next to the font.
POST_FORMAT_NO_NAMES = 3.0
POST_FORMAT_ARGUMENTS = ("2", "3", "shared", "unique")
POST_FORMAT_ARGUMENT_NAMES = "2"
POST_FORMAT_ARGUMENT_NO_NAMES = "3"
# "shared": post format 2 whose non-cmap glyphs share `uniXXXX` names (one per stood-for character), so
# Quartz PDFs still get their text while the table holds each name once. Needs the glyph-ID map like 3.
POST_FORMAT_ARGUMENT_SHARED = "shared"
# "unique" (v3.1 default, RT8-N research/RT8-names.md): every non-cmap glyph is uXXXX.<n>, the AGL `u` form of the
# character it stands for and a decimal counter per character (u0020.1, u0031.7). The repeated shared names fail
# Apple FontValidator ("'post' table usability", the check Font Book runs on install) and break PostScript output
# (Type 42 CharStrings are keyed by name: the last glyph of a name wins); unique names pass both, and Quartz PDF
# text still reads the character before the dot. `uXXXX.` never matches EXPORT_NAME_PATTERN, so a tool that
# skips the glyph-ID map fails loudly instead of reading the counter as a glyph name.
POST_FORMAT_ARGUMENT_UNIQUE = "unique"
SHORT_NAME_PREFIX = "u"
SHORT_NAME_PATTERN = re.compile(r"^u([0-9A-F]{4,6})\.(\d+)$")
DEFAULT_POST_FORMAT = POST_FORMAT_ARGUMENT_UNIQUE
# Apple FontValidator (FontValidator 2.7 in ATS.framework: the engine of Font Book's "Validate Font" and of its install
# check; ftxvalidator's successor, same flags). RT8-N: research/RT8-names.md section 3.
APPLE_FONT_VALIDATOR = ("/System/Library/Frameworks/ApplicationServices.framework/Versions/A/Frameworks/ATS.framework/"
                        "Versions/A/Support/FontValidator")
APPLE_FONT_VALIDATOR_ARGUMENTS = ("-local", "-showWarnings", "-dynamic")
APPLE_FONT_VALIDATOR_TIMEOUT_SECONDS = 600
DISPLAY_KEY_POST_FORMAT = "post_format"
POST_HEADER_BYTES = 32
POST_FIRST_STRING_INDEX = 258
GLYPH_ORDER_INVENTORY = "inventory"
GLYPH_ORDER_ADVANCE = "advance"
GLYPH_ORDER_ARGUMENTS = (GLYPH_ORDER_INVENTORY, GLYPH_ORDER_ADVANCE)
GLYPH_IDS_KEY = "glyph_names_by_id"
# What a tool prints for a glyph that has no name: HarfBuzz and CoreText `gid<N>`, fontTools `glyph<NNNNN>`.
NAMELESS_GLYPH_PATTERN = re.compile(r"^(?:gid|glyph)0*(\d+)$")
EXPORT_NAME_PATTERN = re.compile(r"^uni[0-9A-F]{4}\.(.+)$")


def short_glyph_name(code_point, counter):
    """Return the v3.1 post name of a non-cmap glyph: `uXXXX.<n>` (RT8-N).

    Args:
        code_point: the character a PDF text layer should show for the glyph.
        counter: 1-based number of the glyph among those standing for the same character.
    """
    try:
        return f"{SHORT_NAME_PREFIX}{code_point:04X}{EXPORT_NAME_SEPARATOR}{counter}"
    except Exception as error:
        raise RuntimeError(f"short_glyph_name({code_point}, {counter}) failed: {error}") from error


def export_glyph_name(code_point, internal_name):
    """Return the shipped (post table) name of an internal glyph: `uniXXXX.<internal name>`.

    Args:
        code_point: the character a PDF text layer should show for the glyph.
        internal_name: the glyph's name in the build (GSUB program, display map).
    """
    try:
        return f"{EXPORT_NAME_PREFIX}{code_point:04X}{EXPORT_NAME_SEPARATOR}{internal_name}"
    except Exception as error:
        raise RuntimeError(f"export_glyph_name({code_point}, {internal_name}) failed: {error}") from error


def internal_glyph_name(glyph_name):
    """Return the internal (build) name of a glyph name read from a shipped font.

    Names written by export_glyph_name lose their `uniXXXX.` prefix; every other name (cmap glyphs
    such as `one`, `uniFF10`, `.notdef`) is returned unchanged.

    Args:
        glyph_name: glyph name as read from the post table (fontTools, hb-shape, CoreText).
    """
    try:
        match = EXPORT_NAME_PATTERN.match(glyph_name)
        return match.group(1) if match else glyph_name
    except Exception as error:
        raise RuntimeError(f"internal_glyph_name({glyph_name!r}) failed: {error}") from error


def glyph_ids_path(font_path):
    """Return the path of the glyph-ID map that sits next to a font (v3-size B).

    Args:
        font_path: path of a .ttf or .woff2 (or any file whose stem is the font's base name).
    """
    try:
        return os.path.splitext(font_path)[0] + GLYPH_IDS_SUFFIX
    except Exception as error:
        raise RuntimeError(f"glyph_ids_path({font_path}) failed: {error}") from error


def glyph_ids_candidates(font_path):
    """Return the places a font's glyph-ID map may be: beside the font, then in build/ under the font's base name
    (the shipped layout: fonts/GlyphCalc-Regular.ttf and build/GlyphCalc-Regular.glyphids.json).

    Args:
        font_path: path of a .ttf or .woff2.
    """
    try:
        stem = os.path.splitext(os.path.basename(font_path))[0]
        candidates = [glyph_ids_path(font_path), os.path.join(BUILD_DIR, stem + GLYPH_IDS_SUFFIX)]
        if TIERS_DIR is not None:
            candidates.append(os.path.join(TIERS_DIR, stem + GLYPH_IDS_SUFFIX))
        return candidates
    except Exception as error:
        raise RuntimeError(f"glyph_ids_candidates({font_path}) failed: {error}") from error


GLYPH_ID_MAP_CACHE = {}


def font_glyph_count(font_path):
    """Return the number of glyphs of a font file (maxp), to check that a glyph-ID map belongs to it.

    Args:
        font_path: path of a .ttf or .woff2.
    """
    try:
        from fontTools.ttLib import TTFont
        font = TTFont(font_path, lazy=True)
        count = font["maxp"].numGlyphs
        font.close()
        return count
    except Exception as error:
        raise RuntimeError(f"font_glyph_count({font_path}) failed: {error}") from error


def load_glyph_id_names(font_path):
    """Return the internal glyph names by glyph ID of a font with shared or no post names, or None when it has no
    map (a font whose post names are unique: v3.0 and older, `--post-format 2` variants).

    The map beside the font wins; a map in build/ under the font's base name is used only if its length is the
    font's glyph count (so a copy of an older font with the same file name never decodes through it).

    Args:
        font_path: path of the font.
    """
    try:
        if not isinstance(font_path, (str, os.PathLike)):
            return None
        font_path = os.fspath(font_path)
        if not os.path.exists(font_path):
            return None
        cache_key = (os.path.abspath(font_path), os.path.getmtime(font_path))
        if cache_key in GLYPH_ID_MAP_CACHE:
            return GLYPH_ID_MAP_CACHE[cache_key]
        import json
        names = None
        for position, map_path in enumerate(glyph_ids_candidates(font_path)):
            if not os.path.exists(map_path):
                continue
            with open(map_path, encoding="utf-8") as map_file:
                candidate = json.load(map_file)[GLYPH_IDS_KEY]
            if position == 0 or len(candidate) == font_glyph_count(font_path):
                names = candidate
                break
        GLYPH_ID_MAP_CACHE[cache_key] = names
        return names
    except Exception as error:
        raise RuntimeError(f"load_glyph_id_names({font_path}) failed: {error}") from error


def glyph_name_for_id(glyph_id, glyph_name, id_names=None):
    """Return the internal name of a glyph a tool reported by ID: the ID map wins, else the name it printed.

    A font with shared or no post names (v3-size B) has no unique printed names, so IDs are authoritative.

    Args:
        glyph_id: glyph ID.
        glyph_name: the name the tool printed for it (ignored when there is an ID map).
        id_names: internal names by glyph ID from `load_glyph_id_names`, or None for a font with names.
    """
    try:
        if id_names is not None:
            return id_names[glyph_id]
        return internal_glyph_name(glyph_name)
    except Exception as error:
        raise RuntimeError(f"glyph_name_for_id({glyph_id}, {glyph_name!r}) failed: {error}") from error


def resolve_glyph_name(glyph_name, id_names=None):
    """Return the internal name of a glyph name printed by a tool, through the ID map when the font has no names.

    Args:
        glyph_name: name as printed (post name, `gid<N>`, `glyph<NNNNN>`).
        id_names: internal names by glyph ID from `load_glyph_id_names`, or None for a font with names.
    """
    try:
        if id_names is not None:
            match = NAMELESS_GLYPH_PATTERN.match(glyph_name)
            if match:
                return id_names[int(match.group(1))]
            if glyph_name == NOTDEF:
                return glyph_name
        return internal_glyph_name(glyph_name)
    except Exception as error:
        raise RuntimeError(f"resolve_glyph_name({glyph_name!r}) failed: {error}") from error


# ---------------------------------------------------------------------------
# PDF text-layer test (RT4-C C-1)
# ---------------------------------------------------------------------------
PDF_TEXT_SCRATCH_DIR = os.path.join(BUILD_DIR, "pdf_text")
PDF_TEXT_REPORT_PATH = os.path.join(REPORTS_DIR, "pdf-text.json")
PDF_TEXT_WEBKIT_SOURCE = os.path.join(TESTS_DIR, "browser", "webkit_pdf.swift")
PDF_TEXT_WEBKIT_BINARY = os.path.join(BUILD_DIR, "webkit_pdf")
PDF_TEXT_ENGINE_CHROME = "Chrome"
PDF_TEXT_ENGINE_WEBKIT = "WebKit"
PDF_TEXT_ENGINE_FIREFOX = "Firefox"
PDF_TEXT_ACTUAL_TEXT_KEY = "ActualText"
PDF_TEXT_FONT_SIZE_PX = 28
PDF_TEXT_ZERO_WIDTH_SPACE = "\u200b"


# ---------------------------------------------------------------------------
# v3 item 2.8 (D57): `=?` for a recognised expression without a result (research/v3-qmark-v2.md). The
# default since v3.0, drawn as stacked:D; `build_font.py --qmark off --variant-name NAME` builds the v2.1 '='.
# ---------------------------------------------------------------------------
# The confirmed '=' states (CONFIRM recognised the expression) and the sealed '=' draw `=?` until
# REVEAL_EQ (Type 8, right after REVEAL) turns the sealed '=' next to a visible result glyph into eqShown.
LOOKUP_REVEAL_EQ = "REVEAL_EQ"
GLYPH_EQ_SHOWN = "eqShown"
# Outline helper: the result-underlined '?' one cell to the right (a component only, zero advance).
GLYPH_QMARK_TAIL = "qmarkTail"
GLYPH_QUESTION = "question"
QMARK_ADVANCE = 2 * ADVANCE_WIDTH
QMARK_TAIL_OFFSET = ADVANCE_WIDTH
# Two drawings of the mark (`build_font.py --qmark [STYLE]`, research/v3-qmark-v2.md section 9.6):
#   wide: '=' and an underlined '?' in the next cell, advance two cells (PDFKit merges lines: not shipped);
#   stacked: a small '?' above the '=' in the same cell (like U+225F QUESTIONED EQUAL TO), advance unchanged.
QMARK_STYLE_WIDE = "wide"
QMARK_STYLE_STACKED = "stacked"
# One-cell design variants (research/v3-qmark-v2.md section 13): each draws its whole mark (its own '=' and '?')
# in the qmarkTail outline, advance one cell. Shapes: ("h", left, right, center_y, half) a hexagonal bar,
# ("v", center_x, bottom, top, half) a vertical bar, ("r", left, bottom, right, top) a square dot.
QMARK_STYLE_STACKED_A = "stacked:A"
QMARK_STYLE_STACKED_B = "stacked:B"
QMARK_STYLE_STACKED_C = "stacked:C"
QMARK_STYLE_STACKED_D = "stacked:D"
QMARK_VARIANT_SHAPES = {
    # A: a lowered, tighter '=' (lower 55 % of the cap height) with a tall '?' above it.
    QMARK_STYLE_STACKED_A: (("h", 120, 480, 70, 35), ("h", 120, 480, 220, 35),
                            ("h", 170, 430, 765, 32), ("v", 445, 610, 765, 32), ("h", 300, 445, 600, 32),
                            ("v", 300, 450, 600, 32), ("r", 268, 330, 332, 394)),
    # B: U+225F proportions: a slightly lowered '=' and a '?' of about 45 % of the cap height.
    QMARK_STYLE_STACKED_B: (("h", 120, 480, 175, 35), ("h", 120, 480, 335, 35),
                            ("h", 200, 400, 762, 28), ("v", 372, 650, 762, 28), ("h", 300, 372, 640, 28),
                            ("v", 300, 545, 640, 28), ("r", 272, 455, 328, 511)),
    # C: a dashed '=' (each bar in two pieces), lowered, with a medium '?'.
    QMARK_STYLE_STACKED_C: (("h", 120, 270, 100, 35), ("h", 330, 480, 100, 35),
                            ("h", 120, 270, 250, 35), ("h", 330, 480, 250, 35),
                            ("h", 185, 415, 760, 30), ("v", 415, 620, 760, 30), ("h", 300, 415, 590, 30),
                            ("v", 300, 480, 590, 30), ("r", 270, 370, 330, 430)),
    # D: '=' and '?' side by side, both condensed into the one cell, the '?' at full digit height.
    QMARK_STYLE_STACKED_D: (("h", 40, 250, 255, 35), ("h", 40, 250, 445, 35),
                            ("h", 310, 560, 668, 32), ("v", 528, 430, 668, 32), ("h", 435, 528, 400, 32),
                            ("v", 435, 170, 400, 32), ("r", 403, 0, 467, 64)),
}
QMARK_VARIANT_STYLES = tuple(QMARK_VARIANT_SHAPES)
QMARK_STYLES = (QMARK_STYLE_WIDE, QMARK_STYLE_STACKED) + QMARK_VARIANT_STYLES
# Cells the mark adds to the line (the Oracle's sentinel counts as this many cells in width checks).
QMARK_EXTRA_CELLS = dict({QMARK_STYLE_WIDE: 1, QMARK_STYLE_STACKED: 0},
                         **{style: 0 for style in QMARK_VARIANT_STYLES})
# The stacked '?': solid bars (left, bottom, right, top) above the '=' bars (which end at y 480), under the
# ascent (800): top bar, right bar, middle bar, stem, dot.
QMARK_STACKED_RECTANGLES = ((210, 745, 390, 795), (340, 665, 390, 795), (275, 665, 390, 715),
                            (275, 610, 325, 715), (275, 530, 325, 580))
# build_font.py --qmark: the shipped drawing, and the argument that builds no mark (v2.1's '=').
DEFAULT_QMARK_STYLE = QMARK_STYLE_STACKED_D
QMARK_OFF = "off"
QMARK_ARGUMENTS = QMARK_STYLES + (QMARK_OFF,)
# Display-map keys of a qmark build: the flag and the glyphs that draw `=?` (their display text stays
# '=', so the exported post name, the PDF text layer and copy and paste read '=').
DISPLAY_KEY_QMARK = "qmark"
DISPLAY_KEY_QMARK_GLYPHS = "qmark_glyphs"
DISPLAY_KEY_QMARK_STYLE = "qmark_style"
DISPLAY_KEY_QMARK_CELLS = "qmark_cells"
# Test decoders write this after a '=' drawn as `=?` (mark_qmark=True); the Oracle puts it after every
# recognised '=' that has no result.
QMARK_SENTINEL = "\ue000"
# The shipped fonts' top-level lookups (tiered, `=?` and the division grid since v3.0).
TOP_LEVEL_LOOKUPS = top_level_lookups(DEFAULT_TIER1_DIGITS, DEFAULT_QMARK_STYLE, DEFAULT_DIV_DIGITS)

# ---------------------------------------------------------------------------
# v4 shared glyph-ID layout (glyph_blocks.py, research/v4-glyph-blocks.md; v4 work in progress)
# ---------------------------------------------------------------------------
# HarfBuzz skips a lookup without walking the buffer when one of three digest filters of its coverage misses the
# buffer's; the shift-6 filter keys on (glyph ID >> 6) & 63, the glyph's 64-ID block modulo 64, which repeats every
# 4,096 IDs. glyph_blocks gives each category of glyphs residues of its own, so a line of one category never sets
# a residue another category's lookups need.
LAYOUT_CATEGORY_FRONT = "F"   # front end and ordinary glyphs (the default)
LAYOUT_CATEGORY_MUL = "M"     # the v4 x register (mul_register.py), its row heads and its '=' (D67)
LAYOUT_CATEGORY_DIV = "D"     # division glyphs: the one-digit division and the grid, or the v4 serial machine (D68)
LAYOUT_CATEGORIES = (LAYOUT_CATEGORY_FRONT, LAYOUT_CATEGORY_MUL, LAYOUT_CATEGORY_DIV)
LAYOUT_BLOCK_BITS = 6
LAYOUT_BLOCK_SIZE = 1 << LAYOUT_BLOCK_BITS     # 64 IDs per digest block
LAYOUT_RESIDUES = 64                           # the shift-6 filter's mask bits
LAYOUT_LAP = LAYOUT_BLOCK_SIZE * LAYOUT_RESIDUES  # 4,096 IDs: the residue pattern repeats after one lap
LAYOUT_MAX_LAPS = 6
LAYOUT_FILLER_PREFIX = "gbf"  # gbf{n}: an empty, zero-width filler glyph that keeps a block's residue
LAYOUT_SUBCATEGORY_SEPARATOR = "/"   # "M/P": a sub-block of category M with residues of its own
# F/S: the front end's internal states (every untagged glyph a plain run of text never carries), apart from the
# text glyphs in F, so lookups that read only states are skipped on prose (glyph_inventory.front_state_categories).
LAYOUT_FRONT_STATE = LAYOUT_CATEGORY_FRONT + LAYOUT_SUBCATEGORY_SEPARATOR + "S"
LAYOUT_MODE_BLOCKS = "blocks"     # build_font --glyph-layout: the v4 residue layout (the default)
LAYOUT_MODE_NATURAL = "natural"   # the inventory's own order (a test baseline: same output, other glyph IDs)
LAYOUT_MODES = (LAYOUT_MODE_BLOCKS, LAYOUT_MODE_NATURAL)
DEFAULT_LAYOUT_MODE = LAYOUT_MODE_BLOCKS
# Set by build_font before the inventory is made; layout_inventory records the categories and the plan of the
# last inventory it arranged (test_glyph_blocks reads them).
LAYOUT_STATE = {"mode": DEFAULT_LAYOUT_MODE, "categories": {}, "plan": None}
LAYOUT_SUFFIX = ".layout.json"    # beside the stats of a build with M or D glyphs: categories and the plan
LAYOUT_KEY_CATEGORIES = "categories"
LAYOUT_KEY_LAPS = "laps"
LAYOUT_KEY_RESIDUES = "residues"
LAYOUT_KEY_FILLERS = "fillers"
LAYOUT_KEY_MODE = "mode"
STATS_SUFFIX = ".stats.json"


def layout_path(stats_path):
    """Return the layout side file of a build (beside its stats file).

    Args:
        stats_path: the build's <font>.stats.json.
    """
    try:
        if not stats_path.endswith(STATS_SUFFIX):
            raise ValueError(f"not a stats path: {stats_path}")
        return stats_path[:-len(STATS_SUFFIX)] + LAYOUT_SUFFIX
    except Exception as error:
        raise RuntimeError(f"layout_path({stats_path}) failed: {error}") from error

# v4 x register lane (mul_register.layout_categories): MUL_ACC's product cells mP / mL (2,000) get residues of their
# own inside M, so the other register glyphs fail MUL_ACC's per-glyph digest checks (research/v4-glyph-blocks.md section 2).
MULR_LAYOUT_PRODUCT = LAYOUT_CATEGORY_MUL + LAYOUT_SUBCATEGORY_SEPARATOR + "P"
