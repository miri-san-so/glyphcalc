"""Render every semantic test in Safari (WebKit) and compare with the CoreText CLI.

Every glyph in the test fonts has a unique advance width (100 + glyph id), so
the rendered width of a span identifies the shaping result.  A local HTTP
server serves the page and fonts; the page POSTs its measurements back.

Usage: python3.12 safari_test.py   (requires results.json from run_tests.py)
"""

import http.server
import json
import os
import re
import subprocess
import sys
import threading
import time

from build_fonts import advance_for_index, build_cmap, build_glyph_order
from run_tests import TEST_CASES, expand_repeats

SCRIPT_DIRECTORY = os.path.dirname(os.path.abspath(__file__))
SERVER_PORT = 18931
PAGE_URL = f"http://localhost:{SERVER_PORT}/safari_test.html"
FONT_SIZE_PX = 1000
CSS_VARIANTS = {
    "default": "",
    "optimizeLegibility": "text-rendering: optimizeLegibility;",
    "optimizeSpeed": "text-rendering: optimizeSpeed;",
    "ffs_calt_on": "font-feature-settings: 'calt' 1;",
    "lig_none": "font-variant-ligatures: none;",
    "no_contextual": "font-variant-ligatures: no-contextual;",
    "letter_spacing": "letter-spacing: 1px;",
}
received_payload = {}


def glyph_advances():
    """Return a glyph-name -> advance-width map matching build_fonts.

    Returns:
        dict[str, int]: advance widths in font units.
    """
    try:
        return {glyph_name: advance_for_index(glyph_index) for glyph_index, glyph_name in enumerate(build_glyph_order())}
    except Exception as error:
        raise RuntimeError(f"advance map failed: {error}") from error


def width_of_rle(rle_text, advances):
    """Compute the pixel width of an RLE glyph-name string at FONT_SIZE_PX.

    Args:
        rle_text (str): output like "[c*101|b]".
        advances (dict[str, int]): glyph advances.

    Returns:
        float | None: width in px, or None if unparsable.
    """
    try:
        total_units = 0
        for part in rle_text.strip("[]").split("|"):
            if not part:
                continue
            glyph_name, _, repeat_text = part.partition("*")
            total_units += advances[glyph_name] * (int(repeat_text) if repeat_text else 1)
        return total_units * FONT_SIZE_PX / 1000.0
    except Exception:
        return None


def unshaped_rle(text):
    """Return the RLE of the plain cmap glyphs for ``text`` (no GSUB at all).

    Args:
        text (str): expanded input text.

    Returns:
        str: RLE glyph names.
    """
    try:
        character_map = build_cmap()
        return "[" + "|".join(character_map[ord(character)] for character in text) + "]"
    except Exception as error:
        raise RuntimeError(f"unshaped RLE failed: {error}") from error


def build_page(test_inputs):
    """Write safari_test.html which measures every case under every CSS variant.

    Args:
        test_inputs (list[dict]): id/font/text entries.

    Returns:
        None
    """
    try:
        font_names = sorted({entry["font"] for entry in test_inputs})
        page_source = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>ct-test</title>
<style>.probe {{ font-size: {FONT_SIZE_PX}px; white-space: pre; position: absolute; left: 0; top: 0; }}</style>
</head><body><div id="status">running</div><script>
const FONT_NAMES = {json.dumps(font_names)};
const CASES = {json.dumps(test_inputs)};
const VARIANTS = {json.dumps(CSS_VARIANTS)};
/** Loads every test font through the FontFace API. */
async function loadFonts() {{
  try {{
    for (const fontName of FONT_NAMES) {{
      const fontFace = new FontFace('W' + fontName, 'url(fonts/' + fontName + '.ttf)');
      await fontFace.load();
      document.fonts.add(fontFace);
    }}
  }} catch (error) {{ document.getElementById('status').textContent = 'font error ' + error; throw error; }}
}}
/** Measures each case under each CSS variant plus canvas, then POSTs results. */
async function measureAll() {{
  try {{
    await loadFonts();
    const results = {{}};
    const canvasContext = document.createElement('canvas').getContext('2d');
    for (const testCase of CASES) {{
      results[testCase.id] = {{}};
      for (const [variantName, variantCss] of Object.entries(VARIANTS)) {{
        const probeSpan = document.createElement('span');
        probeSpan.className = 'probe';
        probeSpan.style.cssText = "font-family: 'W" + testCase.font + "';" + variantCss;
        probeSpan.textContent = testCase.text;
        document.body.appendChild(probeSpan);
        results[testCase.id][variantName] = probeSpan.getBoundingClientRect().width;
        probeSpan.remove();
      }}
      canvasContext.font = '{FONT_SIZE_PX}px W' + testCase.font;
      results[testCase.id]['canvas'] = canvasContext.measureText(testCase.text).width;
    }}
    await fetch('/result', {{ method: 'POST', body: JSON.stringify({{ userAgent: navigator.userAgent, results: results }}) }});
    document.getElementById('status').textContent = 'done';
  }} catch (error) {{
    await fetch('/result', {{ method: 'POST', body: JSON.stringify({{ error: String(error) }}) }});
  }}
}}
measureAll();
</script></body></html>"""
        with open(os.path.join(SCRIPT_DIRECTORY, "safari_test.html"), "w") as page_file:
            page_file.write(page_source)
    except Exception as error:
        raise RuntimeError(f"page build failed: {error}") from error


class ResultHandler(http.server.SimpleHTTPRequestHandler):
    """Serves the scratch directory and accepts the page's POSTed measurements."""

    def __init__(self, *args, **kwargs):
        """Serve files from the script directory.

        Args:
            *args: forwarded to SimpleHTTPRequestHandler.
            **kwargs: forwarded to SimpleHTTPRequestHandler.
        """
        try:
            super().__init__(*args, directory=SCRIPT_DIRECTORY, **kwargs)
        except Exception as error:
            raise RuntimeError(f"handler init failed: {error}") from error

    def do_POST(self):
        """Store the JSON body sent by the test page.

        Returns:
            None
        """
        try:
            body_length = int(self.headers.get("Content-Length", "0"))
            received_payload.update(json.loads(self.rfile.read(body_length)))
            self.send_response(200)
            self.end_headers()
        except Exception as error:
            received_payload["error"] = str(error)

    def log_message(self, *args):
        """Silence request logging.

        Args:
            *args: ignored.
        """
        try:
            return
        except Exception:
            return


