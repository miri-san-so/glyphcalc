"""PDF text-layer test (RT4-C C-1): the text a reader extracts from a printed page must be the typed text.

The drawn result of `129+871=` is not text. When a page is printed to PDF the text layer must carry
exactly what was typed (never the result, never a lost character):

  Chrome (Skia PDF)   wraps every multi-glyph cluster in `/Span <</ActualText (...)>> BDC ... EMC`.
                      An ActualText-aware extractor (built here on pdfminer's low-level API) must give
                      each line EXACTLY as typed. Plain pdfminer ignores ActualText and shows NULs
                      (informational only).
  WebKit, Firefox     print through Quartz: no ActualText, ToUnicode comes from the cmap and the post
                      glyph names (`uniXXXX.<internal>`, U+0020 for working and result glyphs). Rule:
                      a glyph whose text is whitespace and whose advance is 0 contributes nothing; then
                      whitespace runs collapse to one space. Compared with the typed line normalized
                      the same way. PDFKit (Quartz.PDFDocument) is cross-checked when available.

PostScript (RT8-N): each Quartz PDF (WebKit, Firefox) is also converted with `cupsfilter -m application/postscript`;
in every embedded Type 42 font no /CharStrings key may be defined twice (a repeated post name makes the last def
win) and every Encoding name must resolve to one entry (tests/ps_type42_check.py).

A leg whose browser or tool is missing is SKIPPED LOUDLY; any mismatch exits non-zero.

--qmark-lines (fonts that draw `=?`, v3 item 2.8, D57) adds lines whose '=' draws `=?` (over-limit
operands) or the finished plain '=' of that build: their text layer must still be the typed text ('=', never
'=?'). When fonts/ holds a multi-digit division build (v3 item 2.1, the default since v3.0), DIV_LINES are
printed too: the grid's results, the cut marker `…` included, must stay out of the text layer like every other
result.

Usage: python3 tests/test_pdf_text.py [--font-dir DIR] [--qmark-lines]
"""

import argparse
import asyncio
import base64
import html
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unicodedata

TESTS_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, TESTS_DIR)

from testlib import constants  # noqa: E402
import ps_type42_check  # noqa: E402

