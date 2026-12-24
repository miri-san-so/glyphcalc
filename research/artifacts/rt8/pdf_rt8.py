#!/usr/bin/env python3
"""RT8 PDF leg: glyphcalc/tests/test_pdf_text.py (Chrome, WebKit, Firefox print to PDF; text layer) on the RT8
3-digit-divisor lines, with the K = 3 candidate fonts (default) or the released v3.0 fonts (--v30).
The text layer must be the typed text (a result, the bar, the cut marker must never be in it).

Usage: <venv python> research/artifacts/rt8/pdf_rt8.py [--v30]
Report: research/artifacts/rt8/results/browser/pdf-text-<k3|v30>.json
"""

import os
import shutil
import sys

import rt8lib
from rt8lib import constants

sys.path.insert(0, rt8lib.TESTS)
import test_pdf_text  # noqa: E402

BODIES = ["1000/37=", "5/007=", "5/0007=", "5/000=", "1/256=", "100/999=", "1/998=", "99999999999999999999/999=",
          "12345678901234567890/123=", "1/7= 1/77= 1/777=", "7/100=", "3/125=", "12/365=", "1000/373="]
SPLITTERS = ("\u00a0", "\u200b", "\u00ad", "\u200d", "\u2060", "\ufe0f")


def pdf_lines(style):
    """Return the typed lines of one style.

    Args:
        style: Regular or Strict.
    """
    try:
        prefix = rt8lib.style_prefix(style)
        lines = [" ".join(prefix + part for part in body.split(" ")) for body in BODIES]
        lines.append(" ".join([prefix + "1000/373="] * 10))
        for character in SPLITTERS:
            for position in (1, 3, 6, 8):
                text = prefix + "1000/373="
                lines.append(text[:position + len(prefix)] + character + text[position + len(prefix):])
        return lines
    except Exception as error:
        raise RuntimeError(f"pdf_lines failed: {error}") from error


def main():
    """Run test_pdf_text on the RT8 lines; return its exit status."""
    try:
        use_v30 = "--v30" in sys.argv[1:]
        name = "v30" if use_v30 else "k3"
        for style in rt8lib.STYLES:
            test_pdf_text.TYPED_LINES[style] = pdf_lines(style)
            test_pdf_text.QMARK_LINES[style] = []
            test_pdf_text.DIV_LINES[style] = []
        constants.PDF_TEXT_FONT_SIZE_PX = 8
        constants.PDF_TEXT_REPORT_PATH = os.path.join(rt8lib.RESULTS, "browser", f"pdf-text-{name}.json")
        constants.PDF_TEXT_SCRATCH_DIR = rt8lib.ensure_dir(os.path.join(rt8lib.SCRATCH, f"pdf-{name}"))
        arguments = []
        if not use_v30:
            font_dir = rt8lib.ensure_dir(os.path.join(rt8lib.SCRATCH, "pdf-fonts-k3"))
            for style in rt8lib.STYLES:
                shutil.copyfile(rt8lib.font_paths("k3", style)["woff2"],
                                os.path.join(font_dir, f"GlyphCalc-{style}.woff2"))
            arguments = ["--font-dir", font_dir]
        return test_pdf_text.main(arguments)
    except Exception as error:
        print(f"pdf_rt8 failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
