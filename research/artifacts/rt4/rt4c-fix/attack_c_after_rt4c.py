#!/usr/bin/env python3
"""RT4 red team C: GlyphCalc in real app and browser contexts.

Reproduces every finding of research/RT4-C-apps.md.

Promise under attack: in real apps the reader sees the correct result or no result, never a
wrong-looking one, and the font never corrupts the user's text (copy, search, accessibility).

How a browser rendering is classified (no guessing from pixels):
  * Diagnostic copies of the shipped fonts are built (``build``): identical, except that every
    visible result glyph (``res0``..``res9``, ``resMinus``, ``resRem``, ``resErr``, ``bead0``..``bead9``)
    gets its own advance, 600 + 10 x code units (digit d: code d + 1). A second copy has no GSUB
    ("off" twin). Every case is rendered three times: real font (for the screenshot), diagnostic
    font and the off twin. The width difference, in font units, is the total advance of the
    visible result glyphs, because every source glyph keeps its advance (checked: ``selfcheck``).
  * That number is compared with what HarfBuzz (uharfbuzz, same diagnostic font) gives for the
    whole text and for every segmentation of the text into at most two or three shaping runs. The
    verdict says which shown results the browser's width is consistent with, and the oracle
    (glyphcalc/tests/testlib.Oracle on the whole text) says what a correct font must show.
  * Screenshots (real fonts) are saved for every case so each verdict can be checked by eye.

Usage (Playwright 1.57 matches the cached browser builds; see ``VENV_HINT``):
    research/artifacts/rt4/tmp/venv/bin/python research/artifacts/rt4/attack_c.py build
    ... attack_c.py selfcheck            # source glyph advances are unchanged by shaping
    ... attack_c.py shape                # font-level findings (uharfbuzz only, no browser)
    ... attack_c.py cases  --engine chrome|firefox|webkit
    ... attack_c.py typing --engine chrome|firefox|webkit
    ... attack_c.py ux     --engine chrome|firefox|webkit   (hit-testing, copy, find, a11y)
    ... attack_c.py pdf                  # Chrome print-to-PDF text layer
    ... attack_c.py all                  # everything, one browser at a time

Outputs: research/artifacts/rt4/results/*.json and research/artifacts/rt4/screens/*.png.
Own HTTP server on port 18977 (not 8000). At most one browser runs at a time.
"""

import argparse
import functools
import html
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import time

# This patched copy (RT4-C fix verification) lives in research/artifacts/rt4/rt4c-fix/; it shares
# the attack's artifact directory (tmp/, screens/, results/) one level up.
ARTIFACT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKTREE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR)))
GLYPHCALC_DIR = os.path.join(WORKTREE_DIR, "glyphcalc")
sys.path.insert(0, os.path.join(GLYPHCALC_DIR, "tests"))
sys.path.insert(0, os.path.join(GLYPHCALC_DIR, "src"))

import constants  # noqa: E402
import testlib  # noqa: E402

TMP_DIR = os.path.join(ARTIFACT_DIR, "tmp")
FONT_TMP_DIR = os.path.join(TMP_DIR, "fonts")
PAGE_TMP_DIR = os.path.join(TMP_DIR, "pages")
SCREENS_DIR = os.path.join(ARTIFACT_DIR, "screens")
RESULTS_DIR = os.path.join(ARTIFACT_DIR, "results")
VENV_HINT = "python3 -m venv --system-site-packages research/artifacts/rt4/tmp/venv && venv/bin/pip install playwright==1.57.0"

SERVER_PORT = 18977
SERVER_HOST = "127.0.0.1"
BASE_URL = f"http://{SERVER_HOST}:{SERVER_PORT}"
CHROME_BINARY = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

ENGINE_CHROME = "chrome"
ENGINE_FIREFOX = "firefox"
ENGINE_WEBKIT = "webkit"
ENGINES = (ENGINE_CHROME, ENGINE_FIREFOX, ENGINE_WEBKIT)

STYLE_REGULAR = constants.STYLE_REGULAR
STYLE_STRICT = constants.STYLE_STRICT
STYLES = (STYLE_REGULAR, STYLE_STRICT)
STYLE_BOUNDARY = {STYLE_REGULAR: constants.BOUNDARY_LOOSE, STYLE_STRICT: constants.BOUNDARY_STRICT}

VARIANT_REAL = "real"
VARIANT_DIAG = "diag"
VARIANT_OFF = "off"
SLICE_LATIN = "latin"
SLICE_REST = "rest"
SLICED_FAMILY_SUFFIX = " Sliced"
CAPS_FAMILY_SUFFIX = " Caps"
CSS_MARK_SLICED = "--sliced"
CSS_MARK_CAPS = "--capsfont"
CAPS_FEATURE_TAGS = ("c2pc", "c2sc", "pcap", "smcp")

RESULT_DIGIT_GLYPHS = tuple(f"res{digit}" for digit in range(10))
BEAD_DIGIT_GLYPHS = tuple(f"bead{digit}" for digit in range(10))
RESULT_SIGN_CODES = {"resMinus": 11, "resRem": 12, "resErr": 13}
DIAG_BASE_ADVANCE = 600
DIAG_STEP_UNITS = 10
UNITS_TOLERANCE = 3.0
UNITS_PER_EM = 1000
FEATURE_SS01 = "ss01"

KIND_HTML = "html"
KIND_CANVAS = "canvas"
KIND_SVG = "svg"
KIND_ELEMENT = "element"
KIND_VISUAL = "visual"
AXIS_X = "x"
AXIS_Y = "y"

VERDICT_CORRECT = "CORRECT"
VERDICT_UNTOUCHED = "UNTOUCHED"
VERDICT_NO_RESULT = "NO-RESULT"
VERDICT_PARTIAL = "PARTIAL"
VERDICT_WRONG = "WRONG"
VERDICT_UNEXPLAINED = "UNEXPLAINED"
VERDICT_VISUAL = "VISUAL-ONLY"
VERDICT_WRONG_LOOKING = "WRONG-LOOKING"
DEFAULT_IGNORABLES = "\u00ad\u200b\u200c\u200d\u2060\ufeff"
SAFE_VERDICTS = (VERDICT_CORRECT, VERDICT_UNTOUCHED, VERDICT_NO_RESULT, VERDICT_PARTIAL, VERDICT_VISUAL)

# Google Fonts' "latin" unicode-range, used verbatim by Fontsource-style slicing pipelines.
GOOGLE_LATIN_RANGE = ("U+0000-00FF, U+0131, U+0152-0153, U+02BB-02BC, U+02C6, U+02DA, U+02DC, U+0304, "
                      "U+0308, U+0329, U+2000-206F, U+20AC, U+2122, U+2191, U+2193, U+2212, U+2215, "
                      "U+FEFF, U+FFFD")

TEXT_HELLO_SUM = "129+871="
TEXT_GUARD_SPACE = "2+2= 5"
TEXT_THOUSANDS = "1 000+1="
TEXT_TWO_SUMS = "1+1= 2+2="
TEXT_SIGNED_ANSWER = "7-9= -2"
TEXT_HEX = "0x10+1="
TEXT_EXPONENT = "1e5+1="
TEXT_CELL = "a1+1="
TEXT_IN_WORDS = "total 64+36= ok"
TEXT_PRODUCT = "512*512="
CSS_SMALL_CAPS = "font-variant-caps: small-caps;"
CSS_NOWRAP = "white-space: nowrap;"
CSS_WRAP_BOX = "white-space: normal; width: 130px; word-break: normal;"

PAGE_FONT_SIZE_PX = 40
CANVAS_FONT_SIZE_PX = 40
PAGE_WAIT_MS = 400


def log(message):
    """Print one progress line, flushed.

    Args:
        message: text to print.
    """
    try:
        print(message, flush=True)
    except Exception as error:
        raise RuntimeError(f"log failed: {error}") from error


def ensure_dirs():
    """Create the output and scratch folders."""
    try:
        for folder in (TMP_DIR, FONT_TMP_DIR, PAGE_TMP_DIR, SCREENS_DIR, RESULTS_DIR):
            os.makedirs(folder, exist_ok=True)
    except Exception as error:
        raise RuntimeError(f"ensure_dirs failed: {error}") from error


# --------------------------------------------------------------------------------------------
# Fonts
# --------------------------------------------------------------------------------------------

def result_code(glyph_name):
    """Return the diagnostic code of a visible result glyph, or None for any other glyph.

    Args:
        glyph_name: glyph name.
    """
    try:
        if glyph_name in RESULT_DIGIT_GLYPHS:
            return RESULT_DIGIT_GLYPHS.index(glyph_name) + 1
        if glyph_name in BEAD_DIGIT_GLYPHS:
            return BEAD_DIGIT_GLYPHS.index(glyph_name) + 1
        return RESULT_SIGN_CODES.get(glyph_name)
    except Exception as error:
        raise RuntimeError(f"result_code({glyph_name}) failed: {error}") from error


def font_file(style_name, variant, slice_name=None, caps=False):
    """Return the path of a generated (or, for VARIANT_REAL unsliced, shipped) font.

    Args:
        style_name: Regular or Strict.
        variant: VARIANT_REAL, VARIANT_DIAG or VARIANT_OFF.
        slice_name: None, SLICE_LATIN or SLICE_REST.
        caps: True for the copy with real small-caps features (suggested fix, finding A).
    """
    try:
        if variant == VARIANT_REAL and slice_name is None and not caps:
            return constants.font_paths(style_name)["ttf"]
        suffix = (f"-{slice_name}" if slice_name else "") + ("-caps" if caps else "")
        return os.path.join(FONT_TMP_DIR, f"GC-{variant}-{style_name}{suffix}.ttf")
    except Exception as error:
        raise RuntimeError(f"font_file failed: {error}") from error


def font_url(style_name, variant, slice_name=None, caps=False):
    """Return the URL (on the RT4 server) of a font file.

    Args:
        style_name: Regular or Strict.
        variant: VARIANT_REAL, VARIANT_DIAG or VARIANT_OFF.
        slice_name: None, SLICE_LATIN or SLICE_REST.
        caps: see font_file.
    """
    try:
        if variant == VARIANT_REAL and slice_name is None and not caps:
            return f"/glyphcalc/fonts/GlyphCalc-{style_name}.woff2"
        relative = os.path.relpath(font_file(style_name, variant, slice_name, caps), WORKTREE_DIR)
        return "/" + relative.replace(os.sep, "/")
    except Exception as error:
        raise RuntimeError(f"font_url failed: {error}") from error


