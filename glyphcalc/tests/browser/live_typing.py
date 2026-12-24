#!/usr/bin/env python3
"""Live-typing test of GlyphCalc in Chrome, driven over the DevTools protocol.

Types expressions character by character (Input.insertText, or appendData on a text node)
into a textarea, a contenteditable and a plain div, and checks that the computed result
appears while typing (research/03, decision D26: the GLUE lookup makes Chrome reshape the
whole expression instead of reusing a stale prefix). A negative control (GlyphCalc-Regular
with the GLUE lookup removed from rlig) must FAIL, proving the test can detect the bug.

The same cases, plus Backspace-then-"=" and an edit in the middle of A, are then typed into
the real demo page (demo/index.html, its textarea) with Regular, Strict and the control. There a
state passes when the typed textarea is pixel-identical to the same text set in one go (a full
reshape) and, if the oracle expects a result, differs from the text rendered with rlig off.
The demo's "@media (max-width: 600px)" rule happens to make Chrome restyle the textarea on every
input, which masks a stale shaping even without GLUE. So the demo is typed twice: as shipped
(Regular, Strict) and with that rule deleted through the CSSOM (Regular, Strict and the control,
which fails there; recorded for information only).
Exit code 1 if any GlyphCalc case fails or the bare-editor control passes everything.

v3 item 2.8: when fonts/ draws `=?` (D57, the default since v3.0), every expected rendering shows a
recognised '=' without a result as `=?` (one more cell), QMARK_TYPING_CASES are typed too (over-limit operands
followed by text), and an edit case crosses the limit: `3x` + N sevens + `= end` (result), insert a seventh
digit before '=' (`=?`), Backspace (result again). Each state must equal the same text set in one go.

Usage: python3 tests/browser/live_typing.py
Outputs: tests/reports/live-typing.json and tests/reports/screens/chrome-typing-*.png
         (chrome-typing-demo-{Regular,Strict,Control}.png: every final demo state, stacked)
"""

import asyncio
import base64
import functools
import http.server
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import unicodedata

import websockets

BROWSER_DIR = os.path.dirname(os.path.abspath(__file__))
TESTS_DIR = os.path.dirname(BROWSER_DIR)
PROJECT_DIR = os.path.dirname(TESTS_DIR)
sys.path.insert(0, TESTS_DIR)
sys.path.insert(0, os.path.join(PROJECT_DIR, "src"))

import constants  # noqa: E402
import testlib  # noqa: E402

# GLYPHCALC_TYPING_SCRATCH: a second run (a prototype's copy of the tree) gets its own Chrome profile.
# A folder passed in through it belongs to the user: only this process's files inside it are removed.
USER_SCRATCH_DIR = os.environ.get("GLYPHCALC_TYPING_SCRATCH")
SCRATCH_DIR = USER_SCRATCH_DIR or testlib.scratch_dir(constants.SCRATCH_LABEL_TYPING)
# Per process (concurrent runs in other checkouts must not share a Chrome profile), removed at the end of main.
PROFILE_DIR = os.path.join(SCRATCH_DIR, f"chrome-profile-{os.getpid()}")
CONTROL_FONT_PATH = os.path.join(SCRATCH_DIR, f"GlyphCalc-Control-{os.getpid()}.woff2")
SCRATCH_URL_PREFIX = "/__scratch__/"
# typing.html loads the control font under this fixed name; the handler serves this process's file for it (without
# that, a fresh scratch folder gives a NetworkError, and an old folder serves a stale control font).
CONTROL_FONT_URL_NAME = "GlyphCalc-Control.woff2"
PAGE_URL_PATH = "/tests/browser/typing.html"
SCREENS_DIR = os.path.join(constants.REPORTS_DIR, "screens")
REPORT_PATH = os.path.join(constants.REPORTS_DIR, "live-typing.json")
LOCAL_HOST = "127.0.0.1"
WINDOW_SIZE = "1400,1000"
PAGE_WIDTH = 1400
CELL_PIXELS = 24.0
CELL_TOLERANCE = 0.2
BORDER_INSET_PIXELS = 2
PORT_FILE_TIMEOUT_SECONDS = 30
FONT_SIZE_LOAD_SPEC = '40px "{family}"'
LOAD_PROBE_TEXT = "0="

FONT_REGULAR = "Regular"
FONT_STRICT = "Strict"
FONT_CONTROL = "Control"
FAMILY_TEMPLATE = "GlyphCalc Test {font}"
FAMILY_CONTROL_NAME = "GlyphCalc Test Control"
FEATURE_TAG_RLIG = "rlig"
STRICT_PREFIX = "="
KEY_BACKSPACE = "Backspace"
KEYCODE_BACKSPACE = 8
KEY_ARROW_LEFT = "ArrowLeft"
KEYCODE_ARROW_LEFT = 37
COMMAND_BACKSPACE = "deleteBackward"
COMMAND_LEFT = "moveLeft"
MAX_ARROW_PRESSES = 40

KIND_TEXTAREA = "textarea"
KIND_CONTENTEDITABLE = "contenteditable"
KIND_APPEND_DIV = "appenddiv"
EDITOR_KINDS = (KIND_TEXTAREA, KIND_CONTENTEDITABLE, KIND_APPEND_DIV)
KIND_EDIT_BACKSPACE = "edit-backspace"
KIND_EDIT_MIDDLE = "edit-middle"

TYPING_CASES = ("129+871=", "9" * 20 + "+1=", "3-5=", "12\u00d79=", "17/5=", "512\u00d7512=",
                " -1.5+2.25-0.75=")
FIRST_CASE = TYPING_CASES[0]
# v3 item 2.8 (`=?` fonts only): `=?` states while typing, with text after the expression.
QMARK_TAIL_TEXT = " end"
QMARK_TYPING_CASES = ("3\u00d7" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "=" + QMARK_TAIL_TEXT,
                      "9" * (constants.DEFAULT_ADDSUB_DIGITS + 1) + "+1=" + QMARK_TAIL_TEXT)
