#!/usr/bin/env python3
"""Generate tests/browser/test.html: the GlyphCalc browser check page.

Every row shows an input rendered in GlyphCalc (Regular or Strict) next to the oracle's expected
rendering. Rows marked "width" are verified automatically in the page: every visible GlyphCalc
glyph advances 0.6 em (full-width digits 1 em) and every internal glyph has zero advance, so a
correctly computed row is exactly as wide as its expected text (data-em, computed here from the
font's own advances), and a row whose result is missing or different has another width.
"correct-or-blank" rows (strict font across a shaping-run split) pass with either the correct
result or no result, never with anything else.
The page reports its results to the local test server (run_browsers.py) and shows a banner.

For a `=?` font (v3 item 2.8, D57: the default since v3.0) every expected
rendering marks the recognised '=' without a result as `=?` (one more 0.6 em cell), and QMARK_ROWS are added:
over-limit operands followed by text, next to the same line within the limit, so the width of each state
(and the shift of the text after it) is measured. A main build writes the page unchanged.

Usage: python3 tests/browser/make_test_page.py
"""

import html
import os
import sys

from fontTools.ttLib import TTFont

BROWSER_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BROWSER_DIR))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402

PAGE_PATH = os.path.join(BROWSER_DIR, "test.html")
CHECK_WIDTH = "width"
CHECK_VISUAL = "visual"
CHECK_NOT_WEBKIT = "width-not-webkit"  # documented WebKit limitation: width-checked in Chrome/Firefox only
CHECK_CORRECT_OR_BLANK = "correct-or-blank"
LONGEST = "9" * constants.DEFAULT_MAX_DIGITS
REGULAR = constants.STYLE_REGULAR
STRICT = constants.STYLE_STRICT
# Pseudo style: the Regular font read with the remainder-form feature (ss02); its oracle is the remainder form.
REGULAR_REMAINDER = "regular-remainder"
REMAINDER_FORM_CSS_CLASS = "ss02"
STYLE_CSS_CLASS = {REGULAR: "", STRICT: "strict", REGULAR_REMAINDER: ""}
# Documented engine behaviour, verified on the screenshots. In these engines the row is measured
# and classified (correct / no result / other) but reported as a known limitation, not a pass.
WEBKIT_ENGINES = ("webkit", "safari")
FIREFOX_ENGINES = ("firefox",)
# WebKit line layout measures each word separately while the painter shapes the whole run: the
# painted result is right, the box width is the width of the separately shaped words.
KNOWN_WEBKIT_WORD_WIDTHS = WEBKIT_ENGINES
# Firefox's word cache splits a run at NBSP when the run has no U+0020: the font sees each word alone.
KNOWN_FIREFOX_NBSP_SPLIT = FIREFOX_ENGINES
# WebKit and Firefox split the shaping run at a zero width space (and WebKit at a soft hyphen): the
# loose font then sees "29+871=" alone and shows 900 under "1". Same class of limit as the NBSP
# split; the Strict font shows nothing there (rows below). Chrome keeps the run and shows 1000.
KNOWN_SOFT_HYPHEN_SPLIT = WEBKIT_ENGINES
KNOWN_ZERO_WIDTH_SPACE_SPLIT = WEBKIT_ENGINES + FIREFOX_ENGINES
# WebKit measures U+3000 wider than its glyph (the painted line is right: no result).
KNOWN_WEBKIT_IDEOGRAPHIC_SPACE_WIDTH = WEBKIT_ENGINES