def close_test_tabs():
    """Close only the Safari tabs that show the test page URL.

    Returns:
        None
    """
    try:
        apple_script = (
            'tell application "Safari"\n'
            f'  repeat with browserWindow in (every window)\n'
            f'    close (every tab of browserWindow whose URL contains "localhost:{SERVER_PORT}")\n'
            '  end repeat\n'
            'end tell'
        )
        subprocess.run(["osascript", "-e", apple_script], capture_output=True, text=True, timeout=30)
    except Exception as error:
        print(f"warning: could not close Safari tab: {error}", file=sys.stderr)


def classify(measured_width, candidates):
    """Name the candidate shaping result whose width matches the measurement.

    Args:
        measured_width (float): width reported by Safari.
        candidates (dict[str, float | None]): candidate name -> expected width.

    Returns:
        str: matching candidate names joined by '=', or 'other(<width>)'.
    """
    try:
        matching_names = [
            candidate_name for candidate_name, candidate_width in candidates.items()
            if candidate_width is not None and abs(candidate_width - measured_width) < max(0.4, candidate_width * 1e-4)
        ]
        return "=".join(matching_names) if matching_names else f"other({measured_width:.1f})"
    except Exception as error:
        raise RuntimeError(f"classification failed: {error}") from error


def main():
    """Serve the page, open it in Safari, wait for results, print a comparison table.

    Returns:
        None
    """
    try:
        with open(os.path.join(SCRIPT_DIRECTORY, "results.json")) as results_file:
            cli_results = {entry["id"]: entry for entry in json.load(results_file)}
        test_inputs = [
            {"id": test_id, "font": font_name, "text": expand_repeats(compact_input)}
            for test_id, _semantic, font_name, compact_input, _expected, coretext_flags, _hb_flags in TEST_CASES
            if not coretext_flags
        ]
        build_page(test_inputs)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", SERVER_PORT), ResultHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        subprocess.run(["open", "-g", "-a", "Safari", PAGE_URL], check=True)
        deadline = time.time() + 90
        while not received_payload and time.time() < deadline:
            time.sleep(0.5)
        close_test_tabs()
        server.shutdown()
        if "results" not in received_payload:
            print(f"no results: {received_payload}")
            sys.exit(1)
        advances = glyph_advances()
        variant_names = list(CSS_VARIANTS) + ["canvas"]
        print(f"UA: {received_payload['userAgent']}")
        print("| id | " + " | ".join(variant_names) + " |")
        print("|---|" + "---|" * len(variant_names))
        for test_input in test_inputs:
            cli_entry = cli_results[test_input["id"]]
            candidates = {
                "CT": width_of_rle(cli_entry["coretext"], advances),
                "HB": width_of_rle(cli_entry["harfbuzz"], advances),
                "raw": width_of_rle(unshaped_rle(test_input["text"]), advances),
            }
            measured = received_payload["results"][test_input["id"]]
            cells = []
            for variant_name in variant_names:
                measured_width = measured[variant_name]
                if variant_name == "letter_spacing":
                    measured_width -= len(test_input["text"])
                cells.append(classify(measured_width, candidates))
            print(f"| {test_input['id']} | " + " | ".join(cells) + " |")
        with open(os.path.join(SCRIPT_DIRECTORY, "safari_results.json"), "w") as output_file:
            json.dump(received_payload, output_file, indent=2)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