QMARK_EDIT_CASE = "3\u00d7" + "7" * constants.DEFAULT_MAX_DIGITS + "=" + QMARK_TAIL_TEXT
KIND_EDIT_LIMIT = "edit-limit"
# v3 item 2.1 (multi-digit division builds in fonts/ only): repeating, cut and exact decimals of the grid.
DIV_TYPING_CASES = ("1000/37=", "1/97=", "17/50=")
EDIT_OPERAND_END = 3

DEMO_URL_PATH = "/demo/index.html"
DEMO_PREFIX = "Demo-"
DEMO_STRIPPED_PREFIX = "Demo-no-media-rule-"
DEMO_FONT_SIZE = "30px"
DEMO_CROP_GAP = 6
DEMO_LABEL_HEIGHT = 18
KIND_DEMO_TEXTAREA = "demo-textarea"
KIND_DEMO_BACKSPACE = "demo-backspace"
KIND_DEMO_MIDDLE = "demo-edit-middle"
DEMO_FONT_VALUE = {FONT_REGULAR: "regular", FONT_STRICT: "strict"}
JS_DEMO_FRAMES = ("new Promise(function waitTwoFrames(resolve) { requestAnimationFrame(function firstFrame() {"
                  " requestAnimationFrame(function secondFrame() { resolve(true); }); }); })")
JS_DEMO_READY = "!!document.body && !document.body.classList.contains('fonts-pending')"
JS_DEMO_SETUP = """(async function setupDemo(fontName, radioValue, controlUrl, controlFamily, fontSize, stripMedia) {
  const calculator = document.getElementById('calculator');
  if (stripMedia) {
    for (const sheet of document.styleSheets) {
      for (let index = sheet.cssRules.length - 1; index >= 0; index -= 1) {
        if (sheet.cssRules[index] instanceof CSSMediaRule) { sheet.deleteRule(index); }
      }
    }
  }
  calculator.style.fontSize = fontSize;
  calculator.style.caretColor = 'transparent';
  calculator.rows = 1;
  if (radioValue) {
    const radio = document.querySelector('input[name="calc-font"][value="' + radioValue + '"]');
    radio.checked = true;
    radio.dispatchEvent(new Event('change', { bubbles: true }));
  } else {
    const face = new FontFace(controlFamily, 'url(' + controlUrl + ')', { display: 'block' });
    await face.load();
    document.fonts.add(face);
    document.documentElement.style.setProperty('--calc-font', '"' + controlFamily + '"');
  }
  await document.fonts.ready;
  return getComputedStyle(calculator).fontFamily;
})"""
JS_DEMO_CLEAR = ("(function clearCalculator() { const calculator = document.getElementById('calculator');"
                 " calculator.value = ''; calculator.focus(); calculator.setSelectionRange(0, 0); return true; })()")
JS_DEMO_FOCUS_END = ("(function focusEnd() { const calculator = document.getElementById('calculator');"
                     " calculator.focus(); const end = calculator.value.length;"
                     " calculator.setSelectionRange(end, end); return end; })()")
JS_DEMO_CARET = "document.getElementById('calculator').selectionStart"
# Capturing must not restyle the textarea: a blur (:focus style) or any inline style change makes
# Chrome re-shape the whole line and would hide a stale shaping. So the caret is made transparent
# once at setup, and a capture only scrolls to the start and reads the rectangle.
JS_DEMO_SETTLE = ("(function settle() { const calculator = document.getElementById('calculator');"
                  " calculator.scrollLeft = 0; const box = calculator.getBoundingClientRect();"
                  " return { value: calculator.value, x: box.left + window.scrollX, y: box.top + window.scrollY,"
                  " width: box.width, height: box.height }; })()")
JS_DEMO_RESHAPE = ("(function reshape() { const calculator = document.getElementById('calculator');"
                   " const value = calculator.value; calculator.value = ''; calculator.value = value; return value; })()")
JS_DEMO_RLIG = ("(function setRlig(enabled) { document.getElementById('calculator').style.fontFeatureSettings ="
                " enabled ? '' : '\"rlig\" 0'; return enabled; })")

JS_TYPING = "window.typing."
JS_AWAIT_FRAMES = "window.typing.frames()"
JS_CREATE_ROW = "window.typing.createRow({label}, {family}, {kind})"


def fonts_have_qmark():
    """Return True if fonts/ holds a `=?` font (its Regular display map lists `=?` glyphs)."""
    try:
        return testlib.has_qmark(testlib.load_display_map(constants.font_paths(constants.STYLE_REGULAR)["display_map"])[1])
    except Exception as error:
        raise RuntimeError(f"fonts_have_qmark failed: {error}") from error


QMARK = fonts_have_qmark()


def fonts_qmark_cells():
    """Return the cells the `=?` mark of the fonts/ prototype adds (wide 1, stacked 0; 0 for main's fonts)."""
    try:
        return testlib.qmark_cells(testlib.load_display_map(constants.font_paths(constants.STYLE_REGULAR)["display_map"])[1])
    except Exception as error:
        raise RuntimeError(f"fonts_qmark_cells failed: {error}") from error


QMARK_CELLS = fonts_qmark_cells()


def expected_rendering(oracle, text):
    """Return the expected rendering of a state: a recognised '=' without a result shows `=?` (as many cells
    as the mark adds: wide 1, stacked 0) when fonts/ holds a `=?` font; otherwise the plain oracle
    rendering.

    Args:
        oracle: testlib.Oracle.
        text: the editor's text.
    """
    try:
        if not QMARK:
            return oracle.render(text)
        return testlib.qmark_width_text(oracle.render(text, mark_qmark=True), QMARK_CELLS)
    except Exception as error:
        raise RuntimeError(f"expected_rendering failed: {error}") from error


def typing_cases(include_qmark=True):
    """Return the typed cases: TYPING_CASES, plus QMARK_TYPING_CASES in a `=?` build and DIV_TYPING_CASES in a
    multi-digit division build (both are the default since v3.0).

    Args:
        include_qmark: False for the demo page, whose pixel check (result drawn or not) has no `=?` state.
    """
    try:
        return (TYPING_CASES + (QMARK_TYPING_CASES if QMARK and include_qmark else ())
                + (DIV_TYPING_CASES if testlib.fonts_div_digits() > 1 else ()))
    except Exception as error:
        raise RuntimeError(f"typing_cases failed: {error}") from error


