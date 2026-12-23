"""RT4 red team A: text-level misreads and policy holes in GlyphCalc (v2, D43 build).

Reproduces every finding of research/RT4-A-misreads.md. For each input line it shapes the
Regular and the Strict font with uharfbuzz and prints what a reader SEES (``visual``), the
testlib decoder's text and the Oracle's expected line. Strict is also shaped with a leading
space, because Strict only computes after a space or '=' (its start marker).

The visual decoder differs from testlib.decode_glyphs in two places, on purpose:
  * the generic combining-mark glyph is shown as U+0304 (a bar above), which is what it draws;
    testlib instead restores the precomposed source character (it prints the '\u2260' that the
    screen no longer shows);
  * a hidden default-ignorable that HarfBuzz merged into a neighbour's cluster is shown as
    nothing (testlib shows the cluster's first character, e.g. '2+2==5' for '2+2=\u200d5').

Results are wrapped in \u27e6 \u27e7 (underlined on screen).

Usage (from the repository root):
    python3 research/artifacts/rt4/attack_a.py                 # uharfbuzz, compare with the record
    python3 research/artifacts/rt4/attack_a.py --record        # rewrite attack_a-observed.json
    python3 research/artifacts/rt4/attack_a.py --hb-versions   # also the six HarfBuzz builds
    python3 research/artifacts/rt4/attack_a.py --browser-page  # write an HTML page of the key lines
    python3 research/artifacts/rt4/attack_a.py --screenshots   # page + headless Chrome / Firefox PNGs
"""

import argparse
import base64
import html
import json
import os
import subprocess
import sys
import tempfile

ARTIFACT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.dirname(os.path.dirname(os.path.dirname(ARTIFACT_DIR)))
GLYPHCALC_DIR = os.path.join(REPO_DIR, "glyphcalc")
TESTS_DIR = os.path.join(GLYPHCALC_DIR, "tests")
sys.path.insert(0, TESTS_DIR)
sys.path.insert(0, os.path.join(GLYPHCALC_DIR, "src"))
sys.path.insert(0, os.path.join(TESTS_DIR, "hb_versions"))

import constants  # noqa: E402
import testlib  # noqa: E402

STYLE_REGULAR = "Regular"
STYLE_STRICT = "Strict"
STYLES = (STYLE_REGULAR, STYLE_STRICT)
STRICT_SPACED = "Strict+space"
COLUMNS = (STYLE_REGULAR, STYLE_STRICT, STRICT_SPACED)
BOUNDARY_OF_STYLE = {STYLE_REGULAR: constants.BOUNDARY_LOOSE, STYLE_STRICT: constants.BOUNDARY_STRICT}
FONT_FILE_PATTERN = os.path.join(GLYPHCALC_DIR, "fonts", "GlyphCalc-{style}.{extension}")
DISPLAY_FILE_PATTERN = os.path.join(GLYPHCALC_DIR, "build", "GlyphCalc-{style}.display.json")
EXTENSION_TTF = "ttf"
EXTENSION_WOFF2 = "woff2"
OBSERVED_PATH = os.path.join(ARTIFACT_DIR, "attack_a-observed.json")
HB_VERSIONS = ("2.6.4", "3.4.0", "8.0.0", "11.0.0", "14.2.1", "15.2.0")
# The six patched HarfBuzz drivers are built in the main checkout (tests/hb_versions/build/bin);
# a worktree has none, so look in the worktree first and then in the main checkout.
HB_BIN_CANDIDATES = (
    os.path.join(TESTS_DIR, "hb_versions", "build", "bin"),
    os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(REPO_DIR))), "glyphcalc", "tests",
                 "hb_versions", "build", "bin"),
)
VISUAL_MARK = "\u0304"      # the generic combining-mark glyph draws a short bar above its base
LEADING_SPACE = " "
STATUS_REPRODUCED = "REPRODUCED"
STATUS_CHANGED = "CHANGED"
STATUS_NEW = "NEW"
ABORTED_TEXT = "<ABORT>"
KEY_VISUAL = "visual"
KEY_DECODED = "decoded"
KEY_ORACLE = "oracle"
PAGE_NAME = "attack_a-page.html"
SCREENSHOT_PATTERN = "attack_a-{browser}.png"
BROWSER_CHROME = "chrome"
BROWSER_FIREFOX = "firefox"
WINDOW_WIDTH = 1100

