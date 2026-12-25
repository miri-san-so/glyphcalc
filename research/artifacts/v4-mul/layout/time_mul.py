"""Orchestrator timing check: interleaved medians of non-multiplication lines, baseline fonts against candidate fonts."""

import statistics
import sys
import time

import uharfbuzz as hb

LINES = ("4×4=", "9999×9999=", "12345678901234567890×98765432109876543210=", "1×12345678901234567890=", "12345678901234567890×1=", "123456789×987654321=", "125125*12512521=", "1.5×2=")
ROUNDS = 301


def load_font(path):
    """Return a uharfbuzz font from path."""
    try:
        with open(path, "rb") as handle:
            return hb.Font(hb.Face(hb.Blob(handle.read())))
    except Exception as error:
        raise RuntimeError(f"load_font failed: {error}") from error


def shape_once(font, text):
    """Shape text once with font."""
    try:
        buffer = hb.Buffer()
        buffer.add_str(text)
        buffer.guess_segment_properties()
        hb.shape(font, buffer)
    except Exception as error:
        raise RuntimeError(f"shape_once failed: {error}") from error


def main():
    """Print median microseconds per line for baseline (argv[1]) and candidate (argv[2]) Regular fonts."""
    try:
        baseline = load_font(sys.argv[1] + "/GlyphCalc-Regular.ttf")
        candidate = load_font(sys.argv[2] + "/GlyphCalc-Regular.ttf")
        for text in LINES:
            samples = {"base": [], "cand": []}
            for _ in range(ROUNDS):
                for label, font in (("base", baseline), ("cand", candidate)):
                    start = time.perf_counter()
                    shape_once(font, text)
                    samples[label].append((time.perf_counter() - start) * 1e6)
            base_us = statistics.median(samples["base"])
            cand_us = statistics.median(samples["cand"])
            print(f"MEASURED {text:34} base {base_us:6.0f} us  cand {cand_us:6.0f} us  {100 * (cand_us / base_us - 1):+.0f}%")
    except Exception as error:
        print(f"main failed: {error}")
        raise


if __name__ == "__main__":
    main()
