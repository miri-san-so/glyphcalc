"""Open the explainer in headless Chrome at two widths and two themes; report errors, overflow, text changes."""
import json
import os
import sys

# The repo's test helpers (scratch_dir) and constants; both import with the standard library only.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "glyphcalc", "tests"))
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/index.html"
SHOTS = os.environ.get("EXPLAINER_SHOTS") or testlib.scratch_dir(constants.SCRATCH_LABEL_EXPLAINER_SHOTS, per_process=False)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def run_case(browser, width, scheme, results):
    """Check one viewport and colour scheme.

    Args:
        browser: Playwright browser.
        width: viewport width.
        scheme: 'light' or 'dark'.
        results: list to append findings to.
    """
    try:
        context = browser.new_context(viewport={"width": width, "height": 900}, color_scheme=scheme, device_scale_factor=2 if width < 500 else 1)
        page = context.new_page()
        messages = []
        page.on("console", lambda message: messages.append(f"{message.type}: {message.text}") if message.type in ("error", "warning") else None)
        page.on("pageerror", lambda error: messages.append(f"pageerror: {error}"))
        page.goto(URL, wait_until="networkidle")
        page.evaluate("document.fonts.ready")
        page.wait_for_timeout(600)
        label = f"{width}-{scheme}"
        overflow = page.evaluate("[document.documentElement.scrollWidth, window.innerWidth]")
        wide = page.evaluate("""() => { const out = []; const limit = window.innerWidth; document.querySelectorAll('body *').forEach((el) => { const r = el.getBoundingClientRect(); if (r.right > limit + 1 && r.width > 0) { let p = el.parentElement, clipped = false; while (p) { const s = getComputedStyle(p); if (['auto','scroll','hidden'].includes(s.overflowX) && p !== document.body && p !== document.documentElement) { clipped = true; break; } p = p.parentElement; } if (!clipped) out.push(el.tagName + '#' + el.id + '.' + el.className); } }); return out.slice(0, 12); }""")
        fonts = page.evaluate("Array.from(document.fonts).filter(f => f.family.includes('GlyphCalc')).map(f => f.family + ':' + f.status)")
        page.screenshot(path=f"{SHOTS}/hero-{label}.png", full_page=False)
        page.screenshot(path=f"{SHOTS}/full-{label}.png", full_page=True)
        before = page.inner_text("[data-text=hero]")
        page.evaluate("document.getElementById('level').value = 4; document.getElementById('level').dispatchEvent(new Event('input', {bubbles:true}))")
        after = page.inner_text("[data-text=hero]")
        line_after = page.inner_text("#pipe-line")
        page.evaluate("document.getElementById('level').value = 0; document.getElementById('level').dispatchEvent(new Event('input', {bubbles:true}))")
        kid = page.inner_text("[data-text=hero]")
        stored = page.evaluate("localStorage.getItem('glyphcalc-explainer-level') + ' ' + location.hash")
        results.append({"case": label, "scroll": overflow, "unclipped_wide": wide, "fonts": fonts, "messages": messages,
                         "text_changed": before != after and after != kid, "stored": stored, "pipe_line_phd": line_after[:80]})
        context.close()
    except Exception as error:
        results.append({"case": f"{width}-{scheme}", "error": str(error)})


def main():
    """Run all cases and print JSON."""
    try:
        results = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
            for width in (400, 700, 1200):
                for scheme in ("light", "dark"):
                    run_case(browser, width, scheme, results)
            browser.close()
        print(json.dumps(results, indent=1, ensure_ascii=False))
    except Exception as error:
        print("failed", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
