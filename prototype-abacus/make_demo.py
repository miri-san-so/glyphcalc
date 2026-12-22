"""Write a self-contained demo page (font embedded as base64) and screenshot it in headless Chrome.

Usage:
    python3.12 make_demo.py --width 16 [--screenshot] [--profile-dir /scratch/chrome-profile]
"""

import argparse
import base64
import html
import os
import subprocess
import sys

import constants as const

DEMO_LINES = (
    "129+871=",
    "99999999+1=",
    "5-7=",
    "100-99=",
    "0-9999999999999999=",
    "9999999999999999+9999999999999999=",
    "12+3= 45-67= 7-7=",
    "1+2=3 (invalid: digit after =)",
)
BEAD_LINES = ("129+871=", "5-7=", "4096+4096=")
MULTIPLY_LINES = ("12*34=", "129\u00d7871=", "99999999*99999999=", "31415926*27182818=", "7*0= 6*7=")
MULTIPLY_SECTION = """<hr><h1>AbacusMul (W={width}): multiplication on a hidden 2-D soroban grid, 7 GSUB passes</h1>
<style>@font-face {{ font-family: "AbacusMul"; src: url(data:font/ttf;base64,{font_base64}) format("truetype"); }}
.mul {{ font-family: "AbacusMul", monospace; }}</style>
{lines}
<div class="calc mul beads">12*34=</div>
"""
PAGE_TEMPLATE = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>AbacusCalc W={width}</title>
<style>
@font-face {{ font-family: "AbacusCalc"; src: url(data:font/ttf;base64,{font_base64}) format("truetype"); }}
body {{ margin: 24px; background: #fbfaf7; color: #222; font-family: Helvetica, Arial, sans-serif; }}
.calc {{ font-family: "AbacusCalc", monospace; font-size: 34px; line-height: 1.5; white-space: pre; }}
.beads {{ font-feature-settings: "ss01" 1; font-size: 64px; line-height: 1.6; }}
h1 {{ font-size: 18px; font-weight: 600; margin: 0 0 8px; }}
p.note {{ font-size: 13px; color: #666; margin: 2px 0 14px; }}
</style></head><body>
<h1>AbacusCalc fixed-frame font (W={width}): text is typed as plain characters; results come from GSUB only</h1>
<p class="note">Underlined digits are inserted by the font. Lines below the rule use ss01 (result drawn as soroban rods).</p>
{lines}
<hr>
{bead_lines}
<div class="calc" contenteditable="true" spellcheck="false">31+11= (editable)</div>
{multiply_section}
</body></html>
"""


def multiply_section(multiply_width):
    """Return the HTML section that demonstrates the multiplication font (empty if width is 0)."""
    try:
        if not multiply_width:
            return ""
        font_path = os.path.join(const.BUILD_DIR, const.MULTIPLY_FONT_FILE_TEMPLATE.format(width=multiply_width))
        with open(font_path, "rb") as font_file:
            font_base64 = base64.b64encode(font_file.read()).decode("ascii")
        lines = "\n".join(f'<div class="calc mul">{html.escape(line)}</div>' for line in MULTIPLY_LINES)
        return MULTIPLY_SECTION.format(width=multiply_width, font_base64=font_base64, lines=lines)
    except Exception as error:
        raise RuntimeError(f"multiply_section({multiply_width}) failed: {error}") from error


def build_page(width, variant, multiply_width=0):
    """Return the demo page HTML for the font of frame width `width` and `variant`."""
    try:
        font_path = os.path.join(const.BUILD_DIR, const.FONT_FILE_TEMPLATE.format(width=width, variant=variant))
        with open(font_path, "rb") as font_file:
            font_base64 = base64.b64encode(font_file.read()).decode("ascii")
        lines = "\n".join(f'<div class="calc">{html.escape(line)}</div>' for line in DEMO_LINES)
        bead_lines = "\n".join(f'<div class="calc beads">{html.escape(line)}</div>' for line in BEAD_LINES)
        return PAGE_TEMPLATE.format(width=width, font_base64=font_base64, lines=lines, bead_lines=bead_lines,
                                    multiply_section=multiply_section(multiply_width))
    except Exception as error:
        raise RuntimeError(f"build_page({width}, {variant}) failed: {error}") from error


def screenshot(page_path, image_path, profile_dir):
    """Render `page_path` in headless Chrome into `image_path` using a fresh profile directory."""
    try:
        os.makedirs(profile_dir, exist_ok=True)
        command = [
            const.CHROME_BINARY, "--headless", "--disable-gpu", "--hide-scrollbars",
            f"--user-data-dir={profile_dir}", f"--screenshot={image_path}", "--window-size=1500,1500",
            "file://" + page_path,
        ]
        completed = subprocess.run(command, capture_output=True, text=True, timeout=120)
        return completed.returncode, completed.stderr[-2000:]
    except Exception as error:
        raise RuntimeError(f"screenshot({page_path}) failed: {error}") from error


def main():
    """Command-line entry point."""
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--width", type=int, default=const.DEFAULT_FRAME_WIDTH)
        parser.add_argument("--screenshot", action="store_true")
        parser.add_argument("--variant", default=const.DEFAULT_VARIANT, choices=const.VARIANTS)
        parser.add_argument("--multiply-width", type=int, default=0, help="also show AbacusMul-W{n}.ttf")
        parser.add_argument("--profile-dir", default=os.path.join(const.BUILD_DIR, "chrome-profile"))
        arguments = parser.parse_args()
        os.makedirs(const.DEMO_DIR, exist_ok=True)
        page_path = os.path.join(const.DEMO_DIR, f"index-W{arguments.width}-{arguments.variant}.html")
        with open(page_path, "w", encoding="utf-8") as page_file:
            page_file.write(build_page(arguments.width, arguments.variant, arguments.multiply_width))
        print(page_path)
        if arguments.screenshot:
            image_path = os.path.join(const.DEMO_DIR, f"chrome-W{arguments.width}-{arguments.variant}.png")
            return_code, stderr_tail = screenshot(page_path, image_path, arguments.profile_dir)
            print(image_path, "exit", return_code)
            if return_code != 0:
                print(stderr_tail, file=sys.stderr)
        return 0
    except Exception as error:
        print(f"demo failed: {error}", file=sys.stderr)
        raise


if __name__ == "__main__":
    sys.exit(main())
