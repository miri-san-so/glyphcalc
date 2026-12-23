#!/usr/bin/env python3
"""RT6-B PDF / copy-paste leg: glyphcalc/tests/test_pdf_text.py on the K = 4 division prototype, with grid lines.

The PDF text layer must equal the typed text (results stay out of it, RT4-C C-1 / D49). The prototype adds the
kd* glyph family (the B digits, operator and '=' forms that draw as the typed characters), the grid cells and the
hNull / hsNull / resNull result family; this runs the shipped PDF test (Chrome, WebKit, Firefox) on the prototype
WOFF2 files with extra multi-digit division lines.

Usage
    python3 research/artifacts/rt6b/pdf_div.py [--main]

It copies the prototype WOFF2 files to a scratch directory under the names test_pdf_text expects and writes the
report to research/artifacts/rt6b/results/pdf-text-div.json (pdf-text-main.json with --main).
"""

import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import attack_div  # noqa: E402
from attack_div import constants  # noqa: E402

sys.path.insert(0, attack_div.TESTS)
import test_pdf_text  # noqa: E402

FONT_DIR = os.path.join(attack_div.SCRATCH, "pdf-fonts")
REPORT = os.path.join(attack_div.RESULTS, "pdf-text-div.json")
REPORT_MAIN = os.path.join(attack_div.RESULTS, "pdf-text-main.json")
MAIN_FLAG = "--main"
EXTRA_REGULAR = ["1000/37=", "10001/1000=", "1000/999= ok", "100/007=", "5/0000=", "84/12=", "1/10= 17/5= 22/7=",
                 "12345678901234567890/77=", "100000/9999=", "1000\u00f737=", "x 1000/37=27r1"]
EXTRA_STRICT = ["=1000/37=", "=10001/1000=", "=1/10= 17/5=", " 100000/9999=", "1000/37="]


def prepare_fonts():
    """Copy the prototype WOFF2 files under the names test_pdf_text expects; return the directory."""
    try:
        attack_div.ensure_dir(FONT_DIR)
        for style in attack_div.STYLES:
            source = attack_div.div_paths(style)["ttf"].replace(".ttf", ".woff2")
            target = os.path.join(FONT_DIR, os.path.basename(constants.font_paths(style)["woff2"]))
            shutil.copyfile(source, target)
        return FONT_DIR
    except Exception as error:
        raise RuntimeError(f"prepare_fonts failed: {error}") from error


def main(argv=None):
    """Patch the line lists and the report path, then run test_pdf_text on the prototype fonts (or, with --main,
    on main's shipped fonts with the same extra lines, as the reference).

    Args:
        argv: argument list (defaults to sys.argv[1:]).
    """
    try:
        use_main = MAIN_FLAG in (sys.argv[1:] if argv is None else argv)
        test_pdf_text.TYPED_LINES[constants.STYLE_REGULAR] += EXTRA_REGULAR
        test_pdf_text.TYPED_LINES[constants.STYLE_STRICT] += EXTRA_STRICT
        constants.PDF_TEXT_REPORT_PATH = REPORT_MAIN if use_main else REPORT
        attack_div.ensure_dir(attack_div.RESULTS)
        return test_pdf_text.main([] if use_main else ["--font-dir", prepare_fonts()])
    except Exception as error:
        raise RuntimeError(f"pdf_div main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
