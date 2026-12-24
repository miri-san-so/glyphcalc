#!/usr/bin/env python3
"""RT8: WebKit lays out a line from per-word widths; where the font's right guard depends on the next word (a valid
expression, then a space, then a word that is not one), the drawn line and the laid-out width disagree. This shapes
a few such lines in Chrome, Firefox and WebKit with the K = 3 and v3.0 fonts, prints the width in cells next to the
uharfbuzz prediction and the per-word sum, and saves a screenshot.

Usage: python3 research/artifacts/rt8/webkit_gap_rt8.py
"""

import os
import sys

from playwright.sync_api import sync_playwright

import browser_rt8
import rt8lib

LINES = {"k3": ["1/77= 1/7777=", "1/7= 1/7777= end", "2+2= 1/7777=", "12/345= 6", "2+2= 5", "1/77= 1/777="],
         "v30": ["1/7= 1/77= 1/777=", "1/77= 1/777=", "2+2= 1/777=", "2+2= 5"]}


def cells_of(font, text):
    """Return (whole-run cells, per-word-sum cells) predicted with uharfbuzz.

    Args:
        font: rt8lib.Font.
        text: line.
    """
    try:
        def advance(piece):
            """Return the advance of one piece in cells.

            Args:
                piece: text.
            """
            try:
                buffer_names, _clusters, _ok = font.shaper.shape_full(piece)
                return sum(1 for name in buffer_names if font.display_map.get(name, "") != "")
            except Exception as error:
                raise RuntimeError(f"advance failed: {error}") from error
        whole = advance(text)
        words = text.split(" ")
        return whole, sum(advance(word) for word in words) + len(words) - 1
    except Exception as error:
        raise RuntimeError(f"cells_of failed: {error}") from error


def main():
    """Measure and screenshot."""
    try:
        rows = []
        for release, lines in LINES.items():
            font = rt8lib.Font(release, "Regular")
            for text in lines:
                whole, per_word = cells_of(font, text)
                rows.append({"release": release, "text": text, "whole": whole, "per_word": per_word,
                             "id": len(rows)})
        body = "".join(f'<div style="height:34px"><span id="r{row["id"]}" class="GC{row["release"]}Regular" '
                       f'style="font-size:20px;white-space:pre">{browser_rt8.escape_text(row["text"])}</span>'
                       f' <span style="font:11px sans-serif">{row["release"]}</span></div>' for row in rows)
        page_html = ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>' + browser_rt8.font_face_css()
                     + "</style></head><body>" + body + "</body></html>")
        with sync_playwright() as playwright:
            for name in (sys.argv[1:] or ["chromium", "firefox", "webkit"]):
                if name == "chromium":
                    browser = playwright.chromium.launch(executable_path=browser_rt8.CHROME)
                else:
                    browser = getattr(playwright, name).launch()
                try:
                    page = browser.new_page(viewport={"width": 900, "height": 420})
                    page.set_content(page_html, wait_until="load")
                    page.evaluate("document.fonts.ready")
                    page.wait_for_timeout(500)
                    for row in rows:
                        width = page.evaluate(f"document.getElementById('r{row['id']}').getBoundingClientRect().width")
                        print(name, row["release"], repr(row["text"]), "measured", round(width / 12, 2),
                              "whole", row["whole"], "per-word", row["per_word"])
                    page.screenshot(path=os.path.join(rt8lib.RESULTS, "browser", f"wordgap-{name}.png"))
                finally:
                    browser.close()
        return 0
    except Exception as error:
        print(f"webkit_gap_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
