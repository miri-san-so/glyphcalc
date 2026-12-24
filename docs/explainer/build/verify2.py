"""Interaction checks: presets in the live field, Strict and ss01, run split, steppers; element screenshots."""
import json
import os
import sys

# The repo's test helpers (scratch_dir) and constants; both import with the standard library only.
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "glyphcalc", "tests"))
import testlib  # noqa: E402
from testlib import constants  # noqa: E402

from playwright.sync_api import sync_playwright

WORK = os.environ.get("EXPLAINER_WORK") or testlib.scratch_dir(constants.SCRATCH_LABEL_EXPLAINER, per_process=False)
with open(os.path.join(WORK, "explainer-data.json"), encoding="utf-8") as handle:
    LOOKUPS = json.load(handle)["lookups"]
PRESET_COUNT = 11


def set_range(page, element_id, value):
    """Set a range input and fire its input event.

    Args:
        page: Playwright page.
        element_id: input id.
        value: new value.
    """
    try:
        page.evaluate(f"const s=document.getElementById('{element_id}'); s.value={int(value)}; s.dispatchEvent(new Event('input',{{bubbles:true}}))")
    except Exception as error:
        raise RuntimeError(f"set_range({element_id}) failed: {error}") from error


def after(lookup):
    """Return the pipeline step right after a lookup.

    Args:
        lookup: lookup name.
    """
    try:
        return LOOKUPS.index(lookup) + 1
    except Exception as error:
        raise RuntimeError(f"after({lookup}) failed: {error}") from error

