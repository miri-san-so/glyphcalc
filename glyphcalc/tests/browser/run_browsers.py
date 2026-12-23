#!/usr/bin/env python3
"""Render the GlyphCalc browser test page (and the demo) in Chrome, Firefox and Safari.

Usage: python3 tests/browser/run_browsers.py [--no-safari] [--no-demo]

* Serves the glyphcalc/ folder on a free http://localhost port (the page POSTs its width checks here).
* Chrome and Firefox run headless with throwaway profiles in the scratch folder, so the user's
  own browser windows and profiles are never touched. Firefox's width report comes from a headless
  run kept open until the page posts it (its --screenshot run exits at the load event, which under
  load is before the page's checks finish); the screenshot is a second run.
* System WebKit (the engine inside Safari) renders the pages off-screen through
  webkit_snapshot.swift (WKWebView): screenshots without needing Screen Recording permission.
* Real Safari: the script opens ONE new Safari window, waits for the page's own width report,
  closes only that window, and quits Safari only if this script started it.
Screenshots go to tests/reports/screens/, results to tests/reports/browsers.json.
"""

import argparse
import http.server
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

BROWSER_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(BROWSER_DIR))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402
import make_test_page  # noqa: E402



def free_local_port():
    """Return a free localhost TCP port (concurrent runs in other checkouts must not collide on a fixed one)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.bind(("localhost", 0))
            return probe.getsockname()[1]
    except Exception as error:
        raise RuntimeError(f"free_local_port failed: {error}") from error


SERVER_PORT = free_local_port()
BASE_URL = f"http://localhost:{SERVER_PORT}"
TEST_PAGE_PATH = "/tests/browser/test.html"
DEMO_PAGE_PATH = "/demo/index.html"
SCREENS_DIR = os.path.join(constants.REPORTS_DIR, "screens")
# Per process (throwaway browser profiles), removed at the end of main.
SCRATCH_DIR = f"/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder/browsers-{os.getpid()}"
WINDOW_SIZE = (1300, 2000)
REPORT_TIMEOUT_SECONDS = 40
# Grace period for the page's POSTed report after a headless Chrome / WebKit run has exited. It returns
# as soon as the report arrives, so a green run is no slower.
POST_RUN_REPORT_TIMEOUT_SECONDS = 30
FIREFOX_STOP_TIMEOUT_SECONDS = 15
FIREFOX_PROFILE_NAME = "firefox-profile"
BROWSER_CHROME = "chrome"
BROWSER_FIREFOX = "firefox"
BROWSER_SAFARI = "safari"
BROWSER_WEBKIT = "webkit"
WEBKIT_SNAPSHOT_SOURCE = os.path.join(BROWSER_DIR, "webkit_snapshot.swift")
WEBKIT_SNAPSHOT_BINARY = os.path.join(constants.BUILD_DIR, "webkit_snapshot")
received_reports = {}


class ReportHandler(http.server.SimpleHTTPRequestHandler):
    """Static file server for glyphcalc/ that also accepts POST /report from the test page."""

    def __init__(self, *args, **kwargs):
        """Serve files from the project directory."""
        try:
            super().__init__(*args, directory=constants.PROJECT_DIR, **kwargs)
        except Exception as error:
            raise RuntimeError(f"ReportHandler init failed: {error}") from error

    def translate_path(self, path):
        """Serve the project folder; with GLYPHCALC_TIERS_DIR set, /fonts/GlyphCalc-* are the tiered builds.

        Args:
            path: request path.
        """
        try:
            return testlib.served_font_path(path) or super().translate_path(path)
        except Exception as error:
            raise RuntimeError(f"translate_path failed: {error}") from error

    def do_POST(self):
        """Store a JSON report posted by the test page, keyed by its browser name."""
        try:
            parsed = urllib.parse.urlparse(self.path)
            browser_name = urllib.parse.parse_qs(parsed.query).get("browser", ["unknown"])[0]
            body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
            received_reports[browser_name] = json.loads(body.decode("utf-8"))
            self.send_response(204)
            self.end_headers()
        except Exception as error:
            raise RuntimeError(f"do_POST failed: {error}") from error

    def end_headers(self):
        """Disable caching so every run loads the freshly built font."""
        try:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()
        except Exception as error:
            raise RuntimeError(f"end_headers failed: {error}") from error

    def log_message(self, format_string, *args):
        """Silence the per-request log lines.

        Args:
            format_string: unused.
            args: unused.
        """
        try:
            return None
        except Exception as error:
            raise RuntimeError(f"log_message failed: {error}") from error


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--no-safari", action="store_true")
        parser.add_argument("--no-demo", action="store_true")
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def start_server():
    """Start the HTTP server in a daemon thread and return it."""
    try:
        server = http.server.ThreadingHTTPServer(("localhost", SERVER_PORT), ReportHandler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        return server
    except Exception as error:
        raise RuntimeError(f"start_server failed: {error}") from error


def wait_for_report(browser_name, timeout_seconds=REPORT_TIMEOUT_SECONDS):
    """Return the page's report for one browser, or None after the timeout.

    Args:
        browser_name: key used in the ?browser= query.
        timeout_seconds: how long to wait.
    """
    try:
        deadline = time.time() + timeout_seconds
        while time.time() < deadline:
            if browser_name in received_reports:
                return received_reports[browser_name]
            time.sleep(0.2)
        return None
    except Exception as error:
        raise RuntimeError(f"wait_for_report failed: {error}") from error


def fresh_directory(path):
    """Delete and recreate a scratch directory (only ever called on paths under SCRATCH_DIR).

    Args:
        path: directory path inside SCRATCH_DIR.
    """
    try:
        if not path.startswith(SCRATCH_DIR):
            raise ValueError(f"refusing to clear {path}")
        shutil.rmtree(path, ignore_errors=True)
        os.makedirs(path, exist_ok=True)
        return path
    except Exception as error:
        raise RuntimeError(f"fresh_directory failed: {error}") from error


def run_chrome(page_path, screenshot_name, browser_key):
    """Load a page in headless Chrome and save a screenshot.

    Args:
        page_path: URL path on the local server.
        screenshot_name: file name under SCREENS_DIR.
        browser_key: ?browser= value for the report.
    """
    try:
        profile_dir = fresh_directory(os.path.join(SCRATCH_DIR, "chrome-profile"))
        screenshot_path = os.path.join(SCREENS_DIR, screenshot_name)
        subprocess.run([
            constants.CHROME_BINARY, "--headless=new", "--disable-gpu", "--hide-scrollbars",
            f"--user-data-dir={profile_dir}", "--no-first-run", "--no-default-browser-check",
            f"--window-size={WINDOW_SIZE[0]},{WINDOW_SIZE[1]}", "--virtual-time-budget=10000",
            f"--screenshot={screenshot_path}", f"{BASE_URL}{page_path}?browser={browser_key}",
        ], capture_output=True, text=True, timeout=120)
        return screenshot_path
    except Exception as error:
        raise RuntimeError(f"run_chrome failed: {error}") from error


def run_firefox(page_path, screenshot_name, browser_key):
    """Load a page in headless Firefox (separate throwaway profile) and save a screenshot.

    Args:
        page_path: URL path on the local server.
        screenshot_name: file name under SCREENS_DIR.
        browser_key: ?browser= value for the report.
    """
    try:
        profile_dir = fresh_directory(os.path.join(SCRATCH_DIR, FIREFOX_PROFILE_NAME))
        screenshot_path = os.path.join(SCREENS_DIR, screenshot_name)
        subprocess.run([
            constants.FIREFOX_BINARY, "--headless", "--no-remote", "--profile", profile_dir,
            "--window-size", f"{WINDOW_SIZE[0]},{WINDOW_SIZE[1]}",
            "--screenshot", screenshot_path, f"{BASE_URL}{page_path}?browser={browser_key}",
        ], capture_output=True, text=True, timeout=120)
        return screenshot_path
    except Exception as error:
        raise RuntimeError(f"run_firefox failed: {error}") from error


def collect_firefox_report(page_path, browser_key):
    """Keep a headless Firefox on a page until it posts its report (or the timeout); return the report or None.

    Firefox's --screenshot mode exits at the load event, which under load comes before the page's
    asynchronous font and width checks have posted their report; this run stays open until they have.

    Args:
        page_path: URL path on the local server.
        browser_key: ?browser= value for the report.
    """
    try:
        profile_dir = fresh_directory(os.path.join(SCRATCH_DIR, FIREFOX_PROFILE_NAME))
        process = subprocess.Popen([
            constants.FIREFOX_BINARY, "--headless", "--no-remote", "--profile", profile_dir,
            "--window-size", f"{WINDOW_SIZE[0]},{WINDOW_SIZE[1]}", f"{BASE_URL}{page_path}?browser={browser_key}",
        ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        try:
            return wait_for_report(browser_key)
        finally:
            process.terminate()
            try:
                process.wait(timeout=FIREFOX_STOP_TIMEOUT_SECONDS)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
    except Exception as error:
        raise RuntimeError(f"collect_firefox_report failed: {error}") from error


def run_applescript(script_text):
    """Run an AppleScript snippet and return its stdout.

    Args:
        script_text: AppleScript source.
    """
    try:
        completed = subprocess.run(["osascript", "-e", script_text], capture_output=True, text=True, timeout=60)
        if completed.returncode != 0:
            raise RuntimeError(completed.stderr.strip())
        return completed.stdout.strip()
    except Exception as error:
        raise RuntimeError(f"run_applescript failed: {error}") from error


def run_safari(page_path, browser_key):
    """Open the page in a NEW Safari window, wait for its width report, then close only that window.

    The page measures itself and POSTs the result, so no screen capture permission is needed.
    Safari is quit afterwards only if it was not running before.

    Args:
        page_path: URL path on the local server.
        browser_key: ?browser= value for the report.
    """
    try:
        was_running = subprocess.run(["pgrep", "-x", "Safari"], capture_output=True).returncode == 0
        page_url = f"{BASE_URL}{page_path}?browser={browser_key}"
        window_id = run_applescript(
            'tell application "Safari"\n'
            f'  make new document with properties {{URL:"{page_url}"}}\n'
            f'  set bounds of front window to {{40, 40, {40 + WINDOW_SIZE[0]}, {40 + WINDOW_SIZE[1]}}}\n'
            '  return id of front window\n'
            'end tell'
        )
        try:
            return wait_for_report(browser_key)
        finally:
            run_applescript(f'tell application "Safari" to close (every window whose id is {window_id})')
            if not was_running:
                run_applescript('tell application "Safari" to quit')
    except Exception as error:
        raise RuntimeError(f"run_safari failed: {error}") from error


def run_webkit_snapshot(page_path, screenshot_name, browser_key):
    """Render a page with the system WebKit (WKWebView, Safari's engine) and save a PNG.

    Args:
        page_path: URL path on the local server.
        screenshot_name: file name under SCREENS_DIR.
        browser_key: ?browser= value for the report.
    """
    try:
        if not (os.path.exists(WEBKIT_SNAPSHOT_BINARY)
                and os.path.getmtime(WEBKIT_SNAPSHOT_BINARY) >= os.path.getmtime(WEBKIT_SNAPSHOT_SOURCE)):
            os.makedirs(os.path.dirname(WEBKIT_SNAPSHOT_BINARY), exist_ok=True)
            subprocess.run([constants.SWIFT_COMPILER, "-O", WEBKIT_SNAPSHOT_SOURCE, "-o", WEBKIT_SNAPSHOT_BINARY],
                           check=True)
        screenshot_path = os.path.join(SCREENS_DIR, screenshot_name)
        subprocess.run([WEBKIT_SNAPSHOT_BINARY, f"{BASE_URL}{page_path}?browser={browser_key}", screenshot_path,
                        str(WINDOW_SIZE[0]), str(WINDOW_SIZE[1]), "2"], check=True, timeout=90)
        return screenshot_path
    except Exception as error:
        raise RuntimeError(f"run_webkit_snapshot failed: {error}") from error


def summarise(browser_name, report):
    """Return a one-line summary for a browser report.

    Args:
        browser_name: browser key.
        report: dict posted by the page, or None.
    """
    try:
        if report is None:
            return f"{browser_name}: no report received (check the screenshot)"
        known = report.get("known", [])
        return (f"{browser_name}: {report['passed']}/{report['total']} width checks pass {report['failures']}"
                f"; known engine limitations: {known}")
    except Exception as error:
        raise RuntimeError(f"summarise failed: {error}") from error


def main(argv=None):
    """Run every browser, collect reports and screenshots; return the exit status.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        make_test_page.main()
        os.makedirs(SCREENS_DIR, exist_ok=True)
        os.makedirs(SCRATCH_DIR, exist_ok=True)
        server = start_server()
        results = {}
        try:
            run_chrome(TEST_PAGE_PATH, "chrome-test.png", BROWSER_CHROME)
            results[BROWSER_CHROME] = wait_for_report(BROWSER_CHROME, POST_RUN_REPORT_TIMEOUT_SECONDS)
            results[BROWSER_FIREFOX] = collect_firefox_report(TEST_PAGE_PATH, BROWSER_FIREFOX)
            run_firefox(TEST_PAGE_PATH, "firefox-test.png", BROWSER_FIREFOX)
            run_webkit_snapshot(TEST_PAGE_PATH, "webkit-test.png", BROWSER_WEBKIT)
            results[BROWSER_WEBKIT] = wait_for_report(BROWSER_WEBKIT, POST_RUN_REPORT_TIMEOUT_SECONDS)
            if not arguments.no_safari:
                results[BROWSER_SAFARI] = run_safari(TEST_PAGE_PATH, BROWSER_SAFARI)
            if not arguments.no_demo:
                run_chrome(DEMO_PAGE_PATH, "chrome-demo.png", "chrome-demo")
                run_firefox(DEMO_PAGE_PATH, "firefox-demo.png", "firefox-demo")
                run_webkit_snapshot(DEMO_PAGE_PATH, "webkit-demo.png", "webkit-demo")
        finally:
            server.shutdown()
            shutil.rmtree(SCRATCH_DIR, ignore_errors=True)
        for browser_name, report in results.items():
            print(summarise(browser_name, report))
        with open(os.path.join(constants.REPORTS_DIR, "browsers.json"), "w", encoding="utf-8") as report_file:
            json.dump(results, report_file, indent=1)
        print(f"screenshots in {SCREENS_DIR}")
        all_pass = all(report is not None and report["passed"] == report["total"] for report in results.values())
        return 0 if all_pass else 1
    except Exception as error:
        raise RuntimeError(f"run_browsers main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