TYPED_LINES = {
    constants.STYLE_REGULAR: [
        "129+871=", "3-5=", "7\u22129=", "6\u00d77=", "12*34=", "512*512=", "84\u00f74=", "17/5=", "22/7=",
        "12+30= 7-9= 6\u00d77=", "total 64+36= ok", "99999999999999999999+1=",
        "2+2= 5", "7-9= -2", "1 000+1=", "0x10+1=", "hello world",
        # RT4-A glyphs (look-alikes and foreign digits are in the cmap and keep their uniXXXX names).
        "2+2\u22605", "\u20ac5+3=", "10\u20133+2=", "3-5=\u20132", "2\u00b2+1=", "\u09673+4=",
        # v2 syntax (D-SYNTAX): a decimal, a negative first operand and a chain (results stay out of the text).
        "1.5+2.25=", "Balance -3+5=", "1-2+3-4=", "sum -1.25+0.5\u22123+9.99999999=",
    ],
    constants.STYLE_STRICT: [
        "=129+871=", "=3-5=", "=6\u00d77=", "=512*512=", "=17/5=", "=1/7=", "=12+30= 7-9=",
        "total 64+36= ok", "=2+2= 5", "129+871=", "hello world",
        "=2+2\u22605", "=\u20ac5+3=", "=10\u20133+2=", "=\u00b9+1=",
        "=1.5+2.25=", "=-3+5=", "=1-2+3-4=",
    ],
}
# v3 item 2.8 (--qmark-lines): `=?` states (B of x over N digits, + over W digits) next to finished lines.
QMARK_LINES = {
    constants.STYLE_REGULAR: [
        "3\u00d7" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "= end",
        # No 161-digit + line: wider than the PDF page, it is clipped (Chrome) or merged with its neighbours
        # (PDFKit) with main's fonts as well; over-limit + ends in the same sealed `=?` glyph as 5*(21 digits).
        "12+30= 5*" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "= 17/5=",
        "x=? 2+2=5",
    ],
    constants.STYLE_STRICT: [
        "=3\u00d7" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "= end",
        "=12+30= =5*" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "= =17/5=",
    ],
}
# v3 item 2.1 (multi-digit division builds in fonts/ only): grid results, incl. the cut marker, stay out of the
# text layer too. No text follows a result wider than 8 cells on the same line: Quartz PDFKit then reads the
# text after the gap as a second column, on its own line (as for main's `99999999999*99999999999= x`).
DIV_LINES = {
    constants.STYLE_REGULAR: ["1000/37=", "1/97=", "17/50=", "84/12= 5/00= x"],
    constants.STYLE_STRICT: ["=1000/37=", "=1/97=", "=17/50= =1000/37="],
}
STYLES = (constants.STYLE_REGULAR, constants.STYLE_STRICT)
FONT_FAMILY = "GlyphCalcPdf"
LINE_Y_PRECISION = 1
NUL_CHAR = "\x00"
SKIP_BANNER = "!!!!!! SKIPPED: {engine} {reason} !!!!!!"
SUMMARY_LINE = "[pdf-text] {engine} {style} {passed}/{total} lines equal the typed text"
CHROME_TIMEOUT_SECONDS = 120
WEBKIT_TIMEOUT_SECONDS = 90
FIREFOX_CONNECT_ATTEMPTS = 150
FIREFOX_SETTLE_SECONDS = 0.5
RETRY_ATTEMPTS = 2
POSTSCRIPT_ENGINE_LABEL = "PostScript"
POSTSCRIPT_REPORT_KEY = "postscript"
POSTSCRIPT_SUMMARY_LINE = ("[pdf-text] {engine} {style} PostScript (cupsfilter): {fonts} fonts, {names} CharStrings names, "
                           "{encoding_names} Encoding names, {repeated} repeated keys, {unresolved} unresolved")
# PDFKit returns compatibility-decomposed text (U+2260 as '=' + U+0338, superscript two as '2'), so
# its cross-check compares both sides in this form. The pdfminer leg checks the ToUnicode text exactly.
PDFKIT_NORMAL_FORM = "NFKD"


def normalize_whitespace(text):
    """Collapse every whitespace run (including zero-width spaces) to one space and strip.

    Args:
        text: any text.
    """
    try:
        cleaned = text.replace(constants.PDF_TEXT_ZERO_WIDTH_SPACE, " ")
        return re.sub(r"\s+", " ", cleaned).strip()
    except Exception as error:
        raise RuntimeError(f"normalize_whitespace({text!r}) failed: {error}") from error


def normalize_pdfkit(text):
    """Return the text as PDFKit extracts it: compatibility-decomposed, whitespace collapsed (RT4-A glyphs).

    Args:
        text: any text.
    """
    try:
        return normalize_whitespace(unicodedata.normalize(PDFKIT_NORMAL_FORM, text))
    except Exception as error:
        raise RuntimeError(f"normalize_pdfkit({text!r}) failed: {error}") from error


def decode_pdf_string(raw_value):
    """Decode a PDF text string (UTF-16BE with BOM, else PDFDocEncoding approximated by latin-1).

    Args:
        raw_value: bytes of the string object.
    """
    try:
        if isinstance(raw_value, str):
            return raw_value
        if raw_value[:2] == b"\xfe\xff":
            return raw_value[2:].decode("utf-16-be")
        return raw_value.decode("latin-1")
    except Exception as error:
        raise RuntimeError(f"decode_pdf_string({raw_value!r}) failed: {error}") from error