# (source text, extra CSS class, inner HTML override or None, check mode, note[, style[, known engines]])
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
    ("22/7=", "", None, CHECK_WIDTH, "repeating decimal, barred digits (D55)"),
    ("22/7=", REMAINDER_FORM_CSS_CLASS, None, CHECK_WIDTH, "ss02: remainder form 3r1 (D55)", REGULAR_REMAINDER),
    ("17/5= 1/7=", REMAINDER_FORM_CSS_CLASS, None, CHECK_WIDTH, "ss02: two remainder forms (D55)",
     REGULAR_REMAINDER, KNOWN_WEBKIT_WORD_WIDTHS),
    ("84\u00f74=", "", None, CHECK_WIDTH, "exact division"),
    ("3/7=", "", None, CHECK_WIDTH, "quotient 0"),
    ("7\u00f70=", "", None, CHECK_WIDTH, "division by zero"),
    (f"{LONGEST}\u00f77=", "", None, CHECK_WIDTH, "20-digit dividend"),
    ("1+2=3", "", None, CHECK_WIDTH, "untouched: = then digit"),
    ("1.5+2=", "", None, CHECK_WIDTH, "decimal (D-SYNTAX)"),
    ("1.50+2.5=", "", None, CHECK_WIDTH, "decimal: scale of the longest fraction (D-SYNTAX)"),
    ("0.1+0.2=", "", None, CHECK_WIDTH, "exact decimal (D-SYNTAX)"),
    # WebKit paints these right (checked on the screenshot) but measures the leading space as its own word.
    (" -1.25-0.75=", "", None, CHECK_WIDTH, "negative first operand, negative decimal result (D-SYNTAX)", REGULAR,
     KNOWN_WEBKIT_WORD_WIDTHS),
    (" -3+5=", "", None, CHECK_WIDTH, "negative first operand after a space (D-SYNTAX)", REGULAR,
     KNOWN_WEBKIT_WORD_WIDTHS),
    ("-3+5=", "", None, CHECK_WIDTH, "untouched: a sign at the run start (RT5-B1, D54)"),
    ("5\u00a0-1.5+2=", "", None, CHECK_WIDTH, "untouched: NBSP then a signed chain (RT5-B1, Firefox split)"),
    (" (2+3) -3+5=", "", None, CHECK_WIDTH, "untouched: operand end, space, signed chain (RT5-A1)"),
    ("\u03c0-3+5=", "", None, CHECK_WIDTH, "untouched: covered Greek letter before the sign (RT5-A2)"),
    ("1\uff0c000+1=", "", None, CHECK_WIDTH, "untouched: full-width comma separator (RT5-A3)"),
    (" 7-9=(-2)", "", None, CHECK_WIDTH, "untouched: written answer in brackets (RT5-A4)"),
    ("10\u22122\u22123=", "", None, CHECK_WIDTH, "U+2212 chain (D-SYNTAX)"),
    ("10-2-3=", "", None, CHECK_WIDTH, "untouched: two ASCII hyphens (D-SYNTAX hyphen guard)"),
    ("2024-12-23=", "", None, CHECK_WIDTH, "untouched: ISO date (D-SYNTAX hyphen guard)"),
    ("3-5=-2", "", None, CHECK_WIDTH, "untouched: signed answer written (D42)"),
    ("1+2+3+4+5=", "", None, CHECK_WIDTH, "untouched: 5 operands (M = 4)"),
    ("1.123456789+1=", "", None, CHECK_WIDTH, "untouched: 9 fraction digits (F = 8)"),
    ("12\u00d734=", "", None, CHECK_WIDTH, "2-digit multiplier (grid, D43)"),
    ("512*512=", "", None, CHECK_WIDTH, "3 x 3 digits (grid, D43)"),
    (f"{LONGEST}\u00d7{LONGEST}=", "", None, CHECK_WIDTH, "20 x 20 digits: the full grid"),
    (f"1\u00d7{LONGEST}9=", "", None, CHECK_WIDTH, "untouched: 21-digit multiplier"),
    ("1+2+3=", "", None, CHECK_WIDTH, "chain (D-SYNTAX)"),
    ("1-2+3-4=", "", None, CHECK_WIDTH, "4-operand chain (D-SYNTAX)"),
    ("123456789012345678901+1=", "", None, CHECK_WIDTH, "untouched: 21 digits"),
    ("12+30= 7-9= 6\u00d77= 85\u00f74=", "", None, CHECK_WIDTH, "several per line ('= 7' guards the first ones)",
     REGULAR, KNOWN_WEBKIT_WORD_WIDTHS),
    ("1+1=\u00a02+2=", "", None, CHECK_WIDTH, "NBSP separator", REGULAR, KNOWN_FIREFOX_NBSP_SPLIT),
    ("total 64+36= ok", "", None, CHECK_WIDTH, "inside text"),
    ("250+750=", "spaced", None, CHECK_VISUAL, "letter-spacing: 2px"),
    ("250+750=", "no-calt", None, CHECK_WIDTH, "calt off (lookups are rlig-only)"),
    ("12+30=", "", '<span lang="ar">12+30=</span>', CHECK_WIDTH, "lang=ar: result printed once (D25)"),
    ("\u0645\u0631\u062d\u0628\u0627 12+30=", "",
     '<span lang="ar"><span dir="rtl">\u0645\u0631\u062d\u0628\u0627</span> 12+30=</span>', CHECK_VISUAL,
     "Arabic word before, lang=ar: 42 printed once (D25)"),
    ("\u0645\u0631\u062d\u0628\u0627 12+30= \u0645\u0631\u062d\u0628\u0627", "",
     '<span lang="ar"><span dir="rtl">\u0645\u0631\u062d\u0628\u0627</span> 12+30= '
     '<span dir="rtl">\u0645\u0631\u062d\u0628\u0627</span></span>', CHECK_VISUAL,
     "Arabic words around, lang=ar: 42 printed once (D25)"),
    ("250+750=", "no-ligatures", None, CHECK_WIDTH, "font-variant-ligatures: none"),
    ("250+750=", "speed", None, CHECK_WIDTH, "text-rendering: optimizeSpeed"),
    ("31415926535-27182818284=", "colored", None, CHECK_WIDTH, "colour"),
    ("12\u00d79=", "", "<span>12</span>\u00d7<span>9</span>=", CHECK_NOT_WEBKIT, "split across spans (not WebKit)"),
    ("3-5=", "break-normal", None, CHECK_NOT_WEBKIT, "word-break: normal (WebKit splits after -)"),
    ("12+34=", "", "<b>12+34=</b>", CHECK_VISUAL, "synthetic bold"),
    ("129+871=", "small", None, CHECK_VISUAL, "12px"),
    ("12+30=", "", '<span dir="rtl">\u05e9\u05dc\u05d5\u05dd <bdi dir="ltr">12+30=</bdi></span>',
     CHECK_VISUAL, "RTL text, isolated"),
    # Red-team RT1 regressions (loose Regular font): no result, never a shorter operand.
    ("1 000+1=", "", None, CHECK_WIDTH, "RT1: thousands space", REGULAR, KNOWN_WEBKIT_WORD_WIDTHS),
    ("1\u00a0000+1=", "", None, CHECK_WIDTH, "RT1: thousands NBSP", REGULAR, KNOWN_FIREFOX_NBSP_SPLIT),
    ("1\u202f000+1=", "", None, CHECK_WIDTH, "RT1: thousands NNBSP"),
    ("0x10+1=", "", None, CHECK_WIDTH, "RT1: hex"),
    ("4:30+1=", "", None, CHECK_WIDTH, "RT1: time"),
    ("1e5+1=", "", None, CHECK_WIDTH, "RT1: exponent"),
    ("l29+871=", "", None, CHECK_WIDTH, "RT1: letter l"),
    ("1\uff129+871=", "", None, CHECK_WIDTH, "RT1: full-width digit"),
    ("2+2= 5", "", None, CHECK_WIDTH, "RT1: = space digit", REGULAR, KNOWN_WEBKIT_WORD_WIDTHS),
    ("1+1==2", "", None, CHECK_WIDTH, "RT1: =="),
    # Red-team RT4-A misreads: other spaces, not-equal signs, operator chains, written answers.
    ("1\u2002000+1=", "", None, CHECK_WIDTH, "RT4: thousands EN SPACE"),
    ("1\u2009000+1=", "", None, CHECK_WIDTH, "RT4: thousands THIN SPACE"),
    ("1\u3000000+1=", "", None, CHECK_WIDTH, "RT4: thousands IDEOGRAPHIC SPACE", REGULAR,
     KNOWN_WEBKIT_IDEOGRAPHIC_SPACE_WIDTH),
    ("1\u205f000+1=", "", None, CHECK_WIDTH, "RT4: thousands MEDIUM MATH SPACE"),
    ("2+2=\u20035", "", None, CHECK_WIDTH, "RT4: = EM SPACE digit"),
    ("1+1=\u30002+2=", "", None, CHECK_WIDTH, "RT4: IDEOGRAPHIC SPACE separator"),
    ("2+2\u22605", "", None, CHECK_WIDTH, "RT4: not-equal sign"),
    ("2+2=\u03385", "", None, CHECK_WIDTH, "RT4: = + combining long solidus"),
    ("3\u226e2+1=", "", None, CHECK_WIDTH, "RT4: not-less-than"),
    ("1 + 2*3=", "", None, CHECK_WIDTH, "RT4: operator, space, A", REGULAR, KNOWN_WEBKIT_WORD_WIDTHS),
    ("2\u00b73+4=", "", None, CHECK_WIDTH, "RT4: middle dot"),
    ("10\u20133+2=", "", None, CHECK_WIDTH, "RT4: en dash"),
    ("5+3=$9", "", None, CHECK_WIDTH, "RT4: = currency digit"),
    ("3-5=\u20132", "", None, CHECK_WIDTH, "RT4: = en dash digit"),
    ("\u221a4+1=", "", None, CHECK_WIDTH, "RT4: square root"),
    ("1\u00ad29+871=", "", None, CHECK_CORRECT_OR_BLANK, "RT4: soft hyphen in A (WebKit splits)", REGULAR,
     KNOWN_SOFT_HYPHEN_SPLIT),
    ("1\u200b29+871=", "", None, CHECK_CORRECT_OR_BLANK, "RT4: zero width space in A (WebKit, Firefox split)",
     REGULAR, KNOWN_ZERO_WIDTH_SPACE_SPLIT),
    ("\U0001d7cf29+871=", "", None, CHECK_WIDTH, "RT4: math bold digit"),
    (" 2+2=5+1=", "", None, CHECK_WIDTH, "RT4: earlier equation's = is no start marker", STRICT),
    (" 1+1=2+2=", "", None, CHECK_WIDTH, "RT4: = after digit", STRICT),
    ("=1\u00ad29+871=", "", None, CHECK_CORRECT_OR_BLANK, "strict: soft hyphen in A", STRICT),
    ("=1\u200b29+871=", "", None, CHECK_CORRECT_OR_BLANK, "strict: zero width space in A", STRICT),
    # Strict font: needs a space or '=' before A in the same run.
    ("=129+871=", "", None, CHECK_WIDTH, "strict: = sentinel", STRICT),
    ("129+871=", "", None, CHECK_WIDTH, "strict: start of run -> nothing", STRICT),
    ("total 64+36= ok", "", None, CHECK_WIDTH, "strict: space before A", STRICT, KNOWN_WEBKIT_WORD_WIDTHS),
    ("=3-5= =12\u00d79= =17/5=", "", None, CHECK_WIDTH, "strict: several", STRICT),
    (f"={LONGEST}+{LONGEST}=", "", None, CHECK_WIDTH, "strict: 20+20 digits", STRICT),
    ("=-3.5+1.25=", "", None, CHECK_WIDTH, "strict: = sentinel before a sign (D-SYNTAX)", STRICT),
    ("-3+5=", "", None, CHECK_WIDTH, "strict: start of run -> nothing (D-SYNTAX)", STRICT),
    ("=129+871=", "", '=<span class="red">1</span>29+871=', CHECK_CORRECT_OR_BLANK,
     "strict: colour span in A (Safari splits)", STRICT),
    ("=129+871=", "", '=<span style="font-size:1.0001em">1</span>29+871=', CHECK_CORRECT_OR_BLANK,
     "strict: size change in A (all split)", STRICT),
    ("=129+871=", "", '=1<wbr>29+871=', CHECK_CORRECT_OR_BLANK, "strict: wbr in A", STRICT),
    ("=129+871=", "", '=12<a href="#">9</a>+871=', CHECK_CORRECT_OR_BLANK, "strict: link in A", STRICT),
    ("=1 000+1=", "", None, CHECK_WIDTH, "strict: thousands space", STRICT),
    ("=1\u00a0000+1=", "", None, CHECK_WIDTH, "strict: thousands NBSP (no result even when split)", STRICT),
]