# Every finding: id, short title, classification, and the exact input lines (Python escapes in
# the report). "page" marks the lines that also go on the browser page.
FINDINGS = (
    {
        "id": "RT4-A1", "classification": "ORACLE-GAP (wrong-looking, both fonts, every engine)",
        "title": "operator, spaces, then A: the right operand of a pending operation is computed alone",
        "lines": ("1 + 2*3=", "10 - 3+2=", "1 + 2+3=", "100 - 20+5=", "8 / 2+2=", "8 \u00f7 2+2=",
                  "2 \u00d7 3+4=", "2 * 3+4=", "- 5+3=", "\u2212 5+3=", "1 +\u00a02*3=", "2*3 + 4*5=",
                  "=1 + 2*3=", "2 x 3+4="),
        "page": ("1 + 2*3=", "10 - 3+2=", "100 - 20+5=", "- 5+3="),
    },
    {
        "id": "RT4-A2", "classification": "WRONG (HarfBuzz engines incl. Chrome; Firefox/CoreText unaffected)",
        "title": "U+2260 '\u2260' is decomposed by HarfBuzz into '=' + U+0338; the font computes after it "
                 "and draws the slash as its generic bar",
        "lines": ("2+2\u22605", "1+1\u22603", "2\u00d73\u22605", "x\u22601+1=", "2+2\u2260",
                  "2+2=\u03385", "1+1\u2260 3", "3\u226e2+1=", "a\u2260b"),
        "page": ("2+2\u22605", "1+1\u22603", "2\u00d73\u22605", "a\u2260b"),
    },
    {
        "id": "RT4-A3", "classification": "ORACLE-GAP (Regular wrong-looking; Strict no result)",
        "title": "uncovered look-alike operators and separators end the run, so the rest is computed",
        "lines": ("2\u00b73+4=", "2\u22c53+4=", "2\u22193+4=", "2\u22173+4=", "2\u27153+4=",
                  "10\u20133+2=", "10\u20143+2=", "10\u20123+2=", "10\u20113+2=", "10\u20103+2=",
                  "10\ufe633+2=", "10\uff0d3+2=", "1\u20442+1=", "3\u22154+1=", "1\uff0b2+3=",
                  "2\u00b75+1=", "1\u02bc000+1=", "1+2\uff1d3+4="),
        "page": ("2\u00b73+4=", "2\u22c53+4=", "10\u20133+2=", "1\u20442+1=", "2\u00b75+1="),
    },
    {
        "id": "RT4-A4", "classification": "ORACLE-GAP (both fonts; D42 recurrence)",
        "title": "a written answer after '=' that starts with a non-ASCII minus, a currency sign, a "
                 "bracket, a comparison or a decimal comma is not a guard",
        "lines": ("3-5=\u20132", "7-9= \u20132", "3-5=\u20112", "3-5=\u20122", "3-5=\u20142",
                  "3-5=\ufe632", "3-5=\uff0d2", "5+3=$9", "5+3= $9", "5+3=\u20ac9", "5+3= \u20ac9",
                  "2+2=\u00a35", "2+2=(5)", "2+2=#5", "2+2=,5", "2+2=\u00b75", "1+1=>2", "2+2=<3",
                  "2+2=~5", "2+2=/=5", "3*4=$12"),
        "page": ("3-5=\u20132", "7-9= \u20132", "5+3=$9", "5+3= \u20ac9", "1+1=>2", "2+2=,5"),
    },
    {
        "id": "RT4-A5", "classification": "WRONG-LOOKING glyphs (both fonts; computes in Regular)",
        "title": "the text glyphs O, l and S are drawn exactly like 0, 1 and 5 (B like 8), so a letter "
                 "after the result reads as more result digits",
        "lines": ("2+2=O", "2+2=OK", "5+5=lO", "1+1=S", "2+2=lb", "0O 1l 5S 8B 6b"),
        "page": ("0O 1l 5S 8B 6b", "2+2=O", "2+2=OK", "5+5=lO", "1+1=S"),
    },
    {
        "id": "RT4-A6", "classification": "INCONSISTENT (HarfBuzz guards; Firefox / CoreText split the run)",
        "title": "space characters outside SPACE_LIKE_CHARS (U+2000-2006, U+205F, U+3000) become the space "
                 "glyph in HarfBuzz but fall back to another font elsewhere",
        "lines": ("1\u2002000+1=", "1\u2003000+1=", "1\u2005000+1=", "1\u205f000+1=", "1\u3000000+1=",
                  "2+2=\u20035", "2+2=\u30005", "2+2=\u20025"),
        "page": ("1\u2002000+1=", "2+2=\u20035", "2+2=\u30005"),
    },
    {
        "id": "RT4-A7", "classification": "ORACLE-GAP (both fonts)",
        "title": "a TAB is not a space: '=' TAB digit computes, digit TAB A computes",
        "lines": ("2+2=\t5", "1\t000+1=", "7+5=\t12"),
        "page": ("2+2=\t5", "1\t000+1="),
    },
    {
        "id": "RT4-A8", "classification": "INCONSISTENT / ORACLE-GAP (Strict only)",
        "title": "Strict's '=' start marker computes the last link of a run-on chain",
        "lines": ("2+2=5+1=", "1+1=2+3=", "2\u00d73=6\u00d74=", "3*4=12+5=", "3+4=9+1="),
        "page": (" 2+2=5+1=", " 1+1=2+3="),
    },
    {
        "id": "RT4-A9", "classification": "ORACLE-GAP (Regular only; Strict no result)",
        "title": "digits the font does not cover (mathematical, Devanagari, circled) end the run in front of A",
        "lines": ("\U0001d7cf29+871=", "\U0001d7d929+871=", "\u09673+4=", "\u24603+4=", "\u00b93+4=",
                  "1\ufe0f\u20e32+3="),
        "page": ("\U0001d7cf29+871=",),
    },
    {
        "id": "RT4-A10", "classification": "ORACLE-GAP (both fonts, rare input)",
        "title": "a combining mark right after '=' (CGJ, strikethrough) does not guard it",
        "lines": ("2+2=\u034f5", "1+1=\u03365", "1+1=\u0301"),
        "page": ("2+2=\u034f5",),
    },
    {
        "id": "RT4-A11", "classification": "TEST-TOOL (no font change)",
        "title": "testlib/Oracle model default-ignorables as run boundaries; HarfBuzz keeps and skips them",
        "lines": ("1\u200b29+871=", "12\u00ad9+871=", "12\u200e9+871=", "2+2=\u200b5", "2+2=\u200d5",
                  "2+2=\ufe0f5", "2+2=\u20605", "129+871=\u200e5"),
        "page": (),
    },
    {
        "id": "RT4-NOT-A-BUG", "classification": "NOT-A-BUG (argued in the report)",
        "title": "checked and found acceptable",
        "lines": ("1920\u00d71080=", "2x3=", "3\u00d74\u00d75=", "2\u00d7-3=", "1e5\u00d72=", "4\u00d74 = 16",
                  "16:9=", "$5+3=", "\u20ac5+3=", "5+5=10kg", "2*3=6m", "1/2=", "3/4=", "9-5=",
                  "2026-12-23=", "192.168.1.1+1=", "a[1+1=]", "1+1==2", "2>=1+1=", "x=12+3=",
                  "1,000,000\u00d72=", "1 000 000\u00d72=", "1_000\u00d72=",
                  "99999999999999999999\u00d799999999999999999999=", "0000000000000000000001\u00d72=",
                  "12\u00d734= 56", "2+2= 3*12=", "\u202e=178+921", "\u202e129+871=", "0\u00d75=",
                  "2+2=?", "7+5= ____"),
        "page": ("\u202e=178+921", "\u202e129+871="),
    },
)


