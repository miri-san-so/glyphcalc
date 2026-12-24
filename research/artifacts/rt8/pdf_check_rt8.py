#!/usr/bin/env python3
"""RT8: read results/browser/pdf-text-<k3|v30>.json (pdf_rt8.py) order-free. test_pdf_text pairs typed and extracted lines by index,
so one line that a PDF writer splits (an emoji on its own line) or a reader that joins lines (PDFKit) shifts every
later pair. Here every typed line is looked up in the whole extracted text with runs of white space collapsed, and
the extracted text is searched for what must never be there: a `?` that was not typed (a copied `=?`) and digit
runs that were not typed (a copied result).

Usage: python3 research/artifacts/rt8/pdf_check_rt8.py
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPACES = re.compile(r"[\s\u00a0\u202f]+")
DIGIT_RUN = re.compile(r"\d+")


def normalize(text):
    """Collapse white space (NBSP and NNBSP included) to one space and strip the ends.

    Args:
        text: a string or None.
    """
    try:
        return SPACES.sub(" ", text or "").strip()
    except Exception as error:
        raise RuntimeError(f"normalize failed: {error}") from error


def flatten(value):
    """Return the extracted text of one entry as a list of strings.

    Args:
        value: a string, a list of strings or None.
    """
    try:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(item) for item in value]
        return [str(value)]
    except Exception as error:
        raise RuntimeError(f"flatten failed: {error}") from error


def check(lines):
    """Return (typed lines found, typed lines, extra '?', extra digit runs) for one extraction.

    Args:
        lines: the report's list of {typed, extracted} pairs.
    """
    try:
        typed = [line["typed"] for line in lines if line.get("typed") is not None]
        extracted = []
        for line in lines:
            extracted.extend(flatten(line.get("extracted")))
        whole = normalize(" ".join(extracted))
        typed_text = " ".join(typed)
        found = sum(1 for line in typed if normalize(line) in whole)
        extra_marks = whole.count("?") - normalize(typed_text).count("?")
        typed_runs = set(DIGIT_RUN.findall(typed_text))
        extra_runs = sorted(set(run for run in DIGIT_RUN.findall(whole) if run not in typed_runs))
        return found, len(typed), extra_marks, extra_runs
    except Exception as error:
        raise RuntimeError(f"check failed: {error}") from error


def main():
    """Print the order-free check for every engine, style and extractor."""
    try:
        for name in ("k3", "v30"):
            with open(os.path.join(HERE, "results", "browser", f"pdf-text-{name}.json"), encoding="utf-8") as handle:
                report = json.load(handle)
            for engine, styles in report["engines"].items():
                for style, entry in styles.items():
                    for extractor in ("lines", "pdfkit"):
                        if not entry.get(extractor):
                            continue
                        found, total, extra_marks, extra_runs = check(entry[extractor])
                        print(f"{name:3} {engine:8} {style:8} {extractor:7} typed lines found {found}/{total}, "
                              f"extra '?' {extra_marks}, digit runs not typed {extra_runs[:6]}")
        return 0
    except Exception as error:
        print(f"pdf_check failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