# v3 item 2.8 (`=?` fonts only): `=?` states and the same lines within the limit, with text after them.
QMARK_TAIL_TEXT = " end"
QMARK_ROWS = [
    ("3\u00d7" + "7" * constants.DEFAULT_MAX_DIGITS + "=" + QMARK_TAIL_TEXT, "", None, CHECK_WIDTH,
     "qmark: x within the limit, text after it"),
    ("3\u00d7" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "=" + QMARK_TAIL_TEXT, "", None, CHECK_WIDTH,
     "qmark: x with B over N digits shows =?"),
    ("9" * constants.DEFAULT_ADDSUB_DIGITS + "+1=" + QMARK_TAIL_TEXT, "", None, CHECK_WIDTH,
     "qmark: + within the limit"),
    ("9" * (constants.DEFAULT_ADDSUB_DIGITS + 1) + "+1=" + QMARK_TAIL_TEXT, "", None, CHECK_WIDTH,
     "qmark: + over W digits shows =?"),
    ("8" * (constants.DEFAULT_MAX_DIGITS + 1) + "\u00d75=" + QMARK_TAIL_TEXT, "", None, CHECK_WIDTH,
     "qmark: x with A over N digits is not recognised (bare =)"),
    ("2+2=5 x1=? 2024-12-23=", "", None, CHECK_WIDTH, "qmark: written answer, typed ?, date: never marked"),
    ("=3\u00d7" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "=" + QMARK_TAIL_TEXT, "", None, CHECK_WIDTH,
     "qmark strict: B over N digits shows =?", STRICT),
    ("=3\u00d7" + "7" * constants.DEFAULT_MAX_DIGITS + "=" + QMARK_TAIL_TEXT, "", None, CHECK_WIDTH,
     "qmark strict: within the limit", STRICT),
]


