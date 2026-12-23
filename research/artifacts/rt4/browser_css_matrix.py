#!/usr/bin/env python3
"""What do CSS switches that touch features, spacing and orientation do to GlyphCalc? (RT4-B)

Renders one line with three expressions under ~25 CSS settings in Chrome (system /Applications
Chrome), Firefox and WebKit (Playwright's builds), records each span's width in units of one glyph
advance (the font is monospaced, 600/1000 em) and saves a screenshot per browser.

A width of TYPED + RESULTS cells means "computed" (results drawn), TYPED cells means "no result";
anything else needs the screenshot (letter-spacing and vertical text change the geometry on purpose).

Usage: python3 browser_css_matrix.py [--browsers chrome,firefox,webkit] [--port 18777]
Writes reports/css-matrix.json and screens/css-<browser>.png next to this script.
"""

import argparse
import functools
import http.server
import json
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import rt4lib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME_BINARY = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
PLAYWRIGHT_CACHE = os.path.expanduser("~/Library/Caches/ms-playwright")
FALLBACK_EXECUTABLES = {
    "firefox": os.path.join(PLAYWRIGHT_CACHE, "firefox-1497", "firefox", "Nightly.app", "Contents", "MacOS", "firefox"),
    "webkit": os.path.join(PLAYWRIGHT_CACHE, "webkit-2227", "pw_run.sh"),
}
DEFAULT_PORT = 18777
FONT_SIZE_PX = 20
ADVANCE_EM = 0.6
LINE = "129+871= 3-5= 512*512="
EXPECTED_RESULT_CELLS = len("1000") + len("-2") + len("262144")
PAGE_NAME = "css_matrix.html"
REPORT_PATH = os.path.join(HERE, "reports", "css-matrix.json")
SCREENS_DIR = os.path.join(HERE, "screens")
FONT_URL = "/glyphcalc/fonts/GlyphCalc-{style}.woff2"
BROWSER_CHROME = "chrome"
BROWSER_FIREFOX = "firefox"
BROWSER_WEBKIT = "webkit"
CSS_CASES = (
    ("baseline", ""),
    ("rlig off", "font-feature-settings: 'rlig' 0;"),
    ("ligatures none", "font-variant-ligatures: none;"),
    ("no-contextual", "font-variant-ligatures: no-contextual;"),
    ("optimizeSpeed", "text-rendering: optimizeSpeed;"),
    ("geometricPrecision", "text-rendering: geometricPrecision;"),
    ("letter-spacing 0.1em", "letter-spacing: 0.1em;"),
    ("letter-spacing 1px", "letter-spacing: 1px;"),
    ("letter-spacing -0.05em", "letter-spacing: -0.05em;"),
    ("word-spacing 1em", "word-spacing: 1em;"),
    ("font-kerning none", "font-kerning: none;"),
    ("ss01", "font-feature-settings: 'ss01';"),
    ("ss01 + letter-spacing", "font-feature-settings: 'ss01'; letter-spacing: 0.1em;"),
    ("ss01 + ligatures none", "font-feature-settings: 'ss01'; font-variant-ligatures: none;"),
    ("small-caps (synthetic)", "font-variant-caps: small-caps;"),
    ("all-small-caps", "font-variant-caps: all-small-caps;"),
    ("position super", "font-variant-position: super;"),
    ("tabular-nums", "font-variant-numeric: tabular-nums;"),
    ("full-width transform", "text-transform: full-width;"),
    ("synthetic bold", "font-weight: 700;"),
    ("synthetic italic", "font-style: italic;"),
    ("justify inter-character", "display: inline-block; width: 40em; text-align: justify; text-align-last: justify; "
                                "text-justify: inter-character;"),
    ("vertical upright", "writing-mode: vertical-rl; text-orientation: upright; display: inline-block;"),
    ("vertical mixed", "writing-mode: vertical-rl; display: inline-block;"),
    ("font-size 0.5px", "font-size: 0.5px;"),
)


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--browsers", default=f"{BROWSER_CHROME},{BROWSER_FIREFOX},{BROWSER_WEBKIT}")
        parser.add_argument("--port", type=int, default=DEFAULT_PORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def page_html():
    """Return the test page: one row per CSS case, each span with id case-<index>."""
    try:
        rows = []
        for index, (label, style) in enumerate(CSS_CASES):
            rows.append(f'<div class="row"><span class="label">{label}</span>'
                        f'<span id="case-{index}" class="gc" style="{style}">{LINE}</span></div>')
        return (
            "<!DOCTYPE html><html><head><meta charset='utf-8'><style>"
            f"@font-face {{ font-family: 'GlyphCalc'; src: url('{FONT_URL.format(style='Regular')}') format('woff2');"
            " font-display: block; }"
            f"body {{ font-size: {FONT_SIZE_PX}px; margin: 10px; }}"
            ".row { margin: 6px 0; white-space: nowrap; }"
            ".label { display: inline-block; width: 220px; font: 12px sans-serif; }"
            ".gc { font-family: 'GlyphCalc'; unicode-bidi: isolate; white-space: pre; word-break: keep-all; }"
            "</style></head><body>" + "".join(rows) + "</body></html>"
        )
    except Exception as error:
        raise RuntimeError(f"page_html failed: {error}") from error


def start_server(port):
    """Serve the repository root on localhost:port in a daemon thread; return the server.

    Args:
        port: TCP port.
    """
    try:
        handler = functools.partial(QuietHandler, directory=rt4lib.REPO)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", port), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
    except Exception as error:
        raise RuntimeError(f"start_server failed: {error}") from error


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Static handler without request logging."""

    def log_message(self, *args):
        """Discard the access log."""
        try:
            return None
        except Exception as error:
            raise RuntimeError(f"log_message failed: {error}") from error


def measure(browser_name, playwright, url):
    """Open the page in one browser; return a list of per-case measurements and save a screenshot.

    Args:
        browser_name: chrome, firefox or webkit.
        playwright: the sync Playwright object.
        url: page URL.
    """
    try:
        if browser_name == BROWSER_CHROME:
            browser = playwright.chromium.launch(executable_path=CHROME_BINARY, headless=True)
        elif browser_name in FALLBACK_EXECUTABLES and os.path.exists(FALLBACK_EXECUTABLES[browser_name]):
            browser = getattr(playwright, browser_name).launch(executable_path=FALLBACK_EXECUTABLES[browser_name],
                                                               headless=True)
        else:
            browser = getattr(playwright, browser_name).launch(headless=True)
        try:
            page = browser.new_page(viewport={"width": 1400, "height": 2200})
            page.goto(url)
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(500)
            version = browser.version
            results = []
            for index, (label, _style) in enumerate(CSS_CASES):
                box = page.evaluate(
                    "(id) => { const r = document.getElementById(id).getBoundingClientRect();"
                    " const s = getComputedStyle(document.getElementById(id));"
                    " return [r.width, r.height, parseFloat(s.fontSize)]; }", f"case-{index}")
                cells = box[0] / (ADVANCE_EM * box[2]) if box[2] else 0.0
                results.append({"case": label, "width_px": round(box[0], 2), "height_px": round(box[1], 2),
                                "cells": round(cells, 2), "typed_cells": len(LINE),
                                "computed_cells": len(LINE) + EXPECTED_RESULT_CELLS})
            os.makedirs(SCREENS_DIR, exist_ok=True)
            page.screenshot(path=os.path.join(SCREENS_DIR, f"css-{browser_name}.png"), full_page=True)
            return version, results
        finally:
            browser.close()
    except Exception as error:
        raise RuntimeError(f"measure({browser_name}) failed: {error}") from error


def main(argv=None):
    """Write the page, render it in each browser and print the cell counts.

    Args:
        argv: argument list.
    """
    try:
        from playwright.sync_api import sync_playwright

        arguments = parse_arguments(argv)
        with open(os.path.join(HERE, PAGE_NAME), "w", encoding="utf-8") as handle:
            handle.write(page_html())
        server = start_server(arguments.port)
        url = f"http://127.0.0.1:{arguments.port}/research/artifacts/rt4/{PAGE_NAME}"
        report = {}
        if os.path.exists(REPORT_PATH):
            with open(REPORT_PATH, encoding="utf-8") as handle:
                report = json.load(handle)
        try:
            with sync_playwright() as playwright:
                for browser_name in arguments.browsers.split(","):
                    version, results = measure(browser_name, playwright, url)
                    report[browser_name] = {"version": version, "results": results}
                    print(f"== {browser_name} {version}")
                    for item in results:
                        print(f"   {item['case']:26} cells={item['cells']:7.2f} (typed {item['typed_cells']}, "
                              f"computed {item['computed_cells']}) h={item['height_px']}")
        finally:
            server.shutdown()
        os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
        with open(REPORT_PATH, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
