#!/usr/bin/env python3
"""RT6-B browser leg: the K = 4 division prototype next to main's v2.1 font in real Firefox and WebKit.

Every printable GlyphCalc glyph advances 0.6 em and every internal glyph 0, so a span's width / 0.6 em is the
number of visible cells. Each line is drawn in the prototype font and in main's font. For every line the script
also predicts, with uharfbuzz, what the line shows when the browser splits the run at the inserted character
(each piece shaped alone) and when it does not split; the measured cell count then says which happened and
whether a piece computed on its own (the documented run-split class, README host rules).

Usage
    <venv with Playwright 1.57>/bin/python research/artifacts/rt6b/browser_div.py [--browsers firefox,webkit]

It copies the prototype WOFF2 files into research/artifacts/rt6b/work/ (not committed) so the static server,
rooted at the repository, can serve them.
"""

import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "research", "artifacts", "rt5"))
sys.path.insert(0, HERE)

import attack_div  # noqa: E402
import browser_b  # noqa: E402
from attack_div import testlib  # noqa: E402

WORK = os.path.join(HERE, "work")
PAGE_NAME = "rt6b-page.html"
VARIANT = "pre"
FONT_DIV = "Div"
FONT_MAIN = "Main"
FIREFOX_PIECE = 32760
CELL_TOLERANCE = 0.05
SPLITTERS = {"nbsp": "\u00a0", "zwsp": "\u200b", "shy": "\u00ad"}
SPLIT_BODIES = ["1000/37=", "10001/1000=", "12345678901234567890/77=", "99999999999999999999/9999=", "1200/25=",
                "1000/7=", "12345678901234567890/7="]


def font_files():
    """Copy the prototype WOFF2 files into WORK and return {font key: path relative to the repository}."""
    try:
        attack_div.ensure_dir(WORK)
        files = {}
        for style in attack_div.STYLES:
            source = attack_div.div_paths(style)["ttf"].replace(".ttf", ".woff2")
            target = os.path.join(WORK, os.path.basename(source))
            shutil.copyfile(source, target)
            files[f"{FONT_DIV}{style}"] = os.path.relpath(target, REPO)
            files[f"{FONT_MAIN}{style}"] = os.path.relpath(
                os.path.join(REPO, "glyphcalc", "fonts", f"GlyphCalc-{style}.woff2"), REPO)
        return files
    except Exception as error:
        raise RuntimeError(f"font_files failed: {error}") from error


def visible_cells(text):
    """Return the number of visible cells of a rendering (default-ignorables draw nothing).

    Args:
        text: rendered text.
    """
    try:
        return sum(1 for character in text if not testlib.is_default_ignorable(character))
    except Exception as error:
        raise RuntimeError(f"visible_cells failed: {error}") from error


def browser_lines(style):
    """Return (text, splitter or None) rows of one style.

    Args:
        style: REGULAR or STRICT.
    """
    try:
        prefix = attack_div.style_prefix(style)
        rows = []
        for body in SPLIT_BODIES:
            for name, character in SPLITTERS.items():
                for position in range(1, len(body)):
                    rows.append((prefix + body[:position] + character + body[position:], character))
        rows += [(line, None) for line in attack_div.sweep_lines_for(style)]
        rows += [(attack_div.SPACE.join([prefix + "1000/37="] * 60), None),
                 (attack_div.SPACE.join([prefix + "12345678901234567890/77="] * 20), None),
                 (attack_div.SPACE.join([prefix + "1/10=", prefix + "17/5=", prefix + "100/007="] * 20), None)]
        for offset in (2, 5, 10, 19, 20, 22, 25):
            # Firefox's 32,760-character piece boundary falls `offset` characters into the line's division.
            rows.append((" " * (FIREFOX_PIECE - offset) + prefix + "12345678901234567890/7777=", None))
        return rows
    except Exception as error:
        raise RuntimeError(f"browser_lines({style}) failed: {error}") from error


def predicted(font, text, splitter):
    """Return (cells without a split, cells when the run splits at `splitter`) from uharfbuzz.

    Args:
        font: attack_div.Font.
        text: line.
        splitter: the inserted character or None.
    """
    try:
        whole = visible_cells(font.seen(text)[0])
        if splitter is None:
            return whole, whole
        pieces = text.split(splitter)
        split_cells = sum(visible_cells(font.seen(piece)[0]) for piece in pieces if piece)
        split_cells += (len(pieces) - 1) * visible_cells(splitter)
        return whole, split_cells
    except Exception as error:
        raise RuntimeError(f"predicted failed: {error}") from error


def main(argv=None):
    """Build the rows, measure them in each browser and report.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--browsers", default="firefox,webkit")
        parser.add_argument("--port", type=int, default=8797)
        arguments = parser.parse_args(argv)
        browser_b.FONT_FILES = font_files()
        browser_b.PAGE_NAME = PAGE_NAME
        rows = []
        for style in attack_div.STYLES:
            fonts = {FONT_DIV: attack_div.Font(attack_div.div_paths(style)),
                     FONT_MAIN: attack_div.Font(attack_div.main_paths(style))}
            for text, splitter in browser_lines(style):
                for font_name, font in fonts.items():
                    whole, split = predicted(font, text, splitter)
                    rows.append({"id": len(rows), "font": font_name + style, "variant": VARIANT, "text": text,
                                 "style": style, "whole": whole, "split": split, "splitter": splitter,
                                 "typed": visible_cells(text)})
        page_path = os.path.join(REPO, PAGE_NAME)
        with open(page_path, "w", encoding="utf-8") as handle:
            handle.write(browser_b.build_page(rows))
        server = browser_b.serve(arguments.port)
        measured = {}
        try:
            for browser_name in arguments.browsers.split(","):
                shot = os.path.join(attack_div.ensure_dir(attack_div.RESULTS), f"rt6b-{browser_name}.png")
                measured[browser_name] = browser_b.measure(
                    browser_name, f"http://127.0.0.1:{arguments.port}/{PAGE_NAME}", rows, shot)
        finally:
            server.shutdown()
            os.unlink(page_path)
        report = {}
        for browser_name, sizes in measured.items():
            tally = {}
            records = []
            for row in rows:
                cells = sizes[row["id"]]
                if abs(cells - row["whole"]) <= CELL_TOLERANCE:
                    verdict = "as uharfbuzz (no split)"
                elif abs(cells - row["split"]) <= CELL_TOLERANCE:
                    verdict = "split"
                else:
                    verdict = "unexplained"
                computed_piece = verdict == "split" and row["split"] > row["typed"] and row["whole"] != row["split"]
                key = f"{row['font']} {verdict}" + (" piece computes" if computed_piece else "")
                tally[key] = tally.get(key, 0) + 1
                shown = row["text"] if len(row["text"]) < 90 else f"<{len(row['text']) - 30} chars>" + row["text"][-30:]
                if verdict != "as uharfbuzz (no split)":
                    records.append({"font": row["font"], "text": shown, "cells": cells, "whole": row["whole"],
                                    "split": row["split"], "typed": row["typed"], "verdict": verdict,
                                    "piece_computes": computed_piece})
            report[browser_name] = {"rows": len(rows), "tally": tally, "records": records}
            print(f"[{browser_name}] {len(rows)} rows: {tally}")
            for record in [item for item in records if item["piece_computes"] or item["verdict"] == "unexplained"][:30]:
                print("    ", record)
        print("report ->", attack_div.write_json("browsers.json", report))
        return 0
    except Exception as error:
        raise RuntimeError(f"browser_div main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
