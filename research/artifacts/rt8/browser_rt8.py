#!/usr/bin/env python3
"""RT8 browser leg: v3.1 K = 3 candidate fonts against the released v3.0 fonts in Chrome, Firefox and WebKit.

Method (RT6-B / RT7): every printable GlyphCalc glyph advances 0.6 em and internal glyphs 0, so the width of a
span in cells (width / (0.6 * font size)) is what the browser drew. For each line the script predicts, with
uharfbuzz (sum of x advances), the width when the run is shaped whole and when the run is split at an inserted
character (each piece shaped alone). A row MATCHES when the measured cells equal the whole-run prediction;
a split row that equals the split prediction instead is recorded as a run split.

Usage: <venv python with Playwright> research/artifacts/rt8/browser_rt8.py [--browsers chrome,firefox,webkit]
Results: research/artifacts/rt8/results/browser/<browser>.json and <browser>-<style>-<release>.png
"""

import argparse
import base64
import html
import json
import os
import sys

import rt8lib
from rt8lib import testlib

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
SHOTS = os.path.join(rt8lib.HERE, "results", "browser")
FONT_PX = 20
CELL_EM = 0.6
TOLERANCE = 0.06
NBSP, ZWSP, SHY, ZWJ, WJ, VS16 = "\u00a0", "\u200b", "\u00ad", "\u200d", "\u2060", "\ufe0f"
SPLITTERS = {"NBSP": NBSP, "ZWSP": ZWSP, "SHY": SHY, "ZWJ": ZWJ, "WJ": WJ, "VS16": VS16}
MAIN_BODIES = ["1000/37=", "5/007=", "5/0007=", "5/000=", "1/256=", "100/999=", "1/998=",
               "99999999999999999999/999=", "12345678901234567890/123=", "1/7= 1/77= 1/777=", "7/100=", "3/125=",
               "12/365=", "1000/373=", "1000/37=27r1"]
PACKED_BODY = " ".join(["1000/373="] * 10)
SPLIT_BODIES = ["1000/373=", "1000/37="]
STYLE_NAMES = ("Regular", "Strict")


def escape_text(text):
    """Return HTML-safe text with every non-ASCII character as a numeric reference.

    Args:
        text: raw line.
    """
    try:
        return "".join(html.escape(character) if ord(character) < 128 else f"&#x{ord(character):X};"
                       for character in text)
    except Exception as error:
        raise RuntimeError(f"escape_text failed: {error}") from error


def describe(text):
    """Return the line with invisible and non-ASCII characters written <U+XXXX>.

    Args:
        text: raw line.
    """
    try:
        return "".join(character if 32 <= ord(character) < 127 else f"<U+{ord(character):04X}>" for character in text)
    except Exception as error:
        raise RuntimeError(f"describe failed: {error}") from error


class Measurer:
    """Width predictions from uharfbuzz for one font."""

    def __init__(self, font):
        """Keep the rt8lib.Font and its upem.

        Args:
            font: rt8lib.Font.
        """
        try:
            self.font = font
            self.upem = font.shaper.face.upem
            self.cmap = font.shaper.font.face.table_tags and None
        except Exception as error:
            raise RuntimeError(f"Measurer failed: {error}") from error

    def cells(self, text, ss02):
        """Return the shaped width of a text in cells (0.6 em).

        Args:
            text: line.
            ss02: apply ss02.
        """
        try:
            if not text:
                return 0.0
            shaper = self.font.shaper
            buffer = shaper.uharfbuzz.Buffer()
            buffer.add_codepoints([ord(character) for character in text])
            buffer.guess_segment_properties()
            shaper.uharfbuzz.shape(shaper.font, buffer, {"ss02": True} if ss02 else {}, shapers=["ot"])
            return sum(position.x_advance for position in buffer.glyph_positions) / self.upem / CELL_EM
        except Exception as error:
            raise RuntimeError(f"cells failed: {error}") from error

    def split_cells(self, text, splitter, ss02):
        """Return the width when the run is split at every `splitter` (pieces shaped alone, splitter 0 or its width).

        Args:
            text: line.
            splitter: the inserted character.
            ss02: apply ss02.
        """
        try:
            pieces = text.split(splitter)
            glyph = self.font.shaper.font.get_nominal_glyph(ord(splitter))
            splitter_width = self.cells(splitter, False) if glyph else 0.0
            return sum(self.cells(piece, ss02) for piece in pieces) + (len(pieces) - 1) * splitter_width
        except Exception as error:
            raise RuntimeError(f"split_cells failed: {error}") from error