def font_path(style, extension=EXTENSION_TTF):
    """Return the path of one shipped font file.

    Args:
        style: STYLE_REGULAR or STYLE_STRICT.
        extension: EXTENSION_TTF or EXTENSION_WOFF2.
    """
    try:
        return FONT_FILE_PATTERN.format(style=style, extension=extension)
    except Exception as error:
        raise RuntimeError(f"font_path({style}, {extension}) failed: {error}") from error


def load_engines():
    """Return {style: (HarfBuzzShaper, display map, Oracle)} for both fonts."""
    try:
        engines = {}
        for style in STYLES:
            shaper = testlib.HarfBuzzShaper(font_path(style))
            widths, display_map = testlib.load_display_map(DISPLAY_FILE_PATTERN.format(style=style))
            oracle = testlib.Oracle(widths, BOUNDARY_OF_STYLE[style])
            engines[style] = (shaper, display_map, oracle)
        return engines
    except Exception as error:
        raise RuntimeError(f"load_engines failed: {error}") from error


def visual_decode(glyph_names, clusters, text, display_map):
    """Return what a reader sees for one shaped line (results wrapped in the result markers).

    Args:
        glyph_names: shaped glyph names.
        clusters: cluster per glyph.
        text: the input line.
        display_map: glyph name -> displayed text (from testlib.load_display_map).
    """
    try:
        result_glyphs = display_map.get(testlib.RESULT_GLYPHS_KEY, frozenset())
        pieces = []
        inside_result = False
        for glyph_name, cluster in zip(glyph_names, clusters):
            is_result = glyph_name in result_glyphs
            if is_result != inside_result:
                pieces.append(testlib.RESULT_OPEN if is_result else testlib.RESULT_CLOSE)
                inside_result = is_result
            source_character = text[cluster] if cluster < len(text) else ""
            if glyph_name == constants.GLYPH_COMBINING_MARK:
                pieces.append(VISUAL_MARK)
            elif glyph_name in testlib.SOURCE_CHARACTER_GLYPHS:
                if glyph_name != constants.NOTDEF and source_character not in constants.SPACE_LIKE_CHARS \
                        and not source_character.isspace():
                    # A hidden default-ignorable merged into a neighbour's cluster: draws nothing.
                    continue
                pieces.append(source_character)
            else:
                pieces.append(display_map.get(glyph_name, f"<{glyph_name}>"))
        if inside_result:
            pieces.append(testlib.RESULT_CLOSE)
        return "".join(pieces)
    except Exception as error:
        raise RuntimeError(f"visual_decode({text!r}) failed: {error}") from error


