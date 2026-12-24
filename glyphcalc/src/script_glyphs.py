"""Outlines of the RT5-A inert glyphs (number forms, Greek, Cyrillic, full-width punctuation, quotes)
and of the RT5-A3 point and separator look-alikes.

The letters are table-driven. RECIPES maps a code point to a space-separated list of tokens, an
optional accent after ';'. A token is one of:
  - an alias of GRID_ALIASES (the classic 7/14-segment names a..g, lw, rw, tw, h, j, k, m, xa ...),
  - a grid bar `H<level><x1><x2>` (horizontal), `V<x><level1><level2>` (vertical) or
    `D<x1><level1><x2><level2>` (diagonal), the levels being the keys of X_LEVELS and Y_LEVELS,
  - `@<letter>`: the Latin letter's own outline (the Latin homoglyphs: Greek Alpha, Cyrillic Be ...),
  - `=<hex>`: the base outline of another recipe,
  - a SEGMENT_SPECS name of segment_glyphs (fallback).
No letter may look like a digit (tests/glyph_distinctness.py): З, Ч, Б and б, Э, Ю ... are drawn
with a diagonal, a missing bar or rounded corners, like the Latin O, S and G.
Full-width glyphs sit in the 1000 unit cell (shifted by FULLWIDTH_SHIFT), the others in the 600 cell.
"""

import math
import unicodedata

import constants
import glyph_outlines as outlines

GAP = outlines.SEGMENT_GAP
CENTER_X = outlines.CENTER_X
FULLWIDTH_SHIFT = 200
DOUBLE_PAREN_SPREAD = 60
FULLWIDTH_ASCII_OFFSET = 0xFEE0
FULLWIDTH_DOUBLE_PARENS = {0xFF5F: "(", 0xFF60: ")"}

# Grid of the letter recipes: x levels (bar axes) and y levels (cap, middle, baseline, x-height ...).
X_LEVELS = {"L": 50, "l": 125, "p": 215, "c": 300, "q": 385, "r": 475, "R": 550}
Y_LEVELS = {"u": 665, "m": 350, "b": 35, "x": 415, "h": 225, "d": -145, "z": 770, "i": 520, "o": 180}
INTERIOR_LEVELS = "mhio"
TOP_LEVELS = "uxz"
BOTTOM_LEVELS = "bd"
DIAGONAL_OUTER_INSET = 8
DIAGONAL_JOINT_TRIM = 20
KIND_HORIZONTAL = "H"
KIND_VERTICAL = "V"
KIND_DIAGONAL = "D"
PREFIX_LATIN = "@"
PREFIX_REFERENCE = "="
ACCENT_SEPARATOR = ";"
GRID_ALIASES = {
    "a": "Hulr", "d": "Hblr", "g": "Hmlr", "g1": "Hmlc", "g2": "Hmcr",
    "f": "Vlmu", "e": "Vlbm", "b": "Vrmu", "c": "Vrbm",
    "lw": "Vlbu", "rw": "Vrbu", "tw": "Vcbu", "ci": "Vcmu", "cl": "Vcbm",
    "h": "Dlucm", "j": "Drucm", "k": "Dlbcm", "m": "Drbcm",
    "xa": "Hxlr", "xg": "Hhlr", "xlw": "Vlbx", "xrw": "Vrbx", "xci": "Vcbx",
    "xf": "Vlhx", "xe": "Vlbh", "xb": "Vrhx", "xc": "Vrbh",
}

# Accent marks: the centre line of the mark above a capital and above a lowercase letter.
ACCENT_CAP_Y = 775
ACCENT_LOW_Y = 560
ACCENT_HALF_WIDTH = 38
ACCENT_HALF_HEIGHT = 50
ACCENT_HALF_THICKNESS = 28
DIAERESIS_SPREAD = 70
BREVE_HALF_WIDTH = 75
BREVE_DROP = 65
STACKED_ACUTE_RAISE = 135
ACCENT_ACUTE = "acute"
ACCENT_GRAVE = "grave"
ACCENT_DIAERESIS = "diaer"
ACCENT_BREVE = "breve"
ACCENT_DIAERESIS_ACUTE = "diaer_acute"
# The Greek tonos stands left of the letter's axis, so it never covers a stem the way an acute would.
TONOS_SHIFT_X = -90
GREEK_RANGE = range(0x0370, 0x0400)

