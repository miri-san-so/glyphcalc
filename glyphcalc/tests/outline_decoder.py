"""Independent outline-based decoder for shaped GlyphCalc glyphs.

The decoder never looks at glyph names, the .display.json map or src/glyph_inventory.py. It
recognises a shaped glyph only by what it draws:

    * the reference table maps the outline of every cmap glyph (composites decomposed) to the
      character(s) the cmap assigns to it;
    * a glyph whose outline contains the full-width underline bar is a RESULT glyph: the bar is
      removed and the rest is looked up in the reference table;
    * an empty outline with zero advance is an internal/blank glyph and decodes to "", unless the cmap
      reaches it: then it is a typed invisible character (VS16 since v3.0, RT6) and decodes to its source
      character, text[cluster];
    * .notdef (glyph 0), an empty outline with a non-zero advance (the shared space glyph) and
      outlines shared by several unrelated code points (the generic text box) decode to the
      source character, text[cluster];
    * an outline shared only by combining characters is the combining-mark glyph;
    * the pending block (glyph_outlines.pending_block_contours, with or without the underline bar) is a
      sealed result glyph that REVEAL has not uncovered (D50) and decodes to constants.DISPLAY_PENDING;
    * a result glyph whose outline also contains the full-width bar over the digit cell
      (glyph_outlines.overbar_contours) is a repeating result digit (D55): the bar is removed, the rest
      is looked up, and the text gets U+0305 COMBINING OVERLINE after it;
    * '=' with the underlined '?' one cell to its right, '=' with the small '?' above it, or one of the one-cell
      drawings that include their own '=' (segment_glyphs.qmark_tail_contours, every constants.QMARK_STYLES) is
      the `=?` mark of a `=?` font (item 2.8): it decodes as '=', followed by
      constants.QMARK_SENTINEL when decode is asked to mark it;
    * a multi-digit division build (v3 item 2.1) adds the cut marker: a result glyph whose body is the cmap
      outline of U+2026 decodes to `…` inside the result, exactly as a result digit does, while a typed U+2026
      (no underline) stays outside it; its sealed form (glyph_outlines.pending_cut_contours, three squares)
      decodes to constants.DISPLAY_PENDING_CUT; the barred 0 and 9 follow the overline rule above, and the
      empty result glyph (no outline, zero advance) decodes to "";
    * anything else decodes to "<?gid>" so that a test fails loudly.

Glyph IDs are the ones HarfBuzz reports (info.codepoint), so the decoder works on subset fonts
whose glyph names and glyph IDs differ from the original.
"""

import os
import sys
import unicodedata

from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(TESTS_DIR), "src"))

import constants  # noqa: E402
import glyph_outlines  # noqa: E402
import segment_glyphs  # noqa: E402

sys.path.insert(0, TESTS_DIR)
import testlib  # noqa: E402

RESULT_OPEN = "\u27e6"
RESULT_CLOSE = "\u27e7"
NOTDEF_GLYPH_ID = 0
UNKNOWN_TEMPLATE = "<?{glyph_id}>"
KIND_BLANK = "blank"
KIND_SOURCE = "source"
KIND_MARK = "mark"
KIND_TEXT = "text"
KIND_UNKNOWN = "unknown"
KIND_PENDING = "pending"
CURVE_OPERATIONS = ("qCurveTo", "curveTo")
START_OPERATION = "moveTo"
LINE_OPERATION = "lineTo"
CLOSE_OPERATIONS = ("closePath", "endPath")
UNICODE_MARK_CATEGORY_PREFIX = "M"
NFD_FORM = "NFD"
ASCII_LIMIT = 0x80


class GlyphClass:
    """What a glyph ID draws: kind, decoded text (for KIND_TEXT) and whether it is a result glyph."""

    def __init__(self, kind, text, is_result, is_qmark=False):
        """Store the classification.

        Args:
            kind: one of the KIND_* constants.
            text: decoded text for KIND_TEXT, otherwise "".
            is_result: True if the outline contains the underline bar.
            is_qmark: True for the `=?` mark of a `=?` font ('=' plus the underlined '?' tail).
        """
        try:
            self.kind = kind
            self.text = text
            self.is_result = is_result
            self.is_qmark = is_qmark
        except Exception as error:
            raise RuntimeError(f"GlyphClass init failed: {error}") from error


