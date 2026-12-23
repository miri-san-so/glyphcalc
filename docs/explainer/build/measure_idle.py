"""Measure idle CPU of the explainer in headless Chrome via CDP Performance.getMetrics.

Scenarios:
  top     - the page itself, 1200 x 900, idle IDLE_SECONDS at each reading level.
  iframe  - the page inside a host frame that sizes the iframe to its content height (like an artifact viewer).
Each also counts timers, animation frames and layouts started by the page (init-script instrumentation).

Usage: python measure_idle.py [seconds_per_level]   (serves nothing: start `python -m http.server 8765` in docs/explainer)
"""
import json
import os
import sys

from playwright.sync_api import sync_playwright

BASE = "http://127.0.0.1:8765/"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
IDLE_SECONDS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
LEVELS = ["age5", "age10", "highschool", "undergrad", "phd"]
METRIC_KEYS = ["TaskDuration", "ScriptDuration", "LayoutDuration", "RecalcStyleDuration", "LayoutCount", "RecalcStyleCount"]
HOST_PAGE = "idle-host.html"
COUNTER_SCRIPT = """
(() => {
  const counts = { raf: 0, interval: 0, timeout: 0, resize: 0 };
  window.__idleCounts = counts;
  const raf = window.requestAnimationFrame.bind(window);
  window.requestAnimationFrame = (callback) => { counts.raf += 1; return raf(callback); };
  const setIntervalOriginal = window.setInterval.bind(window);
  window.setInterval = (...args) => { counts.interval += 1; return setIntervalOriginal(...args); };
  const setTimeoutOriginal = window.setTimeout.bind(window);
  window.setTimeout = (...args) => { counts.timeout += 1; return setTimeoutOriginal(...args); };
  window.addEventListener('resize', () => { counts.resize += 1; });
})();
"""


def metrics(session):
    """Return the selected CDP performance metrics as a dict.

    Args:
        session: CDP session with Performance enabled.
    """
    try:
        values = {item["name"]: item["value"] for item in session.send("Performance.getMetrics")["metrics"]}
        return {key: values.get(key, 0) for key in METRIC_KEYS}
    except Exception as error:
        raise RuntimeError(f"metrics failed: {error}") from error


def frame_counts(page, in_iframe):
    """Return the page's instrumentation counters.

    Args:
        page: Playwright page.
        in_iframe: read them from the embedded frame instead of the top page.
    """
    try:
        target = page.frames[1] if in_iframe else page.main_frame
        return target.evaluate("({ ...window.__idleCounts, animations: document.getAnimations().length })")
    except Exception as error:
        raise RuntimeError(f"frame_counts failed: {error}") from error


def idle_window(page, session, in_iframe, label, results):
    """Sit idle and record metric deltas.

    Args:
        page: Playwright page.
        session: CDP session.
        in_iframe: whether the explainer is in an iframe.
        label: scenario label.
        results: list to append to.
    """
    try:
        before, counts_before = metrics(session), frame_counts(page, in_iframe)
        page.wait_for_timeout(IDLE_SECONDS * 1000)
        after, counts_after = metrics(session), frame_counts(page, in_iframe)
        delta = {key: round(after[key] - before[key], 3) for key in METRIC_KEYS}
        delta["cpu_percent"] = round(100 * delta["TaskDuration"] / IDLE_SECONDS, 2)
        delta["counts"] = {key: counts_after[key] - counts_before.get(key, 0) for key in counts_after}
        delta["counts"]["animations_now"] = counts_after["animations"]
        results.append({"scenario": label, **delta})
        print(json.dumps(results[-1]), flush=True)
    except Exception as error:
        results.append({"scenario": label, "error": str(error)})


def main():
    """Run both scenarios and print the results as JSON lines."""
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        host_path = os.path.join(os.path.dirname(here), HOST_PAGE)
        with open(host_path, "w", encoding="utf-8") as handle:
            handle.write("<!DOCTYPE html><html><body style='margin:0'><iframe id='f' src='index.html' style='width:100%;border:0;display:block' height='900'></iframe>"
                         "<script>const f=document.getElementById('f');f.addEventListener('load',()=>{const d=f.contentDocument;"
                         "new ResizeObserver(()=>{f.style.height=d.documentElement.scrollHeight+'px';}).observe(d.documentElement);});</script></body></html>")
        results = []
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(executable_path=CHROME, headless=True)
            for scenario in ("top", "iframe"):
                context = browser.new_context(viewport={"width": 1200, "height": 900})
                context.add_init_script(COUNTER_SCRIPT)
                page = context.new_page()
                session = context.new_cdp_session(page)
                session.send("Performance.enable", {"timeDomain": "threadTicks"})
                in_iframe = scenario == "iframe"
                for level in LEVELS:
                    url = BASE + (HOST_PAGE if in_iframe else "index.html") + ("" if in_iframe else f"#{level}")
                    page.goto(url, wait_until="networkidle")
                    if in_iframe:
                        page.frames[1].evaluate(f"location.hash = '{level}'")
                    page.wait_for_timeout(3000)
                    idle_window(page, session, in_iframe, f"{scenario}/{level}", results)
                context.close()
            browser.close()
        os.remove(host_path)
        print("SUMMARY", json.dumps(results))
    except Exception as error:
        print("failed", error)
        sys.exit(1)


if __name__ == "__main__":
    main()
