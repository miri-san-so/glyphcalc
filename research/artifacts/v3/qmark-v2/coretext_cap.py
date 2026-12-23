#!/usr/bin/env python3
"""CoreText growth cap (D29) with the v3 `=?` prototype (research/v3-qmark-v2.md).

CoreText skips every later lookup once a shaping grows past about 128x its input. The shipped frame
(W = 160) keeps `1+1=` at 48.25x; a test build with a wider frame (--addsub-digits 700: 1+1= grows past the
cap) shows what a reader sees when CoreText gives up: main's font a bare '=', the qmark font `=?`, never a
number. Both fonts are built here into the output directory and shaped through tests/coretext/ctbatch.

Usage:
    python3 research/artifacts/v3/qmark-v2/coretext_cap.py --output-dir DIR [--addsub-digits 700] [--report PATH]
"""

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
GLYPHCALC_DIR = os.path.join(REPO_DIR, "glyphcalc")
sys.path.insert(0, os.path.join(GLYPHCALC_DIR, "tests"))
sys.path.insert(0, os.path.join(GLYPHCALC_DIR, "src"))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402
import test_coretext  # noqa: E402

BUILD_SCRIPT = os.path.join(GLYPHCALC_DIR, "src", "build_font.py")
CAP_LINES = ("1+1=", "12+30=", "129+871=", "1+1= 2+2=", "3-5=", "6*7=", "17/5=", "2+2=5", "x1=")
VARIANT_MAIN = "main"
VARIANT_QMARK = "qmark"
REPORT_DEFAULT = os.path.join(HERE, "results", "coretext_cap.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--output-dir", required=True)
        parser.add_argument("--addsub-digits", type=int, default=700)
        parser.add_argument("--report", default=REPORT_DEFAULT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def build_variant(output_dir, addsub_digits, qmark):
    """Build one wide-frame Regular font; return (font path, display map path).

    Args:
        output_dir: parent output directory.
        addsub_digits: W of the test build.
        qmark: True for the `=?` prototype.
    """
    try:
        directory = os.path.join(output_dir, VARIANT_QMARK if qmark else VARIANT_MAIN)
        command = [sys.executable, BUILD_SCRIPT, "--boundary", constants.BOUNDARY_LOOSE, "--addsub-digits",
                   str(addsub_digits), "--output-dir", directory] + (["--qmark"] if qmark else [])
        subprocess.run(command, check=True, capture_output=True, text=True)
        basename = constants.font_basename(constants.STYLE_REGULAR)
        return os.path.join(directory, basename + ".ttf"), os.path.join(directory, basename + ".display.json")
    except Exception as error:
        raise RuntimeError(f"build_variant({qmark}) failed: {error}") from error


def main(argv=None):
    """Shape the cap lines with both wide-frame fonts through CoreText and report what shows.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        test_coretext.ensure_binary()
        report = {"addsub_digits": arguments.addsub_digits, "variants": {}}
        for qmark in (False, True):
            font_path, display_path = build_variant(arguments.output_dir, arguments.addsub_digits, qmark)
            _widths, display_map = testlib.load_display_map(display_path)
            results = test_coretext.shape_with_coretext(font_path, list(CAP_LINES))
            rows = []
            for text, (names, clusters) in zip(CAP_LINES, results):
                decoded = testlib.decode_glyphs(names, clusters, text, display_map, mark_results=True, mark_qmark=True)
                # Unfinished state glyphs (CoreText skipped the lookups after the cap) are empty, zero advance.
                hidden = decoded.count(constants.DISPLAY_UNFINISHED)
                shown = decoded.replace(constants.DISPLAY_UNFINISHED, "").replace(constants.QMARK_SENTINEL, "?")
                rows.append({"input": text, "shown": shown, "glyphs": len(names), "invisible_state_glyphs": hidden,
                             "growth": round(len(names) / len(text), 2)})
                print(f"{VARIANT_QMARK if qmark else VARIANT_MAIN:6s} {text!r:14s} -> {shown!r:30s} "
                      f"{len(names)} glyphs ({len(names) / len(text):.1f}x)")
            report["variants"][VARIANT_QMARK if qmark else VARIANT_MAIN] = rows
        os.makedirs(os.path.dirname(arguments.report), exist_ok=True)
        with open(arguments.report, "w", encoding="utf-8") as handle:
            json.dump(report, handle, indent=1, ensure_ascii=False)
        print(f"report -> {arguments.report}")
        return 0
    except Exception as error:
        raise RuntimeError(f"coretext_cap main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