def family_name(style_name, variant, sliced=False, caps=False):
    """Return the CSS family name used on the generated pages.

    Args:
        style_name: Regular or Strict.
        variant: VARIANT_REAL, VARIANT_DIAG or VARIANT_OFF.
        sliced: True for the unicode-range sliced family.
        caps: True for the family with real small-caps features.
    """
    try:
        return (f"GC {variant} {style_name}" + (SLICED_FAMILY_SUFFIX if sliced else "")
                + (CAPS_FAMILY_SUFFIX if caps else ""))
    except Exception as error:
        raise RuntimeError(f"family_name failed: {error}") from error


def build_fonts():
    """Build the diagnostic fonts, the no-GSUB twins and the unicode-range slices."""
    try:
        from fontTools.ttLib import TTFont
        from fontTools import subset

        ensure_dirs()
        for style_name in STYLES:
            shipped = testlib.open_font(constants.font_paths(style_name)["ttf"])
            metrics = shipped["hmtx"].metrics
            for glyph_name in list(metrics):
                code = result_code(glyph_name)
                if code is not None:
                    metrics[glyph_name] = (DIAG_BASE_ADVANCE + DIAG_STEP_UNITS * code, metrics[glyph_name][1])
            shipped.save(font_file(style_name, VARIANT_DIAG))
            no_gsub = TTFont(font_file(style_name, VARIANT_DIAG))
            # The shipped fonts carry smcp/pcap/c2sc/c2pc (C-2 fix): the off twin keeps those
            # lookups (otherwise the browser synthesizes small caps there and the width
            # difference would include the synthesized letters) and loses every computing one.
            for record in no_gsub["GSUB"].table.FeatureList.FeatureRecord:
                if record.FeatureTag not in CAPS_FEATURE_TAGS:
                    record.Feature.LookupListIndex = []
                    record.Feature.LookupCount = 0
            no_gsub.save(font_file(style_name, VARIANT_OFF))
            log(f"built diag/off fonts for {style_name}")
        latin_codepoints = parse_unicode_range(GOOGLE_LATIN_RANGE)
        for style_name in STYLES:
            for variant in (VARIANT_REAL, VARIANT_DIAG, VARIANT_OFF):
                source_path = font_file(style_name, VARIANT_DIAG if variant == VARIANT_DIAG else
                                        (VARIANT_OFF if variant == VARIANT_OFF else VARIANT_REAL))
                cmap_codepoints = set(TTFont(source_path).getBestCmap())
                slices = {SLICE_LATIN: sorted(cmap_codepoints & latin_codepoints),
                          SLICE_REST: sorted(cmap_codepoints - latin_codepoints)}
                for slice_name, codepoints in slices.items():
                    options = subset.Options()
                    options.layout_features = ["*"]
                    options.glyph_names = True
                    options.notdef_outline = True
                    options.name_IDs = ["*"]
                    subsetter = subset.Subsetter(options=options)
                    font = TTFont(source_path)
                    subsetter.populate(unicodes=codepoints)
                    subsetter.subset(font)
                    font.save(font_file(style_name, variant, slice_name))
            log(f"built unicode-range slices for {style_name}")
        for style_name in STYLES:
            for variant in (VARIANT_REAL, VARIANT_DIAG, VARIANT_OFF):
                font = TTFont(font_file(style_name, VARIANT_DIAG if variant == VARIANT_OFF else variant))
                if variant == VARIANT_OFF:
                    # The off twin keeps the caps features (so letters are not synthesized there
                    # either) but no computing feature.
                    for record in font["GSUB"].table.FeatureList.FeatureRecord:
                        if record.FeatureTag not in CAPS_FEATURE_TAGS:
                            record.Feature.LookupListIndex = []
                            record.Feature.LookupCount = 0
                add_caps_features(font)
                font.save(font_file(style_name, variant, caps=True))
            log(f"built small-caps-feature copies for {style_name}")
    except Exception as error:
        raise RuntimeError(f"build_fonts failed: {error}") from error


def add_caps_features(font):
    """Add smcp / pcap (a-z -> A-Z glyphs) and c2sc / c2pc (A-Z identity) so browsers stop synthesizing.

    This is the suggested fix for finding A: with a real feature the browser shapes the letters
    with the font itself, in the same run as the digits, instead of a scaled synthetic run.
    The lookups are appended after every computing lookup and touch letters only.

    Args:
        font: fontTools TTFont with a GSUB table (modified in place).
    """
    try:
        from fontTools.ttLib.tables import otTables

        cmap = font.getBestCmap()
        table = font["GSUB"].table
        if any(record.FeatureTag in CAPS_FEATURE_TAGS for record in table.FeatureList.FeatureRecord):
            # The shipped font already has the caps features (C-2 fix); adding them again
            # would duplicate the tags.
            return
        lower_map = {cmap[code]: cmap[code - 32] for code in range(ord("a"), ord("z") + 1)}
        upper_map = {cmap[code]: cmap[code] for code in range(ord("A"), ord("Z") + 1)}
        new_lookup_index = {}
        for key, mapping in (("lower", lower_map), ("upper", upper_map)):
            subtable = otTables.SingleSubst()
            subtable.mapping = mapping
            lookup = otTables.Lookup()
            lookup.LookupType = 1
            lookup.LookupFlag = 0
            lookup.SubTable = [subtable]
            lookup.SubTableCount = 1
            table.LookupList.Lookup.append(lookup)
            new_lookup_index[key] = len(table.LookupList.Lookup) - 1
        table.LookupList.LookupCount = len(table.LookupList.Lookup)
        records = list(table.FeatureList.FeatureRecord)
        old_tags = [record.FeatureTag for record in records]
        for tag in CAPS_FEATURE_TAGS:
            feature = otTables.Feature()
            feature.FeatureParams = None
            feature.LookupListIndex = [new_lookup_index["lower" if tag in ("smcp", "pcap") else "upper"]]
            feature.LookupCount = 1
            record = otTables.FeatureRecord()
            record.FeatureTag = tag
            record.Feature = feature
            records.append(record)
        order = sorted(range(len(records)), key=lambda index: records[index].FeatureTag)
        remap = {old_index: new_index for new_index, old_index in enumerate(order)}
        table.FeatureList.FeatureRecord = [records[index] for index in order]
        table.FeatureList.FeatureCount = len(records)
        added = [remap[len(old_tags) + offset] for offset in range(len(CAPS_FEATURE_TAGS))]
        for script_record in table.ScriptList.ScriptRecord:
            language_systems = [script_record.Script.DefaultLangSys] + [
                record.LangSys for record in script_record.Script.LangSysRecord]
            for language_system in language_systems:
                if language_system is None:
                    continue
                if not language_system.FeatureIndex:
                    continue
                indices = [remap[index] for index in language_system.FeatureIndex] + added
                language_system.FeatureIndex = sorted(indices)
                language_system.FeatureCount = len(indices)
    except Exception as error:
        raise RuntimeError(f"add_caps_features failed: {error}") from error


def parse_unicode_range(range_text):
    """Return the set of code points of a CSS unicode-range value.

    Args:
        range_text: e.g. "U+0000-00FF, U+0131".
    """
    try:
        codepoints = set()
        for piece in range_text.split(","):
            piece = piece.strip().upper().replace("U+", "")
            if "-" in piece:
                first, last = piece.split("-")
                codepoints.update(range(int(first, 16), int(last, 16) + 1))
            else:
                codepoints.add(int(piece, 16))
        return codepoints
    except Exception as error:
        raise RuntimeError(f"parse_unicode_range failed: {error}") from error


# --------------------------------------------------------------------------------------------
# HarfBuzz candidates
# --------------------------------------------------------------------------------------------

class DiagShaper:
    """Shapes text with the diagnostic font of one style and reports visible results."""

    def __init__(self, style_name):
        """Load the diagnostic font, its display map and the oracle.

        Args:
            style_name: Regular or Strict.
        """
        try:
            self.style_name = style_name
            self.shaper = testlib.HarfBuzzShaper(font_file(style_name, VARIANT_DIAG))
            self.widths, self.display_map = testlib.load_display_map(constants.font_paths(style_name)["display_map"])
            self.oracle = testlib.Oracle(self.widths, STYLE_BOUNDARY[style_name])
            self.advances = {}
            from fontTools.ttLib import TTFont
            metrics = TTFont(font_file(style_name, VARIANT_DIAG))["hmtx"].metrics
            for glyph_name, (advance, _bearing) in metrics.items():
                if result_code(glyph_name) is not None:
                    self.advances[glyph_name] = advance
            self.cache = {}
        except Exception as error:
            raise RuntimeError(f"DiagShaper({style_name}) failed: {error}") from error

    def segment(self, text, features_key):
        """Return (result units, list of shown result strings) for one shaping run.

        Args:
            text: the run's text.
            features_key: tuple of enabled extra feature tags.
        """
        try:
            cache_key = (text, features_key)
            if cache_key in self.cache:
                return self.cache[cache_key]
            if not text:
                self.cache[cache_key] = (0, [])
                return self.cache[cache_key]
            features = {tag: True for tag in features_key}
            names, clusters = self.shaper.shape(text, features)
            units = sum(self.advances.get(name, 0) for name in names)
            decoded = testlib.decode_glyphs(names, clusters, text, self.display_map, mark_results=True)
            shown = extract_results(decoded)
            self.cache[cache_key] = (units, shown)
            return self.cache[cache_key]
        except testlib.ShapingAborted:
            self.cache[(text, features_key)] = (0, ["<abort>"])
            return self.cache[(text, features_key)]
        except Exception as error:
            raise RuntimeError(f"segment({text!r}) failed: {error}") from error

    def expected(self, text):
        """Return (units, shown result strings) a correct font must give for the whole text.

        Args:
            text: the whole logical text.
        """
        try:
            reader_text = "".join(character for character in text if character not in DEFAULT_IGNORABLES)
            rendered = self.oracle.render(reader_text, mark_results=True)
            shown = extract_results(rendered)
            units = 0
            for result_text in shown:
                for character in result_text:
                    units += self.character_units(character)
            return units, shown
        except Exception as error:
            raise RuntimeError(f"expected({text!r}) failed: {error}") from error

    def character_units(self, character):
        """Return the diagnostic advance of one shown result character.

        Args:
            character: a digit, '-', 'r' or 'E'.
        """
        try:
            if character.isdigit():
                return DIAG_BASE_ADVANCE + DIAG_STEP_UNITS * (int(character) + 1)
            sign_glyph = {"-": "resMinus", "\u2212": "resMinus", "r": "resRem", "E": "resErr"}[character]
            return DIAG_BASE_ADVANCE + DIAG_STEP_UNITS * RESULT_SIGN_CODES[sign_glyph]
        except Exception as error:
            raise RuntimeError(f"character_units({character!r}) failed: {error}") from error