def shape_column(engines, style, text):
    """Return {visual, decoded, oracle} for one font and one line.

    Args:
        engines: from load_engines.
        style: STYLE_REGULAR or STYLE_STRICT.
        text: the line as shaped.
    """
    try:
        shaper, display_map, oracle = engines[style]
        names, clusters, succeeded = shaper.shape_full(text)
        if not succeeded:
            return {KEY_VISUAL: ABORTED_TEXT, KEY_DECODED: ABORTED_TEXT, KEY_ORACLE: oracle.render(text, True)}
        return {
            KEY_VISUAL: visual_decode(names, clusters, text, display_map),
            KEY_DECODED: testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True),
            KEY_ORACLE: oracle.render(text, mark_results=True),
        }
    except Exception as error:
        raise RuntimeError(f"shape_column({style}, {text!r}) failed: {error}") from error


def strict_spaced_text(text):
    """Return the line with Strict's start marker (a leading space) unless it already has one.

    Args:
        text: the input line.
    """
    try:
        if text[:1] in (LEADING_SPACE, constants.CHAR_EQUAL):
            return text
        return LEADING_SPACE + text
    except Exception as error:
        raise RuntimeError(f"strict_spaced_text({text!r}) failed: {error}") from error


def shape_line(engines, text):
    """Return {column: {visual, decoded, oracle}} for Regular, Strict and Strict with a leading space.

    Args:
        engines: from load_engines.
        text: the input line.
    """
    try:
        return {
            STYLE_REGULAR: shape_column(engines, STYLE_REGULAR, text),
            STYLE_STRICT: shape_column(engines, STYLE_STRICT, text),
            STRICT_SPACED: shape_column(engines, STYLE_STRICT, strict_spaced_text(text)),
        }
    except Exception as error:
        raise RuntimeError(f"shape_line({text!r}) failed: {error}") from error


def escape(text):
    """Return a Python-escape form of a line (ASCII only), as the report quotes inputs.

    Args:
        text: any string.
    """
    try:
        return text.encode("ascii", "backslashreplace").decode("ascii")
    except Exception as error:
        raise RuntimeError(f"escape failed: {error}") from error


def show(text):
    """Return a line for printing: result markers as [[ ]], everything else ASCII-escaped.

    Args:
        text: a visual or oracle line.
    """
    try:
        return "'" + escape(text.replace(testlib.RESULT_OPEN, "[[").replace(testlib.RESULT_CLOSE, "]]")) + "'"
    except Exception as error:
        raise RuntimeError(f"show failed: {error}") from error


