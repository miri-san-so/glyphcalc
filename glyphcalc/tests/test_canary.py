#!/usr/bin/env python3
"""GSUB-drop canary (decision D21): known expressions MUST compute, or this fails loudly.

HarfBuzz silently discards the whole GSUB when its sanitizer budget runs out, and browsers'
OTS sanitizer can reject or strip tables; either way text then renders unchanged and nothing
looks broken. This canary shapes a few known expressions through every path we can reach:

  * HarfBuzz in-process (uharfbuzz) on the TTF and on the decoded WOFF2
  * the hb-shape CLI (a different HarfBuzz version)
  * HarfBuzz on the font after the OTS sanitizer (what Chrome and Firefox load)
  * Apple CoreText (Safari, TextEdit, Pages)

Usage: python3 tests/test_canary.py [--font PATH] [--woff2 PATH]
"""

import argparse
import io
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402
import test_coretext  # noqa: E402

from fontTools.ttLib import TTFont  # noqa: E402

SCRATCH_DIR = "/private/tmp/claude-501/s/953631655332/scratchpad/v1-builder"
BANNER = "!" * 72


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("--font", default=constants.TTF_PATH)
        parser.add_argument("--woff2", default=constants.WOFF2_PATH)
        parser.add_argument("--display", default=constants.DISPLAY_MAP_PATH)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def decoded_woff2_path(woff2_path):
    """Decode the WOFF2 back to a plain sfnt file and return its path.

    Args:
        woff2_path: path of the WOFF2.
    """
    try:
        font = TTFont(woff2_path)
        font.flavor = None
        output_path = os.path.join(SCRATCH_DIR, "canary_from_woff2.ttf")
        os.makedirs(SCRATCH_DIR, exist_ok=True)
        font.save(output_path)
        return output_path
    except Exception as error:
        raise RuntimeError(f"decoded_woff2_path failed: {error}") from error


def ots_sanitized_path(font_path):
    """Run the OTS sanitizer (as Chrome/Firefox do) and return the sanitized font path.

    Args:
        font_path: path of the TTF or WOFF2.
    """
    try:
        output_path = os.path.join(SCRATCH_DIR, "canary_ots_" + os.path.basename(font_path) + ".ttf")
        completed = subprocess.run([sys.executable, "-m", "ots", font_path, output_path],
                                   capture_output=True, text=True)
        if completed.returncode != 0:
            raise RuntimeError(f"OTS rejected {font_path}: {completed.stdout} {completed.stderr}")
        return output_path
    except Exception as error:
        raise RuntimeError(f"ots_sanitized_path failed: {error}") from error


def check_engine(label, shape_function, display_map):
    """Shape every canary case with one engine; return a list of failure strings.

    Args:
        label: engine description.
        shape_function: callable(list of texts) -> list of (names, clusters).
        display_map: glyph name -> displayed text.
    """
    try:
        texts = [text for text, _ in constants.CANARY_CASES]
        failures = []
        for (text, expected), (names, clusters) in zip(constants.CANARY_CASES, shape_function(texts)):
            actual = testlib.decode_glyphs(names, clusters, text, display_map)
            status = "ok  " if actual == expected else "FAIL"
            print(f"  [{status}] {label:32s} {text!r:16} -> {actual!r}")
            if actual != expected:
                failures.append(f"{label}: {text!r} rendered {actual!r}, expected {expected!r}")
        return failures
    except Exception as error:
        return [f"{label}: engine error {error}"]


def in_process_shaper(font_path):
    """Return a batch shape function backed by uharfbuzz.

    Args:
        font_path: font file path.
    """
    try:
        shaper = testlib.HarfBuzzShaper(font_path)

        def shape_all(texts):
            """Shape every text with uharfbuzz."""
            try:
                return [shaper.shape(text) for text in texts]
            except Exception as inner_error:
                raise RuntimeError(f"shape_all failed: {inner_error}") from inner_error

        return shape_all
    except Exception as error:
        raise RuntimeError(f"in_process_shaper failed: {error}") from error


def main(argv=None):
    """Run the canary on every engine; return 0 only if every case computes everywhere.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        _, display_map = testlib.load_display_map(arguments.display)
        print("GSUB-drop canary")
        failures = []
        failures += check_engine("HarfBuzz (uharfbuzz) TTF", in_process_shaper(arguments.font), display_map)
        failures += check_engine("HarfBuzz (uharfbuzz) WOFF2",
                                 in_process_shaper(decoded_woff2_path(arguments.woff2)), display_map)
        failures += check_engine(
            "hb-shape CLI TTF",
            lambda texts: testlib.shape_with_cli(arguments.font, texts, os.path.join(SCRATCH_DIR, "canary.txt")),
            display_map)
        failures += check_engine("HarfBuzz after OTS (WOFF2)",
                                 in_process_shaper(ots_sanitized_path(arguments.woff2)), display_map)
        if sys.platform == "darwin":
            failures += check_engine("CoreText",
                                     lambda texts: test_coretext.shape_with_coretext(arguments.font, texts),
                                     display_map)
        if failures:
            print(BANNER)
            print("CANARY FAILED: the font does NOT compute. The GSUB was probably dropped by a")
            print("sanitizer (HarfBuzz budget or OTS) or a lookup is broken. Do not ship this build.")
            for failure in failures:
                print("  - " + failure)
            print(BANNER)
            return 1
        print("CANARY OK: every engine computes every canary expression.")
        return 0
    except Exception as error:
        raise RuntimeError(f"test_canary main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