def build_rows():
    """Return the list of row dicts (release, style, text, ss02, kind, splitter, predictions).

    The prediction fields are filled by add_predictions.
    """
    try:
        rows = []
        for release in rt8lib.RELEASES:
            for style in STYLE_NAMES:
                prefix = rt8lib.style_prefix(style)
                for ss02 in (False, True):
                    for body in MAIN_BODIES:
                        text = " ".join(prefix + part for part in body.split(" ")) if " " in body else prefix + body
                        rows.append({"release": release, "style": style, "text": text, "ss02": ss02, "kind": "main",
                                     "splitter": None})
                    packed = " ".join([prefix + "1000/373="] * 10)
                    rows.append({"release": release, "style": style, "text": packed, "ss02": ss02, "kind": "packed",
                                 "splitter": None})
                for body in SPLIT_BODIES:
                    base = prefix + body
                    for name, character in SPLITTERS.items():
                        for position in range(1, len(base) + 1):
                            rows.append({"release": release, "style": style,
                                         "text": base[:position] + character + base[position:], "ss02": False,
                                         "kind": "split", "splitter": name, "body": body, "position": position})
        return rows
    except Exception as error:
        raise RuntimeError(f"build_rows failed: {error}") from error


def add_predictions(rows, fonts):
    """Fill whole, split and the uharfbuzz drawing of every row.

    Args:
        rows: row dicts.
        fonts: {(release, style): Measurer}.
    """
    try:
        for index, row in enumerate(rows):
            row["id"] = index
            measurer = fonts[(row["release"], row["style"])]
            row["whole"] = measurer.cells(row["text"], row["ss02"])
            if row["splitter"]:
                row["split"] = measurer.split_cells(row["text"], SPLITTERS[row["splitter"]], row["ss02"])
            else:
                row["split"] = row["whole"]
            seen, aborted = measurer.font.shape(row["text"], {"ss02": True} if row["ss02"] else None,
                                                mark_results=False)
            row["seen"] = describe(seen)
            row["aborted"] = aborted
            row["typed"] = sum(1 for character in row["text"] if not testlib.is_default_ignorable(character))
    except Exception as error:
        raise RuntimeError(f"add_predictions failed: {error}") from error


def font_face_css():
    """Return the @font-face and class CSS of the four fonts as data URLs."""
    try:
        css = []
        for release in rt8lib.RELEASES:
            for style in STYLE_NAMES:
                with open(rt8lib.font_paths(release, style)["woff2"], "rb") as handle:
                    data = base64.b64encode(handle.read()).decode()
                family = f"GC{release}{style}"
                css.append(f'@font-face {{ font-family: "{family}"; src: url(data:font/woff2;base64,{data}) '
                           'format("woff2"); font-display: block; }')
                css.append(f".{family} {{ font-family: \"{family}\"; }}")
        css.append(f"span.row {{ font-size: {FONT_PX}px; white-space: pre; unicode-bidi: isolate; }}")
        css.append(".ss02 { font-feature-settings: \"ss02\" 1; } div.line { height: 28px; }")
        return "\n".join(css)
    except Exception as error:
        raise RuntimeError(f"font_face_css failed: {error}") from error


def build_page(rows):
    """Return the measuring page.

    Args:
        rows: row dicts.
    """
    try:
        lines = []
        for row in rows:
            family = f"GC{row['release']}{row['style']}"
            classes = f"row {family}" + (" ss02" if row["ss02"] else "")
            lines.append(f'<div class="line"><span class="{classes}" id="r{row["id"]}">{escape_text(row["text"])}'
                         "</span></div>")
        return ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>' + font_face_css() + "</style></head><body>"
                + "\n".join(lines) + "</body></html>")
    except Exception as error:
        raise RuntimeError(f"build_page failed: {error}") from error


def shot_page(rows):
    """Return a screenshot page with the main lines of both releases, one block per (style, release).

    Args:
        rows: row dicts.
    """
    try:
        blocks = {}
        for row in rows:
            if row["kind"] in ("main", "packed") and not row["ss02"] or (row["kind"] == "main" and row["ss02"]
                                                                          and row["text"].replace("=", "") in
                                                                          ("1000/373", "1000/37")):
                blocks.setdefault((row["style"], row["release"]), []).append(row)
        parts = []
        for (style, release), items in blocks.items():
            family = f"GC{release}{style}"
            body = []
            for row in items:
                classes = f"{family}" + (" ss02" if row["ss02"] else "")
                label = ("ss02 " if row["ss02"] else "") + escape_text(describe(row["text"]))[:40]
                body.append(f'<tr><td style="font:11px sans-serif;width:230px">{label}</td>'
                            f'<td><span class="{classes}" style="font-size:26px;white-space:pre">'
                            f"{escape_text(row['text'])}</span></td></tr>")
            parts.append(f'<div id="b-{style}-{release}" style="display:inline-block;vertical-align:top;margin:8px;'
                         f'border:1px solid #888"><div style="font:bold 14px sans-serif">{style} / {release}</div>'
                         f'<table>{"".join(body)}</table></div>')
        return ('<!DOCTYPE html><html><head><meta charset="utf-8"><style>' + font_face_css() + "</style></head><body>"
                + "".join(parts) + "</body></html>")
    except Exception as error:
        raise RuntimeError(f"shot_page failed: {error}") from error