# Greek, Cyrillic and the letter-like number forms U+2180-2188 (see the module docstring).
RECIPES = {
    # Greek capitals and tonos forms.
    0x0386: "=0391;acute", 0x0388: "=0395;acute", 0x0389: "=0397;acute", 0x038A: "=0399;acute",
    0x038C: "=039F;acute", 0x038E: "=03A5;acute", 0x038F: "=03A9;acute", 0x0390: "=03B9;diaer_acute",
    0x0391: "@A", 0x0392: "@B", 0x0393: "a lw", 0x0394: "d Dlbcu Drbcu", 0x0395: "@E", 0x0396: "@Z",
    0x0397: "@H", 0x0398: "@O Hmpq", 0x0399: "@I", 0x039A: "@K", 0x039B: "Dlbcu Drbcu", 0x039C: "@M",
    0x039D: "@N", 0x039E: "a g d", 0x039F: "@O", 0x03A0: "a lw rw", 0x03A1: "@P", 0x03A3: "a d h k",
    0x03A4: "@T", 0x03A5: "@Y", 0x03A6: "@O tw", 0x03A7: "@X", 0x03A8: "f b g tw",
    0x03A9: "round_top round_upper_left round_upper_right round_left round_right Vlbm Vrbm HbLp HbqR",
    0x03AA: "=0399;diaer", 0x03AB: "=03A5;diaer",
    # Greek lowercase.
    0x03AC: "=03B1;acute", 0x03AD: "=03B5;acute", 0x03AE: "=03B7;acute", 0x03AF: "=03B9;acute",
    0x03B0: "=03C5;diaer_acute",
    0x03B1: "Hxlr Hblr Vlbx Vrbx DrhRb", 0x03B2: "Vldu Hulr Hmlr Hblr Vrmu Vrbm Hdlp",
    0x03B3: "Dlxch Drxch Vcdh", 0x03B4: "Hxlr Hblr Vlbx Vrbx Vqxu Hupq", 0x03B5: "Hxlr Hhlc Hblr Vlbx",
    0x03B6: "Hulr Vlmu Hmlq Vqdm Hdpq", 0x03B7: "Vlbx Hxlr Vrdx", 0x03B8: "Hilr Hblr Vlbi Vrbi Hhpq",
    0x03B9: "Vcbx Hbcr", 0x03BA: "Vlbx Dlhrx Dlhrb", 0x03BB: "Dlurb Dlbcm", 0x03BC: "Vldx Vrbx Hblr",
    0x03BD: "@v", 0x03BE: "Hulr Vlmu Hmlq Vlbm Hblq Vqdb Hdpq", 0x03BF: "@o", 0x03C0: "Hxlr Vpbx Vrbx",
    0x03C1: "@p", 0x03C2: "Hxlr Vlbx Hblq Vqdb Hdpq", 0x03C3: "Hxlr Hblr Vlbx Vrbx HxrR",
    0x03C4: "Hxlr Vcbx", 0x03C5: "@u", 0x03C6: "Vcdu Hxlr Hblr Vlbx Vrbx", 0x03C7: "Dlxrd Drxld",
    0x03C8: "Vcdx Vlbx Vrbx Hblr", 0x03C9: "Vlbx Vrbx Hblr Vcbh",
    0x03CA: "=03B9;diaer", 0x03CB: "=03C5;diaer", 0x03CC: "=03BF;acute", 0x03CD: "=03C5;acute",
    0x03CE: "=03C9;acute",
    # Greek letter-like variants.
    0x03D0: "Vldu Hxlr Hblr Vrbx", 0x03D1: "Hilr Hblr Vlbi Vrbi Hhpq HirR", 0x03D2: "@Y Hulp HuqR",
    0x03D3: "=03D2;acute", 0x03D4: "=03D2;diaer", 0x03D5: "Vcdx Hxlr Hblr Vlbx Vrbx",
    0x03D6: "HxLR Vpbx Vrbx", 0x03F0: "Vlbx Dlhrx Dlhrb Hxlp", 0x03F1: "@p HxrR", 0x03F2: "@c",
    0x03F3: "@j", 0x03F4: "@O Hmlr", 0x03F5: "Hxlr Hblr Vrbx Hhcr",
    # Cyrillic capitals.
    0x0400: "@E;grave", 0x0401: "@E;diaer", 0x0402: "a Vlbu Hmlr Vrmd Hdcr", 0x0403: "=0413;acute",
    0x0404: "a d f e g2", 0x0405: "@S", 0x0406: "@I", 0x0407: "@I;diaer", 0x0408: "@J",
    0x0409: "Dpulb Hupq Vqbu Hmqr Vrbm Hbqr", 0x040A: "Vlbu Hmlq Vqbu Hmqr Vrbm Hbqr",
    0x040B: "Hulq Vpbu Hmpr Vrbm", 0x040C: "=041A;acute", 0x040D: "=0418;grave", 0x040E: "=0423;breve",
    0x040F: "Vlbu Vrbu Hblr Vcdb",
    0x0410: "@A", 0x0411: "a lw g1 d m", 0x0412: "@B", 0x0413: "a lw", 0x0414: "a Vpbu Vqbu d Vldb Vrdb",
    0x0415: "@E", 0x0416: "tw h j k m", 0x0417: "a j g2 c d", 0x0418: "lw rw Drulb", 0x0419: "=0418;breve",
    0x041A: "@K", 0x041B: "Hucr Vrbu Dculb", 0x041C: "@M", 0x041D: "@H", 0x041E: "@O", 0x041F: "a lw rw",
    0x0420: "@P", 0x0421: "@C", 0x0422: "@T", 0x0423: "h Drulb", 0x0424: "Vcbu Hilr Holr Vloi Vroi",
    0x0425: "@X", 0x0426: "lw rw d Vrdb", 0x0427: "f g rw d", 0x0428: "lw tw rw d",
    0x0429: "lw tw rw d Vrdb", 0x042A: "Hulp Vpbu Hmpr Vrbm Hbpr", 0x042B: "Vlbu Hmlq Vqbm Hblq Vrbu",
    0x042C: "Vlbu Hmlr Vrbm Hblr",
    0x042D: "round_top round_upper_right round_right round_lower_right round_bottom Hmpr",
    0x042E: "Vlbu Hmlp Vpbu Vrbu Hupr Hbpr", 0x042F: "a rw f g k",
    # Cyrillic lowercase.
    0x0430: "@a", 0x0431: "Vlbu Hxlr Hblr Vrbx Dluqi", 0x0432: "Hxlr Hhlr Hblr Vlbx Vrhx Vrbh",
    0x0433: "Hxlr Vlbx", 0x0434: "Hxlr Vpbx Vqbx Hblr Vldb Vrdb", 0x0435: "@e",
    0x0436: "Vcbx Dlxch Drxch Dlbch Drbch", 0x0437: "Hxlr Hhcr Hblr Vrbx", 0x0438: "Vlbx Vrbx Drxlb",
    0x0439: "=0438;breve", 0x043A: "Vlbx Dlhrx Dlhrb", 0x043B: "Hxcr Vrbx Dcxlb",
    0x043C: "Vlbx Vrbx Dlxch Drxch", 0x043D: "Vlbx Vrbx Hhlr", 0x043E: "@o", 0x043F: "Hxlr Vlbx Vrbx",
    0x0440: "@p", 0x0441: "@c", 0x0442: "Hxlr Vcbx", 0x0443: "@y", 0x0444: "Vcdu Hxlr Hblr Vlbx Vrbx",
    0x0445: "@x", 0x0446: "Vlbx Vrbx Hblr Vrdb", 0x0447: "Vlhx Hhlr Vrbx", 0x0448: "Vlbx Vcbx Vrbx Hblr",
    0x0449: "Vlbx Vcbx Vrbx Hblr Vrdb", 0x044A: "Hxlp Vpbx Hhpr Vrbh Hbpr",
    0x044B: "Vlbx Hhlq Vqbh Hblq Vrbx", 0x044C: "Vlbx Hhlr Vrbh Hblr", 0x044D: "Hxlr Hblr Vrbx Hhcr",
    0x044E: "Vlbx Hhlp Hxpr Hbpr Vpbx Vrbx", 0x044F: "Hxlr Vrbx Vlhx Hhlr Dlbch",
    0x0450: "@e;grave", 0x0451: "@e;diaer", 0x0452: "Vlbu Hulq Hxlr Vrdx Hdcr", 0x0453: "=0433;acute",
    0x0454: "Hxlr Hblr Vlbx Hhcr", 0x0455: "@s", 0x0456: "@i", 0x0457: "xci i_flag i_foot;diaer",
    0x0458: "@j", 0x0459: "Dpxlb Hxpq Vqbx Hhqr Vrbh Hbqr", 0x045A: "Vlbx Hhlq Vqbx Hhqr Vrbh Hbqr",
    0x045B: "Vlbu Hulq Hxlr Vrbx", 0x045C: "=043A;acute", 0x045D: "=0438;grave", 0x045E: "@y;breve",
    0x045F: "Vlbx Vrbx Hblr Vcdb", 0x0490: "a lw Vruz", 0x0491: "Hxlr Vlbx Vrxi",
    # Letter-like Roman numerals U+2180-2188.
    0x2180: "Hulp Hblp Vlbu Vcbu Huqr Hbqr Vrbu", 0x2181: "Vpbu Hupr Hbpr Vrbu",
    0x2182: "Hulr Hblr Vlbu Vrbu Vcbu", 0x2183: "Hulr Hblr Vrbu", 0x2184: "Hxlr Hblr Vrbx",
    0x2185: "Vlbu Hxlr Hblr Vrbx Dluqi", 0x2186: "Vcbu Hblr", 0x2187: "Vlbu Vpbu Hupr Hbpr Vrbu",
    0x2188: "Hulr Hblr Vlbu Vrbu Vpbu Vqbu",
}

