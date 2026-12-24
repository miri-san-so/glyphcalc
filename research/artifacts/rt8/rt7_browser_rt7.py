#!/usr/bin/env python3
"""RT7 browser leg: what Chrome, Firefox and WebKit (Playwright 1.57) draw for keycap, emoji, invisible-character,
run-split and right-to-left lines with the v3.0 RC fonts, next to v2.1.

The `=?` mark is one cell (stacked:D), so a width measurement cannot see it, and pixel comparisons between fonts
are noisy in Firefox. Every line is therefore drawn in four fonts and measured in cells (width / 0.6 em):
  rc     the RC font as shipped;
  plain  the RC font without its GSUB table (nothing computes, nothing is marked);
  wide   the RC font with the advance of its 13 `=?` glyphs doubled (hmtx only: GSUB, cmap and glyph order are the
         shipped ones), so each drawn `=?` adds one cell;
  v21    the v2.1 font.
  result cells = rc - plain; `=?` marks = wide - rc; v2.1 result cells = v21 - plain.
A line is FLAGGED when the browser's result cells or marks differ from the uharfbuzz single-run rendering of the
whole line (a run split, a font fallback or a bidi split changed what the font saw). The rc span of every flagged
line is kept as a PNG in results/browser/ to be read by eye.

Usage: <python with playwright> research/artifacts/rt7/browser_rt7.py [--browsers chromium,firefox,webkit]
"""

import argparse
import functools
import html
import http.server
import json
import os
import shutil
import socketserver
import sys
import threading

import rt7lib
import ct_rt7
from rt7lib import constants, testlib

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
WORK = os.path.join(rt7lib.HERE, "work")
SHOTS = os.path.join(rt7lib.RESULTS, "browser")
PAGE_NAME = "rt7-page.html"
FONT_SIZE_PX = 24
CELL_EM = 0.6
NBSP, ZWSP, SHY, ZWJ, ZWNJ, WJ = "\u00a0", "\u200b", "\u00ad", "\u200d", "\u200c", "\u2060"
VARIANTS = {"pre": "white-space: pre;", "wrap": "white-space: normal; display: inline-block; width: 14em;",
            "rtl": "white-space: pre; direction: rtl; unicode-bidi: embed;",
            "rtl-isolated": "white-space: pre; direction: ltr; unicode-bidi: isolate;"}
ARABIC_WORD = "\u0627\u0644\u0645\u062c\u0645\u0648\u0639"


def font_files():
    """Write the plain (no GSUB) copies and the v2.1 fonts into WORK; return {font key: path relative to REPO}."""
    try:
        from fontTools.ttLib import TTFont

        rt7lib.ensure_dir(WORK)
        files = {}
        for style in rt7lib.STYLES:
            rc_path = rt7lib.font_paths(rt7lib.RELEASE_RC, style)["ttf"]
            plain_path = os.path.join(WORK, f"Plain-{style}.ttf")
            if not os.path.exists(plain_path):
                font = TTFont(rc_path)
                del font["GSUB"]
                font.save(plain_path)
            wide_path = os.path.join(WORK, f"Wide-{style}.ttf")
            if not os.path.exists(wide_path):
                font = TTFont(rc_path)
                _widths, display_map = testlib.load_display_map(rt7lib.font_paths(rt7lib.RELEASE_RC, style)["display_map"])
                metrics = font["hmtx"].metrics
                glyph_order = font.getGlyphOrder()
                internal = {constants.internal_glyph_name(name): name for name in glyph_order}
                for glyph in display_map[testlib.QMARK_GLYPHS_KEY]:
                    advance, side_bearing = metrics[internal[glyph]]
                    metrics[internal[glyph]] = (advance * 2, side_bearing)
                font.save(wide_path)
            files[f"wide{style}"] = os.path.relpath(wide_path, rt7lib.REPO)
            v21_path = os.path.join(WORK, f"V21-{style}.ttf")
            shutil.copyfile(rt7lib.font_paths(rt7lib.RELEASE_V21, style)["ttf"], v21_path)
            files[f"rc{style}"] = os.path.relpath(rc_path, rt7lib.REPO)
            files[f"plain{style}"] = os.path.relpath(plain_path, rt7lib.REPO)
            files[f"v21{style}"] = os.path.relpath(v21_path, rt7lib.REPO)
        return files
    except Exception as error:
        raise RuntimeError(f"font_files failed: {error}") from error


