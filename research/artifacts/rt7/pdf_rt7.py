#!/usr/bin/env python3
"""RT7 PDF leg: glyphcalc/tests/test_pdf_text.py (Chrome, WebKit, Firefox print to PDF; text layer, PDFKit)
on RT7 lines with the v3.0 RC fonts: long-tier results (up to 161 result digits), `=?` lines, the keycap and
VS16 glyphs (covered since v3.0, zero advance for VS16), emoji next to operands, NBSP and ZWSP lines. The text
layer must be the typed text ('=' for every `=?`, never a result digit).

The page font size is lowered to 4 px so a 323-cell line fits the page; the report is written to
results/pdf-text.json (not to tests/reports).

Usage: python3 research/artifacts/rt7/pdf_rt7.py
"""

import os
import sys

import rt7lib
from rt7lib import constants

sys.path.insert(0, rt7lib.TESTS)
import test_pdf_text  # noqa: E402

KEYCAP, VS16 = "\u20e3", "\ufe0f"


def rt7_lines():
    """Return {style: lines} for the RT7 PDF page."""
    try:
        lines = {}
        for style in rt7lib.STYLES:
            prefix = rt7lib.style_prefix(style)
            signed = prefix or " "
            lines[style] = [
                f"{prefix}{'1' * 60}+1=", f"{prefix}{'9' * 160}+1=", f"{prefix}{'9' * 20}+1=",
                f"{prefix}0.00000001+{'9' * 20}=", f"{signed}-{'9' * 21}-1=", f"{prefix}1{'0' * 21}-1=",
                f"{prefix}{'1' * 161}+1=", f"{prefix}5\u00d7{'3' * 21}= {prefix}1+1=",
                f"{prefix}1{VS16}{KEYCAP}+1=", f"#{VS16}{KEYCAP}{prefix}1+1=", f"{prefix}12{KEYCAP}22+1=",
                f"{prefix}1{VS16}000/7=", f"\U0001F44D\U0001F3FD {prefix}1+1=", f"{prefix}2+2=\u00a05",
                f"{prefix}12+30=\u00a0{prefix}7-9=", f"x{prefix}=? {prefix}2+2=5",
            ]
        return lines
    except Exception as error:
        raise RuntimeError(f"rt7_lines failed: {error}") from error


def main():
    """Run test_pdf_text on the RT7 lines; return its exit status."""
    try:
        for style, lines in rt7_lines().items():
            test_pdf_text.TYPED_LINES[style] = lines
            test_pdf_text.QMARK_LINES[style] = []
        constants.PDF_TEXT_FONT_SIZE_PX = 4
        constants.PDF_TEXT_REPORT_PATH = os.path.join(rt7lib.ensure_dir(rt7lib.RESULTS), "pdf-text.json")
        constants.PDF_TEXT_SCRATCH_DIR = rt7lib.ensure_dir(os.path.join(rt7lib.SCRATCH, "pdf"))
        return test_pdf_text.main([])
    except Exception as error:
        print(f"pdf_rt7 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