# Roman numerals U+2160-216F (capitals) and U+2170-217F (lowercase), composed of narrow I, V, X.
ROMAN_CAPITAL_START = 0x2160
ROMAN_LOWERCASE_START = 0x2170
ROMAN_TEXTS = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X", "XI", "XII", "L", "C", "D", "M")
ROMAN_SPAN_LEFT = outlines.DIGIT_LEFT
ROMAN_SPAN_RIGHT = outlines.DIGIT_RIGHT
ROMAN_HALF = 28
ROMAN_MARGIN = 7
ROMAN_BOTTOM_AXIS = 22
ROMAN_CAP_TOP_AXIS = 678
ROMAN_LOW_TOP_AXIS = 415
ROMAN_DOT_BOTTOM = 530
ROMAN_DOT_TOP = 590

# Vulgar fractions: a small numerator top-left, a slash, a small denominator bottom-right.
FRACTION_TEXTS = {
    "\u00bc": "1/4", "\u00bd": "1/2", "\u00be": "3/4", "\u2150": "1/7", "\u2151": "1/9", "\u2152": "1/10",
    "\u2153": "1/3", "\u2154": "2/3", "\u2155": "1/5", "\u2156": "2/5", "\u2157": "3/5", "\u2158": "4/5",
    "\u2159": "1/6", "\u215a": "5/6", "\u215b": "1/8", "\u215c": "3/8", "\u215d": "5/8", "\u215e": "7/8",
    "\u215f": "1/", "\u2189": "0/3",
}
FRACTION_SEPARATOR = "/"
FRACTION_NUMERATOR_BOX = (90, 240, 380, 700)
FRACTION_DENOMINATOR_BOXES = {1: ((360, 510, 0, 320),), 2: ((300, 400, 0, 320), (410, 510, 0, 320))}
FRACTION_DIGIT_HALF = 14
FRACTION_DIGIT_GAP = 5
FRACTION_SLASH_HALF = 16
FRACTION_SLASH_START = (215, 70)
FRACTION_SLASH_END = (385, 630)

# The infinity sign: two loops that cross in the middle.
INFINITY_LEFT_AXIS = 105
INFINITY_RIGHT_AXIS = 495
INFINITY_TOP_AXIS = 510
INFINITY_BOTTOM_AXIS = 190
INFINITY_CROSS_LEFT = 245
INFINITY_CROSS_RIGHT = 355
INFINITY_HALF = 30