def log(message):
    """Print a progress line immediately.

    Args:
        message: text to print.
    """
    try:
        print(message, flush=True)
    except Exception as error:
        raise RuntimeError(f"log failed: {error}") from error


def build_control_font():
    """Write a copy of GlyphCalc-Regular without the GLUE lookup in rlig (the negative control).

    Returns:
        The path of the control WOFF2.
    """
    try:
        from fontTools.ttLib import TTFont

        source_path = constants.font_paths(constants.STYLE_REGULAR)["woff2"]
        font = TTFont(source_path)
        gsub = font["GSUB"].table
        removed = 0
        for record in gsub.FeatureList.FeatureRecord:
            if record.FeatureTag == FEATURE_TAG_RLIG:
                lookup_indexes = record.Feature.LookupListIndex
                if lookup_indexes:
                    lookup_indexes.pop(0)
                    record.Feature.LookupCount = len(lookup_indexes)
                    removed += 1
        if removed == 0:
            raise RuntimeError("no rlig feature record found")
        for name_record in font["name"].names:
            if name_record.nameID in (1, 4, 16):
                name_record.string = FAMILY_CONTROL_NAME
            elif name_record.nameID == 6:
                name_record.string = "GlyphCalcControl-Regular"
        font.flavor = "woff2"
        os.makedirs(SCRATCH_DIR, exist_ok=True)
        font.save(CONTROL_FONT_PATH)
        return CONTROL_FONT_PATH
    except Exception as error:
        raise RuntimeError(f"build_control_font failed: {error}") from error


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Static handler: project folder, plus the scratch folder under /__scratch__/."""

    def translate_path(self, path):
        """Map /__scratch__/ URLs to the scratch folder (the fixed control font name to this process's file).

        Args:
            path: request path.
        """
        try:
            if path.startswith(SCRATCH_URL_PREFIX):
                name = path[len(SCRATCH_URL_PREFIX):].split("?")[0]
                return CONTROL_FONT_PATH if name == CONTROL_FONT_URL_NAME else os.path.join(SCRATCH_DIR, name)
            return testlib.served_font_path(path) or super().translate_path(path)
        except Exception as error:
            raise RuntimeError(f"translate_path failed: {error}") from error

    def end_headers(self):
        """Disable caching so every run loads the current fonts."""
        try:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()
        except Exception as error:
            raise RuntimeError(f"end_headers failed: {error}") from error

    def log_message(self, format, *args):
        """Silence request logging.

        Args:
            format: log format string.
            args: log arguments.
        """
        try:
            return None
        except Exception as error:
            raise RuntimeError(f"log_message failed: {error}") from error


def start_server():
    """Serve the project folder on a free local port in a daemon thread.

    Returns:
        (server, port).
    """
    try:
        handler = functools.partial(QuietHandler, directory=PROJECT_DIR)
        server = http.server.ThreadingHTTPServer((LOCAL_HOST, 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server, server.server_address[1]
    except Exception as error:
        raise RuntimeError(f"start_server failed: {error}") from error


def launch_chrome():
    """Start headless Chrome with a fresh profile and return (process, debugging port).

    Returns:
        (subprocess.Popen, int) of the Chrome this script started.
    """
    try:
        shutil.rmtree(PROFILE_DIR, ignore_errors=True)
        os.makedirs(PROFILE_DIR)
        arguments = [
            constants.CHROME_BINARY, "--headless=new", "--remote-debugging-port=0",
            f"--user-data-dir={PROFILE_DIR}", "--no-first-run", "--no-default-browser-check",
            f"--window-size={WINDOW_SIZE}", "about:blank",
        ]
        process = subprocess.Popen(arguments, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port_file = os.path.join(PROFILE_DIR, "DevToolsActivePort")
        deadline = time.time() + PORT_FILE_TIMEOUT_SECONDS
        while time.time() < deadline:
            if os.path.exists(port_file):
                with open(port_file, encoding="utf-8") as handle:
                    lines = handle.read().split("\n")
                if len(lines) >= 2 and lines[0].strip():
                    return process, int(lines[0]), lines[1].strip()
            time.sleep(0.2)
        process.terminate()
        raise RuntimeError("DevToolsActivePort never appeared")
    except Exception as error:
        raise RuntimeError(f"launch_chrome failed: {error}") from error


class CdpSession:
    """Minimal DevTools protocol client bound to one page target."""

    def __init__(self, websocket):
        """Store the websocket.

        Args:
            websocket: an open websockets connection to the browser endpoint.
        """
        try:
            self.websocket = websocket
            self.next_id = 0
            self.session_id = None
        except Exception as error:
            raise RuntimeError(f"CdpSession init failed: {error}") from error

    async def send(self, method, params=None, use_session=True):
        """Send one command and return its result.

        Args:
            method: protocol method name.
            params: parameters dict.
            use_session: address the attached page session when True.
        """
        try:
            self.next_id += 1
            message = {"id": self.next_id, "method": method, "params": params or {}}
            if use_session and self.session_id:
                message["sessionId"] = self.session_id
            await self.websocket.send(json.dumps(message))
            while True:
                reply = json.loads(await self.websocket.recv())
                if reply.get("id") == self.next_id:
                    if "error" in reply:
                        raise RuntimeError(f"{method}: {reply['error']}")
                    return reply.get("result", {})
        except Exception as error:
            raise RuntimeError(f"send({method}) failed: {error}") from error

    async def attach_new_page(self):
        """Create a blank page target and attach to it."""
        try:
            created = await self.send("Target.createTarget", {"url": "about:blank"}, use_session=False)
            attached = await self.send(
                "Target.attachToTarget", {"targetId": created["targetId"], "flatten": True}, use_session=False)
            self.session_id = attached["sessionId"]
            await self.send("Page.enable")
            await self.send("Runtime.enable")
        except Exception as error:
            raise RuntimeError(f"attach_new_page failed: {error}") from error

    async def evaluate(self, expression, wait=False):
        """Evaluate JavaScript in the page and return its value.

        Args:
            expression: JS source.
            wait: await a returned promise when True.
        """
        try:
            result = await self.send("Runtime.evaluate", {
                "expression": expression, "awaitPromise": wait, "returnByValue": True})
            if "exceptionDetails" in result:
                raise RuntimeError(json.dumps(result["exceptionDetails"])[:400])
            return result.get("result", {}).get("value")
        except Exception as error:
            raise RuntimeError(f"evaluate failed: {error}") from error

    async def insert_text(self, text):
        """Insert text at the caret like an IME commit.

        Args:
            text: text to insert.
        """
        try:
            await self.send("Input.insertText", {"text": text})
        except Exception as error:
            raise RuntimeError(f"insert_text failed: {error}") from error

    async def press_key(self, key, keycode, command):
        """Dispatch a key down and up pair that triggers an editing command.

        Args:
            key: DOM key name.
            keycode: windowsVirtualKeyCode.
            command: editing command executed on keyDown.
        """
        try:
            base = {"key": key, "code": key, "windowsVirtualKeyCode": keycode, "nativeVirtualKeyCode": keycode}
            await self.send("Input.dispatchKeyEvent", dict(base, type="rawKeyDown", commands=[command]))
            await self.send("Input.dispatchKeyEvent", dict(base, type="keyUp"))
        except Exception as error:
            raise RuntimeError(f"press_key failed: {error}") from error

    async def screenshot(self, clip=None, full_page=False):
        """Capture a PNG.

        Args:
            clip: optional {x, y, width, height} rectangle in page coordinates.
            full_page: capture beyond the viewport when True.
        """
        try:
            params = {"format": "png"}
            if clip:
                params["clip"] = dict(clip, scale=1)
                params["captureBeyondViewport"] = True
            result = await self.send("Page.captureScreenshot", params)
            return base64.b64decode(result["data"])
        except Exception as error:
            raise RuntimeError(f"screenshot failed: {error}") from error


def js_quote(text):
    """Return a JS string literal for text.

    Args:
        text: any string.
    """
    try:
        return json.dumps(text)
    except Exception as error:
        raise RuntimeError(f"js_quote failed: {error}") from error


async def type_text(session, row_id, kind, text):
    """Type text one character at a time with a two-frame wait after every character.

    Args:
        session: CdpSession.
        row_id: row id from createRow.
        kind: editor kind.
        text: characters to type.
    """
    try:
        for character in text:
            if kind == KIND_APPEND_DIV:
                await session.evaluate(f"window.typing.appendChar({js_quote(row_id)}, {js_quote(character)})", wait=True)
            else:
                await session.insert_text(character)
                await session.evaluate(JS_AWAIT_FRAMES, wait=True)
    except Exception as error:
        raise RuntimeError(f"type_text failed: {error}") from error


async def measure(session, row_id):
    """Return the row measurement dict from the page.

    Args:
        session: CdpSession.
        row_id: row id.
    """
    try:
        return await session.evaluate(f"window.typing.measureRow({js_quote(row_id)})")
    except Exception as error:
        raise RuntimeError(f"measure failed: {error}") from error


def display_cells(text):
    """Return the 0.6 em cells a rendering takes: its characters without the combining marks (a repetend's
    U+0305 overline is drawn over its digit, D55).

    Args:
        text: an oracle rendering.
    """
    try:
        return sum(1 for character in text if not unicodedata.combining(character))
    except Exception as error:
        raise RuntimeError(f"display_cells failed: {error}") from error


def to_cells(width):
    """Convert a pixel width to a whole number of 0.6 em cells (None stays None).

    Args:
        width: width in CSS pixels or None.
    """
    try:
        return None if width is None else round(width / CELL_PIXELS)
    except Exception as error:
        raise RuntimeError(f"to_cells failed: {error}") from error


def inset_rectangle(rectangle):
    """Shrink a rectangle by the border width so differing border colours are not compared.

    Args:
        rectangle: dict with x, y, width, height.
    """
    try:
        inset = BORDER_INSET_PIXELS
        return {
            "x": rectangle["x"] + inset, "y": rectangle["y"] + inset,
            "width": rectangle["width"] - 2 * inset, "height": rectangle["height"] - 2 * inset,
        }
    except Exception as error:
        raise RuntimeError(f"inset_rectangle failed: {error}") from error


async def check_state(session, row_id, kind, typed_text, expected_text):
    """Measure one editor state and compare it with the expected rendering.

    Args:
        session: CdpSession.
        row_id: row id.
        kind: editor kind.
        typed_text: the text the editor should hold.
        expected_text: the oracle rendering of typed_text.

    Returns:
        dict with measured/expected cells and pass flag.
    """
    try:
        await session.evaluate(f"window.typing.setReference({js_quote(row_id)}, {js_quote(typed_text)})")
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        await session.evaluate(f"window.typing.blurEditor({js_quote(row_id)})")
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        data = await measure(session, row_id)
        expected_cells = display_cells(expected_text)
        reference_cells = to_cells(data["referenceWidth"])
        outcome = {
            "text": data["text"], "expected_cells": expected_cells, "reference_cells": reference_cells,
            "reference_ok": reference_cells == expected_cells, "text_ok": data["text"] == typed_text,
        }
        if kind == KIND_TEXTAREA:
            editor_png = await session.screenshot(inset_rectangle(data["editorRect"]))
            reference_png = await session.screenshot(inset_rectangle(data["referenceRect"]))
            outcome["measured_cells"] = None
            outcome["pixels_match_reference"] = editor_png == reference_png
            outcome["passed"] = outcome["pixels_match_reference"] and outcome["reference_ok"] and outcome["text_ok"]
        else:
            measured_cells = to_cells(data["width"])
            outcome["measured_cells"] = measured_cells
            outcome["raw_width"] = round(data["width"], 2)
            outcome["passed"] = (
                measured_cells == expected_cells
                and abs(data["width"] / CELL_PIXELS - expected_cells) <= CELL_TOLERANCE
                and outcome["text_ok"]
            )
        return outcome
    except Exception as error:
        raise RuntimeError(f"check_state failed: {error}") from error


async def create_row(session, label, family, kind):
    """Create an editor row in the page and return its id.

    Args:
        session: CdpSession.
        label: caption.
        family: CSS family name.
        kind: editor kind.
    """
    try:
        return await session.evaluate(
            JS_CREATE_ROW.format(label=js_quote(label), family=js_quote(family), kind=js_quote(kind)))
    except Exception as error:
        raise RuntimeError(f"create_row failed: {error}") from error


async def run_typing_case(session, font_name, family, oracle, prefix, kind, case_text):
    """Type one case in one editor and check the final state.

    Args:
        session: CdpSession.
        font_name: font label for the report.
        family: CSS family name.
        oracle: Oracle for the font's boundary mode.
        prefix: "" or "=" (Strict).
        kind: editor kind.
        case_text: expression typed (without prefix).
    """
    try:
        typed_text = prefix + case_text
        expected_text = expected_rendering(oracle, typed_text)
        row_id = await create_row(session, f"{font_name} | {kind} | {typed_text}", family, kind)
        await session.evaluate(f"window.typing.focusEnd({js_quote(row_id)})")
        await type_text(session, row_id, kind, typed_text)
        outcome = await check_state(session, row_id, kind, typed_text, expected_text)
        outcome.update({"font": font_name, "editor": kind, "input": typed_text, "expected_text": expected_text})
        return outcome
    except Exception as error:
        raise RuntimeError(f"run_typing_case failed: {error}") from error


async def run_edit_backspace(session, font_name, family, oracle, prefix):
    """Edit case (a): type, Backspace removes the result, typing "=" brings it back.

    Args:
        session: CdpSession.
        font_name: font label.
        family: CSS family name.
        oracle: Oracle.
        prefix: "" or "=".
    """
    try:
        typed_text = prefix + FIRST_CASE
        row_id = await create_row(session, f"{font_name} | edit backspace | {typed_text}", family, KIND_CONTENTEDITABLE)
        await session.evaluate(f"window.typing.focusEnd({js_quote(row_id)})")
        await type_text(session, row_id, KIND_CONTENTEDITABLE, typed_text)
        first = await check_state(session, row_id, KIND_CONTENTEDITABLE, typed_text, expected_rendering(oracle, typed_text))
        await session.evaluate(f"window.typing.focusEnd({js_quote(row_id)})")
        await session.press_key(KEY_BACKSPACE, KEYCODE_BACKSPACE, COMMAND_BACKSPACE)
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        shorter = typed_text[:-1]
        removed = await check_state(session, row_id, KIND_CONTENTEDITABLE, shorter, expected_rendering(oracle, shorter))
        await session.evaluate(f"window.typing.focusEnd({js_quote(row_id)})")
        await type_text(session, row_id, KIND_CONTENTEDITABLE, "=")
        again = await check_state(session, row_id, KIND_CONTENTEDITABLE, typed_text, expected_rendering(oracle, typed_text))
        steps = {"typed": first, "after_backspace": removed, "after_equals_again": again}
        return {
            "font": font_name, "editor": KIND_EDIT_BACKSPACE, "input": typed_text, "steps": steps,
            "expected_cells": again["expected_cells"], "measured_cells": again["measured_cells"],
            "passed": all(step["passed"] for step in steps.values()),
        }
    except Exception as error:
        raise RuntimeError(f"run_edit_backspace failed: {error}") from error


async def run_edit_middle(session, font_name, family, oracle, prefix):
    """Edit case (b): after 129+871= computes, move the caret after 129 and insert "0".

    Args:
        session: CdpSession.
        font_name: font label.
        family: CSS family name.
        oracle: Oracle.
        prefix: "" or "=".
    """
    try:
        typed_text = prefix + FIRST_CASE
        row_id = await create_row(session, f"{font_name} | edit middle | {typed_text}", family, KIND_CONTENTEDITABLE)
        await session.evaluate(f"window.typing.focusEnd({js_quote(row_id)})")
        await type_text(session, row_id, KIND_CONTENTEDITABLE, typed_text)
        target_offset = len(prefix) + EDIT_OPERAND_END
        presses = 0
        while presses < MAX_ARROW_PRESSES:
            offset = await session.evaluate(f"window.typing.caretOffset({js_quote(row_id)})")
            if offset == target_offset:
                break
            await session.press_key(KEY_ARROW_LEFT, KEYCODE_ARROW_LEFT, COMMAND_LEFT)
            presses += 1
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        await session.insert_text("0")
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        edited_text = typed_text[:target_offset] + "0" + typed_text[target_offset:]
        outcome = await check_state(session, row_id, KIND_CONTENTEDITABLE, edited_text, expected_rendering(oracle, edited_text))
        outcome.update({"font": font_name, "editor": KIND_EDIT_MIDDLE, "input": edited_text, "arrow_presses": presses})
        return outcome
    except Exception as error:
        raise RuntimeError(f"run_edit_middle failed: {error}") from error


async def move_caret(session, row_id, target_offset):
    """Focus a contenteditable editor at its end and press ArrowLeft until the caret is at target_offset;
    return the number of presses.

    Args:
        session: CdpSession.
        row_id: row id.
        target_offset: caret offset (UTF-16 units from the start of the text).
    """
    try:
        await session.evaluate(f"window.typing.focusEnd({js_quote(row_id)})")
        presses = 0
        while presses < MAX_ARROW_PRESSES:
            offset = await session.evaluate(f"window.typing.caretOffset({js_quote(row_id)})")
            if offset == target_offset:
                break
            await session.press_key(KEY_ARROW_LEFT, KEYCODE_ARROW_LEFT, COMMAND_LEFT)
            presses += 1
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        return presses
    except Exception as error:
        raise RuntimeError(f"move_caret failed: {error}") from error


async def run_edit_limit(session, font_name, family, oracle, prefix):
    """Edit case (v3 item 2.8, qmark prototype only): `3x` + N sevens + `= end` shows the product; a seventh is
    inserted before '=' (B over N digits: `=?`, the text after it moves); Backspace brings the product back.

    Args:
        session: CdpSession.
        font_name: font label.
        family: CSS family name.
        oracle: Oracle.
        prefix: "" or "=".
    """
    try:
        typed_text = prefix + QMARK_EDIT_CASE
        row_id = await create_row(session, f"{font_name} | edit limit | {typed_text}", family, KIND_CONTENTEDITABLE)
        await session.evaluate(f"window.typing.focusEnd({js_quote(row_id)})")
        await type_text(session, row_id, KIND_CONTENTEDITABLE, typed_text)
        first = await check_state(session, row_id, KIND_CONTENTEDITABLE, typed_text, expected_rendering(oracle, typed_text))
        target_offset = typed_text.index(constants.CHAR_EQUAL, len(prefix))
        # check_state blurs the editor: focus it again before every edit.
        presses = await move_caret(session, row_id, target_offset)
        await session.insert_text("7")
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        longer = typed_text[:target_offset] + "7" + typed_text[target_offset:]
        over = await check_state(session, row_id, KIND_CONTENTEDITABLE, longer, expected_rendering(oracle, longer))
        presses += await move_caret(session, row_id, target_offset + 1)
        await session.press_key(KEY_BACKSPACE, KEYCODE_BACKSPACE, COMMAND_BACKSPACE)
        await session.evaluate(JS_AWAIT_FRAMES, wait=True)
        back = await check_state(session, row_id, KIND_CONTENTEDITABLE, typed_text, expected_rendering(oracle, typed_text))
        steps = {"within_limit": first, "over_limit_qmark": over, "back_within_limit": back}
        return {
            "font": font_name, "editor": KIND_EDIT_LIMIT, "input": typed_text, "steps": steps,
            "arrow_presses": presses, "expected_cells": over["expected_cells"], "measured_cells": over["measured_cells"],
            "passed": all(step["passed"] for step in steps.values()),
        }
    except Exception as error:
        raise RuntimeError(f"run_edit_limit failed: {error}") from error


async def run_font(session, base_url, font_name, family, boundary_mode, prefix, screenshot_name, with_edits):
    """Load the page, wait for the font, run all cases for one font and save the screenshot.

    Args:
        session: CdpSession.
        base_url: http://127.0.0.1:port.
        font_name: Regular, Strict or Control.
        family: CSS family name.
        boundary_mode: constants.BOUNDARY_LOOSE or BOUNDARY_STRICT.
        prefix: "" or "=".
        screenshot_name: file name under screens/.
        with_edits: also run the two edit cases.
    """
    try:
        await session.send("Page.navigate", {"url": f"{base_url}{PAGE_URL_PATH}?font={font_name}"})
        for _ in range(100):
            if await session.evaluate("typeof window.typing === 'object'"):
                break
            await asyncio.sleep(0.1)
        loaded = await session.evaluate(
            f"document.fonts.load({js_quote(FONT_SIZE_LOAD_SPEC.format(family=family))}, {js_quote(LOAD_PROBE_TEXT)})"
            ".then(function reportLoaded(faces) { return faces.length; })", wait=True)
        if not loaded:
            raise RuntimeError(f"font {family} did not load")
        oracle = testlib.build_oracle_pattern(testlib.default_widths(), boundary_mode)
        results = []
        for case_text in typing_cases():
            for kind in EDITOR_KINDS:
                # A line wider than the page scrolls inside a textarea, so its pixel check against the
                # reference cannot apply; such a (qmark-only, 161-digit) line is measured in the other editors.
                if kind == KIND_TEXTAREA and len(prefix + case_text) * CELL_PIXELS > PAGE_WIDTH:
                    continue
                results.append(await run_typing_case(session, font_name, family, oracle, prefix, kind, case_text))
        if with_edits:
            results.append(await run_edit_backspace(session, font_name, family, oracle, prefix))
            results.append(await run_edit_middle(session, font_name, family, oracle, prefix))
            if QMARK:
                results.append(await run_edit_limit(session, font_name, family, oracle, prefix))
        height = await session.evaluate(f"window.typing.setHeading({js_quote(f'GlyphCalc {font_name} - live typing (top = typed, green = full value)')})")
        png = await session.screenshot({"x": 0, "y": 0, "width": PAGE_WIDTH, "height": height}, full_page=True)
        os.makedirs(SCREENS_DIR, exist_ok=True)
        with open(os.path.join(SCREENS_DIR, screenshot_name), "wb") as handle:
            handle.write(png)
        return results
    except Exception as error:
        raise RuntimeError(f"run_font failed: {error}") from error


async def run_all(port, debug_path):
    """Drive Chrome through the three font runs.

    Args:
        port: Chrome debugging port.
        debug_path: browser websocket path.
    """
    try:
        base_url = f"http://{LOCAL_HOST}:{{port}}"
        async with websockets.connect(f"ws://{LOCAL_HOST}:{port}{debug_path}", max_size=None) as websocket:
            session = CdpSession(websocket)
            await session.attach_new_page()
            await session.send("Emulation.setDeviceMetricsOverride", {
                "width": PAGE_WIDTH, "height": 1000, "deviceScaleFactor": 1, "mobile": False})
            server_url = base_url.format(port=SERVER_PORT[0])
            runs = [
                (FONT_REGULAR, constants.BOUNDARY_LOOSE, "", "chrome-typing-Regular.png", True),
                (FONT_STRICT, constants.BOUNDARY_STRICT, STRICT_PREFIX, "chrome-typing-Strict.png", True),
                (FONT_CONTROL, constants.BOUNDARY_LOOSE, "", "chrome-typing-control.png", True),
            ]
            collected = {}
            for font_name, mode, prefix, screenshot, with_edits in runs:
                family = FAMILY_TEMPLATE.format(font=font_name)
                log(f"running {font_name} ...")
                collected[font_name] = await run_font(
                    session, server_url, font_name, family, mode, prefix, screenshot, with_edits)
            for font_name, mode, prefix, _, _ in runs[:2]:
                log(f"running demo page with {font_name} ...")
                collected[DEMO_PREFIX + font_name] = await run_demo(
                    session, server_url, font_name, mode, prefix, False)
            for font_name, mode, prefix, _, _ in runs:
                log(f"running demo page without its @media rule, {font_name} ...")
                collected[DEMO_STRIPPED_PREFIX + font_name] = await run_demo(
                    session, server_url, font_name, mode, prefix, True)
            return collected
    except Exception as error:
        raise RuntimeError(f"run_all failed: {error}") from error


async def demo_wait_frames(session):
    """Wait two animation frames in the demo page.

    Args:
        session: CdpSession.
    """
    try:
        await session.evaluate(JS_DEMO_FRAMES, wait=True)
    except Exception as error:
        raise RuntimeError(f"demo_wait_frames failed: {error}") from error


async def demo_type(session, text):
    """Type text into the focused demo textarea one character at a time (Input.insertText).

    Args:
        session: CdpSession.
        text: characters to type.
    """
    try:
        for character in text:
            await session.insert_text(character)
            await demo_wait_frames(session)
    except Exception as error:
        raise RuntimeError(f"demo_type failed: {error}") from error


async def demo_capture(session):
    """Blur the textarea, scroll it to the start and return (value, inset rectangle, PNG bytes).

    Args:
        session: CdpSession.
    """
    try:
        box = await session.evaluate(JS_DEMO_SETTLE)
        await demo_wait_frames(session)
        rectangle = inset_rectangle({"x": box["x"], "y": box["y"], "width": box["width"], "height": box["height"]})
        return box["value"], rectangle, await session.screenshot(rectangle)
    except Exception as error:
        raise RuntimeError(f"demo_capture failed: {error}") from error


async def demo_check_state(session, oracle, typed_text, crops, label):
    """Compare the typed demo textarea with a full reshape and with rlig off.

    Args:
        session: CdpSession.
        oracle: Oracle for the font's boundary mode.
        typed_text: text the textarea must hold.
        crops: list collecting (label, PNG bytes) for the composite screenshot.
        label: caption of this state.

    Returns:
        dict with the comparison flags and pass flag.
    """
    try:
        value, _, typed_png = await demo_capture(session)
        await session.evaluate(JS_DEMO_RESHAPE)
        _, _, reshaped_png = await demo_capture(session)
        await session.evaluate(f"{JS_DEMO_RLIG}(false)")
        _, _, plain_png = await demo_capture(session)
        await session.evaluate(f"{JS_DEMO_RLIG}(true)")
        await demo_wait_frames(session)
        expected_text = expected_rendering(oracle, typed_text)
        expects_result = expected_text != typed_text
        outcome = {
            "text": value, "text_ok": value == typed_text, "expected_text": expected_text,
            "expected_cells": display_cells(expected_text), "measured_cells": None,
            "typed_matches_full_reshape": typed_png == reshaped_png,
            "result_drawn": reshaped_png != plain_png,
        }
        outcome["passed"] = (outcome["text_ok"] and outcome["typed_matches_full_reshape"]
                             and outcome["result_drawn"] == expects_result)
        crops.append((f"{label}: {'PASS' if outcome['passed'] else 'FAIL'} (typed)", typed_png))
        return outcome
    except Exception as error:
        raise RuntimeError(f"demo_check_state failed: {error}") from error


async def demo_press_until_caret(session, target_offset):
    """Press ArrowLeft until the demo textarea caret is at target_offset; return the presses.

    Args:
        session: CdpSession.
        target_offset: wanted caret offset.
    """
    try:
        presses = 0
        while presses < MAX_ARROW_PRESSES and await session.evaluate(JS_DEMO_CARET) != target_offset:
            await session.press_key(KEY_ARROW_LEFT, KEYCODE_ARROW_LEFT, COMMAND_LEFT)
            presses += 1
        return presses
    except Exception as error:
        raise RuntimeError(f"demo_press_until_caret failed: {error}") from error


def save_demo_composite(crops, screenshot_name, title):
    """Stack the captured textarea images under their captions into one PNG.

    Args:
        crops: list of (caption, PNG bytes).
        screenshot_name: file name under screens/.
        title: heading line.
    """
    try:
        import io
        from PIL import Image, ImageDraw

        images = [(caption, Image.open(io.BytesIO(png)).convert("RGB")) for caption, png in crops]
        width = max(image.width for _, image in images)
        height = DEMO_LABEL_HEIGHT + sum(DEMO_LABEL_HEIGHT + image.height + DEMO_CROP_GAP for _, image in images)
        sheet = Image.new("RGB", (width, height), "white")
        draw = ImageDraw.Draw(sheet)
        draw.text((4, 2), title, fill="black")
        top = DEMO_LABEL_HEIGHT
        for caption, image in images:
            draw.text((4, top + 2), caption, fill="black")
            sheet.paste(image, (0, top + DEMO_LABEL_HEIGHT))
            top += DEMO_LABEL_HEIGHT + image.height + DEMO_CROP_GAP
        os.makedirs(SCREENS_DIR, exist_ok=True)
        sheet.save(os.path.join(SCREENS_DIR, screenshot_name))
    except Exception as error:
        raise RuntimeError(f"save_demo_composite failed: {error}") from error


async def run_demo(session, base_url, font_name, boundary_mode, prefix, strip_media):
    """Type every case into the real demo page with one font and check every state.

    Args:
        session: CdpSession.
        base_url: http://127.0.0.1:port.
        font_name: Regular, Strict or Control.
        boundary_mode: constants.BOUNDARY_LOOSE or BOUNDARY_STRICT.
        prefix: "" or "=".
        strip_media: delete the page's @media rules first (see the module docstring).
    """
    try:
        await session.send("Page.navigate", {"url": f"{base_url}{DEMO_URL_PATH}"})
        for _ in range(100):
            if await session.evaluate(JS_DEMO_READY):
                break
            await asyncio.sleep(0.1)
        else:
            raise RuntimeError("demo fonts never finished loading")
        radio_value = DEMO_FONT_VALUE.get(font_name, "")
        await session.evaluate(
            f"{JS_DEMO_SETUP}({js_quote(font_name)}, {js_quote(radio_value)}, "
            f"{js_quote(SCRATCH_URL_PREFIX + os.path.basename(CONTROL_FONT_PATH))}, "
            f"{js_quote(FAMILY_CONTROL_NAME)}, {js_quote(DEMO_FONT_SIZE)}, {'true' if strip_media else 'false'})",
            wait=True)
        oracle = testlib.build_oracle_pattern(testlib.default_widths(), boundary_mode)
        results = []
        crops = []
        report_name = (DEMO_STRIPPED_PREFIX if strip_media else DEMO_PREFIX) + font_name
        for case_text in typing_cases(include_qmark=False):
            typed_text = prefix + case_text
            await session.evaluate(JS_DEMO_CLEAR)
            await demo_type(session, typed_text)
            outcome = await demo_check_state(session, oracle, typed_text, crops, typed_text)
            outcome.update({"font": report_name, "editor": KIND_DEMO_TEXTAREA, "input": typed_text})
            results.append(outcome)
        typed_text = prefix + FIRST_CASE
        await session.evaluate(JS_DEMO_CLEAR)
        await demo_type(session, typed_text)
        steps = {"typed": await demo_check_state(session, oracle, typed_text, crops, "typed " + typed_text)}
        await session.evaluate(JS_DEMO_FOCUS_END)
        await session.press_key(KEY_BACKSPACE, KEYCODE_BACKSPACE, COMMAND_BACKSPACE)
        await demo_wait_frames(session)
        steps["after_backspace"] = await demo_check_state(session, oracle, typed_text[:-1], crops, "after Backspace")
        await session.evaluate(JS_DEMO_FOCUS_END)
        await demo_type(session, "=")
        steps["after_equals_again"] = await demo_check_state(session, oracle, typed_text, crops, "'=' typed again")
        results.append({"font": report_name, "editor": KIND_DEMO_BACKSPACE, "input": typed_text, "steps": steps,
                        "expected_cells": display_cells(expected_rendering(oracle, typed_text)), "measured_cells": None,
                        "passed": all(step["passed"] for step in steps.values())})
        await session.evaluate(JS_DEMO_CLEAR)
        await demo_type(session, typed_text)
        target_offset = len(prefix) + EDIT_OPERAND_END
        await session.evaluate(JS_DEMO_FOCUS_END)
        presses = await demo_press_until_caret(session, target_offset)
        await session.insert_text("0")
        await demo_wait_frames(session)
        edited_text = typed_text[:target_offset] + "0" + typed_text[target_offset:]
        outcome = await demo_check_state(session, oracle, edited_text, crops, "edit in the middle -> " + edited_text)
        outcome.update({"font": report_name, "editor": KIND_DEMO_MIDDLE, "input": edited_text,
                        "arrow_presses": presses})
        results.append(outcome)
        variant = "-no-media-rule" if strip_media else ""
        save_demo_composite(crops, f"chrome-typing-demo{variant}-{font_name}.png",
                            f"demo/index.html{' without its @media rule' if strip_media else ''}, {font_name}:"
                            " textarea typed with CDP Input.insertText")
        return results
    except Exception as error:
        raise RuntimeError(f"run_demo failed: {error}") from error


SERVER_PORT = [0]


def summarize(collected):
    """Print a table of every case and return (genuine_failures, control_failures).

    Args:
        collected: dict font name -> list of results.
    """
    try:
        genuine_failures = 0
        control_failures = 0
        for font_name, results in collected.items():
            for result in results:
                status = "PASS" if result["passed"] else "FAIL"
                log(f"{status} {font_name:8} {result['editor']:16} {result['input']!r:30} "
                    f"expected={result['expected_cells']} measured={result.get('measured_cells')}")
                if not result["passed"]:
                    if font_name.endswith(FONT_CONTROL):
                        control_failures += 1
                    else:
                        genuine_failures += 1
        return genuine_failures, control_failures
    except Exception as error:
        raise RuntimeError(f"summarize failed: {error}") from error


def main():
    """Run the whole test: server, Chrome, three font runs, report, exit code."""
    process = None
    server = None
    started = time.time()
    try:
        build_control_font()
        server, port = start_server()
        SERVER_PORT[0] = port
        process, debug_port, debug_path = launch_chrome()
        log(f"server :{port}, chrome pid {process.pid}, devtools :{debug_port}")
        collected = asyncio.run(run_all(debug_port, debug_path))
        genuine_failures, control_failures = summarize(collected)
        # Detection is required on the bare editors only (textarea, contenteditable, appended div).
        # The demo-page control is informational: the shipped demo's own CSS already forces a full
        # reshape, so whether its GLUE-less control fails depends on the page, not on the font.
        control_detected = any(not result["passed"] for result in collected[FONT_CONTROL])
        demo_control_results = collected[DEMO_STRIPPED_PREFIX + FONT_CONTROL]
        demo_control_failures = sum(1 for result in demo_control_results if not result["passed"])
        report = {
            "runtime_seconds": round(time.time() - started, 1),
            "genuine_failures": genuine_failures,
            "control_failures": control_failures,
            "control_detects_bug": control_detected,
            "control_first_case_failed": not collected[FONT_CONTROL][0]["passed"],
            "informational_demo_control": {
                "page": "demo/index.html with its @media rules deleted",
                "cases": len(demo_control_results),
                "failed": demo_control_failures,
                "detects_bug": demo_control_failures > 0,
            },
            "cases": [result for results in collected.values() for result in results],
        }
        with open(REPORT_PATH, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=2, ensure_ascii=False)
        log(f"genuine failures: {genuine_failures}; bare-editor control detects the bug: {control_detected}; "
            f"demo control (informational) failed {demo_control_failures}/{len(demo_control_results)}; "
            f"runtime {report['runtime_seconds']}s")
        return 1 if genuine_failures or not control_detected else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except Exception:
                process.kill()
        if server is not None:
            server.shutdown()
        shutil.rmtree(PROFILE_DIR, ignore_errors=True)
        if os.path.exists(CONTROL_FONT_PATH):
            os.remove(CONTROL_FONT_PATH)


if __name__ == "__main__":
    sys.exit(main())
