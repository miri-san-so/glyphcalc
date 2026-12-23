#!/usr/bin/env python3
"""RT6-A PDF / copy-paste leg: glyphcalc/tests/test_pdf_text.py on the TIERS fonts, with tier lines added.

The PDF text layer must equal the typed text (results stay out of it, RT4-C C-1 / D49). The tiers add glyph
families (hd*, hpt*, hpad*, the long rods, ovf1, topL); this runs the shipped PDF test (Chrome, WebKit,
Firefox) on the tiers WOFF2 files with extra lines whose operands use the long tier.

Usage
    python3 research/artifacts/rt6/pdf_tiers.py [--main]

It copies the tiers WOFF2 files (RT6_TIERS_DIR) to a scratch directory under the names test_pdf_text expects
(GlyphCalc-<style>.woff2) and writes the report to research/artifacts/rt6/results/pdf-text-tiers.json.
"""

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import attack_tiers  # noqa: E402
from attack_tiers import constants  # noqa: E402

sys.path.insert(0, attack_tiers.TESTS)
import test_pdf_text  # noqa: E402

FONT_DIR = os.path.join(attack_tiers.SCRATCH, "pdf-fonts")
REPORT = os.path.join(attack_tiers.RESULTS, "pdf-text-tiers.json")
REPORT_MAIN = os.path.join(attack_tiers.RESULTS, "pdf-text-main.json")
MAIN_FLAG = "--main"
W1 = attack_tiers.W1
EXTRA_REGULAR = [
    "123456789012345678901+1=", "1+2+3+" + "1" + "0" * W1 + "=", "total -" + "5" * (W1 + 1) + ".25+1= ok",
    "1+1= " + "1" + "0" * W1 + "-1= 22/7=",
]
EXTRA_STRICT = ["=" + line if line[0].isdigit() else line for line in EXTRA_REGULAR[:2]] + [
    "=1+1= =" + "1" + "0" * W1 + "-1="]


def prepare_fonts():
    """Copy the tiers WOFF2 files under the names test_pdf_text expects; return the directory."""
    try:
        attack_tiers.ensure_dir(FONT_DIR)
        for style in attack_tiers.STYLES:
            source = attack_tiers.tiers_paths(style)["woff2"]
            target = os.path.join(FONT_DIR, os.path.basename(constants.font_paths(style)["woff2"]))
            shutil.copyfile(source, target)
        return FONT_DIR
    except Exception as error:
        raise RuntimeError(f"prepare_fonts failed: {error}") from error


def main(argv=None):
    """Patch the line lists and the report path, then run test_pdf_text on the tiers fonts (or, with --main, on
    main's shipped fonts with the same extra lines, as the reference).

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        use_main = MAIN_FLAG in (sys.argv[1:] if argv is None else argv)
        test_pdf_text.TYPED_LINES[constants.STYLE_REGULAR] += EXTRA_REGULAR
        test_pdf_text.TYPED_LINES[constants.STYLE_STRICT] += EXTRA_STRICT
        constants.PDF_TEXT_REPORT_PATH = REPORT_MAIN if use_main else REPORT
        attack_tiers.ensure_dir(attack_tiers.RESULTS)
        return test_pdf_text.main([] if use_main else ["--font-dir", prepare_fonts()])
    except Exception as error:
        raise RuntimeError(f"pdf_tiers main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