# Quotation marks, guillemets, the ellipsis and the Greek ano teleia.
QUOTE_PAIR_SPREAD = 60
QUOTE_HEAD_HALF = 40
QUOTE_HEAD_BOTTOM = 620
QUOTE_HEAD_TOP = 700
QUOTE_TAIL_LENGTH = 80
QUOTE_TAIL_NOTCH = 60
QUOTE_LOW_DROP = -620
QUOTE_FLIP_AXIS = 660
CHEVRON_HALF_WIDTH = 50
CHEVRON_HALF_HEIGHT = 130
CHEVRON_PAIR_SPREAD = 75
CHEVRON_HALF_THICKNESS = 30
ELLIPSIS_DOT_CENTERS = (150, 300, 450)
ELLIPSIS_DOT_HEIGHT = 42
ANO_TELEIA_HEIGHT = 520
GUILLEMET_LEFT = "\u00ab"
GUILLEMET_RIGHT = "\u00bb"
ANGLE_LEFT = "\u2039"
ANGLE_RIGHT = "\u203a"
QUOTE_LEFT_DOUBLE = "\u201c"
QUOTE_RIGHT_DOUBLE = "\u201d"
QUOTE_LOW_DOUBLE = "\u201e"
QUOTE_HIGH_REVERSED_DOUBLE = "\u201f"
QUOTE_HIGH_REVERSED_SINGLE = "\u201b"
ELLIPSIS = "\u2026"
ANO_TELEIA = "\u0387"

# Half-width punctuation U+FF61-FF65 (600 unit cell).
HALFWIDTH_FULL_STOP = "\uff61"
HALFWIDTH_OPEN_CORNER = "\uff62"
HALFWIDTH_CLOSE_CORNER = "\uff63"
HALFWIDTH_COMMA = "\uff64"
HALFWIDTH_MIDDLE_DOT = "\uff65"
RING_OUTER = (210, 0, 350, 140)
RING_INNER = (250, 40, 310, 100)
CORNER_AXIS_LEFT = 215
CORNER_AXIS_RIGHT = 385
HALFWIDTH_MIDDLE_DOT_HALF = 48

# Point and separator look-alikes (RT5-A3).
FULLWIDTH_DOT_BOX = (280, 0, 380, 100)
FULLWIDTH_COMMA_TAIL = ((280, -150), (380, 0), (380, -80))
IDEOGRAPHIC_COMMA_BAR = ((380, 150), (290, -90))
IDEOGRAPHIC_RING_OUTER = (250, 0, 390, 140)
IDEOGRAPHIC_RING_INNER = (290, 40, 350, 100)
ARABIC_DECIMAL_BAR = ((350, 130), (250, -30))
ARABIC_THOUSANDS_HEAD = (255, 330, 345, 420)
ARABIC_THOUSANDS_TAIL = ((255, 230), (345, 330), (345, 270))
ONE_DOT_LEADER_BOX = (215, 0, 305, 70)
SMALL_DOT_BOX = (275, 0, 325, 50)
SMALL_COMMA_TAIL = ((275, -70), (325, 0), (325, -40))
ARABIC_COMMA_HEAD = (260, 60, 340, 140)
ARABIC_COMMA_TAIL = ((260, 260), (340, 140), (340, 200))
LOW_QUOTE_HEAD = (250, 30, 350, 130)
LOW_QUOTE_TAIL = ((250, -110), (350, 30), (350, -50))
SEPARATOR_BAR_HALF = 28
FULLWIDTH_STOP = "\uff0e"
ARABIC_DECIMAL_SEPARATOR = "\u066b"
ONE_DOT_LEADER = "\u2024"
SMALL_FULL_STOP = "\ufe52"
FULLWIDTH_COMMA = "\uff0c"
ARABIC_THOUSANDS_SEPARATOR = "\u066c"
IDEOGRAPHIC_COMMA = "\u3001"
IDEOGRAPHIC_FULL_STOP = "\u3002"
ARABIC_COMMA = "\u060c"
SMALL_COMMA = "\ufe50"
SINGLE_LOW_QUOTE = "\u201a"
ERROR_UNKNOWN_GLYPH = "unknown glyph"
# RT6-A A2 / RT6-B B2: the combining keycap is a key frame, taller and wider than a digit (it reaches below the
# baseline and above the digit top) and thinner than the .notdef box, so it is read as neither.
KEYCAP_FRAME_OUTER = (20, -120, 580, 780)
KEYCAP_FRAME_INNER = (50, -40, 550, 750)
ERROR_UNKNOWN_TOKEN = "unknown token"


def latin_contours(letter):
    """Return the outline of a Latin letter or sign exactly as the font draws it.

    Args:
        letter: a key of segment_glyphs.CHARACTER_SEGMENTS.
    """
    try:
        import segment_glyphs
        if letter not in segment_glyphs.CHARACTER_SEGMENTS:
            # E and r are raw 7-segment glyphs of glyph_outlines, not part of the 14-segment table.
            glyph_name = {character: name for name, character in constants.RAW_GLYPH_CHARS.items()}[letter]
            return outlines.symbol_contours(glyph_name)
        return segment_glyphs.segments_contours(segment_glyphs.CHARACTER_SEGMENTS[letter])
    except Exception as error:
        raise RuntimeError(f"latin_contours({letter!r}) failed: {error}") from error