def build_page(style, page_path, font_dir=None):
    """Write the HTML page of one style: the font as a data: URL, one <p> per typed line.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        page_path: destination HTML file.
        font_dir: optional directory holding GlyphCalc-<style>.woff2 (negative control with an old build).
    """
    try:
        font_path = constants.font_paths(style)["woff2"]
        if font_dir is not None:
            font_path = os.path.join(font_dir, os.path.basename(font_path))
        with open(font_path, "rb") as handle:
            font_data = base64.b64encode(handle.read()).decode()
        rows = "\n".join(f"<p>{html.escape(line)}</p>" for line in TYPED_LINES[style])
        document = (
            '<!DOCTYPE html><html><head><meta charset="utf-8"><style>\n'
            f'@font-face {{ font-family: "{FONT_FAMILY}"; '
            f'src: url(data:font/woff2;base64,{font_data}) format("woff2"); font-display: block; }}\n'
            f'p {{ font-family: "{FONT_FAMILY}"; font-size: {constants.PDF_TEXT_FONT_SIZE_PX}px; '
            "white-space: pre; unicode-bidi: isolate; margin: 4px 0; }\n"
            f"</style></head><body>{rows}</body></html>"
        )
        with open(page_path, "w", encoding="utf-8") as handle:
            handle.write(document)
    except Exception as error:
        raise RuntimeError(f"build_page({style}, {page_path}) failed: {error}") from error


def make_extractor_class():
    """Build the pdfminer device class that tracks marked content (ActualText) while reading glyphs."""
    try:
        from pdfminer.converter import PDFTextDevice
        from pdfminer.pdfdevice import PDFDevice  # noqa: F401

        class ActualTextDevice(PDFTextDevice):
            """Collects (page, baseline y, text, advance) pieces, honouring ActualText spans."""

            def __init__(self, resource_manager):
                """Create the device.

                Args:
                    resource_manager: pdfminer PDFResourceManager.
                """
                try:
                    super().__init__(resource_manager)
                    self.page_index = -1
                    self.span_stack = []
                    self.pieces = []
                    self.actual_text_spans = 0
                    self.last_y = 0.0
                except Exception as error:
                    raise RuntimeError(f"ActualTextDevice.__init__ failed: {error}") from error

            def begin_page(self, page, ctm):
                """Start a new page.

                Args:
                    page: pdfminer page.
                    ctm: current transformation matrix.
                """
                try:
                    self.page_index += 1
                    self.span_stack = []
                except Exception as error:
                    raise RuntimeError(f"begin_page failed: {error}") from error

            def begin_tag(self, tag, props=None):
                """Open a marked-content span; remember its ActualText, if any.

                Args:
                    tag: marked-content tag.
                    props: property dict, when present.
                """
                try:
                    actual = None
                    if isinstance(props, dict) and constants.PDF_TEXT_ACTUAL_TEXT_KEY in props:
                        actual = decode_pdf_string(props[constants.PDF_TEXT_ACTUAL_TEXT_KEY])
                        self.actual_text_spans += 1
                    self.span_stack.append({"actual": actual, "emitted": False})
                except Exception as error:
                    raise RuntimeError(f"begin_tag({tag}) failed: {error}") from error

            def end_tag(self):
                """Close the innermost span; an ActualText span without glyphs still emits its text."""
                try:
                    if self.span_stack:
                        span = self.span_stack.pop()
                        if span["actual"] is not None and not span["emitted"]:
                            self.pieces.append((self.page_index, self.last_y, span["actual"], 0.0))
                except Exception as error:
                    raise RuntimeError(f"end_tag failed: {error}") from error

            def render_char(self, matrix, font, fontsize, scaling, rise, cid, ncs, graphicstate):
                """Record one glyph and return its advance.

                Args:
                    matrix: text matrix at the glyph.
                    font: pdfminer font.
                    fontsize: font size.
                    scaling: horizontal scaling.
                    rise: text rise.
                    cid: character id.
                    ncs: colour space.
                    graphicstate: graphics state.
                """
                try:
                    try:
                        text = font.to_unichr(cid)
                    except Exception:
                        text = NUL_CHAR
                    textwidth = font.char_width(cid)
                    advance = textwidth * fontsize * scaling
                    baseline = round(matrix[5], LINE_Y_PRECISION)
                    self.last_y = baseline
                    outer = next((span for span in self.span_stack if span["actual"] is not None), None)
                    if outer is None:
                        self.pieces.append((self.page_index, baseline, text, textwidth))
                    elif not outer["emitted"]:
                        outer["emitted"] = True
                        self.pieces.append((self.page_index, baseline, outer["actual"], 0.0))
                    return advance
                except Exception as error:
                    raise RuntimeError(f"render_char({cid}) failed: {error}") from error

        return ActualTextDevice
    except Exception as error:
        raise RuntimeError(f"make_extractor_class() failed: {error}") from error


