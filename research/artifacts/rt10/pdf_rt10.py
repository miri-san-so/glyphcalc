#!/usr/bin/env python3
"""RT10: glyphcalc/tests/test_pdf_text.py with extra K = 2 division lines (the new `kd2Op_*` operator glyphs).

The test is run unchanged except that its DIV_LINES gain RT10_LINES (Strict: with the '=' start marker).

Usage: python3 research/artifacts/rt10/pdf_rt10.py [--qmark-lines]
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "..", "glyphcalc", "tests"))

import test_pdf_text  # noqa: E402
from testlib import constants  # noqa: E402

DIVIDE = "\u00f7"
RT10_LINES = ("1/12=", f"1000{DIVIDE}37=", "-1000/37=", "1000/037=", "1000/00=", f"7{DIVIDE}01= 1/99=",
              "7/3= 1000/37= 1000/123=", "99/99= 0/7=")


def main():
    """Extend the division lines and run the PDF text test; return its exit status."""
    try:
        test_pdf_text.DIV_LINES[constants.STYLE_REGULAR].extend(RT10_LINES)
        test_pdf_text.DIV_LINES[constants.STYLE_STRICT].extend("=" + line.replace(" ", " =") for line in RT10_LINES)
        return test_pdf_text.main(sys.argv[1:])
    except Exception as error:
        raise RuntimeError(f"pdf_rt10 main failed: {error}") from error


if __name__ == "__main__":
    sys.exit(main())