def diagonal_end(x_name, y_name, other_point):
    """Return one end of a grid diagonal: pulled in at the outline, pulled back at a joint.

    Args:
        x_name: key of X_LEVELS.
        y_name: key of Y_LEVELS.
        other_point: (x, y) of the opposite end.
    """
    try:
        own_x, own_y = X_LEVELS[x_name], Y_LEVELS[y_name]
        if y_name in INTERIOR_LEVELS:
            length = math.hypot(other_point[0] - own_x, other_point[1] - own_y)
            return (own_x + (other_point[0] - own_x) * DIAGONAL_JOINT_TRIM / length,
                    own_y + (other_point[1] - own_y) * DIAGONAL_JOINT_TRIM / length)
        step_x = 0 if own_x == CENTER_X else (DIAGONAL_OUTER_INSET if own_x < CENTER_X else -DIAGONAL_OUTER_INSET)
        step_y = (-DIAGONAL_OUTER_INSET if y_name in TOP_LEVELS
                  else (DIAGONAL_OUTER_INSET if y_name in BOTTOM_LEVELS else 0))
        return (own_x + step_x, own_y + step_y)
    except Exception as error:
        raise RuntimeError(f"diagonal_end({x_name!r}, {y_name!r}) failed: {error}") from error


def grid_contour(token):
    """Return the contour of one grid bar token (`H<y><x1><x2>`, `V<x><y1><y2>` or `D<x1><y1><x2><y2>`).

    Args:
        token: the bar token.
    """
    try:
        kind = token[0]
        if kind == KIND_HORIZONTAL:
            left_x, right_x = sorted((X_LEVELS[token[2]], X_LEVELS[token[3]]))
            return outlines.horizontal_segment(left_x + GAP, right_x - GAP, Y_LEVELS[token[1]])
        if kind == KIND_VERTICAL:
            low_name, high_name = sorted(token[2:4], key=lambda level_name: Y_LEVELS[level_name])
            bottom_y = Y_LEVELS[low_name] + (GAP if low_name in INTERIOR_LEVELS else 0)
            top_y = Y_LEVELS[high_name] - (GAP if high_name in INTERIOR_LEVELS else 0)
            return outlines.vertical_segment(X_LEVELS[token[1]], bottom_y, top_y)
        if kind == KIND_DIAGONAL:
            start = (X_LEVELS[token[1]], Y_LEVELS[token[2]])
            end = (X_LEVELS[token[3]], Y_LEVELS[token[4]])
            return outlines.slanted_bar(diagonal_end(token[1], token[2], end), diagonal_end(token[3], token[4], start))
        raise KeyError(f"{ERROR_UNKNOWN_TOKEN} {token!r}")
    except Exception as error:
        raise RuntimeError(f"grid_contour({token!r}) failed: {error}") from error


def token_contours(token):
    """Return the contours of one recipe token (alias, grid bar, Latin letter, reference or segment name).

    Args:
        token: a token of RECIPES.
    """
    try:
        if token.startswith(PREFIX_LATIN):
            return latin_contours(token[1:])
        if token.startswith(PREFIX_REFERENCE):
            return base_contours(int(token[1:], 16))
        expanded = GRID_ALIASES.get(token, token)
        if expanded[0] in (KIND_HORIZONTAL, KIND_VERTICAL, KIND_DIAGONAL) and expanded[1:2].islower():
            return [grid_contour(expanded)]
        import segment_glyphs
        return [segment_glyphs.segment_contour(expanded)]
    except Exception as error:
        raise RuntimeError(f"token_contours({token!r}) failed: {error}") from error


