"""Interaction checks: presets in the live field, Strict and ss01, run split, steppers; element screenshots."""
import json
import os

from playwright.sync_api import sync_playwright

URL = "http://127.0.0.1:8765/index.html"
SHOTS = os.environ.get("EXPLAINER_SHOTS", "/private/tmp/claude-501/s/017868631822/scratchpad/explainer-shots")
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
            for index in range(9):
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
            page.click("#pipe-ex-7")
            page.fill("#pipe-step", "14") if False else page.evaluate("const s=document.getElementById('pipe-step'); s.value=14; s.dispatchEvent(new Event('input',{bubbles:true}))")
            page.locator("#pipeline .panel").screenshot(path=f"{SHOTS}/pipeline-mul-14.png")
            page.click("#pipe-ex-3")
            page.evaluate("const s=document.getElementById('pipe-step'); s.value=21; s.dispatchEvent(new Event('input',{bubbles:true}))")
            page.locator("#pipeline .panel").screenshot(path=f"{SHOTS}/pipeline-dec-21.png")
            summary["pipe_line"] = page.inner_text("#pipe-line")
            # rods: carry stage
            page.click("label[for=rods-stage-3]")
            page.locator("#rods .panel").screenshot(path=f"{SHOTS}/rods-carry.png")
            # grid final
            page.evaluate("const s=document.getElementById('grid-step'); s.value=6; s.dispatchEvent(new Event('input',{bubbles:true}))")
            page.locator("#grid .panel").screenshot(path=f"{SHOTS}/grid-final.png")
            # abort multi-line on 14.2.1
            page.click("label[for=abort-v-1]")
            page.click("#abort-line-2")
            page.locator("#abort .panel").screenshot(path=f"{SHOTS}/abort-1421-multi.png")
            summary["abort_readout"] = page.inner_text("#abort-readout")
            summary["abort_seen"] = page.inner_text("#abort-seen")
            # D54: crossed pending block in the abort readout (HarfBuzz 15.2.0, 129+871=, default stop is pending)
            page.click("label[for=abort-v-0]")
            page.click("#abort-line-0")
            page.locator("#abort .panel").screenshot(path=f"{SHOTS}/abort-1520-pending.png")
            summary["abort_pending_svgs"] = page.locator("#abort-seen svg.pend").count()
            page.click("label[for=rods-stage-5]")
            page.locator("#rods .panel").screenshot(path=f"{SHOTS}/rods-sealed.png")
            # D54 live no-result cases appear from the undergrad level
            page.evaluate("const s=document.getElementById('level'); s.value=3; s.dispatchEvent(new Event('input',{bubbles:true}))")
            page.locator("#guard-live").screenshot(path=f"{SHOTS}/guard-live-undergrad.png")
            summary["guard_live_count_undergrad"] = page.locator("#guard-live figure").count()
            page.evaluate("const s=document.getElementById('level'); s.value=2; s.dispatchEvent(new Event('input',{bubbles:true}))")
            summary["guard_live_count_highschool"] = page.locator("#guard-live figure").count()
            summary["font_label"] = page.inner_text("#font-label")
            # v2.1: decimal division live, then the ss02 remainder form (section and hero)
            page.locator("#divide .panel").screenshot(path=f"{SHOTS}/divide-decimal.png")
            page.check("#divide-ss02")
            page.wait_for_timeout(200)
            page.locator("#divide .panel").screenshot(path=f"{SHOTS}/divide-ss02.png")
            summary["divide_ss02_feature"] = page.evaluate("getComputedStyle(document.querySelector('#divide-live .drawn')).fontFeatureSettings")
            page.uncheck("#divide-ss02")
            page.evaluate("window.scrollTo(0, 0)")
            page.click("#preset-2")
            page.locator(".field-wrap").screenshot(path=f"{SHOTS}/hero-17-5.png")
            page.check("#font-remform")
            page.wait_for_timeout(200)
            page.locator(".field-wrap").screenshot(path=f"{SHOTS}/hero-17-5-ss02.png")
            summary["hero_ss02_feature"] = page.evaluate("getComputedStyle(document.getElementById('demo-input')).fontFeatureSettings")
            page.uncheck("#font-remform")
            page.click("#pipe-ex-6")
            page.evaluate("const s=document.getElementById('pipe-step'); s.value=19; s.dispatchEvent(new Event('input',{bubbles:true}))")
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
            summary["scroll400"] = page.evaluate("[document.documentElement.scrollWidth, innerWidth]")
            browser.close()
        print(json.dumps(summary, indent=1, ensure_ascii=False))
    except Exception as error:
        print("failed", error)


if __name__ == "__main__":
    main()
