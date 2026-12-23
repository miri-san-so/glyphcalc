#!/usr/bin/env python3
"""System WebKit (Safari's engine, off-screen WKWebView) on long lines (RT4-B).

Builds an own copy of glyphcalc/tests/browser/webkit_snapshot.swift into build/bin (the shared build
is not used), serves the repository on its own port and loads a page that measures, in the browser,
the visible result cells of: the Firefox 32,760 cut lines, a 10,241+ character line (CoreText stops
shaping at 10,240) and periodic long lines. The page writes its measurements into document.title,
which the snapshot tool prints.

Usage: python3 webkit_long.py [--port 18782]
"""

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import browser_css_matrix  # noqa: E402
import rt4lib  # noqa: E402

SNAPSHOT_SOURCE = os.path.join(rt4lib.TESTS_DIR, "browser", "webkit_snapshot.swift")
SNAPSHOT_BINARY = os.path.join(rt4lib.HERE, "build", "bin", "webkit_snapshot_rt4")
PAGE_NAME = "webkit_long.html"
SCREEN_PATH = os.path.join(rt4lib.HERE, "screens", "webkit-long.png")
DEFAULT_PORT = 18782
SCREENSHOT_CASES = (0, 1, 2, 3)
CASES = [
    ("cut at 32760: 1234|56+1=", "a" * 32755 + " 123456+1="),
    ("cut at 10240: 1234|56+1=", "a" * 10235 + " 123456+1="),
    ("cut at 8192: 1234|56+1=", "a" * 8187 + " 123456+1="),
    ("short control", "a 123456+1="),
    ("1+1= x2047 (10235 chars)", "1+1= " * 2047),
    ("1+1= x2049 (10245 chars)", "1+1= " * 2049),
    ("20x20 x400 (17200 chars)", ("9" * 20 + "\u00d7" + "9" * 20 + "= ") * 400),
]
PAGE_TEMPLATE = """<!DOCTYPE html><html><head><meta charset='utf-8'><style>
@font-face {{ font-family: 'GlyphCalc'; src: url('/glyphcalc/fonts/GlyphCalc-Regular.woff2') format('woff2'); font-display: block; }}
.gc {{ font-family: 'GlyphCalc'; font-size: 16px; white-space: pre; word-break: keep-all; unicode-bidi: isolate; }}
#box {{ width: 600px; overflow: hidden; white-space: nowrap; }}
</style></head><body><div id='box'><span id='line' class='gc'></span></div><pre id='out'></pre><script>
const cases = {cases};
document.fonts.load('16px GlyphCalc').then(() => {{
  const out = [];
  for (const [label, text, typed, computed] of cases) {{
    const el = document.getElementById('line'); el.textContent = text;
    const cells = Math.round(el.getBoundingClientRect().width / 9.6);
    const range = document.createRange(); const eq = text.lastIndexOf('=');
    range.setStart(el.firstChild, eq); range.setEnd(el.firstChild, eq + 1);
    const eqRight = range.getBoundingClientRect().right; const lineRight = el.getBoundingClientRect().right;
    range.setStart(el.firstChild, Math.max(0, eq - 8)); range.setEnd(el.firstChild, eq + 1);
    const exprCells = Math.round(range.getBoundingClientRect().width / 9.6);
    out.push(label + ': cells ' + cells + ' (typed ' + typed + ', computed ' + computed + '); after last =: '
             + Math.round((lineRight - eqRight) / 9.6) + ' cells; last 9 typed chars span ' + exprCells + ' cells');
  }}
  const pick = parseInt(new URLSearchParams(location.search).get('show') || '0');
  document.getElementById('line').textContent = cases[pick][1];
  const shown = document.getElementById('line'); shown.style.display = 'inline-block';
  shown.style.transform = 'translateX(' + (600 - shown.getBoundingClientRect().width) + 'px)';
  document.getElementById('out').textContent = out.join('\\n');
  document.title = out.join(' || ');
}});
</script></body></html>"""


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list.
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--port", type=int, default=DEFAULT_PORT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def computed_cells(text, judge):
    """Return the visible cells of a correct rendering (oracle per 5,000-character slice of whole units).

    Args:
        text: the line.
        judge: rt4lib.Judge.
    """
    try:
        if len(text) < 20000 and text.count("=") < 500:
            return len(judge.expected(text))
        unit = text[: text.index(" ") + 1]
        return len(text) + (len(text) // len(unit)) * sum(len(result) for _end, result in judge.oracle.expressions(unit))
    except Exception as error:
        raise RuntimeError(f"computed_cells failed: {error}") from error


def main(argv=None):
    """Build the snapshot tool, write the page, load it and print the measurements.

    Args:
        argv: argument list.
    """
    try:
        arguments = parse_arguments(argv)
        if not os.path.exists(SNAPSHOT_BINARY):
            subprocess.run(["swiftc", "-O", SNAPSHOT_SOURCE, "-o", SNAPSHOT_BINARY], check=True)
        judge = rt4lib.Judge(rt4lib.STYLE_REGULAR)
        cases = [[label, text, len(text), computed_cells(text, judge)] for label, text in CASES]
        with open(os.path.join(rt4lib.HERE, PAGE_NAME), "w", encoding="utf-8") as handle:
            handle.write(PAGE_TEMPLATE.format(cases=json.dumps(cases)))
        server = browser_css_matrix.start_server(arguments.port)
        try:
            url = f"http://127.0.0.1:{arguments.port}/research/artifacts/rt4/{PAGE_NAME}"
            completed = subprocess.run([SNAPSHOT_BINARY, url, SCREEN_PATH, "700", "300", "4"], capture_output=True,
                                       text=True, timeout=600)
            for index in SCREENSHOT_CASES:
                subprocess.run([SNAPSHOT_BINARY, f"{url}?show={index}", SCREEN_PATH.replace(".png", f"-{index}.png"),
                                "700", "120", "3"], capture_output=True, text=True, timeout=600)
        finally:
            server.shutdown()
        for item in completed.stdout.replace(" || ", "\n").splitlines():
            print(item)
        if completed.returncode:
            print(completed.stderr)
        return completed.returncode
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