def extract_pieces(pdf_path):
    """Run the ActualText-aware extractor over a PDF.

    Args:
        pdf_path: PDF file.

    Returns:
        (pieces, actual_text_spans) where pieces are (page, baseline y, text, glyph width).
    """
    try:
        from pdfminer.pdfinterp import PDFPageInterpreter, PDFResourceManager
        from pdfminer.pdfpage import PDFPage

        manager = PDFResourceManager()
        device = make_extractor_class()(manager)
        interpreter = PDFPageInterpreter(manager, device)
        with open(pdf_path, "rb") as handle:
            for page in PDFPage.get_pages(handle):
                interpreter.process_page(page)
        return device.pieces, device.actual_text_spans
    except Exception as error:
        raise RuntimeError(f"extract_pieces({pdf_path}) failed: {error}") from error


def pieces_to_lines(pieces, drop_zero_width_whitespace):
    """Group pieces into lines by (page, baseline y), top to bottom, content order within a line.

    Args:
        pieces: output of extract_pieces.
        drop_zero_width_whitespace: apply the Quartz rule (whitespace with zero advance contributes nothing).
    """
    try:
        grouped = {}
        for page_index, baseline, text, width in pieces:
            if drop_zero_width_whitespace and text.strip() == "" and not width:
                continue
            grouped.setdefault((page_index, baseline), []).append(text)
        ordered = sorted(grouped, key=lambda key: (key[0], -key[1]))
        return ["".join(grouped[key]) for key in ordered]
    except Exception as error:
        raise RuntimeError(f"pieces_to_lines failed: {error}") from error


def plain_pdfminer_lines(pdf_path):
    """Return what plain pdfminer.high_level.extract_text gives (informational, ActualText-unaware).

    Args:
        pdf_path: PDF file.
    """
    try:
        from pdfminer.high_level import extract_text

        return [line for line in extract_text(pdf_path).splitlines() if line.strip()]
    except Exception as error:
        raise RuntimeError(f"plain_pdfminer_lines({pdf_path}) failed: {error}") from error


def pdfkit_lines(pdf_path):
    """Return the non-empty lines of Quartz PDFKit's text, or None if pyobjc Quartz is unavailable.

    Args:
        pdf_path: PDF file.
    """
    try:
        try:
            import Quartz
            from Foundation import NSURL
        except Exception:
            return None
        document = Quartz.PDFDocument.alloc().initWithURL_(NSURL.fileURLWithPath_(pdf_path))
        if document is None:
            return None
        return [line for line in (document.string() or "").splitlines() if line.strip()]
    except Exception as error:
        raise RuntimeError(f"pdfkit_lines({pdf_path}) failed: {error}") from error


def print_chrome(page_path, pdf_path, profile_dir):
    """Print a page to a tagged PDF with headless Chrome.

    Args:
        page_path: HTML page.
        pdf_path: PDF destination.
        profile_dir: throwaway --user-data-dir.
    """
    try:
        subprocess.run(
            [constants.CHROME_BINARY, "--headless=new", "--disable-gpu", f"--user-data-dir={profile_dir}",
             "--no-first-run", "--no-pdf-header-footer", "--virtual-time-budget=3000",
             f"--print-to-pdf={pdf_path}", "file://" + os.path.abspath(page_path)],
            check=True, capture_output=True, timeout=CHROME_TIMEOUT_SECONDS)
    except Exception as error:
        raise RuntimeError(f"print_chrome({page_path}) failed: {error}") from error