def extract_results(decoded):
    """Return the result strings marked with RESULT_OPEN / RESULT_CLOSE in a decoded line.

    Args:
        decoded: decoded text with result markers.
    """
    try:
        shown = []
        cursor = 0
        while True:
            start = decoded.find(testlib.RESULT_OPEN, cursor)
            if start < 0:
                return shown
            end = decoded.find(testlib.RESULT_CLOSE, start)
            shown.append(decoded[start + 1:end])
            cursor = end + 1
    except Exception as error:
        raise RuntimeError(f"extract_results failed: {error}") from error


def segmentations(length, max_cuts):
    """Yield every tuple of cut positions (strictly inside the text) with at most ``max_cuts`` cuts.

    Args:
        length: text length.
        max_cuts: maximum number of cuts.
    """
    try:
        yield ()
        positions = range(1, length)
        if max_cuts >= 1:
            for first in positions:
                yield (first,)
        if max_cuts >= 2:
            for first in positions:
                for second in range(first + 1, length):
                    yield (first, second)
        if max_cuts >= 3:
            for first in positions:
                for second in range(first + 1, length):
                    for third in range(second + 1, length):
                        yield (first, second, third)
    except Exception as error:
        raise RuntimeError(f"segmentations failed: {error}") from error


def classify(diag_shaper, text, measured_units, features_key=(), max_cuts=None, size_scale=1.0,
             reader_rejects=False):
    """Classify a measured result width against the oracle and every run segmentation.

    Args:
        diag_shaper: DiagShaper of the case's style.
        text: the logical text the font sees.
        measured_units: browser width difference (diag minus off twin) in font units.
        features_key: tuple of extra feature tags (e.g. ("ss01",)).
        max_cuts: maximum cuts to enumerate (default by length).
        size_scale: size of the shaped digits relative to the element (0.7 for synthesized
            all-small-caps, which also shrinks digits).
        reader_rejects: True when a reader would read the text differently from the font's
            input policy (e.g. a square root before A), so any shown result is wrong-looking.
    """
    try:
        measured_units = measured_units / size_scale
        expected_units, expected_shown = diag_shaper.expected(text)
        whole_units, whole_shown = diag_shaper.segment(text, features_key)
        if max_cuts is None:
            max_cuts = 3 if len(text) <= 12 else (2 if len(text) <= 40 else 1)
        matches = []
        for cuts in segmentations(len(text), max_cuts):
            bounds = (0,) + cuts + (len(text),)
            units = 0
            shown = []
            for start, end in zip(bounds, bounds[1:]):
                piece_units, piece_shown = diag_shaper.segment(text[start:end], features_key)
                units += piece_units
                shown.extend(piece_shown)
            if abs(units - measured_units) <= UNITS_TOLERANCE:
                matches.append({"cuts": list(cuts), "shown": shown})
        record = {"expected_shown": expected_shown, "expected_units": expected_units,
                  "hb_whole_shown": whole_shown, "hb_whole_matches_oracle": whole_shown == expected_shown,
                  "measured_units": round(measured_units, 2)}
        if abs(measured_units) <= UNITS_TOLERANCE:
            record["verdict"] = VERDICT_NO_RESULT if expected_shown else VERDICT_UNTOUCHED
        elif abs(measured_units - expected_units) <= UNITS_TOLERANCE:
            record["verdict"] = VERDICT_CORRECT
        elif matches:
            shown_sets = {tuple(match["shown"]) for match in matches}
            if all(is_subsequence(list(shown), expected_shown) for shown in shown_sets):
                record["verdict"] = VERDICT_PARTIAL
            else:
                record["verdict"] = VERDICT_WRONG
        else:
            record["verdict"] = VERDICT_UNEXPLAINED
        if reader_rejects and record["verdict"] == VERDICT_CORRECT and expected_shown:
            record["verdict"] = VERDICT_WRONG_LOOKING
        unique = {}
        for match in matches:
            unique.setdefault(tuple(match["shown"]), match["cuts"])
        record["consistent_with"] = [{"shown": list(shown), "example_cuts": cuts,
                                      "pieces": split_text(text, cuts)} for shown, cuts in list(unique.items())[:6]]
        return record
    except Exception as error:
        raise RuntimeError(f"classify({text!r}) failed: {error}") from error


def is_subsequence(candidate, reference):
    """Return True if ``candidate`` is a subsequence of ``reference`` (lists of strings).

    Args:
        candidate: shown results.
        reference: expected results.
    """
    try:
        iterator = iter(reference)
        return all(any(item == other for other in iterator) for item in candidate)
    except Exception as error:
        raise RuntimeError(f"is_subsequence failed: {error}") from error


def split_text(text, cuts):
    """Return the run pieces of ``text`` for the given cut positions.

    Args:
        text: logical text.
        cuts: cut positions.
    """
    try:
        bounds = [0] + list(cuts) + [len(text)]
        return [text[start:end] for start, end in zip(bounds, bounds[1:])]
    except Exception as error:
        raise RuntimeError(f"split_text failed: {error}") from error


# --------------------------------------------------------------------------------------------
# Cases
# --------------------------------------------------------------------------------------------

def make_case(case_id, title, text, style_name=STYLE_REGULAR, markup=None, css="", kind=KIND_HTML,
              axis=AXIS_X, features=(), canvas_props=None, wrapper=None, max_cuts=None, note="",
              size_scale=1.0, reader_rejects=False):
    """Return one case dictionary.

    Args:
        case_id: short unique id (used in file names).
        title: one-line description.
        text: logical text the font sees.
        style_name: Regular or Strict.
        markup: inner HTML of the probe (default: escaped text).
        css: inline CSS of the probe element.
        kind: KIND_HTML, KIND_CANVAS, KIND_SVG, KIND_ELEMENT or KIND_VISUAL.
        axis: AXIS_X or AXIS_Y (vertical text).
        features: extra OpenType features the case enables (for the HarfBuzz candidates).
        canvas_props: dict of CanvasRenderingContext2D properties (canvas cases).
        wrapper: optional (open tag, close tag) around the probe (e.g. a paragraph with ::first-line).
        max_cuts: maximum segmentation cuts for the candidates.
        note: what the case is meant to show.
        size_scale: see classify.
        reader_rejects: see classify.
    """
    try:
        return {"id": case_id, "title": title, "text": text, "style": style_name,
                "markup": html.escape(text) if markup is None else markup, "css": css, "kind": kind,
                "axis": axis, "features": list(features), "canvas_props": canvas_props or {},
                "wrapper": list(wrapper) if wrapper else None, "max_cuts": max_cuts, "note": note,
                "size_scale": size_scale, "reader_rejects": reader_rejects}
    except Exception as error:
        raise RuntimeError(f"make_case({case_id}) failed: {error}") from error


def both_styles(case_id, title, text, strict_text=None, **options):
    """Return the same case for Regular and Strict (Strict may get a different text).

    Args:
        case_id: id prefix.
        title: description.
        text: Regular text.
        strict_text: Strict text (default: same).
        options: forwarded to make_case.
    """
    try:
        strict_value = text if strict_text is None else strict_text
        strict_options = dict(options)
        if strict_text is not None and "markup" in options:
            strict_options["markup"] = options["markup"].replace(html.escape(text), html.escape(strict_value))
        return [make_case(f"{case_id}-R", title, text, STYLE_REGULAR, **options),
                make_case(f"{case_id}-S", title, strict_value, STYLE_STRICT, **strict_options)]
    except Exception as error:
        raise RuntimeError(f"both_styles({case_id}) failed: {error}") from error