def run_uharfbuzz(record):
    """Shape every finding line; print it; compare with (or rewrite) the observed record.

    Args:
        record: True to rewrite OBSERVED_PATH instead of comparing with it.

    Returns:
        number of lines whose visual output differs from the record.
    """
    try:
        engines = load_engines()
        previous = {}
        if not record and os.path.exists(OBSERVED_PATH):
            with open(OBSERVED_PATH, encoding="utf-8") as observed_file:
                previous = json.load(observed_file)
        observed = {}
        changed = 0
        for finding in FINDINGS:
            print(f"\n== {finding['id']}: {finding['title']}\n   [{finding['classification']}]")
            for text in finding["lines"]:
                columns = shape_line(engines, text)
                key = escape(text)
                observed[key] = {column: columns[column][KEY_VISUAL] for column in COLUMNS}
                status = STATUS_NEW
                if key in previous:
                    status = STATUS_REPRODUCED if previous[key] == observed[key] else STATUS_CHANGED
                    changed += status == STATUS_CHANGED
                print(f"  input '{key}'  [{status}]")
                for column in COLUMNS:
                    shown = columns[column]
                    oracle_note = "" if shown[KEY_DECODED] == shown[KEY_ORACLE] \
                        else f"   (font != oracle; oracle {show(shown[KEY_ORACLE])})"
                    print(f"    {column:13} sees {show(shown[KEY_VISUAL])}{oracle_note}")
        if record:
            with open(OBSERVED_PATH, "w", encoding="utf-8") as observed_file:
                json.dump(observed, observed_file, indent=1, ensure_ascii=True)
            print(f"\nrecorded {len(observed)} lines to {OBSERVED_PATH}")
        else:
            print(f"\n{len(observed)} lines; {changed} differ from the record")
        return changed
    except Exception as error:
        raise RuntimeError(f"run_uharfbuzz failed: {error}") from error


def hb_bin_dir():
    """Return the first directory that holds the six patched HarfBuzz drivers, or None."""
    try:
        for candidate in HB_BIN_CANDIDATES:
            if os.path.isdir(candidate):
                return candidate
        return None
    except Exception as error:
        raise RuntimeError(f"hb_bin_dir failed: {error}") from error


def run_hb_versions():
    """Shape the page lines of every finding with the six HarfBuzz builds; print the visual output.

    Returns:
        number of lines whose output differs between versions (per font).
    """
    try:
        bin_dir = hb_bin_dir()
        if bin_dir is None:
            print("hb versions: SKIPPED (no tests/hb_versions/build/bin)")
            return 0
        import hb_constants
        import test_hb_versions

        hb_constants.BIN_DIR = bin_dir
        lines = [text for finding in FINDINGS for text in finding["lines"]]
        spaced = [strict_spaced_text(text) for text in lines]
        disagreements = 0
        with tempfile.TemporaryDirectory() as scratch_dir:
            for style, style_lines in ((STYLE_REGULAR, lines), (STYLE_STRICT, spaced)):
                _, display_map = testlib.load_display_map(DISPLAY_FILE_PATTERN.format(style=style))
                outputs = {}
                for version in HB_VERSIONS:
                    _, shaped, _ = test_hb_versions.run_driver(version, font_path(style), style_lines, scratch_dir)
                    outputs[version] = [
                        visual_decode(names, clusters, text, display_map) if succeeded else ABORTED_TEXT
                        for (succeeded, names, clusters), text in zip(shaped, style_lines)
                    ]
                for index, text in enumerate(style_lines):
                    seen = {outputs[version][index] for version in HB_VERSIONS}
                    if len(seen) > 1:
                        disagreements += 1
                        per_version = ", ".join(f"{version} {show(outputs[version][index])}" for version in HB_VERSIONS)
                        print(f"  {style} '{escape(text)}': versions disagree: {per_version}")
                print(f"hb versions {style}: {len(style_lines)} lines x {len(HB_VERSIONS)} versions, "
                      f"{disagreements} disagreements so far")
        return disagreements
    except Exception as error:
        raise RuntimeError(f"run_hb_versions failed: {error}") from error