def split_lines(prefix):
    """Return run-split lines: NBSP, ZWSP, SHY, WJ, ZWJ inside 25- and 161-digit operands and before the '=', and
    the false-mark forms (a split that leaves an over-limit piece after a non-expression start).

    Args:
        prefix: style start marker.
    """
    try:
        long25 = "1234567890123456789012345"
        long161 = "1" * 161
        lines = []
        for separator in (NBSP, ZWSP, SHY, WJ, ZWJ):
            for position in (1, 5, 20, 21):
                lines.append(f"{prefix}{long25[:position]}{separator}{long25[position:]}+1=")
            for position in (1, 141, 160):
                lines.append(f"{prefix}{long161[:position]}{separator}{long161[position:]}+1=")
            lines.append(f"{prefix}129+871{separator}=")
            lines.append(f"{prefix}{long161}+1{separator}=")
            lines.append(f"x{separator}{long161}+1=")
            lines.append(f"x{separator}12+3=")
            lines.append(f"{prefix}2+2={separator}5")
            lines.append(f"{prefix}{long161}+1={separator}5")
        return lines
    except Exception as error:
        raise RuntimeError(f"split_lines failed: {error}") from error


def invisible_lines(prefix):
    """Return `1234X5678+1=` for every candidate of ct_invisible.

    Args:
        prefix: style start marker.
    """
    try:
        import ct_invisible

        return [f"{prefix}1234{chr(code)}5678+1=" for code in ct_invisible.CANDIDATES]
    except Exception as error:
        raise RuntimeError(f"invisible_lines failed: {error}") from error


def guard_rows(style):
    """Return the right-guard rows of one style: a written answer after '=' whose first or last character makes a
    browser split the run (NBSP, ZWSP, WJ, ZWJ, VS15, VS16, keycap, skin tone, RLM, tag characters).

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        prefix = rt7lib.style_prefix(style)
        heads = [f"{prefix}2+2=", f"{prefix}{'1' * 161}+1=", f"{prefix}5\u00d7{'3' * 21}=", f"{prefix}10-3="]
        tails = ["5", " 5", "\u00a05", "\u202f5", "\u200b5", "\u20605", "\u200d5", "5\u200d", "5\ufe0f", "5\ufe0e",
                 "5\ufe0f\u20e3", " 5\ufe0f\u20e3", "5\U0001F3FD", "\u200f5", "5\U000E0031", "5\U000E007F", "\u180e5",
                 "(5\ufe0f)", "\u00a05\ufe0f\u20e3", "\u00a0\u00a05"]
        rows = [("pre", head + tail) for head in heads for tail in tails]
        rows += [("pre", f"{prefix}1+1=2\ufe0f\u20e3 \u2705"), ("pre", f"{prefix}3\u00d73=9\ufe0f\u20e3"),
                 ("pre", f"{prefix}2+2=\u00a05 {prefix}1+1="), ("wrap", f"aaaa bbbb cccc {prefix}2+2=\u00a05"),
                 ("wrap", f"aaaa bbbb cccc {prefix}2+2= 5"), ("wrap", f"aaaa bbbb cccc dd {prefix}{'1' * 20}+1=\u00a05")]
        return rows
    except Exception as error:
        raise RuntimeError(f"guard_rows failed: {error}") from error


def rows_for(style):
    """Return the rows of one style: (variant, text).

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        prefix = rt7lib.style_prefix(style)
        texts = ct_rt7.emoji_lines(prefix) + invisible_lines(prefix) + split_lines(prefix)
        rows = [("pre", text) for text in texts]
        rows += [("wrap", f"aaaa bbbb {prefix}{'1' * 30}-{'1' * 30}="), ("wrap", f"aaaa {prefix}{'1' * 161}+1= cc"),
                 ("wrap", f"aaaa bbbb cccc {prefix}1{'0' * 20}+1="), ("wrap", f"{prefix}2+2= 5 {prefix}2+2= 1 000+1=")]
        for variant in ("rtl", "rtl-isolated"):
            rows += [(variant, f"{prefix}1+1="), (variant, f"{ARABIC_WORD} {prefix}1+1="),
                     (variant, f"{prefix}{'1' * 161}+1="), (variant, f"{ARABIC_WORD} {prefix}{'1' * 161}+1="),
                     (variant, f"{ARABIC_WORD} {prefix}{'9' * 20}+1= {ARABIC_WORD}")]
        return rows
    except Exception as error:
        raise RuntimeError(f"rows_for failed: {error}") from error