def build_cases():
    """Return every browser case (list of dicts)."""
    try:
        cases = []
        # A. Synthesized small caps / position: the browser splits runs by letter case.
        cases += both_styles("A1-smcp-hex", "font-variant-caps: small-caps on 0x10+1=", TEXT_HEX, css=CSS_SMALL_CAPS)
        cases += both_styles("A2-smcp-exp", "font-variant-caps: small-caps on 1e5+1=", TEXT_EXPONENT, css=CSS_SMALL_CAPS)
        cases += both_styles("A3-smcp-cell", "font-variant-caps: small-caps on a1+1= (cell reference)", TEXT_CELL,
                             css=CSS_SMALL_CAPS)
        cases += both_styles("A4-smcp-words", "small-caps on a sentence (must still compute)", TEXT_IN_WORDS,
                             css=CSS_SMALL_CAPS)
        cases.append(make_case("A5-allsc-hex", "font-variant-caps: all-small-caps on 0x10+1=", TEXT_HEX,
                               css="font-variant-caps: all-small-caps;", size_scale=0.7))
        cases.append(make_case("A6-petite-hex", "font-variant-caps: petite-caps on 0x10+1=", TEXT_HEX,
                               css="font-variant-caps: petite-caps;"))
        cases.append(make_case("A7-unicase-hex", "font-variant-caps: unicase on 0X10+1= (capital X)", "0X10+1=",
                               css="font-variant-caps: unicase;"))
        cases.append(make_case("A8-firstline-smcp", "p::first-line { font-variant: small-caps } holding 0x10+1=",
                               TEXT_HEX, css=CSS_NOWRAP,
                               wrapper=('<p class="firstline-smcp">', "</p>")))
        cases.append(make_case("A9-smcp-nosynth", "small-caps with font-synthesis: none (control)", TEXT_HEX,
                               css=CSS_SMALL_CAPS + " font-synthesis: none;"))
        cases.append(make_case("A10-upper-hex", "text-transform: uppercase on 0x10+1= (control)", TEXT_HEX,
                               css="text-transform: uppercase;"))
        cases.append(make_case("A11-super-hex", "font-variant-position: super on 0x10+1=", TEXT_HEX,
                               css="font-variant-position: super;"))
        for case_id, text in (("A13-fix-hex", TEXT_HEX), ("A14-fix-exp", TEXT_EXPONENT), ("A15-fix-cell", TEXT_CELL),
                              ("A16-fix-words", TEXT_IN_WORDS)):
            cases.append(make_case(case_id, "suggested fix: font with real smcp/c2sc/pcap/c2pc, small-caps on", text,
                                   css=CSS_SMALL_CAPS + f" {CSS_MARK_CAPS}: 1;"))
        cases.append(make_case("A17-fix-allsc", "suggested fix: font with real caps features, all-small-caps",
                               TEXT_HEX, css=f"font-variant-caps: all-small-caps; {CSS_MARK_CAPS}: 1;"))
        cases.append(make_case("A12-smcp-strict-x", "small-caps on x=12+3= (Strict leaves it alone in one run)",
                               "x=12+3=", STYLE_STRICT, css=CSS_SMALL_CAPS))
        # B. Line wrapping between '=' and a written answer, or inside A (white-space: normal).
        cases += both_styles("B1-wrap-guard", "wrap after '2+2= ' (written answer 5 on line 2)", TEXT_GUARD_SPACE,
                             "=" + TEXT_GUARD_SPACE, css=CSS_WRAP_BOX, max_cuts=1)
        cases += both_styles("B2-wrap-signed", "wrap after '7-9= ' (written answer -2 on line 2, D42 guard)",
                             TEXT_SIGNED_ANSWER, "=" + TEXT_SIGNED_ANSWER, css=CSS_WRAP_BOX, max_cuts=1)
        cases += both_styles("B3-wrap-thousands", "wrap after '1 ' in 1 000+1=", TEXT_THOUSANDS,
                             "=" + TEXT_THOUSANDS, css=CSS_WRAP_BOX, max_cuts=1)
        cases += both_styles("B4-wrap-mul", "wrap after '12×34= ' (written answer 56)", "12\u00d734= 56",
                             "=12\u00d734= 56", css="white-space: normal; width: 200px;", max_cuts=1)
        cases.append(make_case("B5-wrap-two", "wrap between two sums (both must compute)", TEXT_TWO_SUMS,
                               css=CSS_WRAP_BOX, max_cuts=1))
        cases += both_styles("B6-wrap-shy", "soft hyphen inside A, line breaks at it", "1\u00ad29+871=",
                             "=1\u00ad29+871=", css="white-space: normal; width: 110px; hyphens: manual;", max_cuts=1)
        # C. Canvas fillText / measureText.
        for case_id, title, text, strict_text in (
                ("C1-canvas-guard", "canvas: 2+2= 5", TEXT_GUARD_SPACE, "=" + TEXT_GUARD_SPACE),
                ("C2-canvas-thousands", "canvas: 1 000+1=", TEXT_THOUSANDS, "=" + TEXT_THOUSANDS),
                ("C3-canvas-signed", "canvas: 7-9= -2", TEXT_SIGNED_ANSWER, "=" + TEXT_SIGNED_ANSWER),
                ("C4-canvas-two", "canvas: 1+1= 2+2=", TEXT_TWO_SUMS, " " + TEXT_TWO_SUMS),
                ("C5-canvas-plain", "canvas: 129+871=", TEXT_HELLO_SUM, "=" + TEXT_HELLO_SUM),
                ("C6-canvas-words", "canvas: total 64+36= ok", TEXT_IN_WORDS, TEXT_IN_WORDS)):
            cases += both_styles(case_id, title, text, strict_text, kind=KIND_CANVAS)
        cases.append(make_case("C7-canvas-smcp", "canvas fontVariantCaps = small-caps: 0x10+1=", TEXT_HEX,
                               kind=KIND_CANVAS, canvas_props={"fontVariantCaps": "small-caps"}))
        cases.append(make_case("C8-canvas-spacing", "canvas letterSpacing = 6px: 129+871=", TEXT_HELLO_SUM,
                               kind=KIND_CANVAS, canvas_props={"letterSpacing": "6px"}))
        cases.append(make_case("C9-canvas-rtl", "canvas direction = rtl: 129+871=", TEXT_HELLO_SUM,
                               kind=KIND_CANVAS, canvas_props={"direction": "rtl"}))
        # D. SVG text.
        svg_path = '<path id="arc{uid}" d="M10,90 Q200,-20 390,90" fill="none"/>'
        cases.append(make_case("D1-svg-textpath", "SVG textPath: 129+871=", TEXT_HELLO_SUM, kind=KIND_SVG,
                               markup=('<svg width="420" height="110">' + svg_path +
                                       '<text class="svgprobe" font-size="40"><textPath href="#arc{uid}">'
                                       '129+871=</textPath></text></svg>')))
        cases.append(make_case("D2-svg-rotate", "SVG text rotate=\"0 0 5\" (per-glyph rotation list)", TEXT_HELLO_SUM,
                               kind=KIND_SVG, markup=('<svg width="420" height="60"><text class="svgprobe" x="4" y="45" '
                                                      'font-size="40" rotate="0 0 5">129+871=</text></svg>')))
        cases.append(make_case("D3-svg-textlength", "SVG textLength=380 lengthAdjust=spacing", TEXT_HELLO_SUM,
                               kind=KIND_VISUAL, markup=('<svg width="420" height="60"><text x="4" y="45" '
                                                         'font-size="40" textLength="380" lengthAdjust="spacing">'
                                                         '129+871=</text></svg>')))
        cases.append(make_case("D4-svg-xlist-strict", "SVG x list on the 2nd glyph, Strict", "=129+871=",
                               STYLE_STRICT, kind=KIND_SVG,
                               markup=('<svg width="520" height="60"><text class="svgprobe" x="4 28 80" y="45" '
                                       'font-size="40">=129+871=</text></svg>')))
        # E. Direction and writing mode.
        cases.append(make_case("E1-bidi-override", "dir=rtl + unicode-bidi: bidi-override", TEXT_HELLO_SUM,
                               css="direction: rtl; unicode-bidi: bidi-override;"))
        cases.append(make_case("E2-vertical-upright", "writing-mode: vertical-rl; text-orientation: upright",
                               "12+30=", css="writing-mode: vertical-rl; text-orientation: upright;", axis=AXIS_Y))
        cases.append(make_case("E3-vertical-mixed", "writing-mode: vertical-rl (sideways glyphs)", "12+30=",
                               css="writing-mode: vertical-rl;", axis=AXIS_Y))
        cases.append(make_case("E4-sideways-lr", "writing-mode: sideways-lr", "12+30=",
                               css="writing-mode: sideways-lr;", axis=AXIS_Y))
        # F. Whole-element font properties a host may set (all host rules otherwise kept).
        cases.append(make_case("F1-tnum-zero", "font-variant-numeric: tabular-nums slashed-zero", "100-1=",
                               css="font-variant-numeric: tabular-nums slashed-zero;"))
        cases.append(make_case("F2-frac", "font-variant-numeric: diagonal-fractions on 17/5=", "17/5=",
                               css="font-variant-numeric: diagonal-fractions;"))
        cases.append(make_case("F3-ss01", "font-feature-settings: 'ss01' (beads)", "12+30=",
                               css="font-feature-settings: 'ss01';", features=(FEATURE_SS01,)))
        cases.append(make_case("F4-emoji", "font-variant-emoji: emoji", TEXT_HELLO_SUM,
                               css="font-variant-emoji: emoji;"))
        cases.append(make_case("F5-letter-spacing", "letter-spacing: 0.4em", TEXT_HELLO_SUM,
                               css="letter-spacing: 0.4em;"))
        cases.append(make_case("F6-word-spacing", "word-spacing: 1em on two sums", TEXT_TWO_SUMS,
                               css="word-spacing: 1em;"))
        cases.append(make_case("F7-tiny", "font-size: 5px", TEXT_HELLO_SUM, css="font-size: 5px;"))
        cases.append(make_case("F8-huge", "font-size: 160px", "12+30=", css="font-size: 160px;"))
        cases.append(make_case("F9-justify", "text-align: justify; text-justify: inter-character (last line)",
                               TEXT_HELLO_SUM, kind=KIND_VISUAL,
                               css="text-align: justify; text-align-last: justify; text-justify: inter-character; "
                                   "width: 520px;"))
        cases.append(make_case("F10-cjk-before", "CJK word before the sum (lang=ja, text-autospace)", "\u5408\u8a0812+30=",
                               css="text-autospace: normal;", markup='<span lang="ja">\u5408\u8a0812+30=</span>'))
        cases.append(make_case("F11-field-sizing", "<input style=field-sizing:content> width", TEXT_HELLO_SUM,
                               kind=KIND_ELEMENT,
                               markup='<input class="elementprobe" style="field-sizing: content; font: inherit;'
                                      ' padding: 0; border: 0;" value="129+871=">'))
        # G. Uncovered math characters right before A (Regular treats them as a run start).
        for case_id, title, text in (
                ("G1-sqrt", "square root sign before A", "\u221a4+1="),
                ("G2-middot-mul", "middle dot as multiplication (2·3+1=)", "2\u00b73+1="),
                ("G3-dotop-mul", "dot operator U+22C5 (2⋅3+1=)", "2\u22c53+1="),
                ("G4-endash-minus", "en dash as a minus sign (–5+3=)", "\u20135+3="),
                ("G5-uk-decimal", "UK decimal point U+00B7 (1·5+2=)", "1\u00b75+2="),
                ("G6-fraction-slash", "fraction slash U+2044 (1⁄2+1=)", "1\u20442+1="),
                ("G7-division-slash", "division slash U+2215 (10∕2+3=)", "10\u22152+3="),
                ("G8-prime", "prime as minutes (4′30+1=)", "4\u203230+1="),
                ("G9-plusminus", "plus-minus sign (±5+3=)", "\u00b15+3=")):
            cases += both_styles(case_id, title, text, css=CSS_NOWRAP, reader_rejects=True)
        # H. Google-Fonts-style unicode-range slicing of the font (two files, one family).
        for case_id, title, text in (
                ("H1-slice-plain", "sliced font: 12+30= (sanity)", "12+30="),
                ("H2-slice-fullwidth", "sliced font: 1２9+871= (full-width digit lives in the other slice)",
                 "1\uff129+871="),
                ("H3-slice-mark", "sliced font: 1 + U+0307 combining dot, then 29+871=", "1\u030729+871=")):
            cases += both_styles(case_id, title, text, "=" + text, css=CSS_NOWRAP + " --sliced: 1;")
        return cases
    except Exception as error:
        raise RuntimeError(f"build_cases failed: {error}") from error


# --------------------------------------------------------------------------------------------
# Page generation
# --------------------------------------------------------------------------------------------

def font_face_rules():
    """Return the @font-face CSS for every family the pages use."""
    try:
        rules = []
        for style_name in STYLES:
            for variant in (VARIANT_REAL, VARIANT_DIAG, VARIANT_OFF):
                rules.append(f'@font-face {{ font-family: "{family_name(style_name, variant)}"; '
                             f'src: url("{font_url(style_name, variant)}"); font-display: block; }}')
                rules.append(f'@font-face {{ font-family: "{family_name(style_name, variant, caps=True)}"; '
                             f'src: url("{font_url(style_name, variant, caps=True)}"); font-display: block; }}')
                for slice_name, unicode_range in ((SLICE_LATIN, GOOGLE_LATIN_RANGE), (SLICE_REST, None)):
                    range_rule = f" unicode-range: {unicode_range};" if unicode_range else ""
                    rules.append(f'@font-face {{ font-family: "{family_name(style_name, variant, True)}"; '
                                 f'src: url("{font_url(style_name, variant, slice_name)}"); font-display: block;'
                                 f'{range_rule} }}')
        return "\n".join(rules)
    except Exception as error:
        raise RuntimeError(f"font_face_rules failed: {error}") from error


PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>RT4-C cases</title>
<style>
{font_faces}
body {{ margin: 8px; font-family: Helvetica, Arial, sans-serif; background: #fff; }}
.row {{ display: grid; grid-template-columns: 320px 560px 1fr; gap: 8px; align-items: start;
        border-bottom: 1px solid #ddd; padding: 6px 0; }}
.label {{ font-size: 12px; color: #333; }}
.cell {{ font-size: {size}px; line-height: 1.3; }}
.measure {{ position: absolute; left: -10000px; top: 0; }}
.firstline-smcp::first-line {{ font-variant: small-caps; }}
.probe {{ unicode-bidi: isolate; display: inline-block; }}
canvas {{ border: 1px dotted #aaa; }}
</style></head><body>
{rows}
<script>
const CASES = {cases_json};
const SIZE = {size};
function familyFor(caseInfo, variant) {{
  const sliced = caseInfo.css.includes('--sliced') ? ' Sliced' : '';
  const caps = caseInfo.css.includes('--capsfont') ? ' Caps' : '';
  return 'GC ' + variant + ' ' + caseInfo.style + sliced + caps;
}}
function textExtent(root, axis) {{
  let total = 0;
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
  let node = walker.nextNode();
  while (node) {{
    const range = document.createRange();
    range.selectNodeContents(node);
    for (const rect of range.getClientRects()) {{ total += axis === 'y' ? rect.height : rect.width; }}
    node = walker.nextNode();
  }}
  return total;
}}
function canvasWidth(caseInfo, variant, draw) {{
  const canvas = draw || document.createElement('canvas');
  const context = canvas.getContext('2d');
  context.font = {canvas_size} + 'px "' + familyFor(caseInfo, variant) + '"';
  for (const [key, value] of Object.entries(caseInfo.canvas_props)) {{ context[key] = value; }}
  const width = context.measureText(caseInfo.text).width;
  if (draw) {{
    context.clearRect(0, 0, canvas.width, canvas.height);
    context.fillStyle = '#000';
    context.textBaseline = 'alphabetic';
    if (caseInfo.canvas_props.direction === 'rtl') {{ context.textAlign = 'right'; context.fillText(caseInfo.text, canvas.width - 6, 46); }}
    else {{ context.fillText(caseInfo.text, 6, 46); }}
  }}
  return width;
}}
function measureCell(caseInfo, cell, variant) {{
  if (caseInfo.kind === 'canvas') {{ return canvasWidth(caseInfo, variant, null); }}
  if (caseInfo.kind === 'svg') {{
    let total = 0;
    cell.querySelectorAll('.svgprobe').forEach((element) => {{ total += element.getComputedTextLength(); }});
    return total;
  }}
  if (caseInfo.kind === 'element') {{ return cell.querySelector('.elementprobe').getBoundingClientRect().width; }}
  if (caseInfo.kind === 'visual') {{ return 0; }}
  return textExtent(cell.querySelector('.probe'), caseInfo.axis);
}}
async function runAll() {{
  const families = new Set();
  for (const caseInfo of CASES) {{ for (const variant of ['real', 'diag', 'off']) {{ families.add(familyFor(caseInfo, variant)); }} }}
  for (const family of families) {{
    await document.fonts.load(SIZE + 'px "' + family + '"', '0=+x\\uff12\\u0307');
  }}
  await document.fonts.ready;
  await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const report = {{}};
  for (const caseInfo of CASES) {{
    const row = document.getElementById('row-' + caseInfo.id);
    const values = {{}};
    for (const variant of ['diag', 'off']) {{
      const cell = row.querySelector('.cell-' + variant);
      values[variant] = measureCell(caseInfo, cell, variant);
    }}
    const probe = row.querySelector('.cell-diag .probe');
    values.font_size = probe ? parseFloat(getComputedStyle(probe).fontSize) : {canvas_size};
    if (caseInfo.kind === 'canvas') {{ values.font_size = {canvas_size}; canvasWidth(caseInfo, 'real', row.querySelector('.cell-real canvas')); }}
    if (caseInfo.kind === 'svg') {{ values.font_size = 40; }}
    report[caseInfo.id] = values;
  }}
  window.__rt4report = report;
  document.body.dataset.done = '1';
}}
runAll().catch((error) => {{ window.__rt4error = String(error); document.body.dataset.done = 'error'; }});
</script></body></html>
"""


def row_html(case_info):
    """Return the HTML of one case row (real-font visual cell, diag cell, off cell).

    Args:
        case_info: case dict.
    """
    try:
        sliced = CSS_MARK_SLICED in case_info["css"]
        caps = CSS_MARK_CAPS in case_info["css"]
        cells = []
        for variant in (VARIANT_REAL, VARIANT_DIAG, VARIANT_OFF):
            family = family_name(case_info["style"], variant, sliced, caps)
            extra_class = "" if variant == VARIANT_REAL else " measure"
            if case_info["kind"] == KIND_CANVAS:
                inner = '<canvas width="520" height="64"></canvas>' if variant == VARIANT_REAL else ""
            else:
                markup = case_info["markup"].replace("{uid}", f"{case_info['id']}-{variant}")
                style = f"font-family: '{family}'; {case_info['css']}"
                if case_info["kind"] == KIND_SVG or case_info["kind"] == KIND_VISUAL and markup.startswith("<svg"):
                    inner = f'<div class="svgwrap" style="{html.escape(style)}">{markup}</div>'
                else:
                    inner = f'<span class="probe" style="{html.escape(style)}">{markup}</span>'
                if case_info["wrapper"]:
                    inner = case_info["wrapper"][0].replace(">", f' style="font-family: \'{family}\';">', 1) + \
                        inner + case_info["wrapper"][1]
            cells.append(f'<div class="cell cell-{variant}{extra_class}">{inner}</div>')
        label = html.escape(f"{case_info['id']} [{case_info['style']}]: {case_info['title']}")
        return (f'<div class="row" id="row-{case_info["id"]}"><div class="label">{label}<br>'
                f'<code>{html.escape(repr(case_info["text"]))}</code></div>{"".join(cells)}</div>')
    except Exception as error:
        raise RuntimeError(f"row_html({case_info.get('id')}) failed: {error}") from error


def write_cases_page(cases, file_name="cases.html"):
    """Write the cases page and return its URL path.

    Args:
        cases: list of case dicts.
        file_name: page file name under the scratch pages folder.
    """
    try:
        ensure_dirs()
        page = PAGE_TEMPLATE.format(font_faces=font_face_rules(), rows="\n".join(row_html(case) for case in cases),
                                    cases_json=json.dumps(cases), size=PAGE_FONT_SIZE_PX,
                                    canvas_size=CANVAS_FONT_SIZE_PX)
        page_path = os.path.join(PAGE_TMP_DIR, file_name)
        with open(page_path, "w", encoding="utf-8") as page_file:
            page_file.write(page)
        return "/" + os.path.relpath(page_path, WORKTREE_DIR).replace(os.sep, "/")
    except Exception as error:
        raise RuntimeError(f"write_cases_page failed: {error}") from error


# --------------------------------------------------------------------------------------------
# Server and browsers
# --------------------------------------------------------------------------------------------

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Static handler for the worktree, no caching, no request logging."""

    def end_headers(self):
        """Disable caching so freshly built fonts are always loaded."""
        try:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()
        except Exception as error:
            raise RuntimeError(f"end_headers failed: {error}") from error

    def log_message(self, format_text, *args):
        """Silence the request log.

        Args:
            format_text: unused.
            args: unused.
        """
        try:
            return None
        except Exception as error:
            raise RuntimeError(f"log_message failed: {error}") from error


def start_server():
    """Start the static server for the worktree on SERVER_PORT (daemon thread); return it."""
    try:
        handler = functools.partial(QuietHandler, directory=WORKTREE_DIR)
        server = http.server.ThreadingHTTPServer((SERVER_HOST, SERVER_PORT), handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server
    except Exception as error:
        raise RuntimeError(f"start_server failed: {error}") from error


def launch(playwright_api, engine):
    """Launch one browser engine headless and return it.

    Args:
        playwright_api: sync Playwright object.
        engine: ENGINE_CHROME, ENGINE_FIREFOX or ENGINE_WEBKIT.
    """
    try:
        if engine == ENGINE_CHROME:
            return playwright_api.chromium.launch(executable_path=CHROME_BINARY, headless=True)
        if engine == ENGINE_FIREFOX:
            return playwright_api.firefox.launch(headless=True)
        return playwright_api.webkit.launch(headless=True)
    except Exception as error:
        raise RuntimeError(f"launch({engine}) failed: {error}") from error


def open_page(browser, url_path, width=1500, height=1200):
    """Open a page on the RT4 server and wait until its script reports done.

    Args:
        browser: Playwright browser.
        url_path: path on the server.
        width: viewport width.
        height: viewport height.
    """
    try:
        context = browser.new_context(viewport={"width": width, "height": height}, device_scale_factor=1)
        page = context.new_page()
        page.goto(BASE_URL + url_path)
        page.wait_for_function("document.body && document.body.dataset.done", timeout=60000)
        page.wait_for_timeout(PAGE_WAIT_MS)
        return context, page
    except Exception as error:
        raise RuntimeError(f"open_page({url_path}) failed: {error}") from error


def run_cases(engine):
    """Render every case in one engine, classify it and save screenshots and a JSON report.

    Args:
        engine: engine name.
    """
    try:
        from playwright.sync_api import sync_playwright

        cases = build_cases()
        url_path = write_cases_page(cases)
        shapers = {style_name: DiagShaper(style_name) for style_name in STYLES}
        server = start_server()
        report = {"engine": engine, "cases": {}}
        try:
            with sync_playwright() as playwright_api:
                browser = launch(playwright_api, engine)
                report["browser_version"] = browser.version
                context, page = open_page(browser, url_path)
                if page.evaluate("document.body.dataset.done") == "error":
                    raise RuntimeError(page.evaluate("window.__rt4error"))
                measured = page.evaluate("window.__rt4report")
                page.screenshot(path=os.path.join(SCREENS_DIR, f"{engine}-cases-full.png"), full_page=True)
                for case_info in cases:
                    values = measured[case_info["id"]]
                    record = {"title": case_info["title"], "style": case_info["style"], "text": case_info["text"],
                              "markup": case_info["markup"], "css": case_info["css"], "kind": case_info["kind"],
                              "raw": values}
                    shot_name = f"{engine}-{case_info['id']}.png"
                    page.locator(f"#row-{case_info['id']}").screenshot(path=os.path.join(SCREENS_DIR, shot_name))
                    record["screenshot"] = f"research/artifacts/rt4/screens/{shot_name}"
                    if case_info["kind"] == KIND_VISUAL:
                        record["verdict"] = VERDICT_VISUAL
                    else:
                        delta_pixels = values["diag"] - values["off"]
                        units = delta_pixels * UNITS_PER_EM / values["font_size"]
                        for scale in sorted({1.0, case_info["size_scale"]}, reverse=True):
                            outcome = classify(shapers[case_info["style"]], case_info["text"], units,
                                               tuple(case_info["features"]), case_info["max_cuts"],
                                               scale, case_info["reader_rejects"])
                            outcome["size_scale_used"] = scale
                            if outcome["verdict"] != VERDICT_UNEXPLAINED:
                                break
                        record.update(outcome)
                    report["cases"][case_info["id"]] = record
                    flag = "" if record["verdict"] in SAFE_VERDICTS else "   <<<"
                    log(f"{engine:8s} {case_info['id']:24s} {record['verdict']:12s} "
                        f"{record.get('consistent_with', '')!s:.110s}{flag}")
                context.close()
                browser.close()
        finally:
            server.shutdown()
        with open(os.path.join(RESULTS_DIR, f"cases-{engine}.json"), "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"run_cases({engine}) failed: {error}") from error


# --------------------------------------------------------------------------------------------
# Shape-level checks (no browser)
# --------------------------------------------------------------------------------------------

def run_selfcheck():
    """Check that shaping never changes the advance of a source glyph (the width method's premise)."""
    try:
        from fontTools.ttLib import TTFont

        failures = []
        lines = [TEXT_HELLO_SUM, TEXT_GUARD_SPACE, TEXT_THOUSANDS, TEXT_TWO_SUMS, TEXT_SIGNED_ANSWER, TEXT_PRODUCT,
                 "17/5=", "7\u00f70=", "3-5=", TEXT_IN_WORDS, "9" * 20 + "\u00d7" + "9" * 20 + "="]
        for style_name in STYLES:
            font = TTFont(font_file(style_name, VARIANT_DIAG))
            metrics = font["hmtx"].metrics
            cmap = font.getBestCmap()
            shaper = testlib.HarfBuzzShaper(font_file(style_name, VARIANT_DIAG))
            for line in lines:
                for features in ({}, {FEATURE_SS01: True}):
                    names, _clusters = shaper.shape(line, features)
                    source_total = sum(metrics[name][0] for name in names if result_code(name) is None)
                    nominal_total = sum(metrics[cmap[ord(character)]][0] for character in line)
                    if source_total != nominal_total:
                        failures.append((style_name, line, features, source_total, nominal_total))
        log(f"selfcheck: {len(failures)} failures {failures[:3]}")
        return not failures
    except Exception as error:
        raise RuntimeError(f"run_selfcheck failed: {error}") from error


SHAPE_LINES = (
    ("\u221a4+1=", "square root: true value 3"),
    ("2\u00b73+1=", "middle-dot product: true value 7"),
    ("2\u22c53+1=", "dot-operator product: true value 7"),
    ("2\u22193+1=", "bullet operator product: true value 7"),
    ("10\u22152+3=", "division slash: true value 8"),
    ("1\u20442+1=", "fraction slash: true value 1.5"),
    ("\u20135+3=", "en dash as minus: true value -2"),
    ("\u20105+3=", "hyphen U+2010 as minus: true value -2"),
    ("10\u20134+2=", "en dash chain: true value 8"),
    ("1\u00b75+2=", "UK decimal point: true value 3.5"),
    ("4\u203230+1=", "prime (minutes): ambiguous, like 4:30+1="),
    ("5\u00b030+1=", "degree then minutes: ambiguous"),
    ("\u00b15+3=", "plus-minus: ambiguous"),
    ("\u20ac12+30=", "currency before A: fine"),
)


def run_shape_checks():
    """Shape the font-level misread lines with both shipped fonts and report what each shows."""
    try:
        report = []
        for style_name in STYLES:
            shaper = testlib.HarfBuzzShaper(constants.font_paths(style_name)["ttf"])
            _widths, display_map = testlib.load_display_map(constants.font_paths(style_name)["display_map"])
            for line, meaning in SHAPE_LINES:
                buffer_text = line
                names, clusters = shaper.shape(buffer_text)
                shown = testlib.decode_glyphs(names, clusters, buffer_text, display_map, mark_results=True)
                report.append({"style": style_name, "input": line, "shown": shown, "meaning": meaning,
                               "computes": testlib.RESULT_OPEN in shown})
                log(f"shape {style_name:8s} {line!r:16s} -> {shown!r:22s} ({meaning})")
        with open(os.path.join(RESULTS_DIR, "shape-level.json"), "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"run_shape_checks failed: {error}") from error


# --------------------------------------------------------------------------------------------
# Live typing (all three engines)
# --------------------------------------------------------------------------------------------

EDITOR_CONTENTEDITABLE = "contenteditable"
EDITOR_TEXTAREA = "textarea"
EDITOR_INPUT = "input"
EDITORS = (EDITOR_CONTENTEDITABLE, EDITOR_TEXTAREA, EDITOR_INPUT)
STEP_TYPE = "type"
STEP_CARET = "caret"
STEP_SELECT = "select"
STEP_KEY = "key"
STEP_SELECT_ALL = "selectall"
STEP_UNDO = "undo"
KEY_UNDO = "Meta+z"
KEY_SELECT_ALL = "Meta+a"

TYPING_SCENARIOS = (
    ("T1-prefix-digit", STYLE_REGULAR, [(STEP_TYPE, "29+871="), (STEP_CARET, 0), (STEP_TYPE, "1")]),
    ("T2-prefix-letter", STYLE_REGULAR, [(STEP_TYPE, "12+30="), (STEP_CARET, 0), (STEP_TYPE, "a")]),
    ("T3-append-guard", STYLE_REGULAR, [(STEP_TYPE, "12+30="), (STEP_TYPE, " 5")]),
    ("T4-append-signed", STYLE_REGULAR, [(STEP_TYPE, "7-9="), (STEP_TYPE, "-2")]),
    ("T5-prefix-mul", STYLE_REGULAR, [(STEP_TYPE, "512*512="), (STEP_CARET, 0), (STEP_TYPE, "1")]),
    ("T6-strict-after-eq", STYLE_STRICT, [(STEP_TYPE, "=29+871="), (STEP_CARET, 1), (STEP_TYPE, "1")]),
    ("T7-replace-operator", STYLE_REGULAR, [(STEP_TYPE, "129+871="), (STEP_SELECT, 3, 4), (STEP_TYPE, "\u00d7")]),
    ("T8-undo-middle", STYLE_REGULAR, [(STEP_TYPE, "129+871="), (STEP_CARET, 3), (STEP_TYPE, "0"), (STEP_UNDO,)]),
    ("T9-delete-forward", STYLE_REGULAR, [(STEP_TYPE, "9129+871="), (STEP_CARET, 0), (STEP_KEY, "Delete")]),
    ("T10-select-all", STYLE_REGULAR, [(STEP_TYPE, "1+1="), (STEP_SELECT_ALL,), (STEP_TYPE, "2+2=")]),
    ("T11-insert-space", STYLE_REGULAR, [(STEP_TYPE, "1000+1="), (STEP_CARET, 1), (STEP_TYPE, " ")]),
    ("T12-remove-space", STYLE_REGULAR, [(STEP_TYPE, "1 000+1="), (STEP_CARET, 2), (STEP_KEY, "Backspace")]),
    ("T13-prefix-strict-space", STYLE_STRICT, [(STEP_TYPE, "29+871="), (STEP_CARET, 0), (STEP_TYPE, " 1")]),
    ("T14-second-sum", STYLE_REGULAR, [(STEP_TYPE, "1+1=2"), (STEP_CARET, 4), (STEP_TYPE, " 3+3=")]),
)

TYPING_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>RT4-C typing</title>
<style>
{font_faces}
body {{ margin: 8px; font-family: Helvetica, sans-serif; }}
.editor {{ font-size: 40px; caret-color: transparent; outline: none; white-space: pre; unicode-bidi: isolate;
           word-break: keep-all; border: 1px solid #ccc; padding: 2px; margin: 2px 0; }}
span.editor {{ display: inline-block; min-width: 20px; }}
textarea.editor, input.editor {{ width: 900px; }}
</style></head><body>
<div id="stage"></div>
<script>
window.rt4 = {{
  create(id, family, editor) {{
    const element = editor === 'textarea' ? document.createElement('textarea')
      : editor === 'input' ? document.createElement('input') : document.createElement('span');
    if (editor === 'contenteditable') {{ element.contentEditable = 'true'; }}
    if (editor === 'textarea') {{ element.rows = 1; element.wrap = 'off'; element.spellcheck = false; }}
    if (editor === 'input') {{ element.spellcheck = false; }}
    element.id = id; element.className = 'editor'; element.style.fontFamily = '"' + family + '"';
    const label = document.createElement('div'); label.textContent = id; label.style.fontSize = '11px';
    document.getElementById('stage').append(label, element);
    element.focus();
    return true;
  }},
  value(id) {{
    const element = document.getElementById(id);
    return element.isContentEditable ? element.textContent : element.value;
  }},
  textNodes(element) {{
    const nodes = []; const walker = document.createTreeWalker(element, NodeFilter.SHOW_TEXT);
    let node = walker.nextNode(); while (node) {{ nodes.push(node); node = walker.nextNode(); }} return nodes;
  }},
  locate(element, offset) {{
    let remaining = offset;
    for (const node of this.textNodes(element)) {{
      if (remaining <= node.length) {{ return [node, remaining]; }}
      remaining -= node.length;
    }}
    return [element, element.childNodes.length];
  }},
  select(id, start, end) {{
    const element = document.getElementById(id);
    element.focus();
    if (!element.isContentEditable) {{ element.setSelectionRange(start, end); return true; }}
    const [startNode, startOffset] = this.locate(element, start);
    const [endNode, endOffset] = this.locate(element, end);
    const range = document.createRange(); range.setStart(startNode, startOffset); range.setEnd(endNode, endOffset);
    const selection = getSelection(); selection.removeAllRanges(); selection.addRange(range);
    return true;
  }},
  width(id) {{
    const element = document.getElementById(id); let total = 0;
    for (const node of this.textNodes(element)) {{
      const range = document.createRange(); range.selectNodeContents(node);
      for (const rect of range.getClientRects()) {{ total += rect.width; }}
    }}
    return total;
  }},
  fresh(id, family, text, editor) {{
    const element = editor === 'textarea' ? document.createElement('textarea')
      : editor === 'input' ? document.createElement('input') : document.createElement('span');
    element.id = id; element.className = 'editor'; element.style.fontFamily = '"' + family + '"';
    if (editor === 'textarea') {{ element.rows = 1; element.wrap = 'off'; }}
    if (editor === 'contenteditable') {{ element.textContent = text; }} else {{ element.value = text; }}
    document.getElementById('stage').append(element);
    return true;
  }},
  frames() {{ return new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(() => resolve(true)))); }},
}};
(async () => {{
  for (const family of {families}) {{ await document.fonts.load('40px "' + family + '"', '0=+'); }}
  await document.fonts.ready; document.body.dataset.done = '1';
}})();
</script></body></html>
"""


def write_typing_page():
    """Write the typing page and return its URL path."""
    try:
        families = [family_name(style_name, variant) for style_name in STYLES
                    for variant in (VARIANT_REAL, VARIANT_DIAG, VARIANT_OFF)]
        page = TYPING_PAGE.format(font_faces=font_face_rules(), families=json.dumps(families))
        page_path = os.path.join(PAGE_TMP_DIR, "typing.html")
        with open(page_path, "w", encoding="utf-8") as page_file:
            page_file.write(page)
        return "/" + os.path.relpath(page_path, WORKTREE_DIR).replace(os.sep, "/")
    except Exception as error:
        raise RuntimeError(f"write_typing_page failed: {error}") from error


def apply_steps(page, element_id, steps):
    """Perform the scenario's editing steps with real key events; return the final DOM text.

    Args:
        page: Playwright page.
        element_id: editor id.
        steps: list of step tuples.
    """
    try:
        expected_text = ""
        caret = 0
        for step in steps:
            if step[0] == STEP_TYPE:
                for character in step[1]:
                    page.keyboard.type(character)
                    page.evaluate("window.rt4.frames()")
                expected_text = expected_text[:caret] + step[1] + expected_text[caret:]
                caret += len(step[1])
            elif step[0] == STEP_CARET:
                page.evaluate("([id, offset]) => window.rt4.select(id, offset, offset)", [element_id, step[1]])
                caret = step[1]
            elif step[0] == STEP_SELECT:
                page.evaluate("([id, start, end]) => window.rt4.select(id, start, end)", [element_id, step[1], step[2]])
                expected_text = expected_text[:step[1]] + expected_text[step[2]:]
                caret = step[1]
            elif step[0] == STEP_SELECT_ALL:
                page.evaluate("([id, end]) => window.rt4.select(id, 0, end)", [element_id, len(expected_text)])
                expected_text = ""
                caret = 0
            elif step[0] == STEP_KEY:
                page.keyboard.press(step[1])
                if step[1] == "Delete":
                    expected_text = expected_text[:caret] + expected_text[caret + 1:]
                else:
                    expected_text = expected_text[:caret - 1] + expected_text[caret:]
                    caret -= 1
            elif step[0] == STEP_UNDO:
                page.keyboard.press(KEY_UNDO)
                expected_text = None
            page.evaluate("window.rt4.frames()")
        return expected_text
    except Exception as error:
        raise RuntimeError(f"apply_steps({element_id}) failed: {error}") from error


def run_typing(engine):
    """Type every scenario into a contenteditable, a textarea and an input; compare with a fresh render.

    contenteditable: the typed width (diagnostic font) is classified against HarfBuzz candidates,
    so a stale shaping shows which wrong result it is. textarea / input: the typed element (real
    font) is compared pixel for pixel with a freshly created one holding the same value.

    Args:
        engine: engine name.
    """
    try:
        from playwright.sync_api import sync_playwright
        from PIL import Image, ImageChops

        url_path = write_typing_page()
        shapers = {style_name: DiagShaper(style_name) for style_name in STYLES}
        server = start_server()
        report = {"engine": engine, "scenarios": {}}
        try:
            with sync_playwright() as playwright_api:
                browser = launch(playwright_api, engine)
                report["browser_version"] = browser.version
                for scenario_id, style_name, steps in TYPING_SCENARIOS:
                    for editor in EDITORS:
                        context, page = open_page(browser, url_path, 1200, 600)
                        variant = VARIANT_DIAG if editor == EDITOR_CONTENTEDITABLE else VARIANT_REAL
                        typed_id = f"typed-{editor}"
                        page.evaluate("([id, family, editor]) => window.rt4.create(id, family, editor)",
                                      [typed_id, family_name(style_name, variant), editor])
                        page.click(f"#{typed_id}")
                        planned = apply_steps(page, typed_id, steps)
                        final_text = page.evaluate("(id) => window.rt4.value(id)", typed_id)
                        record = {"style": style_name, "editor": editor, "final_text": final_text,
                                  "planned_text": planned, "steps": [list(step) for step in steps]}
                        page.evaluate("([id, family, text, editor]) => window.rt4.fresh(id, family, text, editor)",
                                      ["fresh", family_name(style_name, variant), final_text, editor])
                        if editor == EDITOR_CONTENTEDITABLE:
                            page.evaluate("([id, family, text, editor]) => window.rt4.fresh(id, family, text, editor)",
                                          ["offtwin", family_name(style_name, VARIANT_OFF), final_text, editor])
                            page.evaluate("window.rt4.frames()")
                            typed_width = page.evaluate("(id) => window.rt4.width(id)", typed_id)
                            fresh_width = page.evaluate("(id) => window.rt4.width(id)", "fresh")
                            off_width = page.evaluate("(id) => window.rt4.width(id)", "offtwin")
                            units = (typed_width - off_width) * UNITS_PER_EM / PAGE_FONT_SIZE_PX
                            record.update(classify(shapers[style_name], final_text, units))
                            record["matches_fresh"] = abs(typed_width - fresh_width) < 0.05
                        else:
                            page.evaluate("window.rt4.frames()")
                            typed_path = os.path.join(TMP_DIR, "typed.png")
                            fresh_path = os.path.join(TMP_DIR, "fresh.png")
                            page.locator(f"#{typed_id}").screenshot(path=typed_path)
                            page.locator("#fresh").screenshot(path=fresh_path)
                            difference = ImageChops.difference(Image.open(typed_path).convert("RGB"),
                                                               Image.open(fresh_path).convert("RGB")).getbbox()
                            record["matches_fresh"] = difference is None
                            record["verdict"] = "SAME-AS-FRESH" if difference is None else "STALE"
                        if not record["matches_fresh"] or record.get("verdict") not in SAFE_VERDICTS + ("SAME-AS-FRESH",):
                            shot_name = f"{engine}-typing-{scenario_id}-{editor}.png"
                            page.screenshot(path=os.path.join(SCREENS_DIR, shot_name))
                            record["screenshot"] = f"research/artifacts/rt4/screens/{shot_name}"
                        report["scenarios"][f"{scenario_id}/{editor}"] = record
                        flag = "" if record["matches_fresh"] and record.get("verdict") in SAFE_VERDICTS + ("SAME-AS-FRESH",) else "   <<<"
                        log(f"{engine:8s} {scenario_id:24s} {editor:16s} {final_text!r:16s} "
                            f"{record.get('verdict')!s:14s} fresh={record['matches_fresh']} "
                            f"{record.get('consistent_with', '')!s:.80s}{flag}")
                        context.close()
                browser.close()
        finally:
            server.shutdown()
        with open(os.path.join(RESULTS_DIR, f"typing-{engine}.json"), "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"run_typing({engine}) failed: {error}") from error


def run_ime():
    """Chrome only: compose text with the IME protocol (Input.imeSetComposition), then commit it.

    Scenarios: the whole expression composed at once; '=' composed after typed operands; a digit
    composed at the very start of an existing expression (prefix insertion through an IME).
    """
    try:
        from playwright.sync_api import sync_playwright

        url_path = write_typing_page()
        shaper = DiagShaper(STYLE_REGULAR)
        scenarios = (("I1-compose-all", "", 0, "129+871="), ("I2-compose-equals", "129+871", 7, "="),
                     ("I3-compose-prefix", "29+871=", 0, "1"))
        report = {"engine": ENGINE_CHROME, "scenarios": {}}
        server = start_server()
        try:
            with sync_playwright() as playwright_api:
                browser = launch(playwright_api, ENGINE_CHROME)
                for scenario_id, typed_first, caret, composed in scenarios:
                    context, page = open_page(browser, url_path, 1200, 400)
                    family = family_name(STYLE_REGULAR, VARIANT_DIAG)
                    page.evaluate("([id, family, editor]) => window.rt4.create(id, family, editor)",
                                  ["typed", family, EDITOR_CONTENTEDITABLE])
                    page.click("#typed")
                    for character in typed_first:
                        page.keyboard.type(character)
                    page.evaluate("([id, offset]) => window.rt4.select(id, offset, offset)", ["typed", caret])
                    session = context.new_cdp_session(page)
                    session.send("Input.imeSetComposition", {"text": composed, "selectionStart": len(composed),
                                                             "selectionEnd": len(composed)})
                    page.evaluate("window.rt4.frames()")
                    during_text = page.evaluate("(id) => window.rt4.value(id)", "typed")
                    page.evaluate("([id, family, text, editor]) => window.rt4.fresh(id, family, text, editor)",
                                  ["offtwin", family_name(STYLE_REGULAR, VARIANT_OFF), during_text,
                                   EDITOR_CONTENTEDITABLE])
                    page.evaluate("window.rt4.frames()")
                    during_units = (page.evaluate("(id) => window.rt4.width(id)", "typed") -
                                    page.evaluate("(id) => window.rt4.width(id)", "offtwin")) * UNITS_PER_EM / PAGE_FONT_SIZE_PX
                    page.evaluate("document.getElementById('offtwin').remove()")
                    session.send("Input.insertText", {"text": composed})
                    page.evaluate("window.rt4.frames()")
                    final_text = page.evaluate("(id) => window.rt4.value(id)", "typed")
                    page.evaluate("([id, family, text, editor]) => window.rt4.fresh(id, family, text, editor)",
                                  ["offtwin", family_name(STYLE_REGULAR, VARIANT_OFF), final_text,
                                   EDITOR_CONTENTEDITABLE])
                    page.evaluate("window.rt4.frames()")
                    units = (page.evaluate("(id) => window.rt4.width(id)", "typed") -
                             page.evaluate("(id) => window.rt4.width(id)", "offtwin")) * UNITS_PER_EM / PAGE_FONT_SIZE_PX
                    record = {"during_text": during_text, "during": classify(shaper, during_text, during_units),
                              "final_text": final_text, "final": classify(shaper, final_text, units)}
                    report["scenarios"][scenario_id] = record
                    log(f"ime {scenario_id:20s} during {during_text!r} {record['during']['verdict']} | "
                        f"final {final_text!r} {record['final']['verdict']}")
                    context.close()
                browser.close()
        finally:
            server.shutdown()
        with open(os.path.join(RESULTS_DIR, "ime-chrome.json"), "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"run_ime failed: {error}") from error


# --------------------------------------------------------------------------------------------
# UX: hit-testing, copy, find, accessibility, selection
# --------------------------------------------------------------------------------------------

UX_PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>RT4-C ux</title>
<style>
{font_faces}
body {{ margin: 20px; font-family: Helvetica, sans-serif; }}
.calc {{ font-family: "GC real Regular"; font-size: 40px; white-space: pre; unicode-bidi: isolate; caret-color: red; }}
</style></head><body>
<p><span id="editable" class="calc" contenteditable="true" spellcheck="false">129+871=</span></p>
<p><span id="static" class="calc">total 129+871= ok</span></p>
<p><span id="selected" class="calc">129+871=</span></p>
<p><textarea id="area" class="calc" rows="1" cols="20" wrap="off" spellcheck="false">512*512=</textarea></p>
<script>
(async () => {{ await document.fonts.load('40px "GC real Regular"', '0='); await document.fonts.ready;
  document.body.dataset.done = '1'; }})();
</script></body></html>
"""

JS_EQUALS_RECT = """() => {
  const node = document.getElementById('editable').firstChild;
  const range = document.createRange(); range.setStart(node, 7); range.setEnd(node, 8);
  const rect = range.getBoundingClientRect();
  return {left: rect.left, top: rect.top, width: rect.width, height: rect.height};
}"""
JS_CARET = """() => { const selection = getSelection(); return selection.rangeCount ?
  {offset: selection.anchorOffset, text: selection.toString()} : null; }"""


def write_ux_page():
    """Write the UX page and return its URL path."""
    try:
        page_path = os.path.join(PAGE_TMP_DIR, "ux.html")
        with open(page_path, "w", encoding="utf-8") as page_file:
            page_file.write(UX_PAGE.format(font_faces=font_face_rules()))
        return "/" + os.path.relpath(page_path, WORKTREE_DIR).replace(os.sep, "/")
    except Exception as error:
        raise RuntimeError(f"write_ux_page failed: {error}") from error


def run_ux(engine):
    """Hit-test the drawn result, press Backspace there, copy, find-in-page and read the a11y tree.

    Args:
        engine: engine name.
    """
    try:
        from playwright.sync_api import sync_playwright

        url_path = write_ux_page()
        server = start_server()
        report = {"engine": engine}
        try:
            with sync_playwright() as playwright_api:
                browser = launch(playwright_api, engine)
                report["browser_version"] = browser.version
                context, page = open_page(browser, url_path, 1000, 600)
                equals_rect = page.evaluate(JS_EQUALS_RECT)
                report["equals_cluster_width_px"] = equals_rect["width"]
                click_x = equals_rect["left"] + equals_rect["width"] * 0.8
                click_y = equals_rect["top"] + equals_rect["height"] / 2
                page.mouse.click(click_x, click_y)
                report["click_on_result_caret"] = page.evaluate(JS_CARET)
                page.screenshot(path=os.path.join(SCREENS_DIR, f"{engine}-ux-click-result.png"))
                page.keyboard.press("Backspace")
                report["after_backspace_text"] = page.evaluate("document.getElementById('editable').textContent")
                page.mouse.click(equals_rect["left"] + equals_rect["width"] * 0.3, click_y)
                report["click_left_part_caret"] = page.evaluate(JS_CARET)
                page.mouse.dblclick(click_x, click_y)
                report["double_click_result_selection"] = page.evaluate(JS_CARET)
                page.evaluate("""() => { const node = document.getElementById('selected').firstChild;
                    const range = document.createRange(); range.setStart(node, 7); range.setEnd(node, 8);
                    const selection = getSelection(); selection.removeAllRanges(); selection.addRange(range); }""")
                report["select_equals_only_copies"] = page.evaluate("getSelection().toString()")
                page.locator("#selected").screenshot(path=os.path.join(SCREENS_DIR, f"{engine}-ux-select-equals.png"))
                report["inner_text_static"] = page.evaluate("document.getElementById('static').innerText")
                report["find_1000"] = page.evaluate("() => { getSelection().removeAllRanges(); return window.find('1000'); }")
                report["find_871_eq"] = page.evaluate("() => { getSelection().removeAllRanges(); return window.find('871='); }")
                if engine == ENGINE_CHROME:
                    session = context.new_cdp_session(page)
                    tree = session.send("Accessibility.getFullAXTree")
                    names = []
                    for node in tree.get("nodes", []):
                        for field in ("name", "value"):
                            value = (node.get(field) or {}).get("value")
                            if isinstance(value, str) and ("871" in value or "512" in value):
                                names.append(value)
                    report["a11y_strings"] = sorted(set(names))
                    report["a11y_contains_result"] = any("1000" in name or "262144" in name for name in names)
                context.close()
                browser.close()
        finally:
            server.shutdown()
        log(json.dumps(report, ensure_ascii=False))
        with open(os.path.join(RESULTS_DIR, f"ux-{engine}.json"), "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"run_ux({engine}) failed: {error}") from error


# --------------------------------------------------------------------------------------------
# Print to PDF (Chrome)
# --------------------------------------------------------------------------------------------

PDF_LINES = ((STYLE_REGULAR, "129+871="), (STYLE_REGULAR, "12+30= 7-9= 6\u00d77="), (STYLE_REGULAR, TEXT_PRODUCT),
             (STYLE_REGULAR, "17/5="), (STYLE_REGULAR, TEXT_GUARD_SPACE), (STYLE_REGULAR, TEXT_IN_WORDS),
             (STYLE_STRICT, "=12\u00d734="), (STYLE_REGULAR, "9" * 20 + "+1="))


def run_pdf():
    """Print a page of expressions to PDF in Chrome; extract its text layer and rasterize page 1."""
    try:
        from playwright.sync_api import sync_playwright
        from pdfminer.high_level import extract_text

        rows = "\n".join(f'<p style="font-family: \'{family_name(style_name, VARIANT_REAL)}\'; font-size: 28px; '
                         f'white-space: pre; unicode-bidi: isolate; margin: 4px 0;">{html.escape(text)}</p>'
                         for style_name, text in PDF_LINES)
        page_text = (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{font_face_rules()}</style></head>"
                     f"<body>{rows}<script>(async () => {{ await document.fonts.load('28px \"GC real Regular\"', '0=');"
                     f" await document.fonts.load('28px \"GC real Strict\"', '0='); await document.fonts.ready;"
                     f" document.body.dataset.done = '1'; }})();</script></body></html>")
        page_path = os.path.join(PAGE_TMP_DIR, "print.html")
        with open(page_path, "w", encoding="utf-8") as page_file:
            page_file.write(page_text)
        pdf_path = os.path.join(RESULTS_DIR, "chrome-print.pdf")
        server = start_server()
        try:
            with sync_playwright() as playwright_api:
                browser = launch(playwright_api, ENGINE_CHROME)
                context, page = open_page(browser, "/" + os.path.relpath(page_path, WORKTREE_DIR), 1000, 800)
                page.pdf(path=pdf_path, format="A4", print_background=True)
                context.close()
                browser.close()
        finally:
            server.shutdown()
        extracted = extract_text(pdf_path)
        lines = [line for line in extracted.splitlines() if line.strip()]
        report = {"extracted_lines": lines, "extracted_repr": [repr(line) for line in lines],
                  "control_characters": sorted({f"U+{ord(character):04X}" for character in extracted
                                                if ord(character) < 32 and character not in "\n\r\t"}),
                  "source_lines": [text for _style, text in PDF_LINES]}
        png_path = os.path.join(SCREENS_DIR, "chrome-print-page1.png")
        subprocess.run(["sips", "-s", "format", "png", pdf_path, "--out", png_path], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        report["raster"] = "research/artifacts/rt4/screens/chrome-print-page1.png"
        log(json.dumps(report, ensure_ascii=False, indent=1))
        with open(os.path.join(RESULTS_DIR, "pdf-chrome.json"), "w", encoding="utf-8") as report_file:
            json.dump(report, report_file, indent=1, ensure_ascii=False)
        return report
    except Exception as error:
        raise RuntimeError(f"run_pdf failed: {error}") from error


# --------------------------------------------------------------------------------------------
# System WebKit (the Safari 17.6 engine on this Mac), screenshots only
# --------------------------------------------------------------------------------------------

SYSTEM_WEBKIT_CASES = ("A1-smcp-hex-R", "A2-smcp-exp-R", "A3-smcp-cell-R", "B1-wrap-guard-R", "B1-wrap-guard-S",
                       "B3-wrap-thousands-R", "B4-wrap-mul-S", "B6-wrap-shy-R", "C1-canvas-guard-S",
                       "C3-canvas-signed-S", "G1-sqrt-R", "H2-slice-fullwidth-R", "H3-slice-mark-R", "E1-bidi-override",
                       "A4-smcp-words-R", "E2-vertical-upright", "C7-canvas-smcp")
SYSTEM_WEBKIT_BINARY = os.path.join(GLYPHCALC_DIR, "build", "webkit_snapshot")


def run_system_webkit():
    """Render the key cases with the system WebKit (WKWebView, the engine of the installed Safari)."""
    try:
        selected = [case for case in build_cases() if case["id"] in SYSTEM_WEBKIT_CASES]
        url_path = write_cases_page(selected, "system-webkit.html")
        server = start_server()
        try:
            shot_path = os.path.join(SCREENS_DIR, "system-webkit-key-cases.png")
            completed = subprocess.run([SYSTEM_WEBKIT_BINARY, BASE_URL + url_path, shot_path, "1500", "1900", "3"],
                                       check=False, timeout=120, capture_output=True, text=True)
            log(f"system webkit: exit {completed.returncode} {completed.stdout.strip()} {completed.stderr.strip()[:200]}")
        finally:
            server.shutdown()
        return shot_path
    except Exception as error:
        raise RuntimeError(f"run_system_webkit failed: {error}") from error


def main():
    """Parse arguments and run the requested step."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("step", choices=("build", "selfcheck", "shape", "cases", "typing", "ux", "pdf",
                                                   "syswebkit", "ime", "all"))
        parser.add_argument("--engine", choices=ENGINES, default=ENGINE_CHROME)
        arguments = parser.parse_args()
        ensure_dirs()
        if arguments.step == "build":
            build_fonts()
        elif arguments.step == "selfcheck":
            run_selfcheck()
        elif arguments.step == "shape":
            run_shape_checks()
        elif arguments.step == "cases":
            run_cases(arguments.engine)
        elif arguments.step == "typing":
            run_typing(arguments.engine)
        elif arguments.step == "ux":
            run_ux(arguments.engine)
        elif arguments.step == "pdf":
            run_pdf()
        elif arguments.step == "syswebkit":
            run_system_webkit()
        elif arguments.step == "ime":
            run_ime()
        else:
            build_fonts()
            run_selfcheck()
            run_shape_checks()
            for engine in ENGINES:
                run_cases(engine)
                run_typing(engine)
                run_ux(engine)
            run_pdf()
            run_ime()
            run_system_webkit()
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    main()
