#!/usr/bin/env python3
"""RT5-B browser leg: measure how many visible cells each test line shows in Chrome, Firefox and WebKit.

Every printable GlyphCalc glyph advances 0.6 em and every internal glyph 0, so a span's width in em / 0.6 is
the number of visible characters. A line whose width differs from the oracle's rendering of the WHOLE line
shows something else (a run split computed a tail, or a result went missing); the screenshot is kept so
the reader can confirm what is drawn.

Usage (needs Playwright; attack_b.py `browsers` writes the rows file and calls this):
    python browser_b.py ROWS.json OUT.json [--port 8791] [--browsers chromium,firefox,webkit]
"""

import argparse
import functools
import html
import http.server
import json
import os
import socketserver
import sys
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CELL_EM = 0.6
FONT_SIZE_PX = 40
PAGE_NAME = "rt5-page.html"
STYLE_VARIANTS = {
    "pre": "white-space: pre;",
    "pre-keepall": "white-space: pre; word-break: keep-all;",
    "normal": "white-space: normal;",
    "smallcaps": "white-space: pre; font-variant: small-caps;",
    "vertical": "white-space: pre; writing-mode: vertical-rl; text-orientation: upright;",
}
FONT_FILES = {"Regular": "glyphcalc/fonts/GlyphCalc-Regular.woff2", "Strict": "glyphcalc/fonts/GlyphCalc-Strict.woff2"}


def build_page(rows):
    """Return the HTML of the test page.

    Args:
        rows: list of dicts with id, style (font), variant, text.
    """
    try:
        faces = "".join(f"@font-face {{ font-family: 'GC-{name}'; src: url('/{path}') format('woff2'); }}\n"
                        for name, path in FONT_FILES.items())
        body = []
        for row in rows:
            css = STYLE_VARIANTS[row["variant"]]
            body.append(f"<div style='margin: 4px 0; width: 30000px'><span id='r{row['id']}' "
                        f"style=\"font-family: 'GC-{row['font']}'; font-size: {FONT_SIZE_PX}px; {css}\">"
                        f"{html.escape(row['text'])}</span></div>")
        return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{faces} body {{ margin: 8px; }}"
                f"</style></head><body>{''.join(body)}</body></html>")
    except Exception as error:
        raise RuntimeError(f"build_page failed: {error}") from error


def serve(port):
    """Start a quiet static server at the repository root on a background thread; return it.

    Args:
        port: TCP port.
    """
    try:
        class QuietHandler(http.server.SimpleHTTPRequestHandler):
            """Static handler without request logging."""

            def log_message(self, *_arguments):
                """Drop the access log line."""
                try:
                    return None
                except Exception as error:
                    raise RuntimeError(f"log_message failed: {error}") from error

        handler = functools.partial(QuietHandler, directory=REPO)
        socketserver.TCPServer.allow_reuse_address = True
        server = socketserver.TCPServer(("127.0.0.1", port), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
    except Exception as error:
        raise RuntimeError(f"serve({port}) failed: {error}") from error


def measure(browser_name, url, rows, shot_path):
    """Open the page in one browser and return {row id: visible cells (width or height in em / 0.6)}.

    Args:
        browser_name: chromium, firefox or webkit.
        url: page URL.
        rows: the rows (for the vertical variant, height is measured).
        shot_path: screenshot path.
    """
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as playwright:
            launcher = getattr(playwright, browser_name)
            options = {"executable_path": CHROME} if browser_name == "chromium" else {}
            browser = launcher.launch(**options)
            page = browser.new_page(viewport={"width": 1600, "height": 1200})
            page.goto(url, timeout=180000)
            page.evaluate("document.fonts.ready.then(() => true)")
            page.wait_for_timeout(500)
            sizes = page.evaluate("""(ids) => ids.map(([id, vertical]) => {
                const rect = document.getElementById('r' + id).getBoundingClientRect();
                return [id, vertical ? rect.height : rect.width]; })""",
                                  [[row["id"], row["variant"] == "vertical"] for row in rows])
            page.screenshot(path=shot_path, full_page=False)
            browser.close()
        return {row_id: round(size / FONT_SIZE_PX / CELL_EM, 2) for row_id, size in sizes}
    except Exception as error:
        raise RuntimeError(f"measure({browser_name}) failed: {error}") from error


def main(argv=None):
    """Write the page, serve it, measure it in each browser and write OUT.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser()
        parser.add_argument("rows")
        parser.add_argument("out")
        parser.add_argument("--port", type=int, default=8791)
        parser.add_argument("--browsers", default="chromium,firefox,webkit")
        parser.add_argument("--only-long", action="store_true", help="only the rows longer than 1,000 characters")
        arguments = parser.parse_args(argv)
        with open(arguments.rows, encoding="utf-8") as handle:
            rows = json.load(handle)
        if arguments.only_long:
            rows = [row for row in rows if len(row["text"]) > 1000]
        else:
            rows = [row for row in rows if len(row["text"]) <= 1000]
        page_path = os.path.join(REPO, PAGE_NAME)
        with open(page_path, "w", encoding="utf-8") as handle:
            handle.write(build_page(rows))
        server = serve(arguments.port)
        results = {}
        try:
            for browser_name in arguments.browsers.split(","):
                shot = os.path.join(os.path.dirname(os.path.abspath(arguments.out)), f"rt5-{browser_name}.png")
                try:
                    results[browser_name] = measure(browser_name, f"http://127.0.0.1:{arguments.port}/{PAGE_NAME}",
                                                    rows, shot)
                except RuntimeError as browser_error:
                    print(f"{browser_name}: {str(browser_error)[:300]}", file=sys.stderr)
        finally:
            server.shutdown()
            os.unlink(page_path)
        with open(arguments.out, "w", encoding="utf-8") as handle:
            json.dump(results, handle, indent=1)
        return 0
    except Exception as error:
        raise RuntimeError(f"browser_b main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