def ensure_webkit_helper():
    """Compile build/webkit_pdf with swiftc when missing or older than its source."""
    try:
        binary = constants.PDF_TEXT_WEBKIT_BINARY
        source = constants.PDF_TEXT_WEBKIT_SOURCE
        if not (os.path.exists(binary) and os.path.getmtime(binary) >= os.path.getmtime(source)):
            os.makedirs(os.path.dirname(binary), exist_ok=True)
            subprocess.run([constants.SWIFT_COMPILER, "-O", source, "-o", binary], check=True)
    except Exception as error:
        raise RuntimeError(f"ensure_webkit_helper() failed: {error}") from error


def print_webkit(page_path, pdf_path):
    """Print a page to PDF with WKWebView.createPDF.

    Args:
        page_path: HTML page.
        pdf_path: PDF destination.
    """
    try:
        subprocess.run([constants.PDF_TEXT_WEBKIT_BINARY, os.path.abspath(page_path), pdf_path],
                       check=True, capture_output=True, timeout=WEBKIT_TIMEOUT_SECONDS)
    except Exception as error:
        raise RuntimeError(f"print_webkit({page_path}) failed: {error}") from error


def free_port():
    """Return a free localhost TCP port."""
    try:
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            return probe.getsockname()[1]
    except Exception as error:
        raise RuntimeError(f"free_port() failed: {error}") from error