def measure(browser_name, rows, playwright):
    """Open the page in one browser, return ({id: cells}, version, screenshot paths).

    Args:
        browser_name: chrome, firefox or webkit.
        rows: row dicts.
        playwright: the sync Playwright object.
    """
    try:
        if browser_name == "chrome":
            browser = playwright.chromium.launch(executable_path=CHROME, args=["--disable-gpu"])
        else:
            browser = getattr(playwright, browser_name).launch()
        try:
            version = browser.version
            page = browser.new_page(viewport={"width": 1500, "height": 900})
            page.set_content(build_page(rows), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(500)
            widths = page.evaluate(
                "ids => ids.map(id => document.getElementById('r' + id).getBoundingClientRect().width)",
                [row["id"] for row in rows])
            cells = {row["id"]: width / (FONT_PX * CELL_EM) for row, width in zip(rows, widths)}
            shots = []
            page.set_content(shot_page(rows), wait_until="load")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(500)
            for style in STYLE_NAMES:
                for release in rt8lib.RELEASES:
                    path = os.path.join(SHOTS, f"{browser_name}-{style}-{release}.png")
                    page.locator(f"#b-{style}-{release}").screenshot(path=path)
                    shots.append(path)
            return cells, version, shots
        finally:
            browser.close()
    except Exception as error:
        raise RuntimeError(f"measure({browser_name}) failed: {error}") from error


def verdict(row, cells):
    """Return 'match', 'split' or 'unexplained' for one measured row.

    Args:
        row: row dict.
        cells: measured cells.
    """
    try:
        if abs(cells - row["whole"]) <= TOLERANCE:
            return "match"
        if row["splitter"] and abs(cells - row["split"]) <= TOLERANCE:
            return "split"
        return "unexplained"
    except Exception as error:
        raise RuntimeError(f"verdict failed: {error}") from error


def main(argv=None):
    """Build the rows, measure in each browser, write the JSON reports and print the tallies.

    Args:
        argv: argument list.
    """
    try:
        from playwright.sync_api import sync_playwright

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--browsers", default="chrome,firefox,webkit")
        arguments = parser.parse_args(argv)
        os.makedirs(SHOTS, exist_ok=True)
        fonts = {(release, style): Measurer(rt8lib.Font(release, style))
                 for release in rt8lib.RELEASES for style in STYLE_NAMES}
        rows = build_rows()
        add_predictions(rows, fonts)
        print(f"{len(rows)} rows")
        for browser_name in arguments.browsers.split(","):
            with sync_playwright() as playwright:
                cells, version, shots = measure(browser_name, rows, playwright)
            tally, records = {}, []
            for row in rows:
                outcome = verdict(row, cells[row["id"]])
                key = f"{row['release']}/{row['style']}/{row['kind']}{'+ss02' if row['ss02'] else ''}"
                tally.setdefault(key, {"rows": 0, "match": 0, "split": 0, "unexplained": 0})
                tally[key]["rows"] += 1
                tally[key][outcome] += 1
                if outcome != "match":
                    records.append({"release": row["release"], "style": row["style"], "kind": row["kind"],
                                    "text": describe(row["text"]), "ss02": row["ss02"], "splitter": row["splitter"],
                                    "body": row.get("body"), "position": row.get("position"), "verdict": outcome,
                                    "measured_cells": round(cells[row["id"]], 2), "whole_cells": round(row["whole"], 2),
                                    "split_cells": round(row["split"], 2), "typed_cells": row["typed"],
                                    "uharfbuzz_draws": row["seen"]})
            report = {"browser": browser_name, "version": version, "rows": len(rows), "tally": tally,
                      "records": records, "screenshots": shots}
            with open(os.path.join(SHOTS, f"{browser_name}.json"), "w", encoding="utf-8") as handle:
                json.dump(report, handle, ensure_ascii=False, indent=1)
            print(f"[{browser_name} {version}]")
            for key, counts in sorted(tally.items()):
                print("  ", key, counts)
        return 0
    except Exception as error:
        print(f"browser_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
