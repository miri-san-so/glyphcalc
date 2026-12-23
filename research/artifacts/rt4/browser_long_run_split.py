#!/usr/bin/env python3
"""Firefox shapes a long run in pieces of 32,760 characters, cut mid-number (RT4-B finding).

gfxFont splits any text run longer than MAX_SHAPING_LENGTH (32,760) and only backs off to a
cluster start, not to a space, so the cut can fall inside an operand. In Regular the piece after
the cut starts a new expression at the start of a run (a valid loose boundary) and computes the
tail of the operand: `...1234|56+1=` shows `123456+1=57`.

The page puts `filler + " " + expression` in a nowrap, horizontally scrolled box, with the filler
sized so the cut falls at a chosen offset inside the expression, measures the visible result cells
(the font is monospaced) and screenshots the end of the line.

Usage: python3 browser_long_run_split.py [--browsers firefox,chrome] [--port 18781]
Writes reports/long-run-split.json and screens/split-<browser>-<case>.png next to this script.
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import browser_css_matrix  # noqa: E402
import browser_dos  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT_PATH = os.path.join(HERE, "reports", "long-run-split.json")
SCREENS_DIR = os.path.join(HERE, "screens")
PAGE_NAME = "split.html"
DEFAULT_PORT = 18781
FIREFOX_PIECE = 32760
CELL_PX = 9.6
FILLER_CHAR = "a"
# (label, expression, number of expression characters that stay BEFORE the cut, style)
CASES = (
    ("sum cut in A", "123456+1=", 4, "Regular"),
    ("difference cut in A", "1000-1=", 1, "Regular"),
    ("product cut in A", "1234\u00d75=", 2, "Regular"),
    ("quotient cut in A", "100/7=", 1, "Regular"),
    ("sum cut in A, Strict", "123456+1=", 4, "Strict"),
    ("sum cut in B", "1+123456=", 4, "Regular"),
    ("control: no cut", "123456+1=", 9, "Regular"),
)
PAGE = """<!DOCTYPE html><html><head><meta charset='utf-8'><style>
@font-face { font-family: 'GlyphCalc'; src: url('/glyphcalc/fonts/GlyphCalc-Regular.woff2') format('woff2'); font-display: block; }
@font-face { font-family: 'GlyphCalcStrict'; src: url('/glyphcalc/fonts/GlyphCalc-Strict.woff2') format('woff2'); font-display: block; }
#box { width: 400px; overflow-x: scroll; white-space: pre; }
.gc { font-size: 16px; white-space: pre; word-break: keep-all; unicode-bidi: isolate; }
</style></head><body><div id='box'><span id='line' class='gc'></span></div></body></html>"""
SET_LINE = """([text, family]) => { const el = document.getElementById('line'); el.style.fontFamily = family;
  el.textContent = text; const box = document.getElementById('box'); box.scrollLeft = box.scrollWidth;
  return el.getBoundingClientRect().width; }"""


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--browsers", default="firefox,chrome")
        parser.add_argument("--port", type=int, default=DEFAULT_PORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_line(expression, kept):
    """Return the line whose 32,760-character cut falls after ``kept`` characters of ``expression``.

    Args:
        expression: the expression text.
        kept: characters of the expression before the cut.
    """
    try:
        filler_length = FIREFOX_PIECE - kept - 1
        return FILLER_CHAR * filler_length + " " + expression
    except Exception as error:
        raise RuntimeError(f"build_line failed: {error}") from error


def main(argv=None):
    """Render every case in every browser and report the visible result cells.

    Args:
        argv: argument list.
    """
    try:
        from playwright.sync_api import sync_playwright
        import rt4lib

        arguments = parse_arguments(argv)
        with open(os.path.join(HERE, PAGE_NAME), "w", encoding="utf-8") as handle:
            handle.write(PAGE)
        server = browser_css_matrix.start_server(arguments.port)
        url = f"http://127.0.0.1:{arguments.port}/research/artifacts/rt4/{PAGE_NAME}"
        report = []
        os.makedirs(SCREENS_DIR, exist_ok=True)
        try:
            with sync_playwright() as playwright:
                for browser_name in arguments.browsers.split(","):
                    browser = browser_dos.launch(playwright, browser_name)
                    try:
                        page = browser.new_page(viewport={"width": 500, "height": 120})
                        page.goto(url)
                        page.evaluate("Promise.all([document.fonts.load('16px GlyphCalc'),"
                                      " document.fonts.load('16px GlyphCalcStrict')])")
                        page.wait_for_timeout(300)
                        for label, expression, kept, style in CASES:
                            text = build_line(expression, kept)
                            family = "GlyphCalc" if style == rt4lib.STYLE_REGULAR else "GlyphCalcStrict"
                            width = page.evaluate(SET_LINE, [text, family])
                            page.wait_for_timeout(100)
                            result_cells = round(width / CELL_PX) - len(text)
                            expected = rt4lib.Judge(style).expected(" " + expression)[len(expression) + 1:]
                            shot = os.path.join(SCREENS_DIR, f"split-{browser_name}-{label.replace(' ', '_').replace(',', '').replace(':', '')}.png")
                            page.locator("#box").screenshot(path=shot)
                            entry = {"browser": browser_name, "version": browser.version, "case": label,
                                     "expression": expression, "cut_after": expression[:kept],
                                     "line_length": len(text), "result_cells": result_cells,
                                     "expected_result": expected, "screenshot": os.path.basename(shot)}
                            report.append(entry)
                            print(f"{browser_name:8} {label:24} cut {expression[:kept]!r}|{expression[kept:]!r}: "
                                  f"result cells {result_cells} (correct {expected!r})", flush=True)
                    finally:
                        browser.close()
        finally:
            server.shutdown()
        with open(REPORT_PATH, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1, ensure_ascii=False)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