def build_page(rows, files):
    """Return the test page.

    Args:
        rows: list of row dicts (id, font key, variant, text).
        files: {font key: path}.
    """
    try:
        faces = "".join(f"@font-face {{ font-family: 'GC-{key}'; src: url('/{path}'); font-display: block; }}\n"
                        for key, path in files.items())
        body = []
        for row in rows:
            body.append(f"<div style='margin: 6px 0; width: 9000px'><span id='r{row['id']}' "
                        f"style=\"font-family: 'GC-{row['font']}'; font-size: {FONT_SIZE_PX}px; font-synthesis: none; "
                        f"{VARIANTS[row['variant']]}\">{html.escape(row['text'])}</span></div>")
        return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{faces} body {{ margin: 8px; "
                f"background: white; color: black; }}</style></head><body>{''.join(body)}</body></html>")
    except Exception as error:
        raise RuntimeError(f"build_page failed: {error}") from error


def serve(port):
    """Start a quiet static server rooted at the repository; return it.

    Args:
        port: TCP port.
    """
    try:
        class QuietHandler(http.server.SimpleHTTPRequestHandler):
            """Static handler without the access log."""

            def log_message(self, *_arguments):
                """Drop the access log line."""
                try:
                    return None
                except Exception as error:
                    raise RuntimeError(f"log_message failed: {error}") from error

        socketserver.TCPServer.allow_reuse_address = True
        server = socketserver.TCPServer(("127.0.0.1", port), functools.partial(QuietHandler, directory=rt7lib.REPO))
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
    except Exception as error:
        raise RuntimeError(f"serve({port}) failed: {error}") from error


def measure(browser_name, url, rows):
    """Open the page; return {row id: (cells, png bytes)}.

    Args:
        browser_name: chromium, firefox or webkit.
        url: page URL.
        rows: rows.
    """
    try:
        from playwright.sync_api import sync_playwright

        out = {}
        with sync_playwright() as playwright:
            launcher = getattr(playwright, browser_name)
            browser = launcher.launch(**({"executable_path": CHROME} if browser_name == "chromium" else {}))
            page = browser.new_page(viewport={"width": 1800, "height": 1000})
            page.goto(url, timeout=180000)
            page.evaluate("document.fonts.ready.then(() => true)")
            page.wait_for_timeout(800)
            widths = page.evaluate("""(ids) => ids.map((id) => [id, document.getElementById('r' + id)
                .getBoundingClientRect().width])""", [row["id"] for row in rows])
            for row_id, width in widths:
                shot = page.locator(f"#r{row_id}").screenshot()
                out[row_id] = (round(width / FONT_SIZE_PX / CELL_EM, 2), shot)
            browser.close()
        return out
    except Exception as error:
        raise RuntimeError(f"measure({browser_name}) failed: {error}") from error


def main(argv=None):
    """Build the page, measure it in each browser, judge every line and write results/browser.json.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--browsers", default="chromium,firefox,webkit")
        parser.add_argument("--port", type=int, default=8797)
        parser.add_argument("--set", default="main", choices=("main", "guard"))
        arguments = parser.parse_args(argv)
        files = font_files()
        rows, lines = [], []
        fonts = {style: rt7lib.Font(rt7lib.RELEASE_RC, style) for style in rt7lib.STYLES}
        for style in rt7lib.STYLES:
            for variant, text in (rows_for(style) if arguments.set == "main" else guard_rows(style)):
                single, _aborted = fonts[style].shape(text)
                line = {"style": style, "variant": variant, "text": text, "single_run": single,
                        "single_computes": testlib.RESULT_OPEN in single, "single_marks": rt7lib.MARK_TEXT in single,
                        "ids": {}}
                for kind in ("rc", "plain", "wide", "v21"):
                    line["ids"][kind] = len(rows)
                    rows.append({"id": len(rows), "font": f"{kind}{style}", "variant": variant, "text": text})
                lines.append(line)
        page_path = os.path.join(rt7lib.REPO, PAGE_NAME)
        with open(page_path, "w", encoding="utf-8") as handle:
            handle.write(build_page(rows, files))
        server = serve(arguments.port)
        rt7lib.ensure_dir(SHOTS)
        report = {"lines": len(lines), "browsers": {}}
        try:
            for browser_name in arguments.browsers.split(","):
                measured = measure(browser_name, f"http://127.0.0.1:{arguments.port}/{PAGE_NAME}", rows)
                flagged, counts = [], {"changed": 0, "unchanged": 0, "flagged": 0}
                for index, line in enumerate(lines):
                    rc_cells, rc_png = measured[line["ids"]["rc"]]
                    plain_cells, _plain_png = measured[line["ids"]["plain"]]
                    wide_cells, _wide_png = measured[line["ids"]["wide"]]
                    v21_cells, _v21_png = measured[line["ids"]["v21"]]
                    result_cells = round(rc_cells - plain_cells, 2)
                    marks = round(wide_cells - rc_cells, 2)
                    expected_cells = len(rt7lib.strip_marks(line["single_run"])) - len(line["text"])
                    expected_marks = rt7lib.marked_count(line["single_run"])
                    changed = abs(result_cells) > 0.05 or abs(marks) > 0.05
                    counts["changed" if changed else "unchanged"] += 1
                    entry = {"style": line["style"], "variant": line["variant"], "text": rt7lib.short(line["text"], 120),
                             "single_run": rt7lib.short(line["single_run"], 160), "result_cells": result_cells,
                             "marks": marks, "single_result_cells": expected_cells, "single_marks": expected_marks,
                             "v21_result_cells": round(v21_cells - plain_cells, 2)}
                    if abs(result_cells - expected_cells) > 0.05 or abs(marks - expected_marks) > 0.05:
                        counts["flagged"] += 1
                        shot_name = f"{arguments.set}-{browser_name}-{index:03d}.png"
                        with open(os.path.join(SHOTS, shot_name), "wb") as handle:
                            handle.write(rc_png)
                        entry["shot"] = shot_name
                        flagged.append(entry)
                report["browsers"][browser_name] = {"counts": counts, "flagged": flagged}
                print(f"[{browser_name}] {counts}")
                for entry in flagged:
                    print(f"    {entry['style'][:3]} {entry['variant']} {entry['text'][:70]!r} cells={entry['result_cells']} "
                          f"marks={entry['marks']} single={entry['single_result_cells']}/{entry['single_marks']} "
                          f"v21={entry['v21_result_cells']} {entry['shot']}")
        finally:
            server.shutdown()
            os.unlink(page_path)
        with open(os.path.join(rt7lib.RESULTS, f"browser-{arguments.set}.json"), "w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=1)
        return 0
    except Exception as error:
        print(f"browser_rt7 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
