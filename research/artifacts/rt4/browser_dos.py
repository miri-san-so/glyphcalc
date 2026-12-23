#!/usr/bin/env python3
"""Layout time of very long GlyphCalc lines in Chrome and Firefox (RT4-B, denial of service).

For each unit and length, the page puts `unit * n` (cut to the length) into a nowrap div in
GlyphCalc, forces layout (offsetWidth) and records the time; then appends one character to a
textarea holding the same text and records the time of the next layout (one keystroke).
Each measurement is repeated REPEATS times; the median is reported (the machine is shared: noisy).

Usage: python3 browser_dos.py [--browsers chrome,firefox] [--lengths 10000,100000] [--port 18778]
Writes reports/dos-layout.json next to this script.
"""

import argparse
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import browser_css_matrix  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
REPORT_PATH = os.path.join(HERE, "reports", "dos-layout.json")
PAGE_NAME = "dos.html"
DEFAULT_PORT = 18778
REPEATS = 3
CELL_EM = 0.6
FONT_PX = 16
UNITS = (
    ("plain text", "abcdefghij "),
    ("1+1=", "1+1= "),
    ("169+169 digits", "9" * 169 + "+" + "9" * 169 + "= "),
    ("9x11 digits (ops peak)", "9\u00d799999999999= "),
    ("20x20 grid", "9" * 20 + "\u00d7" + "9" * 20 + "= "),
    ("17/5=", "17/5= "),
)
PAGE = """<!DOCTYPE html><html><head><meta charset='utf-8'><style>
@font-face { font-family: 'GlyphCalc'; src: url('/glyphcalc/fonts/GlyphCalc-Regular.woff2') format('woff2'); font-display: block; }
.gc { font-family: 'GlyphCalc'; font-size: 16px; white-space: pre; word-break: keep-all; unicode-bidi: isolate; }
textarea.gc { width: 600px; height: 40px; }
</style></head><body><span id='line' class='gc' style='display: inline-block'></span><br><textarea id='area' class='gc' wrap='off'></textarea>
<script>
window.measureLine = (text) => { const el = document.getElementById('line'); el.textContent = '';
  el.offsetWidth; const t0 = performance.now(); el.textContent = text; const width = el.offsetWidth;
  const t1 = performance.now(); el.textContent = ''; el.offsetWidth; return [t1 - t0, width]; };
window.measureKeystroke = (text) => { const area = document.getElementById('area'); area.value = text;
  area.scrollWidth; const t0 = performance.now(); area.value = text + '1'; const width = area.scrollWidth;
  const t1 = performance.now(); area.value = ''; area.scrollWidth; return [t1 - t0, width]; };
</script></body></html>"""


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--browsers", default="chrome,firefox")
        parser.add_argument("--lengths", default="10000,100000")
        parser.add_argument("--port", type=int, default=DEFAULT_PORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def expected_results(text, unit):
    """Return the oracle's (end, result) pairs for a periodic line, evaluated per unit (the oracle
    recurses once per chained expression, so it cannot take 100k characters at once).

    Args:
        text: the line (``unit`` repeated, cut to length).
        unit: the repeated unit.
    """
    try:
        import rt4lib

        oracle = rt4lib.Judge(rt4lib.STYLE_REGULAR).oracle
        unit_results = oracle.expressions(unit)
        pairs = []
        for start in range(0, len(text), len(unit)):
            for end, result in unit_results:
                if start + end <= len(text):
                    pairs.append((start + end, result))
        return pairs
    except Exception as error:
        raise RuntimeError(f"expected_results failed: {error}") from error


def launch(playwright, browser_name):
    """Launch one headless browser the way browser_css_matrix does.

    Args:
        playwright: sync Playwright object.
        browser_name: chrome or firefox.
    """
    try:
        if browser_name == browser_css_matrix.BROWSER_CHROME:
            return playwright.chromium.launch(executable_path=browser_css_matrix.CHROME_BINARY, headless=True)
        executable = browser_css_matrix.FALLBACK_EXECUTABLES.get(browser_name)
        if executable and os.path.exists(executable):
            return getattr(playwright, browser_name).launch(executable_path=executable, headless=True)
        return getattr(playwright, browser_name).launch(headless=True)
    except Exception as error:
        raise RuntimeError(f"launch({browser_name}) failed: {error}") from error


def measure_browser(playwright, browser_name, url, lengths):
    """Return a list of measurement dicts for one browser.

    Args:
        playwright: sync Playwright object.
        browser_name: chrome or firefox.
        url: page URL.
        lengths: list of line lengths (characters).
    """
    try:
        browser = launch(playwright, browser_name)
        results = []
        try:
            page = browser.new_page()
            page.set_default_timeout(600000)
            page.goto(url)
            page.evaluate("document.fonts.load('16px GlyphCalc')")
            page.wait_for_timeout(300)
            for label, unit in UNITS:
                for length in lengths:
                    # Whole units only: a cut unit at the end (e.g. "17/5" after "= ") is a written
                    # answer that guards the '=' before it, and the guard cascades through the whole chain.
                    text = unit * max(1, length // len(unit))
                    layout_times, key_times, width = [], [], 0
                    for _ in range(REPEATS):
                        elapsed, width = page.evaluate("(t) => window.measureLine(t)", text)
                        layout_times.append(elapsed)
                        elapsed_key, _ = page.evaluate("(t) => window.measureKeystroke(t)", text)
                        key_times.append(elapsed_key)
                    typed_cells = len(text)
                    computed_cells = typed_cells + sum(len(result) for _end, result in expected_results(text, unit))
                    entry = {"typed_cells": typed_cells, "computed_cells": computed_cells,
                             "cells": round(width / (CELL_EM * FONT_PX), 1), "browser": browser_name, "version": browser.version, "unit": label, "length": length,
                             "layout_ms_median": round(statistics.median(layout_times), 1),
                             "keystroke_ms_median": round(statistics.median(key_times), 1),
                             "layout_ms_all": [round(value, 1) for value in layout_times],
                             "width_px": width}
                    results.append(entry)
                    print(f"{browser_name:8} {label:24} {length:7} chars: layout {entry['layout_ms_median']:9.1f} ms, "
                          f"keystroke {entry['keystroke_ms_median']:9.1f} ms, cells {entry['cells']} "
                          f"(typed {typed_cells}, computed {computed_cells})", flush=True)
        finally:
            browser.close()
        return results
    except Exception as error:
        raise RuntimeError(f"measure_browser({browser_name}) failed: {error}") from error


def main(argv=None):
    """Entry point.

    Args:
        argv: argument list.
    """
    try:
        from playwright.sync_api import sync_playwright

        arguments = parse_arguments(argv)
        with open(os.path.join(HERE, PAGE_NAME), "w", encoding="utf-8") as handle:
            handle.write(PAGE)
        server = browser_css_matrix.start_server(arguments.port)
        url = f"http://127.0.0.1:{arguments.port}/research/artifacts/rt4/{PAGE_NAME}"
        lengths = [int(value) for value in arguments.lengths.split(",")]
        report = []
        try:
            with sync_playwright() as playwright:
                for browser_name in arguments.browsers.split(","):
                    report.extend(measure_browser(playwright, browser_name, url, lengths))
        finally:
            server.shutdown()
        with open(REPORT_PATH, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1)
        return 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