class OutlineDecoder:
    """Decode shaped glyph IDs by outline signature, independent of glyph names."""

    def __init__(self, font_path):
        """Load the font and build the outline reference table from its cmap.

        Args:
            font_path: path of the TTF (original or subset).
        """
        try:
            self.font = TTFont(font_path)
            # Shipped fonts carry PDF export names (`uni0031.aP1`, RT4-C C-1): use the internal ones.
            # A name-free font (post format 3, v3-size B) takes its names from the glyph-ID map beside it.
            id_names = constants.load_glyph_id_names(font_path)
            self.font.setGlyphOrder(list(id_names) if id_names is not None
                                    else [constants.internal_glyph_name(name) for name in self.font.getGlyphOrder()])
            self.glyph_order = self.font.getGlyphOrder()
            self.glyph_set = self.font.getGlyphSet()
            self.advances = self.font["hmtx"]
            self.bar_signature = frozenset((
                (0, glyph_outlines.UNDERBAR_BOTTOM), (constants.ADVANCE_WIDTH, glyph_outlines.UNDERBAR_BOTTOM),
                (constants.ADVANCE_WIDTH, glyph_outlines.UNDERBAR_TOP), (0, glyph_outlines.UNDERBAR_TOP)))
            self.pending_signature = frozenset(frozenset(contour) for contour in glyph_outlines.pending_block_contours())
            # v3 prototype (research/v3-div-v2.md, option (c)): the sealed cut marker.
            self.pending_cut_signature = frozenset(frozenset(contour)
                                                   for contour in glyph_outlines.pending_cut_contours())
            self.overbar_signature = frozenset(frozenset(contour) for contour in glyph_outlines.overbar_contours())
            # Every `=?` drawing: a tail drawn with the '=' glyph (wide, stacked) or a whole mark (one-cell variants).
            self.qmark_tail_signatures = tuple(
                frozenset(frozenset(contour) for contour in segment_glyphs.qmark_tail_contours(style))
                for style in constants.QMARK_STYLES)
            self.qmark_whole_signatures = frozenset(
                frozenset(frozenset(contour) for contour in segment_glyphs.qmark_tail_contours(style))
                for style in constants.QMARK_VARIANT_STYLES)
            self.signature_cache = {}
            self.class_cache = {}
            self.reference = {}
            self.cmap_glyph_ids = set()
            self.build_reference()
        except Exception as error:
            raise RuntimeError(f"OutlineDecoder({font_path}) failed: {error}") from error

    def glyph_signature(self, glyph_id):
        """Return the normalised outline of a glyph: a frozenset of contours, each a frozenset of points.

        Composite glyphs are decomposed first, so a result glyph (digit + underbar components)
        and a plain glyph are compared by what they draw.

        Args:
            glyph_id: glyph ID in this font.
        """
        try:
            if glyph_id in self.signature_cache:
                return self.signature_cache[glyph_id]
            pen = DecomposingRecordingPen(self.glyph_set)
            self.glyph_set[self.glyph_order[glyph_id]].draw(pen)
            contours = []
            current_points = []
            for operation, arguments in pen.value:
                if operation == START_OPERATION:
                    current_points = [tuple(arguments[0])]
                elif operation == LINE_OPERATION or operation in CURVE_OPERATIONS:
                    current_points.extend(tuple(point) for point in arguments if point is not None)
                elif operation in CLOSE_OPERATIONS:
                    if current_points:
                        contours.append(frozenset(current_points))
                    current_points = []
            signature = frozenset(contours)
            self.signature_cache[glyph_id] = signature
            return signature
        except Exception as error:
            raise RuntimeError(f"glyph_signature({glyph_id}) failed: {error}") from error

    def build_reference(self):
        """Fill self.reference: outline signature -> sorted list of characters (ASCII first)."""
        try:
            name_to_id = {glyph_name: glyph_id for glyph_id, glyph_name in enumerate(self.glyph_order)}
            for code_point, glyph_name in self.font.getBestCmap().items():
                self.cmap_glyph_ids.add(name_to_id[glyph_name])
                signature = self.glyph_signature(name_to_id[glyph_name])
                self.reference.setdefault(signature, []).append(chr(code_point))
            for signature, characters in self.reference.items():
                characters.sort(key=lambda character: (ord(character) >= ASCII_LIMIT, ord(character)))
        except Exception as error:
            raise RuntimeError(f"build_reference failed: {error}") from error

    def classify(self, glyph_id):
        """Return the GlyphClass of one glyph ID (cached).

        Args:
            glyph_id: glyph ID as reported by HarfBuzz.
        """
        try:
            if glyph_id in self.class_cache:
                return self.class_cache[glyph_id]
            signature = self.glyph_signature(glyph_id)
            advance = self.advances[self.glyph_order[glyph_id]][0]
            if glyph_id == NOTDEF_GLYPH_ID:
                glyph_class = GlyphClass(KIND_SOURCE, "", False)
            else:
                glyph_class = self.classify_signature(glyph_id, signature, advance)
            self.class_cache[glyph_id] = glyph_class
            return glyph_class
        except Exception as error:
            raise RuntimeError(f"classify({glyph_id}) failed: {error}") from error

    def is_qmark_mark(self, body):
        """Return True if an outline is a `=?` mark: a whole one-cell drawing that no cmap glyph draws, or the
        cmap '=' outline plus a qmark tail.

        Args:
            body: outline signature without result bars.
        """
        try:
            if body in self.qmark_whole_signatures and body not in self.reference:
                return True
            return any(tail < body and self.reference.get(body - tail) == [constants.CHAR_EQUAL]
                       for tail in self.qmark_tail_signatures)
        except Exception as error:
            raise RuntimeError(f"is_qmark_mark failed: {error}") from error

    def classify_signature(self, glyph_id, signature, advance):
        """Return the GlyphClass of one glyph's outline signature.

        Args:
            glyph_id: glyph ID (for the unknown marker).
            signature: outline signature of the glyph.
            advance: advance width of the glyph.
        """
        try:
            is_result = self.bar_signature in signature
            body = signature - {self.bar_signature} if is_result else signature
            barred = is_result and self.overbar_signature <= body and body != self.overbar_signature
            if barred:
                body = body - self.overbar_signature
            if not body:
                if is_result:
                    glyph_class = GlyphClass(KIND_TEXT, "", True)
                elif advance == 0 and glyph_id not in self.cmap_glyph_ids:
                    glyph_class = GlyphClass(KIND_BLANK, "", False)
                else:
                    glyph_class = GlyphClass(KIND_SOURCE, "", False)
            elif body == self.pending_signature:
                glyph_class = GlyphClass(KIND_PENDING, constants.DISPLAY_PENDING, False)
            elif not is_result and self.is_qmark_mark(body):
                glyph_class = GlyphClass(KIND_TEXT, constants.CHAR_EQUAL, False, is_qmark=True)
            elif body == self.pending_cut_signature:
                glyph_class = GlyphClass(KIND_PENDING, constants.DISPLAY_PENDING_CUT, False)
            elif body in self.reference:
                characters = self.reference[body]
                if barred:
                    glyph_class = (GlyphClass(KIND_TEXT, characters[0] + constants.CHAR_COMBINING_OVERLINE, True)
                                   if characters[0] in constants.DIGIT_CHARS else
                                   GlyphClass(KIND_UNKNOWN, UNKNOWN_TEMPLATE.format(glyph_id=glyph_id), True))
                elif len(characters) == 1:
                    glyph_class = GlyphClass(KIND_TEXT, characters[0], is_result)
                elif all(unicodedata.category(character).startswith(UNICODE_MARK_CATEGORY_PREFIX)
                         for character in characters):
                    glyph_class = GlyphClass(KIND_MARK, "", is_result)
                elif is_result:
                    glyph_class = GlyphClass(KIND_TEXT, characters[0], True)
                else:
                    # A shared outline (homoglyphs such as Latin e / Cyrillic U+0435, D54): read from
                    # the source, but keep the candidates for a base HarfBuzz decomposed out of it.
                    glyph_class = GlyphClass(KIND_SOURCE, "".join(characters), False)
            else:
                glyph_class = GlyphClass(KIND_UNKNOWN, UNKNOWN_TEMPLATE.format(glyph_id=glyph_id), is_result)
            return glyph_class
        except Exception as error:
            raise RuntimeError(f"classify_signature({glyph_id}) failed: {error}") from error

    def decomposed_base(self, glyph_class, text, start, end):
        """Return the base character of a shared (homoglyph) outline when HarfBuzz decomposed it out of
        a typed precomposed character (U+00E9 -> e + U+0301, D54), else "".

        Args:
            glyph_class: the glyph's GlyphClass.
            text: the input line.
            start: first index of the glyph's cluster.
            end: index after the cluster.
        """
        try:
            if glyph_class.kind != KIND_SOURCE or not glyph_class.text:
                return ""
            typed = text[start:end]
            for character in unicodedata.normalize("NFD", typed):
                if character in glyph_class.text and character not in typed:
                    return character
            return ""
        except Exception as error:
            raise RuntimeError(f"decomposed_base failed: {error}") from error

    def decode(self, glyph_ids, clusters, text, mark_results=True, mark_qmark=False):
        """Turn shaped glyph IDs into the text a reader would see (same format as testlib.decode_glyphs).

        Args:
            glyph_ids: shaped glyph IDs (info.codepoint).
            clusters: cluster value (character index) per glyph.
            text: the input line.
            mark_results: wrap each run of result glyphs in RESULT_OPEN / RESULT_CLOSE.
            mark_qmark: write constants.QMARK_SENTINEL after a `=?` mark (`=?` font, item 2.8).
        """
        try:
            # The same reading rules as testlib.decode_glyphs (RT4-A2/A11): logical order, honest
            # marks, one source character per source glyph of a cluster, composed typed text.
            glyph_ids, clusters = testlib.logical_order(glyph_ids, clusters)
            spans = testlib.cluster_spans(clusters, len(text))
            pending_sources = {}
            mark_decoder = testlib.MarkDecoder(text)
            pieces = []
            inside_result = False
            previous_cluster = None
            previous_piece_is_base = False
            for glyph_id, cluster in zip(glyph_ids, clusters):
                glyph_class = self.classify(glyph_id)
                if glyph_class.kind == KIND_BLANK:
                    # Draws nothing and takes no room: it neither ends nor starts a result (the grid's empty
                    # result glyph hNull sits inside `71r5` under ss02).
                    continue
                if mark_results and glyph_class.is_result != inside_result:
                    pieces.append(RESULT_OPEN if glyph_class.is_result else RESULT_CLOSE)
                    inside_result = glyph_class.is_result
                piece_is_base = False
                decomposed_base = self.decomposed_base(glyph_class, text, cluster, spans[cluster])
                if decomposed_base:
                    pieces.append(testlib.composed_source(decomposed_base, text, cluster, spans[cluster]))
                    piece_is_base = True
                elif glyph_class.kind == KIND_SOURCE:
                    if cluster not in pending_sources:
                        pending_sources[cluster] = testlib.source_characters(text, cluster, spans[cluster])
                    queue = pending_sources[cluster]
                    pieces.append(queue.pop(0) if queue else text[cluster])
                elif glyph_class.kind == KIND_MARK:
                    mark_decoder.decode(pieces, cluster, previous_cluster, previous_piece_is_base)
                    piece_is_base = previous_piece_is_base
                else:
                    pieces.append(testlib.composed_source(glyph_class.text, text, cluster, spans[cluster]))
                    if mark_qmark and glyph_class.is_qmark:
                        pieces.append(constants.QMARK_SENTINEL)
                    piece_is_base = not glyph_class.is_result
                previous_cluster = cluster
                previous_piece_is_base = piece_is_base
            if mark_results and inside_result:
                pieces.append(RESULT_CLOSE)
            return "".join(pieces)
        except Exception as error:
            raise RuntimeError(f"decode failed: {error}") from error
