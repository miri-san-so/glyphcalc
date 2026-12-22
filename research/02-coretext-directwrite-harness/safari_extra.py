"""Extra Safari probes: >10240-character text, context across spaces, wrapped lines.

Opens a page in Safari (served locally), collects measurements via POST,
closes only its own tab, and prints raw widths with candidate interpretations.
"""

import http.server
import json
import os
import subprocess
import sys
import threading
import time

from build_fonts import advance_for_index, build_glyph_order
from safari_test import SCRIPT_DIRECTORY, ResultHandler, received_payload

SERVER_PORT = 18932
PAGE_URL = f"http://localhost:{SERVER_PORT}/safari_extra.html"
FONT_SIZE_PX = 1000

PAGE_SOURCE = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>ct-extra</title>
<style>.probe { font-size: {FONT_SIZE_PX}px; white-space: pre; position: absolute; left: 0; top: 0; }
.wrapped { font-size: {FONT_SIZE_PX}px; width: 5000px; word-break: break-all; position: absolute; left: 0; top: 0; }</style>
</head><body><script>
/** Loads a font through the FontFace API under the family name W<name>. */
async function loadFont(fontName) {
  try {
    const fontFace = new FontFace('W' + fontName, 'url(fonts/' + fontName + '.ttf)');
    await fontFace.load();
    document.fonts.add(fontFace);
  } catch (error) { throw error; }
}
/** Measures a single-line span of text in the given font. */
function measureSpan(fontName, text) {
  try {
    const probeSpan = document.createElement('span');
    probeSpan.className = 'probe';
    probeSpan.style.fontFamily = 'W' + fontName;
    probeSpan.textContent = text;
    document.body.appendChild(probeSpan);
    const measuredWidth = probeSpan.getBoundingClientRect().width;
    probeSpan.remove();
    return measuredWidth;
  } catch (error) { return String(error); }
}
/** Measures every line box width of wrapped text in a fixed-width div. */
function measureWrapped(fontName, text) {
  try {
    const wrapperDiv = document.createElement('div');
    wrapperDiv.className = 'wrapped';
    wrapperDiv.style.fontFamily = 'W' + fontName;
    wrapperDiv.textContent = text;
    document.body.appendChild(wrapperDiv);
    const textRange = document.createRange();
    textRange.selectNodeContents(wrapperDiv.firstChild);
    const lineWidths = Array.from(textRange.getClientRects()).map(rect => rect.width);
    wrapperDiv.remove();
    return lineWidths;
  } catch (error) { return String(error); }
}
/** Returns run-length encoded per-character laid-out widths of wrapped text. */
function perCharacterWidths(fontName, text, cssText) {
  try {
    const wrapperDiv = document.createElement('div');
    wrapperDiv.className = 'wrapped';
    wrapperDiv.style.cssText = cssText || '';
    wrapperDiv.style.fontFamily = 'W' + fontName;
    wrapperDiv.textContent = text;
    document.body.appendChild(wrapperDiv);
    const textNode = wrapperDiv.firstChild;
    const encodedParts = [];
    let previousWidth = null;
    let repeatCount = 0;
    for (let characterIndex = 0; characterIndex <= text.length; characterIndex++) {
      let characterWidth = null;
      if (characterIndex < text.length) {
        const characterRange = document.createRange();
        characterRange.setStart(textNode, characterIndex);
        characterRange.setEnd(textNode, characterIndex + 1);
        characterWidth = Math.round(characterRange.getBoundingClientRect().width);
      }
      if (characterWidth === previousWidth) { repeatCount++; continue; }
      if (previousWidth !== null) { encodedParts.push(previousWidth + '*' + repeatCount); }
      previousWidth = characterWidth;
      repeatCount = 1;
    }
    wrapperDiv.remove();
    return encodedParts.join(' ');
  } catch (error) { return String(error); }
}
/** Runs all probes and POSTs the measurements to the local server. */
async function runProbes() {
  try {
    for (const fontName of ['TRsub', 'TSpaceCtx', 'TChainFwd']) { await loadFont(fontName); }
    const results = {
      long_10240: measureSpan('TRsub', 'a'.repeat(10239) + 'b'),
      long_10241: measureSpan('TRsub', 'a'.repeat(10240) + 'b'),
      long_12001: measureSpan('TRsub', 'a'.repeat(12000) + 'b'),
      space_fwd: measureSpan('TSpaceCtx', 'b a'),
      space_rtl: measureSpan('TSpaceCtx', 'd e'),
      chars_wrapped_rsub: perCharacterWidths('TRsub', 'a'.repeat(300) + 'b'),
      chars_wrapped_chain: perCharacterWidths('TChainFwd', 'b' + 'a'.repeat(300)),
      chars_nowrap_rsub: perCharacterWidths('TRsub', 'a'.repeat(300) + 'b', 'width: auto; white-space: pre; word-break: normal'),
      space_fwd_legibility: (() => { const probeSpan = document.createElement('span'); probeSpan.className = 'probe'; probeSpan.style.cssText = "font-family: WTSpaceCtx; text-rendering: optimizeLegibility"; probeSpan.textContent = 'b a'; document.body.appendChild(probeSpan); const measuredWidth = probeSpan.getBoundingClientRect().width; probeSpan.remove(); return measuredWidth; })(),
      space_fwd_nbsp: measureSpan('TSpaceCtx', 'b\u00a0a'),
      space_fwd_thin: measureSpan('TSpaceCtx', 'b\u2009a'),
      space_rtl_nbsp: measureSpan('TSpaceCtx', 'd\u00a0e'),
      space_fwd_canvas: (() => { const canvasContext = document.createElement('canvas').getContext('2d'); canvasContext.font = '1000px WTSpaceCtx'; return canvasContext.measureText('b a').width; })(),
      wrapped_rsub: measureWrapped('TRsub', 'a'.repeat(300) + 'b'),
      wrapped_chain: measureWrapped('TChainFwd', 'b' + 'a'.repeat(300)),
    };
    await fetch('/result', { method: 'POST', body: JSON.stringify({ userAgent: navigator.userAgent, results: results }) });
  } catch (error) {
    await fetch('/result', { method: 'POST', body: JSON.stringify({ error: String(error) }) });
  }
}
runProbes();
</script></body></html>""".replace("{FONT_SIZE_PX}", str(FONT_SIZE_PX))


def close_extra_tabs():
    """Close only Safari tabs showing this probe page.

    Returns:
        None
    """
    try:
        apple_script = (
            'tell application "Safari"\n'
            '  repeat with browserWindow in (every window)\n'
            f'    close (every tab of browserWindow whose URL contains "localhost:{SERVER_PORT}")\n'
            '  end repeat\n'
            'end tell'
        )
        subprocess.run(["osascript", "-e", apple_script], capture_output=True, text=True, timeout=30)
    except Exception as error:
        print(f"warning: {error}", file=sys.stderr)


def main():
    """Serve the probe page, open Safari, wait for results and print them with interpretations.

    Returns:
        None
    """
    try:
        with open(os.path.join(SCRIPT_DIRECTORY, "safari_extra.html"), "w") as page_file:
            page_file.write(PAGE_SOURCE)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", SERVER_PORT), ResultHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        subprocess.run(["open", "-g", "-a", "Safari", PAGE_URL], check=True)
        deadline = time.time() + 90
        while not received_payload and time.time() < deadline:
            time.sleep(0.5)
        close_extra_tabs()
        server.shutdown()
        advances = {glyph_name: advance_for_index(glyph_index) for glyph_index, glyph_name in enumerate(build_glyph_order())}
        scale = FONT_SIZE_PX / 1000.0
        print(json.dumps(received_payload, indent=1)[:3000])
        print("reference widths px: a=", advances["a"] * scale, "b=", advances["b"] * scale, "c=", advances["c"] * scale,
              "space=", advances["space"] * scale, "d/e/f=", advances["d"] * scale, advances["e"] * scale, advances["f"] * scale)
    except Exception as error:
        print(f"error: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