def font_has_qmark():
    """Return True if the built Regular font is a `=?` font (its display map lists `=?` glyphs)."""
    try:
        return testlib.has_qmark(testlib.load_display_map(constants.font_paths(REGULAR)["display_map"])[1])
    except Exception as error:
        raise RuntimeError(f"font_has_qmark failed: {error}") from error


def font_qmark_cells():
    """Return the cells the `=?` mark of the built `=?` font adds (wide 1, stacked 0; 0 without the mark)."""
    try:
        return testlib.qmark_cells(testlib.load_display_map(constants.font_paths(REGULAR)["display_map"])[1])
    except Exception as error:
        raise RuntimeError(f"font_qmark_cells failed: {error}") from error


# v3 item 2.1 (multi-digit division builds only, option (c)): exact, repeating and cut decimals, and the ss02
# remainder form of a two-digit divisor.
DIV_ROWS = [
    ("1000/37=", "", None, CHECK_WIDTH, "div grid: repeating decimal 27.0(27)"),
    ("1/97=", "", None, CHECK_WIDTH, "div grid: cut after 8 digits, marker \u2026"),
    ("17/50=", "", None, CHECK_WIDTH, "div grid: exact decimal"),
    ("84/12= 5/00=", "", None, CHECK_WIDTH, "div grid: integer result and zero divisor"),
    ("1000/37=", REMAINDER_FORM_CSS_CLASS, None, CHECK_WIDTH, "div grid ss02: remainder form 27r1",
     REGULAR_REMAINDER),
    ("=1/97= =1000/37=", "", None, CHECK_WIDTH, "div grid strict: cut and repeating", STRICT),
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
    font-display: block;
  }}
  @font-face {{
    font-family: "GlyphCalc Strict";
    src: url("../../fonts/GlyphCalc-Strict.woff2") format("woff2");
    font-display: block;
  }}
  body {{ margin: 12px; background: #fff; color: #111; font-family: Helvetica, Arial, sans-serif; }}
  h1 {{ font-size: 16px; margin: 0 0 6px; }}
  #banner {{ font-size: 22px; font-weight: bold; padding: 6px 10px; margin-bottom: 8px; background: #eee; }}
  #banner.pass {{ background: #d9f7df; color: #05651c; }}
  #banner.fail {{ background: #ffd6d6; color: #9c0000; }}
  table {{ border-collapse: collapse; }}
  td {{ padding: 1px 8px; border-bottom: 1px solid #ddd; vertical-align: middle; white-space: nowrap; }}
  td.number {{ color: #888; font-size: 11px; }}
  /* research/03 rule 4.2.1, plus word-break: keep-all (WebKit splits shaping after '-'). */
  .calc {{ font-family: "GlyphCalc", Helvetica, sans-serif; font-size: 22px; white-space: pre;
          unicode-bidi: isolate; overflow-wrap: normal; word-break: keep-all; letter-spacing: normal;
          text-transform: none; }}
  .calc.strict {{ font-family: "GlyphCalc Strict", Helvetica, sans-serif; }}
  .red {{ color: #c00; }}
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
  .ss02 {{ font-feature-settings: "ss02"; }}
  .colored {{ color: #c0392b; }}
  .small {{ font-size: 12px; }}
</style>
</head>
<body>
<div id="banner">waiting for fonts...</div>
<h1>GlyphCalc (N = {max_digits}), Regular and Strict: left = font output, green = oracle; width rows are measured automatically</h1>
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
    const summary = {{ passed: 0, total: 0, failures: [], known: [] }};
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
        const expectedWidth = parseFloat(row.dataset.em ?? "0") * fontSize;
        const blankWidth = parseFloat(row.dataset.blankEm ?? "0") * fontSize;
        const measuredWidth = calcElement.getBoundingClientRect().width;
        const isCorrect = Math.abs(measuredWidth - expectedWidth) <= TOLERANCE_PX;
        const isBlank = Math.abs(measuredWidth - blankWidth) <= TOLERANCE_PX;
        const isPass = isCorrect || (row.dataset.check === "correct-or-blank" && isBlank);
        const knownEngines = (row.dataset.known ?? "").split(",").filter((engine) => engine);
        if (knownEngines.includes(BROWSER_NAME) && !isCorrect) {{
          const verdict = isBlank ? "no result" : "other width";
          summary.known.push(`row ${{row.dataset.index}}: ${{verdict}}`);
          statusCell.textContent = `KNOWN (${{verdict}})`;
          return;
        }}
        summary.total += 1;
        if (isPass) {{
          summary.passed += 1;
        }} else {{
          summary.failures.push(`row ${{row.dataset.index}}: ${{measuredWidth.toFixed(1)}}px != ${{expectedWidth.toFixed(1)}}px`);
        }}
        const passLabel = isCorrect ? "PASS" : "PASS (no result)";
        statusCell.textContent = isPass ? passLabel : `FAIL ${{measuredWidth.toFixed(0)}}/${{expectedWidth.toFixed(0)}}`;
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
      (summary.known.length ? `, ${{summary.known.length}} known engine limitations` : "") +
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
    await document.fonts.load('22px "GlyphCalc"', "0=");
    await document.fonts.load('22px "GlyphCalc Strict"', "0=");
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


def advance_table():
    """Return a dict character -> advance in em, read from the built Regular font."""
    try:
        font = TTFont(constants.TTF_PATH)
        character_map = font.getBestCmap()
        metrics = font["hmtx"].metrics
        return {chr(codepoint): metrics[glyph_name][0] / constants.UNITS_PER_EM
                for codepoint, glyph_name in character_map.items()}
    except Exception as error:
        raise RuntimeError(f"advance_table failed: {error}") from error


def text_width_em(text, advances):
    """Return the advance width of a rendering in em (result characters are 0.6 em each; default
    ignorables such as SHY and ZWSP are not drawn and count 0).

    Args:
        text: visible text.
        advances: from advance_table.
    """
    try:
        return round(sum(0 if testlib.is_default_ignorable(character)
                         else advances.get(character, constants.ADVANCE_WIDTH / constants.UNITS_PER_EM)
                         for character in text), 4)
    except Exception as error:
        raise RuntimeError(f"text_width_em failed: {error}") from error


def build_row(index, row, oracles, advances, qmark=False, qmark_cells=1):
    """Return the HTML of one table row.

    Args:
        index: 1-based row number.
        row: tuple (source, css class, inner html override, check mode, note[, style]).
        oracles: dict style -> testlib.Oracle.
        advances: from advance_table.
        qmark: the fonts are a `=?` font: a recognised '=' without a result shows `=?`.
        qmark_cells: cells the mark adds (wide: the '?' takes one 0.6 em cell, like the '?' character;
            stacked: 0, the '?' sits above the '=').
    """
    try:
        source, css_class, inner_html, check_mode, note = row[:5]
        style_name = row[5] if len(row) > 5 else REGULAR
        known_engines = row[6] if len(row) > 6 else ()
        if qmark:
            expected = testlib.qmark_width_text(oracles[style_name].render(source, mark_qmark=True), qmark_cells)
        else:
            expected = testlib.expected_rendering(source, oracles[style_name])
        content = inner_html if inner_html is not None else html.escape(source)
        classes = " ".join(part for part in ("calc", STYLE_CSS_CLASS[style_name], css_class) if part)
        return (
            f'<tr data-index="{index}" data-check="{check_mode}" data-expected="{html.escape(expected)}" '
            f'data-em="{text_width_em(expected, advances)}" data-blank-em="{text_width_em(source, advances)}" '
            f'data-known="{",".join(known_engines)}">'
            f'<td class="number">{index}</td><td><span dir="ltr" class="{classes}">{content}</span></td>'
            f'<td class="expected">{html.escape(expected)}</td><td class="note">{html.escape(note)}</td>'
            f'<td class="status"></td></tr>'
        )
    except Exception as error:
        raise RuntimeError(f"build_row({index}) failed: {error}") from error


def main():
    """Write the test page next to this script."""
    try:
        oracles = {
            REGULAR: testlib.build_oracle_pattern(testlib.default_widths(), constants.BOUNDARY_LOOSE),
            STRICT: testlib.build_oracle_pattern(testlib.default_widths(), constants.BOUNDARY_STRICT),
            REGULAR_REMAINDER: testlib.build_oracle_pattern(
                testlib.default_widths(), constants.BOUNDARY_LOOSE,
                division_form=constants.DIVISION_FORM_REMAINDER),
        }
        advances = advance_table()
        qmark = font_has_qmark()
        qmark_cells = font_qmark_cells()
        div_build = testlib.fonts_div_digits() > 1
        rows = ROWS + (QMARK_ROWS if qmark else []) + (DIV_ROWS if div_build else [])
        rows_html = "\n".join(build_row(index + 1, row, oracles, advances, qmark, qmark_cells)
                              for index, row in enumerate(rows))
        with open(PAGE_PATH, "w", encoding="utf-8") as page_file:
            page_file.write(PAGE_TEMPLATE.format(rows=rows_html, max_digits=constants.DEFAULT_MAX_DIGITS))
        print(f"wrote {PAGE_PATH} ({len(rows)} rows{', =? font' if qmark else ''}{', division grid' if div_build else ''})")
        return 0
    except Exception as error:
        raise RuntimeError(f"make_test_page main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