URL = "http://127.0.0.1:8765/index.html"
SHOTS = os.environ.get("EXPLAINER_SHOTS") or testlib.scratch_dir(constants.SCRATCH_LABEL_EXPLAINER_SHOTS, per_process=False)
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def main():
    """Run the interaction checks and print a JSON summary."""
    try:
        summary = {"messages": []}
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
            page = browser.new_page(viewport={"width": 1200, "height": 900})
            page.on("console", lambda message: summary["messages"].append(f"{message.type}: {message.text}") if message.type in ("error", "warning") else None)
            page.on("pageerror", lambda error: summary["messages"].append(f"pageerror: {error}"))
            page.goto(URL, wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(500)
            for index in range(PRESET_COUNT):
                page.click(f"#preset-{index}")
                page.wait_for_timeout(150)
                page.locator(".field-wrap").screenshot(path=f"{SHOTS}/preset-{index}.png")
            page.click("#preset-0")
            page.click("label[for=font-strict]")
            page.wait_for_timeout(300)
            page.locator(".specimen").screenshot(path=f"{SHOTS}/strict-plain.png")
            page.fill("#demo-input", " 129+871=")
            page.wait_for_timeout(200)
            page.locator(".field-wrap").screenshot(path=f"{SHOTS}/strict-space.png")
            page.click("label[for=font-regular]")
            page.check("#font-beads")
            page.fill("#demo-input", "512*512=")
            page.wait_for_timeout(300)
            page.locator(".field-wrap").screenshot(path=f"{SHOTS}/beads.png")
            page.uncheck("#font-beads")
            # live typing, character by character
            page.fill("#demo-input", "")
            page.click("#demo-input")
            page.keyboard.type("99+1=", delay=60)
            page.wait_for_timeout(200)
            page.locator(".field-wrap").screenshot(path=f"{SHOTS}/typed.png")
            # split demo
            page.locator("#limits").scroll_into_view_if_needed()
            page.locator("#split-line").screenshot(path=f"{SHOTS}/split-off.png")
            page.check("#split-toggle")
            page.wait_for_timeout(200)
            page.locator("#split-line").screenshot(path=f"{SHOTS}/split-on-regular.png")
            page.click("label[for=split-strict]")
            page.wait_for_timeout(300)
            page.locator("#split-line").screenshot(path=f"{SHOTS}/split-on-strict.png")
            # pipeline
            page.click('#pipe-chips .chip[data-example="12*34="]')
            set_range(page, "pipe-step", after("MUL_CSA"))
            page.locator("#pipeline .panel").screenshot(path=f"{SHOTS}/pipeline-mul-csa.png")
            page.click('#pipe-chips .chip[data-example="1.5+2.25="]')
            set_range(page, "pipe-step", after("SEAL"))
            page.locator("#pipeline .panel").screenshot(path=f"{SHOTS}/pipeline-dec-seal.png")
            summary["pipe_line"] = page.inner_text("#pipe-line")
            summary["pipe_seen_seal_qmark_svgs"] = page.locator("#pipe-seen svg.qm").count()
            page.click('#pipe-chips .chip[data-example="12345678901234567890123+1="]')
            set_range(page, "pipe-step", after("EXPAND"))
            page.locator("#pipeline .panel").screenshot(path=f"{SHOTS}/pipeline-long-expand.png")
            summary["pipe_expand_readout"] = page.inner_text("#pipe-readout")
            page.click('#pipe-chips .chip[data-example="1000/37="]')
            set_range(page, "pipe-step", after("KDIV_STATUS"))
            page.locator("#pipeline .panel").screenshot(path=f"{SHOTS}/pipeline-1000-37-status.png")
            summary["pipe_kdiv_status_line"] = page.inner_text("#pipe-line")
            set_range(page, "pipe-step", len(LOOKUPS))
            summary["pipe_1000_37_seen"] = page.inner_text("#pipe-seen")
            # rods: carry stage
            page.click("label[for=rods-stage-3]")
            page.locator("#rods .panel").screenshot(path=f"{SHOTS}/rods-carry.png")
            # grid final
            set_range(page, "grid-step", 6)
            page.locator("#grid .panel").screenshot(path=f"{SHOTS}/grid-final.png")
            # abort multi-line on 14.2.1
            page.click("label[for=abort-v-1]")
            page.click('#abort-lines .chip[data-line="129+871= 3-5= 17/5="]')
            page.locator("#abort .panel").screenshot(path=f"{SHOTS}/abort-1421-multi.png")
            summary["abort_readout"] = page.inner_text("#abort-readout")
            summary["abort_seen"] = page.inner_text("#abort-seen")
            # D54: crossed pending block in the abort readout (HarfBuzz 15.2.0, 129+871=, default stop is pending)
            page.click("label[for=abort-v-0]")
            page.click('#abort-lines .chip[data-line="129+871="]')
            page.locator("#abort .panel").screenshot(path=f"{SHOTS}/abort-1520-pending.png")
            summary["abort_pending_svgs"] = page.locator("#abort-seen svg.pend").count()
            summary["abort_pending_qmark_svgs"] = page.locator("#abort-seen svg.qm").count()
            page.click('#abort-lines .chip[data-line="1000/37="]')
            set_range(page, "abort-run", 2)
            page.locator("#abort .panel").screenshot(path=f"{SHOTS}/abort-1520-division-early.png")
            summary["abort_division_early"] = [page.inner_text("#abort-readout"), page.locator("#abort-seen svg.qm").count()]
            page.click("label[for=rods-stage-5]")
            page.locator("#rods .panel").screenshot(path=f"{SHOTS}/rods-sealed.png")
            # D54 live no-result cases appear from the undergrad level
            set_range(page, "level", 3)
            page.locator("#guard-live").screenshot(path=f"{SHOTS}/guard-live-undergrad.png")
            summary["guard_live_count_undergrad"] = page.locator("#guard-live figure").count()
            set_range(page, "level", 2)
            summary["guard_live_count_highschool"] = page.locator("#guard-live figure").count()
            summary["font_label"] = page.inner_text("#font-label")
            # v3.0: =? section, tier table, long-division table
            page.locator("#qmark .panel").screenshot(path=f"{SHOTS}/qmark.png")
            summary["qmark_live"] = page.locator("#qmark-live figure").count()
            summary["qmark_keys"] = page.inner_text("#qmark-keys")
            summary["tier_rows"] = page.locator("#tier-table tbody tr").count()
            summary["tier_table"] = page.inner_text("#tier-table")
            page.locator("#rods .panel").screenshot(path=f"{SHOTS}/rods-tiers.png")
            summary["division_rows"] = page.locator("#division-table tbody tr").count()
            page.click('#division-chips .chip[data-example="1/97="]')
            summary["division_97_cut_rows"] = page.locator("#division-table tbody tr.cut").count()
            page.click('#division-chips .chip[data-example="1000/37="]')
            summary["division_37_bar_rows"] = page.locator("#division-table tbody tr.bar").count()
            # decimal division live, then the ss02 remainder form (section and hero)
            page.locator("#divide .panel").screenshot(path=f"{SHOTS}/divide-decimal.png")
            page.check("#divide-ss02")
            page.wait_for_timeout(200)
            page.locator("#divide .panel").screenshot(path=f"{SHOTS}/divide-ss02.png")
            summary["divide_ss02_feature"] = page.evaluate("getComputedStyle(document.querySelector('#divide-live .drawn')).fontFeatureSettings")
            page.uncheck("#divide-ss02")
            page.evaluate("window.scrollTo(0, 0)")
            page.click("#preset-2")
            page.locator(".field-wrap").screenshot(path=f"{SHOTS}/hero-1000-37.png")
            page.check("#font-remform")
            page.wait_for_timeout(200)
            page.locator(".field-wrap").screenshot(path=f"{SHOTS}/hero-1000-37-ss02.png")
            summary["hero_ss02_feature"] = page.evaluate("getComputedStyle(document.getElementById('demo-input')).fontFeatureSettings")
            page.uncheck("#font-remform")
            page.click('#pipe-chips .chip[data-example="22/7="]')
            set_range(page, "pipe-step", after("REMAINDER"))
            page.locator("#pipeline .panel").screenshot(path=f"{SHOTS}/pipeline-22-7-remainder.png")
            summary["pipe_22_7_line"] = page.inner_text("#pipe-line")
            # level hash
            page.goto(URL + "#phd", wait_until="networkidle")
            summary["hash_level"] = page.evaluate("document.getElementById('level').value")
            browser.close()
            # reduced motion and 400 px pass
            browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
            context = browser.new_context(viewport={"width": 400, "height": 860}, reduced_motion="reduce", device_scale_factor=2)
            page = context.new_page()
            page.on("pageerror", lambda error: summary["messages"].append(f"pageerror400: {error}"))
            page.goto(URL, wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            page.wait_for_timeout(400)
            page.screenshot(path=f"{SHOTS}/hero2-400.png")
            page.click("#rods-play")
            page.locator("#rods .panel").screenshot(path=f"{SHOTS}/rods-400.png")
            page.locator("#grid .panel").screenshot(path=f"{SHOTS}/grid-400.png")
            page.locator("#guards .panel").screenshot(path=f"{SHOTS}/guards-400.png")
            page.locator("#divide .panel").screenshot(path=f"{SHOTS}/divide-400.png")
            page.locator("#qmark .panel").screenshot(path=f"{SHOTS}/qmark-400.png")
            page.locator("#proof .panel").screenshot(path=f"{SHOTS}/proof-400.png")
            summary["scroll400"] = page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
            browser.close()
        print(json.dumps(summary, indent=1, ensure_ascii=False))
    except Exception as error:
        print("failed", error)


if __name__ == "__main__":
    main()
