#!/usr/bin/env python3
"""Generate tests/browser/test.html: the GlyphCalc browser check page.

Every row shows an input rendered in GlyphCalc next to the oracle's expected rendering. Rows
marked "width" are verified automatically in the page: all GlyphCalc glyphs are monospace
(0.6 em) except the zero-width padding, so a correctly computed row is exactly
len(expected) x 0.6 x font-size pixels wide, and a row whose GSUB did not run is narrower.
The page reports its results to the local test server (run_browsers.py) and shows a banner.

Usage: python3 tests/browser/make_test_page.py
"""

import html
import os
import sys

BROWSER_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BROWSER_DIR))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

PAGE_PATH = os.path.join(BROWSER_DIR, "test.html")
CHECK_WIDTH = "width"
CHECK_VISUAL = "visual"
CHECK_NOT_WEBKIT = "width-not-webkit"  # documented WebKit limitation: width-checked in Chrome/Firefox only
LONGEST = "9" * constants.DEFAULT_MAX_DIGITS

# (source text, extra CSS class, inner HTML override or None, check mode, note)
ROWS = [
    ("129+871=", "", None, CHECK_WIDTH, "canary: baseline example"),
    ("3-5=", "", None, CHECK_WIDTH, "negative result"),
    ("7\u22129=", "", None, CHECK_WIDTH, "U+2212 minus"),
    ("100-1=", "", None, CHECK_WIDTH, "borrow chain"),
    ("5-5=", "", None, CHECK_WIDTH, "zero result"),
    ("007+005=", "", None, CHECK_WIDTH, "leading zeros"),
    (f"{LONGEST}+1=", "", None, CHECK_WIDTH, "20-digit carry"),
    (f"1-{LONGEST}=", "", None, CHECK_WIDTH, "20-digit negative"),
    ("12*9=", "", None, CHECK_WIDTH, "asterisk"),
    ("12\u00d79=", "", None, CHECK_WIDTH, "times sign"),
    (f"{LONGEST}\u00d79=", "", None, CHECK_WIDTH, "20 digits x 9"),
    ("0\u00d77=", "", None, CHECK_WIDTH, "zero product"),
    ("17/5=", "", None, CHECK_WIDTH, "remainder"),
    ("84\u00f74=", "", None, CHECK_WIDTH, "exact division"),
    ("3/7=", "", None, CHECK_WIDTH, "quotient 0"),
    ("7\u00f70=", "", None, CHECK_WIDTH, "division by zero"),
    (f"{LONGEST}\u00f77=", "", None, CHECK_WIDTH, "20-digit dividend"),
    ("1+2=3", "", None, CHECK_WIDTH, "untouched: = then digit"),
    ("1.5+2=", "", None, CHECK_WIDTH, "untouched: decimal"),
    ("12\u00d734=", "", None, CHECK_WIDTH, "untouched: 2-digit multiplier"),
    ("1+2+3=", "", None, CHECK_WIDTH, "untouched: chain"),
    ("123456789012345678901+1=", "", None, CHECK_WIDTH, "untouched: 21 digits"),
    ("12+30= 7-9= 6\u00d77= 85\u00f74=", "", None, CHECK_WIDTH, "several per line"),
    ("1+1=\u00a02+2=", "", None, CHECK_WIDTH, "NBSP separator"),
    ("total 64+36= ok", "", None, CHECK_VISUAL, "inside text (fallback font)"),
    ("250+750=", "spaced", None, CHECK_VISUAL, "letter-spacing: 2px"),
    ("250+750=", "no-calt", None, CHECK_WIDTH, "calt off (rlig/rclt on)"),
    ("250+750=", "no-ligatures", None, CHECK_WIDTH, "font-variant-ligatures: none"),
    ("250+750=", "speed", None, CHECK_WIDTH, "text-rendering: optimizeSpeed"),
    ("31415926535-27182818284=", "colored", None, CHECK_WIDTH, "color (COLR currentColor)"),
    ("12\u00d79=", "", "<span>12</span>\u00d7<span>9</span>=", CHECK_NOT_WEBKIT, "split across spans (not WebKit)"),
    ("3-5=", "break-normal", None, CHECK_NOT_WEBKIT, "word-break: normal (WebKit splits after -)"),
    ("12+34=", "", "<b>12+34=</b>", CHECK_VISUAL, "synthetic bold"),
    ("129+871=", "small", None, CHECK_VISUAL, "12px"),
    ("12+30=", "", '<span dir="rtl">\u05e9\u05dc\u05d5\u05dd <bdi dir="ltr">12+30=</bdi></span>',
     CHECK_VISUAL, "RTL text, isolated"),
]