def write_browser_page(page_path):
    """Write a self-contained HTML page (fonts inlined) with the page lines of every finding.

    Args:
        page_path: output path.
    """
    try:
        faces = []
        for style in STYLES:
            with open(font_path(style, EXTENSION_WOFF2), "rb") as font_file:
                encoded = base64.b64encode(font_file.read()).decode("ascii")
            faces.append(f'@font-face{{font-family:"GC{style}";src:url(data:font/woff2;base64,{encoded}) '
                         f'format("woff2");font-display:block}}')
        rows = []
        for finding in FINDINGS:
            for text in finding["page"]:
                cells = "".join(f'<td><span class="gc {style}" dir="ltr">{html.escape(text)}</span></td>'
                                for style in STYLES)
                rows.append(f'<tr><td class="label">{finding["id"]} {html.escape(escape(text))}</td>{cells}</tr>')
        page = ("<!DOCTYPE html><meta charset=utf-8><title>RT4-A misreads</title><style>"
                + "\n".join(faces)
                + ".gc{unicode-bidi:isolate;white-space:pre;word-break:keep-all;overflow-wrap:normal;"
                  "font-size:26px}.Regular{font-family:GCRegular}.Strict{font-family:GCStrict}"
                  "td{padding:1px 12px}.label{font:12px monospace;color:#555}</style>"
                  "<table><tr><td></td><td>Regular</td><td>Strict</td></tr>" + "".join(rows) + "</table>")
        with open(page_path, "w", encoding="utf-8") as page_file:
            page_file.write(page)
        return page_path
    except Exception as error:
        raise RuntimeError(f"write_browser_page failed: {error}") from error


def page_height():
    """Return a window height that fits every page row."""
    try:
        row_count = sum(len(finding["page"]) for finding in FINDINGS)
        return 60 + 36 * row_count
    except Exception as error:
        raise RuntimeError(f"page_height failed: {error}") from error


def take_screenshots(page_path):
    """Render the page in headless Chrome and Firefox (throwaway profiles); save PNGs next to this file.

    Args:
        page_path: path of the page from write_browser_page.
    """
    try:
        url = "file://" + os.path.abspath(page_path)
        size = (WINDOW_WIDTH, page_height())
        with tempfile.TemporaryDirectory() as profile_root:
            chrome_png = os.path.join(ARTIFACT_DIR, SCREENSHOT_PATTERN.format(browser=BROWSER_CHROME))
            subprocess.run([constants.CHROME_BINARY, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                            f"--user-data-dir={os.path.join(profile_root, BROWSER_CHROME)}", "--no-first-run",
                            "--no-default-browser-check", f"--window-size={size[0]},{size[1]}",
                            "--virtual-time-budget=5000", f"--screenshot={chrome_png}", url],
                           capture_output=True, text=True, timeout=120, check=False)
            firefox_profile = os.path.join(profile_root, BROWSER_FIREFOX)
            os.makedirs(firefox_profile)
            firefox_png = os.path.join(ARTIFACT_DIR, SCREENSHOT_PATTERN.format(browser=BROWSER_FIREFOX))
            subprocess.run([constants.FIREFOX_BINARY, "--headless", "--no-remote", "--profile", firefox_profile,
                            "--window-size", f"{size[0]},{size[1]}", "--screenshot", firefox_png, url],
                           capture_output=True, text=True, timeout=120, check=False)
        print(f"screenshots: {chrome_png}, {firefox_png}")
        return chrome_png, firefox_png
    except Exception as error:
        raise RuntimeError(f"take_screenshots failed: {error}") from error


def parse_arguments(argv=None):
    """Parse the command line.

    Args:
        argv: argument list (None: sys.argv).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
        parser.add_argument("--record", action="store_true", help="rewrite the observed record")
        parser.add_argument("--hb-versions", action="store_true", help="also shape with the six HarfBuzz builds")
        parser.add_argument("--browser-page", action="store_true", help="write the HTML page of key lines")
        parser.add_argument("--screenshots", action="store_true", help="page + headless Chrome/Firefox PNGs")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def main(argv=None):
    """Run the attack and return a process exit code (1 if the record no longer reproduces).

    Args:
        argv: argument list (None: sys.argv).
    """
    try:
        arguments = parse_arguments(argv)
        changed = run_uharfbuzz(arguments.record)
        if arguments.hb_versions:
            run_hb_versions()
        if arguments.browser_page or arguments.screenshots:
            page_path = write_browser_page(os.path.join(tempfile.gettempdir(), PAGE_NAME))
            print(f"page: {page_path}")
            if arguments.screenshots:
                take_screenshots(page_path)
        return 1 if changed else 0
    except Exception as error:
        raise RuntimeError(f"main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
