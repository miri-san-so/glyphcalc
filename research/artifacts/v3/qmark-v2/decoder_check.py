#!/usr/bin/env python3
"""Check that the independent outline decoder (tests/outline_decoder.py) tells every `=?` drawing apart from the
plain '=', the '?', the '≠' and a typed '≟' (U+225F, not in the font: it decodes to the source character), and
that it agrees with the display-map decoder on mixed lines (research/v3-qmark-v2.md section 13).

Usage:
    python3 research/artifacts/v3/qmark-v2/decoder_check.py FONT_DIR [FONT_DIR ...] [--report PATH]
Each FONT_DIR holds GlyphCalc-Regular.ttf and its .display.json (build_font.py --qmark STYLE --output-dir).
"""

import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_DIR = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "tests"))
sys.path.insert(0, os.path.join(REPO_DIR, "glyphcalc", "src"))

import testlib  # noqa: E402
from testlib import constants  # noqa: E402
from outline_decoder import OutlineDecoder  # noqa: E402
from test_outline_decoder import IdShaper  # noqa: E402

OVER_LIMIT = "3\u00d7" + "7" * (constants.DEFAULT_MAX_DIGITS + 1) + "="
LINES = (OVER_LIMIT + " end", "x=? 1\u225f2 2\u22603 1=1", "129+871= " + OVER_LIMIT + " 17/5=",
         "9" * (constants.DEFAULT_ADDSUB_DIGITS + 1) + "+1= ?=")
PROBE_CHARACTERS = (constants.CHAR_EQUAL, "?", "\u2260")
REPORT_DEFAULT = os.path.join(HERE, "results", "decoder_check.json")


def parse_arguments(argv=None):
    """Parse command-line arguments.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
        parser.add_argument("font_dirs", nargs="+")
        parser.add_argument("--report", default=REPORT_DEFAULT)
        return parser.parse_args(argv)
    except Exception as error:
        raise RuntimeError(f"parse_arguments failed: {error}") from error


def check_font(font_dir):
    """Return the check results of one font directory.

    Args:
        font_dir: directory with GlyphCalc-Regular.ttf and .display.json.
    """
    try:
        font_path = os.path.join(font_dir, "GlyphCalc-Regular.ttf")
        widths, display_map = testlib.load_display_map(os.path.join(font_dir, "GlyphCalc-Regular.display.json"))
        oracle = testlib.build_oracle_pattern(widths, constants.BOUNDARY_LOOSE)
        decoder = OutlineDecoder(font_path)
        shaper = IdShaper(font_path)
        names = shaper.glyph_names
        mark_ids = [names.index(name) for name in sorted(display_map[testlib.QMARK_GLYPHS_KEY])]
        mark_classes = {(decoder.classify(glyph_id).text, decoder.classify(glyph_id).is_qmark) for glyph_id in mark_ids}
        probes = {}
        for character in PROBE_CHARACTERS:
            glyph_id = names.index(decoder.font.getBestCmap()[ord(character)])
            glyph_class = decoder.classify(glyph_id)
            probes[character] = {"text": glyph_class.text, "is_qmark": glyph_class.is_qmark,
                                 "same_outline_as_mark": decoder.glyph_signature(glyph_id)
                                 in {decoder.glyph_signature(mark_id) for mark_id in mark_ids}}
        lines = []
        for text in LINES:
            glyph_ids, clusters = shaper.shape(text)
            outline_text = decoder.decode(glyph_ids, clusters, text, mark_results=True, mark_qmark=True)
            expected = oracle.render(text, mark_results=True, mark_qmark=True)
            lines.append({"input": text[:40], "outline": outline_text, "expected": expected,
                          "ok": outline_text == expected})
        passed = (mark_classes == {(constants.CHAR_EQUAL, True)}
                  and all(not probe["is_qmark"] and not probe["same_outline_as_mark"] and probe["text"] == character
                          for character, probe in probes.items())
                  and all(line["ok"] for line in lines))
        return {"font_dir": font_dir, "qmark_cells": display_map.get(testlib.QMARK_CELLS_KEY),
                "mark_classes": sorted(mark_classes), "probes": probes, "lines": lines, "passed": passed}
    except Exception as error:
        raise RuntimeError(f"check_font({font_dir}) failed: {error}") from error


def main(argv=None):
    """Run the checks on every font directory; return 1 on any failure.

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        arguments = parse_arguments(argv)
        results = [check_font(font_dir) for font_dir in arguments.font_dirs]
        for result in results:
            print(f"{os.path.basename(result['font_dir']):12s} passed={result['passed']} marks={result['mark_classes']} "
                  f"probes={ {key: (value['text'], value['is_qmark']) for key, value in result['probes'].items()} } "
                  f"lines ok {sum(line['ok'] for line in result['lines'])}/{len(result['lines'])}")
            for line in result["lines"]:
                if not line["ok"]:
                    print(f"    MISMATCH {line['input']!r}: outline {line['outline']!r} expected {line['expected']!r}")
        with open(arguments.report, "w", encoding="utf-8") as handle:
            json.dump(results, handle, indent=1, ensure_ascii=False)
        return 0 if all(result["passed"] for result in results) else 1
    except Exception as error:
        raise RuntimeError(f"decoder_check main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
