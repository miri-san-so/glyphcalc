#!/usr/bin/env python3
"""RT6-A browser leg: the tiers font next to main's v2.1 font in real Firefox and WebKit (Playwright).

Every printable GlyphCalc glyph advances 0.6 em and every internal glyph 0, so a span's width / 0.6 em is the
number of visible cells. Each line is drawn in the tiers font and in main's font; the check reports every line
where the two fonts show a different number of cells, and every line where the tiers font differs from the
oracle's rendering of the whole line (a run split computing a piece, or a missing result).

Usage
    python3 research/artifacts/rt6/browser_tiers.py [--browsers firefox,webkit] [--port 8796]

It copies the tiers WOFF2 files (RT6_TIERS_DIR) into research/artifacts/rt6/work/ (not committed) so the
static server, rooted at the repository, can serve them.
"""

import argparse
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "research", "artifacts", "rt5"))
sys.path.insert(0, HERE)

import attack_tiers  # noqa: E402
import browser_b  # noqa: E402
from attack_tiers import constants, testlib, test_harfbuzz  # noqa: E402

WORK = os.path.join(HERE, "work")
PAGE_NAME = "rt6-page.html"
VARIANT = "pre"
FONT_TIERS = "Tiers"
FONT_MAIN = "Main"
FIREFOX_PIECE = 32760
CELL_TOLERANCE = 0.05


def font_files():
    """Copy the tiers WOFF2 files into WORK and return {font key: path relative to the repository}."""
    try:
        attack_tiers.ensure_dir(WORK)
        files = {}
        for style in attack_tiers.STYLES:
            source = attack_tiers.tiers_paths(style)["woff2"]
            target = os.path.join(WORK, os.path.basename(source))
            shutil.copyfile(source, target)
            files[f"{FONT_TIERS}{style}"] = os.path.relpath(target, REPO)
            files[f"{FONT_MAIN}{style}"] = os.path.relpath(constants.font_paths(style)["woff2"], REPO)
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
    """Return the test lines of one style: run-split cases, tier lines, packed lines, 32,760-character cuts.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
    """
    try:
        prefix = attack_tiers.style_prefix(style)
        lines = [text for text, _separator in attack_tiers.split_cases(prefix)]
        lines += attack_tiers.sweep_lines_for(style)
        lines += [attack_tiers.SPACE.join([prefix + "1+1="] * 60),
                  attack_tiers.SPACE.join([prefix + "1" + "0" * attack_tiers.W1 + "+1="] * 20),
                  prefix + "9" * attack_tiers.W1 + "+1= " + prefix + "22/7= " + prefix + "12\u00d79="]
        operand = "123456789012345678901234"
        for offset in (2, 5, 10, 19, 20, 21, 22, 23):
            # The 32,760-character piece boundary falls `offset` characters into the 24-digit operand.
            lines.append(" " * (FIREFOX_PIECE - offset) + prefix + operand + "+1=")
        return lines
    except Exception as error:
        raise RuntimeError(f"browser_lines({style}) failed: {error}") from error


def main(argv=None):
    """Build the rows, measure them in each browser and report the differences.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--browsers", default="firefox,webkit")
        parser.add_argument("--port", type=int, default=8796)
        arguments = parser.parse_args(argv)
        browser_b.FONT_FILES = font_files()
        browser_b.PAGE_NAME = PAGE_NAME
        rows = []
        oracles = {}
        for style in attack_tiers.STYLES:
            widths, _display_map = testlib.load_display_map(attack_tiers.tiers_paths(style)["display_map"])
            oracles[style] = testlib.build_oracle_pattern(widths, test_harfbuzz.STYLE_BOUNDARY[style])
            for text in browser_lines(style):
                expected = visible_cells(oracles[style].render(text))
                for font_key in (FONT_TIERS + style, FONT_MAIN + style):
                    rows.append({"id": len(rows), "font": font_key, "variant": VARIANT, "text": text,
                                 "style": style, "expected": expected})
        page_path = os.path.join(REPO, PAGE_NAME)
        with open(page_path, "w", encoding="utf-8") as handle:
            handle.write(browser_b.build_page(rows))
        server = browser_b.serve(arguments.port)
        measured = {}
        try:
            for browser_name in arguments.browsers.split(","):
                shot = os.path.join(attack_tiers.ensure_dir(attack_tiers.RESULTS), f"rt6-{browser_name}.png")
                measured[browser_name] = browser_b.measure(
                    browser_name, f"http://127.0.0.1:{arguments.port}/{PAGE_NAME}", rows, shot)
        finally:
            server.shutdown()
            os.unlink(page_path)
        report = {}
        for browser_name, sizes in measured.items():
            font_differs, oracle_differs = [], []
            for row in rows[::2]:
                tiers_cells = sizes[row["id"]]
                main_cells = sizes[row["id"] + 1]
                shown = row["text"] if len(row["text"]) < 90 else f"<{len(row['text']) - 30} spaces>" + row["text"][-30:]
                record = {"style": row["style"], "text": shown, "tiers": tiers_cells, "main": main_cells,
                          "oracle": row["expected"]}
                if abs(tiers_cells - main_cells) > CELL_TOLERANCE:
                    font_differs.append(record)
                if abs(tiers_cells - row["expected"]) > CELL_TOLERANCE:
                    oracle_differs.append(record)
            report[browser_name] = {"lines": len(rows) // 2, "tiers_vs_main": font_differs,
                                    "tiers_vs_oracle": oracle_differs}
            print(f"[{browser_name}] {len(rows) // 2} lines: tiers != main {len(font_differs)}, "
                  f"tiers != oracle {len(oracle_differs)}")
            for record in font_differs[:10]:
                print("    FONT", record)
            for record in oracle_differs[:10]:
                print("    ORACLE", record)
        print("report ->", attack_tiers.write_json("browsers.json", report))
        return 0
    except Exception as error:
        raise RuntimeError(f"browser_tiers main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