async def firefox_print_async(page_urls, pdf_paths, profile_dir):
    """Print pages to PDF in headless Firefox through WebDriver BiDi (browsingContext.print).

    Args:
        page_urls: file URLs to print, one per PDF.
        pdf_paths: PDF destinations, same order.
        profile_dir: throwaway Firefox profile.
    """
    try:
        import websockets

        port = free_port()
        process = subprocess.Popen(
            [constants.FIREFOX_BINARY, "--headless", "--no-remote", "--profile", profile_dir,
             f"--remote-debugging-port={port}"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            socket_connection = None
            for _attempt in range(FIREFOX_CONNECT_ATTEMPTS):
                try:
                    socket_connection = await websockets.connect(f"ws://127.0.0.1:{port}/session", max_size=None)
                    break
                except Exception:
                    await asyncio.sleep(0.2)
            if socket_connection is None:
                raise RuntimeError("could not connect to Firefox BiDi")
            counter = [0]

            async def call(method, params):
                """Send one BiDi command and wait for its result.

                Args:
                    method: BiDi method name.
                    params: parameters dict.
                """
                try:
                    counter[0] += 1
                    await socket_connection.send(json.dumps({"id": counter[0], "method": method, "params": params}))
                    while True:
                        message = json.loads(await socket_connection.recv())
                        if message.get("id") == counter[0]:
                            if message.get("type") == "error":
                                raise RuntimeError(str(message))
                            return message["result"]
                except Exception as error:
                    raise RuntimeError(f"call({method}) failed: {error}") from error

            await call("session.new", {"capabilities": {}})
            tree = await call("browsingContext.getTree", {})
            context = tree["contexts"][0]["context"]
            for page_url, pdf_path in zip(page_urls, pdf_paths):
                await call("browsingContext.navigate", {"context": context, "url": page_url, "wait": "complete"})
                await call("script.evaluate", {"expression": "document.fonts.ready.then(() => 1)",
                                               "target": {"context": context}, "awaitPromise": True})
                await asyncio.sleep(FIREFOX_SETTLE_SECONDS)
                result = await call("browsingContext.print", {"context": context, "background": True})
                with open(pdf_path, "wb") as handle:
                    handle.write(base64.b64decode(result["data"]))
            await socket_connection.close()
        finally:
            process.terminate()
            process.wait(timeout=30)
    except Exception as error:
        raise RuntimeError(f"firefox_print_async() failed: {error}") from error


def with_retry(action, label):
    """Run an action, retrying once (shared machine: browsers occasionally time out).

    Args:
        action: zero-argument callable.
        label: text for the retry message.
    """
    try:
        last_error = None
        for attempt in range(RETRY_ATTEMPTS):
            try:
                return action()
            except Exception as error:
                last_error = error
                print(f"[pdf-text] {label}: attempt {attempt + 1} failed ({error}); retrying" if attempt + 1 < RETRY_ATTEMPTS
                      else f"[pdf-text] {label}: attempt {attempt + 1} failed ({error})")
        raise last_error
    except Exception as error:
        raise RuntimeError(f"with_retry({label}) failed: {error}") from error


def compare_lines(typed_lines, extracted_lines, normalizer):
    """Compare typed and extracted lines pairwise.

    Args:
        typed_lines: the DOM lines.
        extracted_lines: extracted lines, same order.
        normalizer: function applied to both sides (identity for exact comparison).
    """
    try:
        rows = []
        for index, typed in enumerate(typed_lines):
            extracted = extracted_lines[index] if index < len(extracted_lines) else None
            matches = extracted is not None and normalizer(typed) == normalizer(extracted)
            rows.append({"typed": typed, "extracted": extracted, "ok": matches})
        if len(extracted_lines) != len(typed_lines):
            rows.append({"typed": None, "extracted": extracted_lines[len(typed_lines):], "ok": False,
                         "note": f"line count {len(extracted_lines)} != {len(typed_lines)}"})
        return rows
    except Exception as error:
        raise RuntimeError(f"compare_lines failed: {error}") from error


def check_engine_style(engine, style, pdf_path, report, failures, exact, require_actual_text):
    """Extract one PDF, compare with the typed lines, print the summary line and record the result.

    Args:
        engine: engine name.
        style: font style.
        pdf_path: printed PDF.
        report: report dict to fill.
        failures: list collecting failure messages.
        exact: True for Chrome (exact comparison, ActualText-aware), False for Quartz PDFs.
        require_actual_text: assert ActualText spans exist in the PDF.
    """
    try:
        typed_lines = TYPED_LINES[style]
        pieces, span_count = extract_pieces(pdf_path)
        lines = pieces_to_lines(pieces, drop_zero_width_whitespace=not exact)
        normalizer = (lambda text: text) if exact else normalize_whitespace
        rows = compare_lines(typed_lines, lines, normalizer)
        entry = {"pdf": os.path.relpath(pdf_path, constants.PROJECT_DIR), "actual_text_spans": span_count,
                 "lines": rows}
        passed = sum(1 for row in rows if row["ok"] and row["typed"] is not None)
        print(SUMMARY_LINE.format(engine=engine, style=style, passed=passed, total=len(typed_lines)))
        for row in rows:
            if not row["ok"]:
                failures.append(f"{engine} {style}: typed {row['typed']!r} extracted {row['extracted']!r}")
                print(f"    MISMATCH typed={row['typed']!r} extracted={row['extracted']!r}")
        if require_actual_text:
            print(f"[pdf-text] {engine} {style}: {span_count} ActualText spans in the PDF")
            if span_count == 0:
                failures.append(f"{engine} {style}: no ActualText spans found")
        if exact:
            plain = plain_pdfminer_lines(pdf_path)
            readable = [line.replace(NUL_CHAR, "<NUL>") for line in plain if line.replace(NUL_CHAR, "").strip()]
            nul_only = len(plain) - len(readable)
            entry["pdfminer_plain_extract_text_informational"] = {"lines_with_text": readable,
                                                                  "nul_only_lines": nul_only}
            print(f"[pdf-text] {engine} {style}: plain pdfminer extract_text (informational, ActualText-unaware): "
                  f"{len(readable)} lines with text, {nul_only} NUL-only lines; first lines {readable[:8]!r}")
        else:
            kit_lines = pdfkit_lines(pdf_path)
            if kit_lines is None:
                print(SKIP_BANNER.format(engine=engine + " PDFKit cross-check", reason="pyobjc Quartz not available"))
            else:
                kit_rows = compare_lines(typed_lines, kit_lines, normalize_pdfkit)
                kit_passed = sum(1 for row in kit_rows if row["ok"] and row["typed"] is not None)
                entry["pdfkit"] = kit_rows
                print(f"[pdf-text] {engine} {style} PDFKit {kit_passed}/{len(typed_lines)} lines equal the typed text")
                for row in kit_rows:
                    if not row["ok"]:
                        failures.append(f"{engine} {style} PDFKit: typed {row['typed']!r} extracted {row['extracted']!r}")
                        print(f"    MISMATCH (PDFKit) typed={row['typed']!r} extracted={row['extracted']!r}")
        report.setdefault(engine, {})[style] = entry
    except Exception as error:
        raise RuntimeError(f"check_engine_style({engine}, {style}) failed: {error}") from error


def check_postscript_leg(engine, style, pdf_path, report, failures):
    """Convert one Quartz PDF to PostScript and fail on repeated /CharStrings keys (RT8-N guard).

    Args:
        engine: engine name (a Quartz engine: WebKit or Firefox).
        style: font style.
        pdf_path: printed PDF.
        report: report dict (the entry of engine and style is extended).
        failures: list collecting failure messages.
    """
    try:
        postscript = ps_type42_check.pdf_to_postscript(pdf_path)
        result = ps_type42_check.check_postscript(postscript)
        print(POSTSCRIPT_SUMMARY_LINE.format(engine=engine, style=style, **result))
        for example in result["repeated_examples"]:
            print(f"    REPEATED KEY {example}")
        for example in result["unresolved_examples"]:
            print(f"    UNRESOLVED NAME {example}")
        if result["fonts"] == 0:
            failures.append(f"{engine} {style} PostScript: no embedded font found in the cupsfilter output")
            print(f"    NO FONT BLOCK in the PostScript of {pdf_path}")
        if result["repeated"]:
            failures.append(f"{engine} {style} PostScript: {result['repeated']} repeated CharStrings keys "
                            f"{result['repeated_examples']!r}")
        if result["unresolved"]:
            failures.append(f"{engine} {style} PostScript: {result['unresolved']} unresolved Encoding names "
                            f"{result['unresolved_examples']!r}")
        report.setdefault(engine, {}).setdefault(style, {})[POSTSCRIPT_REPORT_KEY] = result
    except Exception as error:
        raise RuntimeError(f"check_postscript_leg({engine}, {style}) failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font-dir", default=None,
                            help="test the WOFF2 files in this directory instead of fonts/ (negative control)")
        parser.add_argument("--qmark-lines", action="store_true",
                            help="also print the `=?` lines (`=?` font, item 2.8)")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def fonts_are_div_build():
    """Return True if fonts/ holds a multi-digit division build (its Regular display map names K, v3 item 2.1)."""
    try:
        with open(constants.font_paths(constants.STYLE_REGULAR)["display_map"], encoding="utf-8") as display_file:
            return bool(json.load(display_file).get(constants.DISPLAY_KEY_DIV_DIGITS))
    except Exception as error:
        raise RuntimeError(f"fonts_are_div_build failed: {error}") from error


def main(argv=None):
    """Print every style page with Chrome, WebKit and Firefox, check each text layer, write the report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        started = time.time()
        if arguments.qmark_lines:
            for style in STYLES:
                TYPED_LINES[style].extend(QMARK_LINES[style])
        if fonts_are_div_build():
            for style in STYLES:
                TYPED_LINES[style].extend(DIV_LINES[style])
        os.makedirs(constants.PDF_TEXT_SCRATCH_DIR, exist_ok=True)
        os.makedirs(constants.REPORTS_DIR, exist_ok=True)
        pages = {}
        for style in STYLES:
            pages[style] = os.path.join(constants.PDF_TEXT_SCRATCH_DIR, f"{style}.html")
            build_page(style, pages[style], arguments.font_dir)
        report = {}
        failures = []
        postscript_missing = (None if os.path.exists(ps_type42_check.CUPSFILTER_BINARY)
                              else f"{ps_type42_check.CUPSFILTER_BINARY} not found")
        if postscript_missing:
            print(SKIP_BANNER.format(engine=POSTSCRIPT_ENGINE_LABEL, reason=postscript_missing))

        if not os.path.exists(constants.CHROME_BINARY):
            print(SKIP_BANNER.format(engine=constants.PDF_TEXT_ENGINE_CHROME, reason=f"{constants.CHROME_BINARY} not found"))
        else:
            for style in STYLES:
                pdf_path = os.path.join(constants.PDF_TEXT_SCRATCH_DIR, f"{style}-chrome.pdf")
                profile_dir = tempfile.mkdtemp(prefix="chrome-profile-", dir=constants.PDF_TEXT_SCRATCH_DIR)
                with_retry(lambda: print_chrome(pages[style], pdf_path, profile_dir), f"Chrome {style}")
                check_engine_style(constants.PDF_TEXT_ENGINE_CHROME, style, pdf_path, report, failures,
                                   exact=True, require_actual_text=True)

        if not os.path.exists(constants.SWIFT_COMPILER):
            print(SKIP_BANNER.format(engine=constants.PDF_TEXT_ENGINE_WEBKIT, reason=f"{constants.SWIFT_COMPILER} not found"))
        else:
            ensure_webkit_helper()
            for style in STYLES:
                pdf_path = os.path.join(constants.PDF_TEXT_SCRATCH_DIR, f"{style}-webkit.pdf")
                with_retry(lambda: print_webkit(pages[style], pdf_path), f"WebKit {style}")
                check_engine_style(constants.PDF_TEXT_ENGINE_WEBKIT, style, pdf_path, report, failures,
                                   exact=False, require_actual_text=False)
                if not postscript_missing:
                    check_postscript_leg(constants.PDF_TEXT_ENGINE_WEBKIT, style, pdf_path, report, failures)

        try:
            import websockets  # noqa: F401
            firefox_missing = None if os.path.exists(constants.FIREFOX_BINARY) else f"{constants.FIREFOX_BINARY} not found"
        except Exception:
            firefox_missing = "python package `websockets` not installed"
        if firefox_missing:
            print(SKIP_BANNER.format(engine=constants.PDF_TEXT_ENGINE_FIREFOX, reason=firefox_missing))
        else:
            pdf_paths = [os.path.join(constants.PDF_TEXT_SCRATCH_DIR, f"{style}-firefox.pdf") for style in STYLES]
            urls = ["file://" + os.path.abspath(pages[style]) for style in STYLES]

            def run_firefox():
                """Run one Firefox session printing both pages with a fresh profile."""
                try:
                    profile_dir = tempfile.mkdtemp(prefix="ff-profile-", dir=constants.PDF_TEXT_SCRATCH_DIR)
                    asyncio.run(firefox_print_async(urls, pdf_paths, profile_dir))
                except Exception as error:
                    raise RuntimeError(f"run_firefox failed: {error}") from error

            with_retry(run_firefox, "Firefox")
            for style, pdf_path in zip(STYLES, pdf_paths):
                check_engine_style(constants.PDF_TEXT_ENGINE_FIREFOX, style, pdf_path, report, failures,
                                   exact=False, require_actual_text=False)
                if not postscript_missing:
                    check_postscript_leg(constants.PDF_TEXT_ENGINE_FIREFOX, style, pdf_path, report, failures)

        with open(constants.PDF_TEXT_REPORT_PATH, "w", encoding="utf-8") as handle:
            json.dump({"engines": report, "failures": failures}, handle, ensure_ascii=False, indent=2)
        print(f"[pdf-text] report: {os.path.relpath(constants.PDF_TEXT_REPORT_PATH, constants.PROJECT_DIR)} "
              f"({time.time() - started:.1f}s)")
        if failures:
            print(f"[pdf-text] FAILED: {len(failures)} mismatch(es)")
            return 1
        print("[pdf-text] PASS")
        return 0
    except Exception as error:
        raise RuntimeError(f"main() failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