PAGE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>GlyphCalc browser check</title>
<style>
  @font-face {{
    font-family: "GlyphCalc";
    src: url("../../fonts/GlyphCalc-Regular.woff2") format("woff2");
  }}
  body {{ margin: 12px; background: #fff; color: #111; font-family: Helvetica, Arial, sans-serif; }}
  h1 {{ font-size: 16px; margin: 0 0 6px; }}
  #banner {{ font-size: 22px; font-weight: bold; padding: 6px 10px; margin-bottom: 8px; background: #eee; }}
  #banner.pass {{ background: #d9f7df; color: #05651c; }}
  #banner.fail {{ background: #ffd6d6; color: #9c0000; }}
  table {{ border-collapse: collapse; }}
  td {{ padding: 1px 8px; border-bottom: 1px solid #ddd; vertical-align: middle; white-space: nowrap; }}
  td.number {{ color: #888; font-size: 11px; }}
  .calc {{ font-family: "GlyphCalc", Helvetica, sans-serif; font-size: 22px; white-space: nowrap; word-break: keep-all; }}
  .break-normal {{ word-break: normal; }}
  td.expected {{ font-family: Menlo, monospace; font-size: 13px; color: #0a5; }}
  td.note {{ font-size: 11px; color: #555; }}
  td.status {{ font-size: 11px; font-weight: bold; }}
  td.status.pass {{ color: #0a5; }}
  td.status.fail {{ color: #c00; }}
  .spaced {{ letter-spacing: 2px; }}
  .no-calt {{ font-feature-settings: "calt" 0; }}
  .no-ligatures {{ font-variant-ligatures: none; }}
  .speed {{ text-rendering: optimizeSpeed; }}
  .colored {{ color: #c0392b; }}
  .small {{ font-size: 12px; }}
</style>
</head>
<body>
<div id="banner">waiting for fonts...</div>
<h1>GlyphCalc v1 (N = {max_digits}): left = font output, green = oracle; width rows are measured automatically</h1>
<table>
{rows}
</table>
<script>
/** Character width of every GlyphCalc glyph, in em. */
const CELL_EM = 0.6;
/** Allowed width error in CSS pixels. */
const TOLERANCE_PX = 1.5;
const CLASS_PASS = "pass";
const CLASS_FAIL = "fail";
/** Engines whose documented limitations skip the "width-not-webkit" rows. */
const WEBKIT_NAMES = ["safari", "webkit"];
const BROWSER_NAME = new URLSearchParams(location.search).get("browser") ?? "";

/**
 * Measure every width-checked row and mark it PASS or FAIL.
 * @returns {{{{passed: number, total: number, failures: string[]}}}} summary of the width checks.
 */
function checkRows() {{
  try {{
    const summary = {{ passed: 0, total: 0, failures: [] }};
    document.querySelectorAll("tr[data-check]").forEach((row) => {{
      try {{
        const statusCell = row.querySelector("td.status");
        const isSkippedHere = row.dataset.check === "width-not-webkit" && WEBKIT_NAMES.includes(BROWSER_NAME);
        if (row.dataset.check === "visual" || isSkippedHere) {{
          statusCell.textContent = "look";
          return;
        }}
        const calcElement = row.querySelector(".calc");
        const fontSize = parseFloat(getComputedStyle(calcElement)?.fontSize ?? "0");
        const expectedWidth = Array.from(row.dataset.expected ?? "").length * CELL_EM * fontSize;
        const measuredWidth = calcElement.getBoundingClientRect().width;
        const isPass = Math.abs(measuredWidth - expectedWidth) <= TOLERANCE_PX;
        summary.total += 1;
        if (isPass) {{
          summary.passed += 1;
        }} else {{
          summary.failures.push(`row ${{row.dataset.index}}: ${{measuredWidth.toFixed(1)}}px != ${{expectedWidth.toFixed(1)}}px`);
        }}
        statusCell.textContent = isPass ? "PASS" : `FAIL ${{measuredWidth.toFixed(0)}}/${{expectedWidth.toFixed(0)}}`;
        statusCell.classList.add(isPass ? CLASS_PASS : CLASS_FAIL);
      }} catch (rowError) {{
        console.error("row check failed", rowError);
      }}
    }});
    return summary;
  }} catch (error) {{
    throw new Error(`checkRows failed: ${{error}}`);
  }}
}}

/**
 * Show the summary banner and report it to the local test server, if there is one.
 * @param {{{{passed: number, total: number, failures: string[]}}}} summary width-check results.
 * @returns {{void}}
 */
function reportSummary(summary) {{
  try {{
    const banner = document.getElementById("banner");
    const isAllPass = summary.passed === summary.total && summary.total > 0;
    banner.textContent = `${{isAllPass ? "PASS" : "FAIL"}}: ${{summary.passed}}/${{summary.total}} width checks` +
      (isAllPass ? "" : ` (${{summary.failures.join("; ")}})`);
    banner.className = isAllPass ? CLASS_PASS : CLASS_FAIL;
    document.title = banner.textContent;
    if (location.protocol.startsWith("http") && BROWSER_NAME) {{
      fetch(`/report?browser=${{encodeURIComponent(BROWSER_NAME)}}`, {{
        method: "POST",
        body: JSON.stringify({{ ...summary, userAgent: navigator.userAgent }}),
      }}).catch((fetchError) => console.error("report failed", fetchError));
    }}
  }} catch (error) {{
    throw new Error(`reportSummary failed: ${{error}}`);
  }}
}}

/**
 * Wait for the web font, then run the checks.
 * @returns {{Promise<void>}}
 */
async function runChecks() {{
  try {{
    await document.fonts.load('22px "GlyphCalc"');
    await document.fonts.ready;
    reportSummary(checkRows());
  }} catch (error) {{
    document.getElementById("banner").textContent = `ERROR: ${{error}}`;
  }}
}}

runChecks();
</script>
</body>
</html>
"""


def build_row(index, row, pattern):
    """Return the HTML of one table row.

    Args:
        index: 1-based row number.
        row: tuple (source, css class, inner html override, check mode, note).
        pattern: oracle pattern.
    """
    try:
        source, css_class, inner_html, check_mode, note = row
        expected = testlib.expected_rendering(source, pattern)
        content = inner_html if inner_html is not None else html.escape(source)
        classes = ("calc " + css_class).strip()
        return (
            f'<tr data-index="{index}" data-check="{check_mode}" data-expected="{html.escape(expected)}">'
            f'<td class="number">{index}</td><td><span class="{classes}">{content}</span></td>'
            f'<td class="expected">{html.escape(expected)}</td><td class="note">{html.escape(note)}</td>'
            f'<td class="status"></td></tr>'
        )
    except Exception as error:
        raise RuntimeError(f"build_row({index}) failed: {error}") from error


def main():
    """Write the test page next to this script."""
    try:
        pattern = testlib.build_oracle_pattern(constants.DEFAULT_MAX_DIGITS)
        rows_html = "\n".join(build_row(index + 1, row, pattern) for index, row in enumerate(ROWS))
        with open(PAGE_PATH, "w", encoding="utf-8") as page_file:
            page_file.write(PAGE_TEMPLATE.format(rows=rows_html, max_digits=constants.DEFAULT_MAX_DIGITS))
        print(f"wrote {PAGE_PATH} ({len(ROWS)} rows)")
        return 0
    except Exception as error:
        raise RuntimeError(f"make_test_page main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
