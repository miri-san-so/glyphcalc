#!/usr/bin/env python3
"""Gecko fallback for the browser width rows (research/v3-qmark-v2.md, section 9).

tests/browser/run_browsers.py drives the stock Firefox with `--headless --screenshot`; on a loaded machine that
mode can exit before `document.fonts.ready` resolves ("no report received", seen on main's unchanged fonts too).
This script loads the same test page in Playwright's Firefox (Gecko) and waits for the page's own report, so the
known-width rows of a test tree (make_test_tree.sh) are still measured on Gecko.

Usage: python3 research/artifacts/v3/qmark-v2/gecko_rows.py TREE_DIR [--port 18963] [--report PATH]
"""

import argparse
import functools
import http.server
import json
import os
import sys
import threading

from playwright.sync_api import sync_playwright

TEST_PAGE = "tests/browser/test.html"
REPORT_ROUTE = "**/report*"
BROWSER_KEY = "firefox"   # the page applies its per-browser known limitations by this key
WAIT_MILLISECONDS = 120000
WINDOW = {"width": 1300, "height": 2000}
# The installed Playwright package and its browser cache may differ in revision; GLYPHCALC_GECKO_BINARY picks one.
GECKO_BINARY = os.environ.get("GLYPHCALC_GECKO_BINARY")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("tree")
        parser.add_argument("--port", type=int, default=18963)
        parser.add_argument("--report", default=None)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    """Static file handler without per-request logging or caching."""

    def end_headers(self):
        """Disable caching so the freshly built font loads."""
        try:
            self.send_header("Cache-Control", "no-store")
            super().end_headers()
        except Exception as error:
            raise RuntimeError(f"end_headers failed: {error}") from error

    def log_message(self, format_string, *args):
        """Silence the request log.

        Args:
            format_string: unused.
            args: unused.
        """
        try:
            return None
        except Exception as error:
            raise RuntimeError(f"log_message failed: {error}") from error


def main(argv=None):
    """Serve the tree, load the page in Playwright Firefox and print/write the page's report.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        handler = functools.partial(QuietHandler, directory=os.path.abspath(arguments.tree))
        server = http.server.ThreadingHTTPServer(("localhost", arguments.port), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        captured = {}

        def on_report(route):
            """Keep the posted report and answer 204.

            Args:
                route: Playwright route of the POST.
            """
            try:
                captured["report"] = json.loads(route.request.post_data or "{}")
                route.fulfill(status=204, body="")
            except Exception as error:
                raise RuntimeError(f"on_report failed: {error}") from error

        with sync_playwright() as playwright:
            browser = playwright.firefox.launch(executable_path=GECKO_BINARY)
            page = browser.new_page(viewport=WINDOW)
            page.route(REPORT_ROUTE, on_report)
            page.goto(f"http://localhost:{arguments.port}/{TEST_PAGE}?browser={BROWSER_KEY}")
            page.wait_for_function("document.title.startsWith('PASS') || document.title.startsWith('FAIL')"
                                   " || document.title.startsWith('ERROR')", timeout=WAIT_MILLISECONDS)
            page.wait_for_timeout(500)
            title = page.title()
            version = browser.version
            browser.close()
        server.shutdown()
        report = dict(captured.get("report", {}), title=title, gecko_version=version)
        print(f"gecko {version}: {title}")
        print(f"  passed {report.get('passed')}/{report.get('total')} failures {report.get('failures')} "
              f"known {report.get('known')}")
        if arguments.report:
            with open(arguments.report, "w", encoding="utf-8") as handle:
                json.dump(report, handle, indent=1, ensure_ascii=False)
        return 0 if title.startswith("PASS") else 1
    except Exception as error:
        raise RuntimeError(f"gecko_rows main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