def accent_contours(accent_name, capital, shift_x=0):
    """Return the contours of an accent mark above a capital or a lowercase letter.

    Args:
        accent_name: one of the ACCENT_* names.
        capital: True for the cap-height position, False for the x-height one.
        shift_x: units to move the acute and grave marks sideways (the Greek tonos).
    """
    try:
        center_x = CENTER_X + shift_x
        center_y = ACCENT_CAP_Y if capital else ACCENT_LOW_Y
        half_width, half_height, half = ACCENT_HALF_WIDTH, ACCENT_HALF_HEIGHT, ACCENT_HALF_THICKNESS
        if accent_name == ACCENT_ACUTE:
            return [outlines.slanted_bar((center_x - half_width, center_y - half_height),
                                         (center_x + half_width, center_y + half_height), half)]
        if accent_name == ACCENT_GRAVE:
            return [outlines.slanted_bar((center_x + half_width, center_y - half_height),
                                         (center_x - half_width, center_y + half_height), half)]
        if accent_name == ACCENT_DIAERESIS:
            return [outlines.dot(CENTER_X - DIAERESIS_SPREAD, center_y), outlines.dot(CENTER_X + DIAERESIS_SPREAD, center_y)]
        if accent_name == ACCENT_BREVE:
            return [
                outlines.slanted_bar((CENTER_X - BREVE_HALF_WIDTH, center_y + BREVE_DROP // 2),
                                     (CENTER_X, center_y - BREVE_DROP // 2), half),
                outlines.slanted_bar((CENTER_X, center_y - BREVE_DROP // 2),
                                     (CENTER_X + BREVE_HALF_WIDTH, center_y + BREVE_DROP // 2), half),
            ]
        if accent_name == ACCENT_DIAERESIS_ACUTE:
            raised = accent_contours(ACCENT_ACUTE, capital, shift_x)
            return accent_contours(ACCENT_DIAERESIS, capital) + [
                [(point_x, point_y + STACKED_ACUTE_RAISE) for point_x, point_y in contour] for contour in raised]
        raise KeyError(f"{ERROR_UNKNOWN_TOKEN} {accent_name!r}")
    except Exception as error:
        raise RuntimeError(f"accent_contours({accent_name!r}) failed: {error}") from error


def base_contours(code_point):
    """Return the contours of a recipe without its accent.

    Args:
        code_point: a key of RECIPES.
    """
    try:
        contours = []
        for token in RECIPES[code_point].partition(ACCENT_SEPARATOR)[0].split():
            contours += token_contours(token)
        return contours
    except Exception as error:
        raise RuntimeError(f"base_contours({code_point:#06x}) failed: {error}") from error


def recipe_contours(code_point):
    """Return the contours of a recipe glyph (a letter with its accent, if any).

    Args:
        code_point: a key of RECIPES.
    """
    try:
        contours = base_contours(code_point)
        accent_name = RECIPES[code_point].partition(ACCENT_SEPARATOR)[2]
        if accent_name:
            contours += accent_contours(accent_name, unicodedata.category(chr(code_point)) == "Lu",
                                        TONOS_SHIFT_X if code_point in GREEK_RANGE else 0)
        return contours
    except Exception as error:
        raise RuntimeError(f"recipe_contours({code_point:#06x}) failed: {error}") from error


def slot_letter_contours(letter, left_x, right_x, lowercase):
    """Return a narrow I, V or X (thin strokes) drawn inside one slot of a Roman numeral.

    Args:
        letter: 'I', 'V' or 'X'.
        left_x: left edge of the slot.
        right_x: right edge of the slot.
        lowercase: True for the x-height forms.
    """
    try:
        half = ROMAN_HALF
        top_axis = ROMAN_LOW_TOP_AXIS if lowercase else ROMAN_CAP_TOP_AXIS
        bottom_axis = ROMAN_BOTTOM_AXIS
        inner_left, inner_right = left_x + ROMAN_MARGIN, right_x - ROMAN_MARGIN
        center_x = (left_x + right_x) // 2
        if letter == "I":
            contours = [outlines.vertical_segment(center_x, bottom_axis, top_axis, half),
                        outlines.horizontal_segment(inner_left, inner_right, bottom_axis, half)]
            if lowercase:
                contours.append(outlines.rectangle(center_x - half, ROMAN_DOT_BOTTOM, center_x + half, ROMAN_DOT_TOP))
            else:
                contours.append(outlines.horizontal_segment(inner_left, inner_right, top_axis, half))
            return contours
        if letter == "V":
            return [outlines.slanted_bar((inner_left, top_axis), (center_x, bottom_axis), half),
                    outlines.slanted_bar((inner_right, top_axis), (center_x, bottom_axis), half)]
        if letter == "X":
            return [outlines.slanted_bar((inner_left, top_axis), (inner_right, bottom_axis), half),
                    outlines.slanted_bar((inner_left, bottom_axis), (inner_right, top_axis), half)]
        raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {letter!r}")
    except Exception as error:
        raise RuntimeError(f"slot_letter_contours({letter!r}) failed: {error}") from error


def roman_numeral_contours(code_point):
    """Return a Roman numeral U+2160-217F: the Latin letter, or the letters squeezed into one cell.

    Args:
        code_point: U+2160-217F.
    """
    try:
        lowercase = code_point >= ROMAN_LOWERCASE_START
        text = ROMAN_TEXTS[code_point - (ROMAN_LOWERCASE_START if lowercase else ROMAN_CAPITAL_START)]
        text = text.lower() if lowercase else text
        if len(text) == 1:
            return latin_contours(text)
        slot_width = (ROMAN_SPAN_RIGHT - ROMAN_SPAN_LEFT) // len(text)
        contours = []
        for index, letter in enumerate(text.upper()):
            left_x = ROMAN_SPAN_LEFT + index * slot_width
            contours += slot_letter_contours(letter, left_x, left_x + slot_width, lowercase)
        return contours
    except Exception as error:
        raise RuntimeError(f"roman_numeral_contours({code_point:#06x}) failed: {error}") from error


def fraction_contours(character):
    """Return a vulgar fraction: small numerator top-left, slash, small denominator bottom-right.

    Args:
        character: a key of FRACTION_TEXTS.
    """
    try:
        import segment_glyphs
        numerator, separator, denominator = FRACTION_TEXTS[character].partition(FRACTION_SEPARATOR)
        contours = segment_glyphs.boxed_digit_contours(
            int(numerator), FRACTION_NUMERATOR_BOX, FRACTION_DIGIT_HALF, FRACTION_DIGIT_GAP)
        contours.append(outlines.slanted_bar(FRACTION_SLASH_START, FRACTION_SLASH_END, FRACTION_SLASH_HALF))
        for digit_text, box in zip(denominator, FRACTION_DENOMINATOR_BOXES.get(len(denominator), ())):
            contours += segment_glyphs.boxed_digit_contours(int(digit_text), box, FRACTION_DIGIT_HALF, FRACTION_DIGIT_GAP)
        return contours
    except Exception as error:
        raise RuntimeError(f"fraction_contours({character!r}) failed: {error}") from error


def infinity_contours():
    """Return the infinity sign: two loops joined by a crossing."""
    try:
        half = INFINITY_HALF
        left, right = INFINITY_LEFT_AXIS, INFINITY_RIGHT_AXIS
        top, bottom = INFINITY_TOP_AXIS, INFINITY_BOTTOM_AXIS
        cross_left, cross_right = INFINITY_CROSS_LEFT, INFINITY_CROSS_RIGHT
        return [
            outlines.vertical_segment(left, bottom, top, half),
            outlines.vertical_segment(right, bottom, top, half),
            outlines.horizontal_segment(left + GAP, cross_left, top, half),
            outlines.horizontal_segment(left + GAP, cross_left, bottom, half),
            outlines.horizontal_segment(cross_right, right - GAP, top, half),
            outlines.horizontal_segment(cross_right, right - GAP, bottom, half),
            outlines.slanted_bar((cross_left, top), (cross_right, bottom), half),
            outlines.slanted_bar((cross_left, bottom), (cross_right, top), half),
        ]
    except Exception as error:
        raise RuntimeError(f"infinity_contours failed: {error}") from error


def quote_head_contours(tail_to_right, flipped=False, drop=0, center_x=CENTER_X):
    """Return one quotation comma (head and tail), optionally flipped upside down or moved down.

    Args:
        tail_to_right: True for the opening (reversed) form whose tail points right.
        flipped: True to mirror it vertically about the head (tail above the head).
        drop: units added to y.
        center_x: x of the head centre.
    """
    try:
        half = QUOTE_HEAD_HALF
        tail_far_x, tail_near_x = ((center_x + half, center_x - half) if tail_to_right
                                   else (center_x - half, center_x + half))
        tail = [(tail_far_x, QUOTE_HEAD_BOTTOM - QUOTE_TAIL_LENGTH), (tail_near_x, QUOTE_HEAD_BOTTOM),
                (tail_near_x, QUOTE_HEAD_BOTTOM - QUOTE_TAIL_NOTCH)]
        head = outlines.rectangle(center_x - half, QUOTE_HEAD_BOTTOM, center_x + half, QUOTE_HEAD_TOP)
        if flipped:
            tail = [(point_x, 2 * QUOTE_FLIP_AXIS - point_y) for point_x, point_y in tail]
        return [outlines.clockwise([(point_x, point_y + drop) for point_x, point_y in contour])
                for contour in (head, tail)]
    except Exception as error:
        raise RuntimeError(f"quote_head_contours failed: {error}") from error


def chevron_contours(center_x, points_left):
    """Return one angle bracket (a chevron) of a guillemet.

    Args:
        center_x: x of the chevron centre.
        points_left: True for '<', False for '>'.
    """
    try:
        tip_x = center_x - CHEVRON_HALF_WIDTH if points_left else center_x + CHEVRON_HALF_WIDTH
        open_x = center_x + CHEVRON_HALF_WIDTH if points_left else center_x - CHEVRON_HALF_WIDTH
        middle_y = outlines.MIDDLE_AXIS
        return [outlines.slanted_bar((open_x, middle_y + CHEVRON_HALF_HEIGHT), (tip_x, middle_y), CHEVRON_HALF_THICKNESS),
                outlines.slanted_bar((tip_x, middle_y), (open_x, middle_y - CHEVRON_HALF_HEIGHT), CHEVRON_HALF_THICKNESS)]
    except Exception as error:
        raise RuntimeError(f"chevron_contours failed: {error}") from error


def quote_contours(character):
    """Return a quotation mark, guillemet, ellipsis or the Greek ano teleia.

    Args:
        character: one of constants.QUOTE_PUNCTUATION_CHARS.
    """
    try:
        spread = QUOTE_PAIR_SPREAD
        if character == QUOTE_LEFT_DOUBLE:
            return (quote_head_contours(True, center_x=CENTER_X - spread) + quote_head_contours(True, center_x=CENTER_X + spread))
        if character == QUOTE_RIGHT_DOUBLE:
            return (quote_head_contours(False, center_x=CENTER_X - spread) + quote_head_contours(False, center_x=CENTER_X + spread))
        if character == QUOTE_LOW_DOUBLE:
            return (quote_head_contours(False, drop=QUOTE_LOW_DROP, center_x=CENTER_X - spread)
                    + quote_head_contours(False, drop=QUOTE_LOW_DROP, center_x=CENTER_X + spread))
        if character == QUOTE_HIGH_REVERSED_DOUBLE:
            return (quote_head_contours(True, True, center_x=CENTER_X - spread) + quote_head_contours(True, True, center_x=CENTER_X + spread))
        if character == QUOTE_HIGH_REVERSED_SINGLE:
            return quote_head_contours(True, True)
        if character in (GUILLEMET_LEFT, GUILLEMET_RIGHT):
            points_left = character == GUILLEMET_LEFT
            return (chevron_contours(CENTER_X - CHEVRON_PAIR_SPREAD, points_left)
                    + chevron_contours(CENTER_X + CHEVRON_PAIR_SPREAD, points_left))
        if character in (ANGLE_LEFT, ANGLE_RIGHT):
            return chevron_contours(CENTER_X, character == ANGLE_LEFT)
        if character == ELLIPSIS:
            return [outlines.dot(center_x, ELLIPSIS_DOT_HEIGHT) for center_x in ELLIPSIS_DOT_CENTERS]
        if character == ANO_TELEIA:
            return [outlines.dot(CENTER_X, ANO_TELEIA_HEIGHT)]
        raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {character!r}")
    except Exception as error:
        raise RuntimeError(f"quote_contours({character!r}) failed: {error}") from error


def ring_contours(outer_box, inner_box):
    """Return a square ring: a clockwise outer contour and a counter-clockwise hole.

    Args:
        outer_box: (left, bottom, right, top) of the outside.
        inner_box: (left, bottom, right, top) of the hole.
    """
    try:
        return [outlines.rectangle(*outer_box), list(reversed(outlines.rectangle(*inner_box)))]
    except Exception as error:
        raise RuntimeError(f"ring_contours failed: {error}") from error


def comma_contours(head_box, tail_points):
    """Return a square head with a triangular tail (a comma).

    Args:
        head_box: (left, bottom, right, top) of the head.
        tail_points: three (x, y) points of the tail.
    """
    try:
        return [outlines.rectangle(*head_box), outlines.clockwise(list(tail_points))]
    except Exception as error:
        raise RuntimeError(f"comma_contours failed: {error}") from error


def fullwidth_contours(character):
    """Return a full-width punctuation glyph: the ASCII outline moved into the middle of the 1000 cell.

    Args:
        character: one of constants.FULLWIDTH_PUNCTUATION_CHARS.
    """
    try:
        import segment_glyphs
        code_point = ord(character)
        if code_point in FULLWIDTH_DOUBLE_PARENS:
            paren = latin_contours(FULLWIDTH_DOUBLE_PARENS[code_point])
            return [segment_glyphs.shift_contour(contour, FULLWIDTH_SHIFT + offset)
                    for offset in (-DOUBLE_PAREN_SPREAD, DOUBLE_PAREN_SPREAD) for contour in paren]
        ascii_character = chr(code_point - FULLWIDTH_ASCII_OFFSET)
        return [segment_glyphs.shift_contour(contour, FULLWIDTH_SHIFT) for contour in latin_contours(ascii_character)]
    except Exception as error:
        raise RuntimeError(f"fullwidth_contours({character!r}) failed: {error}") from error


def halfwidth_contours(character):
    """Return a half-width ideographic punctuation glyph (U+FF61-FF65).

    Args:
        character: one of constants.HALFWIDTH_PUNCTUATION_CHARS.
    """
    try:
        if character == HALFWIDTH_FULL_STOP:
            return ring_contours(RING_OUTER, RING_INNER)
        if character == HALFWIDTH_OPEN_CORNER:
            return [outlines.vertical_segment(CORNER_AXIS_LEFT, 430, Y_LEVELS["u"]),
                    outlines.horizontal_segment(CORNER_AXIS_LEFT, 430, Y_LEVELS["u"])]
        if character == HALFWIDTH_CLOSE_CORNER:
            return [outlines.vertical_segment(CORNER_AXIS_RIGHT, -70, 250),
                    outlines.horizontal_segment(170, CORNER_AXIS_RIGHT, -70)]
        if character == HALFWIDTH_COMMA:
            return [outlines.slanted_bar((350, 150), (270, -70), SEPARATOR_BAR_HALF - 2)]
        if character == HALFWIDTH_MIDDLE_DOT:
            half = HALFWIDTH_MIDDLE_DOT_HALF
            return [outlines.rectangle(CENTER_X - half, outlines.MIDDLE_AXIS - half, CENTER_X + half, outlines.MIDDLE_AXIS + half)]
        raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {character!r}")
    except Exception as error:
        raise RuntimeError(f"halfwidth_contours({character!r}) failed: {error}") from error


def inert_glyph_contours(character):
    """Return the contours of an RT5-A2 inert glyph (clockwise polygons, holes counter-clockwise).

    Args:
        character: one of constants.INERT_TEXT_CHARS.
    """
    try:
        code_point = ord(character)
        if character in constants.FULLWIDTH_PUNCTUATION_CHARS:
            return fullwidth_contours(character)
        if character in constants.HALFWIDTH_PUNCTUATION_CHARS:
            return halfwidth_contours(character)
        if character in constants.QUOTE_PUNCTUATION_CHARS:
            return quote_contours(character)
        if character == constants.CHAR_INFINITY:
            return infinity_contours()
        if character in FRACTION_TEXTS:
            return fraction_contours(character)
        if character == constants.CHAR_COMBINING_KEYCAP:
            return ring_contours(KEYCAP_FRAME_OUTER, KEYCAP_FRAME_INNER)
        if character in constants.ZERO_ADVANCE_INERT_CHARS:
            return []
        if code_point in RECIPES:
            return recipe_contours(code_point)
        if ROMAN_CAPITAL_START <= code_point < ROMAN_LOWERCASE_START + len(ROMAN_TEXTS):
            return roman_numeral_contours(code_point)
        raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {character!r}")
    except Exception as error:
        raise RuntimeError(f"inert_glyph_contours({character!r}) failed: {error}") from error


def separator_lookalike_contours(character):
    """Return the contours of an RT5-A3 point or separator look-alike, each unlike the ASCII '.' and ','.

    Args:
        character: one of constants.POINT_LOOKALIKE_CHARS + constants.DIGIT_SEPARATOR_LOOKALIKE_CHARS.
    """
    try:
        builders = {
            FULLWIDTH_STOP: lambda: [outlines.rectangle(*FULLWIDTH_DOT_BOX)],
            FULLWIDTH_COMMA: lambda: comma_contours(FULLWIDTH_DOT_BOX, FULLWIDTH_COMMA_TAIL),
            IDEOGRAPHIC_COMMA: lambda: [outlines.slanted_bar(*IDEOGRAPHIC_COMMA_BAR, 30)],
            IDEOGRAPHIC_FULL_STOP: lambda: ring_contours(IDEOGRAPHIC_RING_OUTER, IDEOGRAPHIC_RING_INNER),
            ARABIC_DECIMAL_SEPARATOR: lambda: [outlines.slanted_bar(*ARABIC_DECIMAL_BAR, SEPARATOR_BAR_HALF)],
            ARABIC_THOUSANDS_SEPARATOR: lambda: comma_contours(ARABIC_THOUSANDS_HEAD, ARABIC_THOUSANDS_TAIL),
            ONE_DOT_LEADER: lambda: [outlines.rectangle(*ONE_DOT_LEADER_BOX)],
            SMALL_FULL_STOP: lambda: [outlines.rectangle(*SMALL_DOT_BOX)],
            SMALL_COMMA: lambda: comma_contours(SMALL_DOT_BOX, SMALL_COMMA_TAIL),
            ARABIC_COMMA: lambda: comma_contours(ARABIC_COMMA_HEAD, ARABIC_COMMA_TAIL),
            SINGLE_LOW_QUOTE: lambda: comma_contours(LOW_QUOTE_HEAD, LOW_QUOTE_TAIL),
        }
        if character not in builders:
            raise KeyError(f"{ERROR_UNKNOWN_GLYPH} {character!r}")
        return builders[character]()
    except Exception as error:
        raise RuntimeError(f"separator_lookalike_contours({character!r}) failed: {error}") from error
